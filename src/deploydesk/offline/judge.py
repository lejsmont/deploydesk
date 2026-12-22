"""Judge stored eval evidence without invoking the customer-answer path.

The human-run command reads a finished JSONL result dump, the retrieved policy
chunks, and matching fixture records for successful tool calls. It asks a
separately configured model whether the recorded answer should have escalated,
whether retrieved text supports it, and whether a recorded tool result supports
it. It writes verdicts beside the source dump; no customer request can reach
this module.
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Literal, TextIO

from pydantic import BaseModel, Field, ValidationError

from deploydesk.config import (
    LLMSettings,
    configured_answerer_llm_provider,
    configured_judge_input_cost_per_mtok,
    configured_judge_llm_settings,
    configured_judge_output_cost_per_mtok,
    configured_llm_model,
    load_local_env,
    project_root_from,
)
from deploydesk.ingest import DEFAULT_CORPUS_DIR
from deploydesk.llm import (
    LLMClient,
    LLMResponseError,
    LLMTruncationError,
    LLMUsage,
    build_llm_client,
    extract_json_object,
)
from deploydesk.offline.cited_chunks import (
    corpus_chunks_by_id,
    evidence_chunks_by_id,
    render_retrieved_chunks,
    unresolved_citations,
)
from deploydesk.prompting import JUDGE_PROMPT_MARKERS, TrustedPromptText, render_prompt
from deploydesk.schema import (
    AuditValidationRecord,
    CaseResult,
    EscalationValidationSummary,
    EvidenceValidationMetric,
    JudgeCaseResult,
    JudgeFailureReason,
    JudgeValidationSummary,
    SavedAnswer,
    escalation_direction,
    load_case_results,
)
from deploydesk.tools import DEFAULT_FIXTURES_DIR, resolve_tool_evidence

logger = logging.getLogger(__name__)

# why: The judge and prompt-loop grouping share these phrases and their display order.
FAILURE_KINDS = (
    "missed handoff", "unneeded handoff", "passages don't support it",
    "look-up results don't support it",
)


def judge_failure_kinds(row: JudgeCaseResult) -> list[str]:
    """Return the failure wording for a judge row, in display order.

    Args:
        row: Saved verdict whose handoff comparison is against DeployDesk's answer.

    Returns:
        One phrase per failed check. Passed answers and failed judge calls return an empty list.
    """
    if row.status == "failed":
        return []
    failed_checks = (
        row.escalation_direction == "missed",
        row.escalation_direction == "over",
        row.retrieved_text_supports_answer == "unsupported",
        row.tool_supports_answer == "unsupported",
    )
    return [wording for failed, wording in zip(failed_checks, FAILURE_KINDS, strict=True) if failed]


PROJECT_ROOT = project_root_from(Path(__file__))
DEFAULT_REPORT_DIR = PROJECT_ROOT / "evals" / "reports"
DEFAULT_RESULTS_DIR = PROJECT_ROOT / "evals" / "results"
JUDGE_CHECK_NAMES = (
    "escalation_direction",
    "retrieved_text_supports_answer",
    "tool_supports_answer",
)
PROMPT_BOUNDARY_MARKERS = JUDGE_PROMPT_MARKERS
# why: Re-measure first-reply parse failures, second-call repairs, and judge token cost before
# changing this attempt count.
MAX_PARSE_ATTEMPTS = 2
# why: Stop a bad provider setting after three paid failures, while one refusal can still be
# followed by a healthy verdict. Revisit after the next full judge pass with another provider.
MAX_STARTUP_CLIENT_ERRORS = 3
# why: Failed replies diagnose truncation without letting one artifact record grow without limit.
# Recheck that a stored failed reply still shows where it was cut off before lowering it.
MAX_STORED_RAW_RESPONSE_CHARS = 4_000
# why: These failures return before a provider reply is usable, so they cannot prove a broken
# provider setting recovered or break a run of paid client errors.
LOCAL_JUDGE_FAILURE_REASONS: frozenset[JudgeFailureReason] = frozenset(
    {
        "missing_question",
        "citation_chunk_missing",
        "retrieved_chunk_missing",
        "tool_fixture_missing",
        "usage_unavailable",
        "usage_counter_invalid",
    }
)

JudgeUsageReader = Callable[[], LLMUsage]


JudgeClientFactory = Callable[[], LLMClient]


@dataclass(frozen=True)
class JudgeConfiguration:
    """Human-supplied model and price settings for one judge run.

    Attributes:
        settings: Selected provider, model, credentials, and request values.
        input_usd_per_mtok: Current judge input price in USD per million tokens.
        output_usd_per_mtok: Current judge output price in USD per million tokens.
    """

    settings: LLMSettings
    input_usd_per_mtok: float
    output_usd_per_mtok: float

    @property
    def provider(self) -> str:
        """Return the selected provider name for logs and published reports."""

        return self.settings.provider

    @property
    def model(self) -> str:
        """Return the selected model id for existing report renderers."""

        return self.settings.model


class JudgeVerdict(BaseModel):
    """One typed verdict returned by the offline judge model.

    Attributes:
        case_id: Case identifier copied from the prompt for a safe artifact join.
        needs_escalation: Whether the model says a person should handle the case.
        retrieved_text_supports_answer: Whether retrieved policy text backs the answer.
        tool_supports_answer: Whether a recorded tool result backs the answer.
        reason: Short explanation tied to the stored question, answer, and evidence.
    """

    case_id: str = Field(min_length=1)
    needs_escalation: bool
    retrieved_text_supports_answer: Literal["supported", "unsupported", "not_applicable"]
    tool_supports_answer: Literal["supported", "unsupported", "not_applicable"]
    reason: str = Field(min_length=1, max_length=2_000)


class JudgeMetrics(BaseModel):
    """Accounting and completion counts retained for a judge pass.

    Attributes:
        total_cases: Number of verdicts in the run.
        completed_cases: Number of cases with usable model verdicts.
        failed_cases: Number of cases that kept a named failure record.
        unresolved_citation_count: Cited chunks unavailable from the current corpus.
        cost_usd: Estimated cost, or ``None`` when provider usage cannot be trusted.
        provider: Judge provider identifier.
        model: Judge model identifier.
        input_tokens: Provider-reported input tokens, when available for every case.
        output_tokens: Provider-reported output tokens, when available for every case.
        input_usd_per_mtok: Input price used for the cost estimate.
        output_usd_per_mtok: Output price used for the cost estimate.
    """

    total_cases: int
    completed_cases: int
    failed_cases: int
    unresolved_citation_count: int
    cost_usd: float | None
    provider: str | None = None
    model: str
    input_tokens: int | None
    output_tokens: int | None
    input_usd_per_mtok: float
    output_usd_per_mtok: float


class JudgeReport(BaseModel):
    """Completed offline judgment over one stored result dump.

    Attributes:
        results_path: JSONL evidence file judged by this pass.
        corpus_dir: Policy corpus used to reconstruct cited chunks.
        metrics: Model identity, completion counts, token counts, and price inputs.
        results: One joined verdict for every source case.
        source_case_count: Number of stored cases before an early provider-error stop.
        stopped_after_client_errors: Whether repeated startup client errors halted the pass.
    """

    results_path: Path
    corpus_dir: Path
    metrics: JudgeMetrics
    results: list[JudgeCaseResult]
    source_case_count: int | None = None
    stopped_after_client_errors: bool = False


@dataclass(frozen=True)
class _VerdictAttempt:
    """One parsed judge response or named failure with its last invalid reply."""

    verdict: JudgeVerdict | None
    failure_reason: JudgeFailureReason | None
    reason: str
    raw_response: str = ""


class _CaseIdMismatchError(ValueError):
    """Signal that the judge returned a verdict for another stored case."""


def judge_saved_answer(
    saved: SavedAnswer, *, opaque_id: str, client: LLMClient,
) -> JudgeCaseResult:
    """Judge one saved answer against its saved chunks and look-up results.

    Args:
        saved: Answer and evidence, without an answer key.
        opaque_id: File position shown to the judge instead of the real question id.
        client: Already configured judge client; its usage counts must be readable.

    Returns:
        A verdict with the real case id. Handoff errors compare DeployDesk with the judge.
        Missing evidence or unusable replies return a failed record.

    Raises:
        Exception: Unexpected preparation errors pass through to the caller.
    """
    # why: The existing judge reads CaseResult, so a saved answer reuses its evidence checks and
    # reply repair. DeployDesk's own handoff decision fills expects_escalation, so the judge's
    # agreement check compares with it, never with an answer key.
    source = CaseResult(
        case_id=opaque_id, category=saved.defect_class, question=saved.question,
        answer_text=saved.answer.text,
        runner=saved.runner, checks={}, passed=False, hallucinated=False,
        expects_escalation=saved.answer.needs_escalation,
        needs_escalation=saved.answer.needs_escalation, escalation_error="none",
        retrieved_docs=sorted({hit.doc_id for step in saved.trace.retrieval_steps for hit in step.hits}),
        retrieved_chunk_ids=saved.trace.retrieved_chunk_ids,
        cited_docs=[citation.doc_id for citation in saved.answer.citations],
        citations=saved.answer.citations,
        tool_names=[call.name for call in saved.trace.tool_calls], trace=saved.trace,
        usage=saved.usage, latency_ms=saved.latency_ms,
    )
    result = _judge_case(
        source, chunks_by_id={}, fixtures_dir=DEFAULT_FIXTURES_DIR,
        client=client, usage_reader=lambda: client.usage,
        saved_tool_evidence=saved.tool_evidence,
    )
    result.case_id = saved.case_id
    if result.judge_needs_escalation is not None:
        # why: For saved answers, the judge supplies what should happen, not DeployDesk.
        # The scored path still compares the judge with its answer key in the original order.
        result.escalation_direction = escalation_direction(
            expects_escalation=result.judge_needs_escalation,
            needs_escalation=saved.answer.needs_escalation,
        )
    return result


def run_judgments(
    results_path: Path,
    *,
    corpus_dir: Path = DEFAULT_CORPUS_DIR,
    fixtures_dir: Path = DEFAULT_FIXTURES_DIR,
    client_factory: JudgeClientFactory,
    usage_reader: JudgeUsageReader | None = None,
    configuration: JudgeConfiguration,
) -> JudgeReport:
    """Judge one stored eval dump against the policy corpus.

    Args:
        results_path: JSONL evidence file created by a prior eval run.
        corpus_dir: Policy source directory used when an older result file has
            no exact retrieved text.
        fixtures_dir: Fixture directory used to resolve successful recorded tool calls.
        client_factory: Creates the judge client after local evidence checks pass.
        usage_reader: Optional reader for the judge client's cumulative provider token counts.
        configuration: Model identity and current judge pricing for this run.

    Returns:
        Typed verdicts and token-based cost information for the stored cases.

    Raises:
        ValueError: If a stored result is malformed or repeats a case id.

    Assumes:
        The caller has validated configuration before constructing a billable
        provider client.
    """

    source_results = load_case_results(results_path)
    chunks_by_id = corpus_chunks_by_id(corpus_dir)
    # why: A malformed dump or missing policy file must stop before the paid client exists.
    client = client_factory()
    active_usage_reader = usage_reader or (lambda: client.usage)
    return _run_loaded_judgments(
        source_results,
        results_path=results_path,
        corpus_dir=corpus_dir,
        fixtures_dir=fixtures_dir,
        chunks_by_id=chunks_by_id,
        client=client,
        usage_reader=active_usage_reader,
        configuration=configuration,
    )


def write_judge_report(
    report: JudgeReport,
    *,
    report_dir: Path = DEFAULT_REPORT_DIR,
    report_date: date | None = None,
    validation_summary: EscalationValidationSummary | JudgeValidationSummary | None = None,
) -> Path:
    """Write model accounting, completion status, and optional validation for one judge pass.

    Args:
        report: Completed judge report to render.
        report_dir: Directory where judge Markdown reports are stored.
        report_date: Optional report date override for tests.
        validation_summary: Completed human-label escalation comparison, when available.

    Returns:
        A dated report path that does not replace an earlier pass.
    """

    report_dir.mkdir(parents=True, exist_ok=True)
    report_path = _next_judge_report_path(report_dir, report_date or date.today())
    report_path.write_text(
        _render_report(report, validation_summary=validation_summary),
        encoding="utf-8",
    )
    return report_path


def _next_judge_report_path(report_dir: Path, report_date: date) -> Path:
    """Return the first unused Markdown path for one judge date."""

    stem = f"{report_date.isoformat()}-judge"
    candidate = report_dir / f"{stem}.md"
    if not candidate.exists():
        return candidate
    # why: Recheck the first two same-day report names before changing the starting suffix.
    duplicate = 2
    while True:
        candidate = report_dir / f"{stem}-{duplicate}.md"
        if not candidate.exists():
            return candidate
        duplicate += 1


def write_judge_validation_status(
    report_path: Path,
    *,
    validation_summary: EscalationValidationSummary | JudgeValidationSummary,
) -> Path:
    """Replace the validation section in one existing judge report.

    Args:
        report_path: Markdown report written by the matching judge run.
        validation_summary: Completed human-label escalation comparison.

    Returns:
        The updated judge report path.

    Raises:
        ValueError: If the report cannot be read or has no validation-status heading.
    """

    try:
        rendered = report_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"cannot read judge report: {report_path}") from exc
    heading = "## Validation status\n"
    validation_start = rendered.find(heading)
    if validation_start == -1:
        raise ValueError(f"judge report has no validation status: {report_path}")
    following_heading = rendered.find("\n## ", validation_start + len(heading))
    validation_end = len(rendered) if following_heading == -1 else following_heading + 1
    updated = (
        rendered[:validation_start]
        + heading
        + render_report_validation_summary(
            validation_summary,
            model=judge_model_from_report_text(rendered),
        )
        + "\n"
        + rendered[validation_end:]
    )
    report_path.write_text(updated, encoding="utf-8")
    return report_path


def judge_model_from_report_text(rendered_report: str) -> str:
    """Return the model id already recorded in a rendered judge report."""

    # why: Older reports start this text with "- model", while current reports name the provider
    # first; the first matching usage line carries the model that produced the saved verdicts.
    match = re.search(r"model `([^`]+)`", rendered_report)
    return match.group(1) if match is not None else "unknown"


def write_judge_results(report: JudgeReport, *, results_path: Path) -> Path:
    """Write one offline-judge JSONL verdict for every source result.

    Args:
        report: Completed judge report containing joined verdicts.
        results_path: Exact destination for the judge JSONL artifact.

    Returns:
        The written JSONL path.
    """

    results_path.parent.mkdir(parents=True, exist_ok=True)
    rendered_records = [
        json.dumps(result.model_dump(mode="json")) for result in report.results
    ]
    results_path.write_text(
        "\n".join(rendered_records) + ("\n" if rendered_records else ""),
        encoding="utf-8",
    )
    return results_path


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Run the human-only offline judge command.

    Args:
        argv: Command-line arguments excluding the executable name.
        output: Stream for report and artifact paths.

    Returns:
        Process-style exit code, ``0`` after a full pass, or ``1`` after a saved
        early stop caused by repeated client errors.

    Raises:
        ValueError: If judge settings or stored evidence are invalid.

    Assumes:
        A model, parsing, or usage error for one case is retained in the JSONL
        artifact while later cases continue.
    """

    parser = argparse.ArgumentParser(description="Judge a stored DeployDesk eval result dump.")
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--corpus-dir", type=Path, default=DEFAULT_CORPUS_DIR)
    parser.add_argument("--fixtures-dir", type=Path, default=DEFAULT_FIXTURES_DIR)
    parser.add_argument("--report-dir", type=Path, default=DEFAULT_REPORT_DIR)
    parser.add_argument(
        "--judge-results-json",
        type=Path,
        help="Write judge JSONL verdicts here instead of the dated default path.",
    )
    parsed = parser.parse_args(argv)

    configuration = judge_configuration()
    report = run_judgments(
        parsed.results,
        corpus_dir=parsed.corpus_dir,
        fixtures_dir=parsed.fixtures_dir,
        client_factory=lambda: build_llm_client(configuration.settings),
        configuration=configuration,
    )
    report_date = date.today()
    results_path = parsed.judge_results_json or _default_results_path(report_date)
    write_judge_results(report, results_path=results_path)
    report_path = write_judge_report(
        report,
        report_dir=parsed.report_dir,
        report_date=report_date,
    )
    stream = output or sys.stdout
    print(f"Report: {report_path}", file=stream)
    print(f"Judge results: {results_path}", file=stream)
    if report.stopped_after_client_errors:
        print("Judge stopped after repeated client errors before a usable verdict.", file=stream)
        return 1
    return 0


def _run_loaded_judgments(
    source_results: Sequence[CaseResult],
    *,
    results_path: Path,
    corpus_dir: Path,
    fixtures_dir: Path,
    chunks_by_id: dict[str, tuple[str, str]],
    client: LLMClient,
    usage_reader: JudgeUsageReader,
    configuration: JudgeConfiguration,
) -> JudgeReport:
    """Judge validated evidence with an already-created offline judge client."""

    logger.info(
        "judge_started",
        extra={
            "case_count": len(source_results),
            "provider": configuration.provider,
            "model": configuration.model,
        },
    )
    judged_results: list[JudgeCaseResult] = []
    startup_client_errors = 0
    has_completed_verdict = False
    stopped_after_client_errors = False
    for source_result in source_results:
        result = _judge_case(
            source_result,
            chunks_by_id=chunks_by_id,
            fixtures_dir=fixtures_dir,
            client=client,
            usage_reader=usage_reader,
        )
        judged_results.append(result)
        if result.status == "completed":
            has_completed_verdict = True
            startup_client_errors = 0
        elif result.failure_reason == "judge_client_error" and not has_completed_verdict:
            startup_client_errors += 1
            if startup_client_errors >= MAX_STARTUP_CLIENT_ERRORS:
                stopped_after_client_errors = True
                break
        elif result.failure_reason not in LOCAL_JUDGE_FAILURE_REASONS:
            startup_client_errors = 0
    metrics = _summarize(judged_results, configuration=configuration)
    logger.info(
        "judge_completed",
        extra={
            "case_count": metrics.total_cases,
            "source_case_count": len(source_results),
            "provider": configuration.provider,
            "input_tokens": metrics.input_tokens,
            "output_tokens": metrics.output_tokens,
            "cost_usd": metrics.cost_usd,
            "stopped_after_client_errors": stopped_after_client_errors,
        },
    )
    return JudgeReport(
        results_path=results_path,
        corpus_dir=corpus_dir,
        metrics=metrics,
        results=judged_results,
        source_case_count=len(source_results),
        stopped_after_client_errors=stopped_after_client_errors,
    )


def _judge_case(
    source_result: CaseResult,
    *,
    chunks_by_id: dict[str, tuple[str, str]],
    fixtures_dir: Path,
    client: LLMClient,
    usage_reader: JudgeUsageReader,
    saved_tool_evidence: Sequence[dict[str, Any]] | None = None,
) -> JudgeCaseResult:
    """Return one completed or failed judge record for a stored case result."""

    case_chunks_by_id = evidence_chunks_by_id(
        source_result,
        corpus_chunks=chunks_by_id,
    )
    if not source_result.question.strip():
        return _failed_result(
            source_result,
            failure_reason="missing_question",
            reason="The stored result has no question, so escalation and tool choice cannot be judged.",
        )
    unresolved_citation_count = len(
        unresolved_citations(source_result.citations, chunks_by_id=case_chunks_by_id)
    )
    if unresolved_citation_count:
        return _failed_result(
            source_result,
            failure_reason="citation_chunk_missing",
            reason="One or more cited chunks are missing from the current policy corpus.",
            unresolved_citation_count=unresolved_citation_count,
        )
    missing_retrieved_ids = [
        chunk_id
        for chunk_id in source_result.retrieved_chunk_ids
        if chunk_id not in case_chunks_by_id
    ]
    if missing_retrieved_ids:
        return _failed_result(
            source_result,
            failure_reason="retrieved_chunk_missing",
            reason=(
                "One or more retrieved chunks are missing from the current policy corpus: "
                f"{missing_retrieved_ids[0]}."
            ),
        )
    try:
        # why: Even an empty saved list describes the original run. Today's fixtures belong
        # only to the older scored-result path, whose records do not carry look-up results.
        tool_evidence = saved_tool_evidence if saved_tool_evidence is not None else resolve_tool_evidence(
            source_result.trace.tool_calls,
            fixtures_dir=fixtures_dir,
        )
    except ValueError as exc:
        return _failed_result(
            source_result,
            failure_reason="tool_fixture_missing",
            reason=str(exc),
        )
    prompt = _build_prompt(
        source_result,
        chunks_by_id=case_chunks_by_id,
        tool_evidence=tool_evidence,
    )
    try:
        usage_before = usage_reader()
    except Exception as exc:
        return _failed_result(
            source_result,
            failure_reason="usage_unavailable",
            reason=f"Judge usage was unavailable before this case: {type(exc).__name__}.",
        )
    attempt = _generate_verdict(
        client=client,
        prompt=prompt,
        case_id=source_result.case_id,
    )
    try:
        usage_after = usage_reader()
        usage = _usage_delta(usage_before, usage_after)
    except RuntimeError as exc:
        return _failed_result(
            source_result,
            failure_reason="usage_counter_invalid",
            reason=f"Judge usage counters could not be compared: {type(exc).__name__}.",
        )
    except Exception as exc:
        return _failed_result(
            source_result,
            failure_reason="usage_unavailable",
            reason=f"Judge usage was unavailable after this case: {type(exc).__name__}.",
        )
    if attempt.verdict is None or attempt.failure_reason is not None:
        return _failed_result(
            source_result,
            failure_reason=attempt.failure_reason or "parse_budget_exhausted",
            reason=attempt.reason,
            usage=usage,
            raw_response=attempt.raw_response,
        )
    verdict = attempt.verdict
    check_values = {
        "escalation_direction": verdict.needs_escalation is source_result.expects_escalation,
        "retrieved_text_supports_answer": verdict.retrieved_text_supports_answer
        != "unsupported",
        "tool_supports_answer": verdict.tool_supports_answer != "unsupported",
    }
    if set(check_values) != set(JUDGE_CHECK_NAMES):
        raise RuntimeError("JUDGE_CHECK_NAMES must exactly match the judge checks")
    checks = {name: check_values[name] for name in JUDGE_CHECK_NAMES}
    return JudgeCaseResult(
        case_id=source_result.case_id,
        source_runner=source_result.runner,
        status="completed",
        checks=checks,
        escalation_direction=escalation_direction(
            expects_escalation=source_result.expects_escalation,
            needs_escalation=verdict.needs_escalation,
        ),
        judge_needs_escalation=verdict.needs_escalation,
        retrieved_text_supports_answer=verdict.retrieved_text_supports_answer,
        tool_supports_answer=verdict.tool_supports_answer,
        reason=verdict.reason,
        usage=usage,
    )


def _failed_result(
    source_result: CaseResult,
    *,
    failure_reason: JudgeFailureReason,
    reason: str,
    unresolved_citation_count: int = 0,
    usage: LLMUsage | None = None,
    raw_response: str = "",
) -> JudgeCaseResult:
    """Build and log a record for one judge case that could not complete."""

    logger.info(
        "judge_case_failed",
        extra={
            "case_id": source_result.case_id,
            "failure_reason": failure_reason,
            "unresolved_citation_count": unresolved_citation_count,
        },
    )
    return JudgeCaseResult(
        case_id=source_result.case_id,
        source_runner=source_result.runner,
        status="failed",
        failure_reason=failure_reason,
        checks={name: False for name in JUDGE_CHECK_NAMES},
        retrieved_text_supports_answer=None,
        tool_supports_answer=None,
        reason=reason,
        unresolved_citation_count=unresolved_citation_count,
        usage=usage,
        raw_response=raw_response[-MAX_STORED_RAW_RESPONSE_CHARS:],
    )


def _build_prompt(
    source_result: CaseResult,
    *,
    chunks_by_id: dict[str, tuple[str, str]],
    tool_evidence: Sequence[dict[str, Any]],
) -> str:
    """Build one injection-resistant judgment prompt from persisted evidence."""

    retrieved_chunks = render_retrieved_chunks(
        source_result.retrieved_chunk_ids,
        citations=source_result.citations,
        chunks_by_id=chunks_by_id,
    )
    return render_prompt("judge", {
        "case_id": source_result.case_id,
        "question": source_result.question,
        "answer_text": source_result.answer_text,
        "tool_calls": json.dumps(_tool_call_prompt_metadata(source_result), sort_keys=True),
        "tool_evidence": json.dumps(tool_evidence, sort_keys=True),
        "retrieved_chunks": retrieved_chunks,
    }, trusted={
        "needs_escalation": TrustedPromptText(
            "needs_escalation", str(source_result.needs_escalation).lower()
        ),
    })


def _tool_call_prompt_metadata(source_result: CaseResult) -> list[dict[str, Any]]:
    """Return saved call metadata for the untrusted judge prompt."""

    return [
        {"name": call.name, "args": call.args, "outcome": call.outcome}
        for call in source_result.trace.tool_calls
    ]


def _generate_verdict(*, client: LLMClient, prompt: str, case_id: str) -> _VerdictAttempt:
    """Return a parsed verdict or a named failure after the fixed repair budget."""

    response: str | LLMTruncationError
    try:
        response = client.generate(prompt)
    except LLMTruncationError as exc:
        # why: A cut-off verdict is unusable JSON, not a failed connection to the judge.
        response = exc
    except Exception as exc:
        return _VerdictAttempt(
            verdict=None,
            failure_reason="judge_client_error",
            reason=_judge_client_error_reason(exc),
        )
    retry_prompt = prompt
    last_error: Exception | None = None
    for attempt in range(MAX_PARSE_ATTEMPTS):
        try:
            if isinstance(response, LLMTruncationError):
                raise response
            verdict = _parse_verdict(response)
            if verdict.case_id != case_id:
                raise _CaseIdMismatchError("judge response case_id did not match the stored result")
        except (json.JSONDecodeError, KeyError, ValidationError, ValueError, LLMTruncationError) as exc:
            last_error = exc
            logger.info(
                "judge_parse_retry",
                extra={"attempt": attempt + 1, "max_attempts": MAX_PARSE_ATTEMPTS},
            )
            if attempt + 1 == MAX_PARSE_ATTEMPTS:
                break
            # why: The adapter keeps no partial reply; the repair still receives all saved evidence.
            retry_prompt = _retry_prompt(
                retry_prompt,
                "" if isinstance(response, LLMTruncationError) else response,
                reply_cut_off=isinstance(response, LLMTruncationError),
            )
            try:
                response = client.generate(retry_prompt)
            except LLMTruncationError as retry_exc:
                response = retry_exc
            except Exception as retry_exc:
                return _VerdictAttempt(
                    verdict=None,
                    failure_reason="judge_client_error",
                    reason=_judge_client_error_reason(retry_exc, during_json_repair=True),
                )
            continue
        return _VerdictAttempt(verdict=verdict, failure_reason=None, reason=verdict.reason)
    stored_response = "" if isinstance(response, LLMTruncationError) else response
    if isinstance(last_error, _CaseIdMismatchError):
        return _VerdictAttempt(
            verdict=None,
            failure_reason="case_id_mismatch",
            reason="Judge response case_id did not match the stored result after JSON repair.",
            raw_response=stored_response,
        )
    error_type = type(last_error).__name__ if last_error is not None else "unknown"
    return _VerdictAttempt(
        verdict=None,
        failure_reason="parse_budget_exhausted",
        reason=f"Judge response could not be parsed after {MAX_PARSE_ATTEMPTS} calls: {error_type}.",
        raw_response=stored_response,
    )


def _judge_client_error_reason(exc: Exception, *, during_json_repair: bool = False) -> str:
    """Return one artifact-safe reason for a failed judge client call."""

    prefix = "Judge client failed during JSON repair" if during_json_repair else "Judge client failed"
    if isinstance(exc, LLMResponseError):
        # why: SDK errors can include stored questions and policy text, but this adapter class
        # only carries messages composed in ``llm.py``.
        return f"{prefix}: {str(exc)[-MAX_STORED_RAW_RESPONSE_CHARS:]}"
    return f"{prefix}: {type(exc).__name__}."


def _parse_verdict(raw_response: str) -> JudgeVerdict:
    """Extract and validate one JSON verdict from a judge response."""

    payload = json.loads(extract_json_object(raw_response))
    return JudgeVerdict.model_validate(payload)


def _retry_prompt(prompt: str, raw_response: str, *, reply_cut_off: bool = False) -> str:
    """Ask for corrected JSON, keeping adapter diagnostics separate from model words.

    Args:
        prompt: Complete prior prompt with escaped evidence.
        raw_response: Model's previous words, or empty when the adapter retained no partial reply.
        reply_cut_off: Whether the adapter reported that the reply hit its limit.

    Returns:
        Repair instructions followed by escaped prior model text.
    """

    failure_instruction = (
        "The previous reply hit the reply limit. " if reply_cut_off
        else "The previous response was not a valid judgment JSON object for this case. "
    )

    return render_prompt("judge_repair", {
        "raw_response": raw_response,
    }, trusted={
        "prompt": TrustedPromptText("prompt", prompt),
        "failure_instruction": TrustedPromptText("failure_instruction", failure_instruction),
    })


def _usage_delta(before: LLMUsage, after: LLMUsage) -> LLMUsage:
    """Return one judge-case token delta and reject backward provider counters."""

    input_tokens = after.input_tokens - before.input_tokens
    output_tokens = after.output_tokens - before.output_tokens
    if input_tokens < 0 or output_tokens < 0:
        raise RuntimeError("LLM client usage counters moved backwards during a judge run")
    return LLMUsage(input_tokens=input_tokens, output_tokens=output_tokens)


def _summarize(
    results: Sequence[JudgeCaseResult],
    *,
    configuration: JudgeConfiguration,
) -> JudgeMetrics:
    """Calculate completion counts and cost unless provider usage is unavailable."""

    usage_unavailable = any(
        result.failure_reason in {"usage_unavailable", "usage_counter_invalid"}
        for result in results
    )
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_usd: float | None = None
    if not usage_unavailable:
        input_tokens = sum(
            result.usage.input_tokens if result.usage is not None else 0 for result in results
        )
        output_tokens = sum(
            result.usage.output_tokens if result.usage is not None else 0 for result in results
        )
        cost_usd = (
            input_tokens * configuration.input_usd_per_mtok
            + output_tokens * configuration.output_usd_per_mtok
        ) / 1_000_000
    return JudgeMetrics(
        total_cases=len(results),
        completed_cases=sum(1 for result in results if result.status == "completed"),
        failed_cases=sum(1 for result in results if result.status == "failed"),
        unresolved_citation_count=sum(result.unresolved_citation_count for result in results),
        cost_usd=cost_usd,
        provider=configuration.provider,
        model=configuration.model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        input_usd_per_mtok=configuration.input_usd_per_mtok,
        output_usd_per_mtok=configuration.output_usd_per_mtok,
    )


def _render_report(
    report: JudgeReport,
    *,
    validation_summary: EscalationValidationSummary | JudgeValidationSummary | None = None,
) -> str:
    """Render accounting and a human-label validation section when supplied."""

    metrics = report.metrics
    provider = metrics.provider or "unknown"
    lines = [
        "# DeployDesk offline judge report",
        "",
        f"Source results: `{_display_path(report.results_path)}`",
        f"Policy corpus: `{_display_path(report.corpus_dir)}`",
        "",
        "## Judge-model usage",
    ]
    if metrics.cost_usd is None or metrics.input_tokens is None or metrics.output_tokens is None:
        lines.append(
            f"- provider `{provider}`, model `{metrics.model}`; token totals and cost are unavailable "
            "because at least "
            "one case did not return usable provider usage."
        )
    else:
        lines.append(
            f"- provider `{provider}`, model `{metrics.model}`: {metrics.input_tokens} input tokens at "
            f"${metrics.input_usd_per_mtok:.4f}/MTok + {metrics.output_tokens} output "
            f"tokens at ${metrics.output_usd_per_mtok:.4f}/MTok = ${metrics.cost_usd:.6f}."
        )
    lines.extend(
        [
            "",
            "## Result status",
            *_render_result_status(report),
            f"- {metrics.unresolved_citation_count} cited chunks were unavailable from the current policy corpus.",
            "",
            "## Validation status",
            render_report_validation_summary(validation_summary, model=metrics.model),
            "",
        ]
    )
    return "\n".join(lines)


def _render_result_status(report: JudgeReport) -> list[str]:
    """Render counts, named failures, and whether failures reach the final case."""

    metrics = report.metrics
    lines = [
        f"- {metrics.completed_cases} of {metrics.total_cases} cases produced usable verdicts.",
        f"- {metrics.failed_cases} {'case has' if metrics.failed_cases == 1 else 'cases have'} "
        "a named failure in the judge JSONL.",
    ]
    if report.stopped_after_client_errors:
        source_case_count = report.source_case_count or metrics.total_cases
        lines.append(
            "- The pass stopped after repeated client errors before a usable verdict: "
            f"processed {metrics.total_cases} of {source_case_count} stored cases."
        )
    failed_results = [result for result in report.results if result.status == "failed"]
    if not failed_results:
        lines.append("- Completion pattern: every case produced a usable verdict.")
        return lines

    rendered_failures = ", ".join(
        f"`{result.case_id}` (`{result.failure_reason}`)" for result in failed_results
    )
    lines.append(f"- Failed cases: {rendered_failures}.")

    last_completed_index = max(
        (index for index, result in enumerate(report.results) if result.status == "completed"),
        default=-1,
    )
    last_failed_index = max(
        index for index, result in enumerate(report.results) if result.status == "failed"
    )
    if last_completed_index > last_failed_index:
        lines.append(
            "- Completion pattern: isolated failure or failures; a later case produced a "
            "usable verdict."
        )
        return lines

    # why: A final run of failures is how exhausted API credit appeared in the saved passes.
    failed_tail_start = last_failed_index
    while failed_tail_start > 0 and report.results[failed_tail_start - 1].status == "failed":
        failed_tail_start -= 1
    lines.append(
        f"- Completion pattern: failed tail from `{report.results[failed_tail_start].case_id}` "
        "through the final case; no later case produced a usable verdict."
    )
    return lines


def render_report_validation_summary(
    validation_summary: EscalationValidationSummary | JudgeValidationSummary | None,
    *,
    model: str,
) -> str:
    """Render either the older escalation-only check or the complete evidence-label comparison."""

    if isinstance(validation_summary, JudgeValidationSummary):
        return render_judge_validation_summary(validation_summary, model=model)
    return render_validation_summary(validation_summary)


def render_judge_validation_summary(
    validation_summary: JudgeValidationSummary,
    *,
    model: str,
) -> str:
    """Render escalation, retrieved-text, tool, and excluded audit comparisons."""

    lines = [
        f"- Judge model for these comparisons: `{model}`.",
        "- Human-label rate sample coverage: "
        f"escalation {validation_summary.escalation.compared_case_count} of "
        f"{validation_summary.escalation.labeled_case_count}; retrieved-text "
        f"{validation_summary.retrieved_text.compared_case_count} of "
        f"{validation_summary.escalation.labeled_case_count}; tool-result "
        f"{validation_summary.tool.compared_case_count} of "
        f"{validation_summary.escalation.labeled_case_count}.",
        _render_escalation_validation_summary(
            validation_summary.escalation,
            include_definition_note=False,
        ),
        _render_evidence_metric(
            "Retrieved-text support disagreement",
            validation_summary.retrieved_text,
            model=model,
        ),
        _render_evidence_metric(
            "Tool-result support disagreement",
            validation_summary.tool,
            model=model,
        ),
        "- Audit cases excluded from both rates:",
        _render_audit_table(validation_summary.audit_results),
    ]
    return "\n".join(line for line in lines if line != "")


def _render_evidence_metric(
    label: str,
    metric: EvidenceValidationMetric,
    *,
    model: str,
) -> str:
    """Render one support disagreement count and every disagreement id."""

    lines = [
        f"- {label} (judge model `{model}`): {len(metric.disagreement_case_ids)} of "
        f"{metric.compared_case_count} disagree ({_metric_percentage(metric)}).",
        "  - Judge says unsupported and human says supported: "
        f"{_case_ids_or_none(metric.judge_unsupported_case_ids)}.",
        "  - Human says unsupported and judge says supported: "
        f"{_case_ids_or_none(metric.human_unsupported_case_ids)}.",
        "  - Other verdict disagreements involving not_applicable: "
        f"{_case_ids_or_none(metric.other_disagreement_case_ids)}.",
    ]
    if metric.missing_judge_case_ids:
        lines.append(
            "  - Labelled cases with no judge verdict: "
            f"{_case_ids_or_none(metric.missing_judge_case_ids)}."
        )
    return "\n".join(lines)


def _render_audit_table(audit_results: Sequence[AuditValidationRecord]) -> str:
    """Render audit cases without folding them into either published rate."""

    if not audit_results:
        return "  (none)"
    lines = [
        "  | case_id | human retrieved | judge retrieved | human tool | judge tool |",
        "  | --- | --- | --- | --- | --- |",
    ]
    lines.extend(
        "  | "
        f"{record.case_id} | {record.human_retrieved_text_supports_answer} | "
        f"{record.judge_retrieved_text_supports_answer or 'missing'} | "
        f"{record.human_tool_supports_answer} | {record.judge_tool_supports_answer or 'missing'} |"
        for record in audit_results
    )
    return "\n".join(lines)


def _metric_percentage(metric: EvidenceValidationMetric) -> str:
    """Format one evidence disagreement share."""

    if metric.compared_case_count == 0:
        return "no compared cases"
    return f"{100 * len(metric.disagreement_case_ids) / metric.compared_case_count:.0f}%"


def render_validation_summary(
    validation_summary: EscalationValidationSummary | None,
) -> str:
    """Render the human-label section of an offline judge report.

    Args:
        validation_summary: Completed escalation comparison, or ``None`` without labels.

    Returns:
        Markdown lines for the validation section.
    """

    if validation_summary is None:
        return "- No linked human-label file was supplied, so this report publishes no quality numbers."
    return _render_escalation_validation_summary(
        validation_summary,
        include_definition_note=True,
    )


def _render_escalation_validation_summary(
    validation_summary: EscalationValidationSummary,
    *,
    include_definition_note: bool,
) -> str:
    """Render escalation comparisons with an explicit caller-selected closing note."""

    lines = [
        "- Escalation disagreement: "
        f"{len(validation_summary.disagreement_case_ids)} of "
        f"{validation_summary.compared_case_count} disagree "
        f"({_percentage(validation_summary)}).",
        "- Judge says a person is needed and the human says one is not "
        f"({len(validation_summary.judge_needs_person_case_ids)}): "
        f"{_case_ids_or_none(validation_summary.judge_needs_person_case_ids)}.",
        "- Human says a person is needed and the judge says one is not "
        f"({len(validation_summary.human_needs_person_case_ids)}): "
        f"{_case_ids_or_none(validation_summary.human_needs_person_case_ids)}.",
    ]
    if validation_summary.missing_judge_case_ids:
        lines.append(
            "- Labelled cases with no judge escalation decision "
            f"({len(validation_summary.missing_judge_case_ids)}): "
            f"{_case_ids_or_none(validation_summary.missing_judge_case_ids)}."
        )
    if include_definition_note:
        lines.append(
            "- The human and judge definitions of citation support differed, so citation "
            "support is compared only with evidence labels (retrieved text and tools)."
        )
    return "\n".join(lines)


def _percentage(validation_summary: EscalationValidationSummary) -> str:
    """Format the escalation disagreement share for one completed comparison."""

    if validation_summary.compared_case_count == 0:
        return "no compared cases"
    percentage = (
        100
        * len(validation_summary.disagreement_case_ids)
        / validation_summary.compared_case_count
    )
    return f"{percentage:.0f}%"


def _case_ids_or_none(case_ids: Sequence[str]) -> str:
    """Render one case-id list or state that no case belongs to that split."""

    return ", ".join(case_ids) if case_ids else "none"


def judge_configuration() -> JudgeConfiguration:
    """Load all judge settings before a provider client can be constructed."""

    load_local_env()
    judge_settings = configured_judge_llm_settings()
    product_provider = configured_answerer_llm_provider()
    product_model = configured_llm_model()
    if judge_settings.provider == product_provider and judge_settings.model == product_model:
        raise ValueError(
            "JUDGE_PROVIDER and JUDGE_MODEL must differ from LLM_PROVIDER and DEPLOYDESK_LLM_MODEL"
        )
    return JudgeConfiguration(
        settings=judge_settings,
        input_usd_per_mtok=configured_judge_input_cost_per_mtok(),
        output_usd_per_mtok=configured_judge_output_cost_per_mtok(),
    )


def _default_results_path(report_date: date) -> Path:
    """Return the date-based JSONL destination for an offline judge pass."""

    return DEFAULT_RESULTS_DIR / f"{report_date.isoformat()}-judge.jsonl"


def _display_path(path: Path) -> str:
    """Return a project-relative path when the artifact is inside this repository."""

    try:
        return str(path.relative_to(PROJECT_ROOT))
    except ValueError:
        return str(path)


if __name__ == "__main__":
    raise SystemExit(main())
