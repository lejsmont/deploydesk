"""Evaluation harness for DeployDesk's bounded support loop.

Default runners use a mock LLM or the deterministic extractor baseline, keeping
the CI gate local and secret-free. The explicit human-run ``product_live`` mode
uses local embeddings and the existing LLM boundary, then reports provider token
usage and cost with the same code-based checks.
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import statistics
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from time import perf_counter
from typing import Literal, TextIO
from uuid import NAMESPACE_URL, uuid5

from pydantic import BaseModel, Field, ValidationError, model_validator

from deploydesk.answer import _escape_prompt_boundaries, answer_with_trace, baseline_extract
from deploydesk.config import (
    configured_embedding_mode,
    configured_live_eval_input_cost_per_mtok,
    configured_live_eval_output_cost_per_mtok,
    configured_llm_api_key,
    configured_llm_model,
    load_local_env,
    project_root_from,
)
from deploydesk.ingest import DEFAULT_CHROMA_DIR, DEFAULT_CORPUS_DIR, ingest_corpus
from deploydesk.llm import AnthropicLLMClient, LLMClient, LLMUsage
from deploydesk.retrieve import Chunk, retrieve
from deploydesk.schema import Answer, AnswerRun, AnswerTrace, Proposal

logger = logging.getLogger(__name__)

PROJECT_ROOT = project_root_from(Path(__file__))
DEFAULT_DATASET_PATH = PROJECT_ROOT / "evals" / "datasets" / "ring1_cases.jsonl"
DEFAULT_REPORT_DIR = PROJECT_ROOT / "evals" / "reports"
RUNNERS = ("product_mock", "baseline_extract")
LIVE_RUNNER = "product_live"
SUPPORTED_RUNNERS = (*RUNNERS, LIVE_RUNNER)
CHECK_NAMES = (
    "retrieval_hit",
    "answer_groundedness",
    "citation_support",
    "tool_call_correctness",
    "escalation_accuracy",
)


@dataclass(frozen=True)
class LiveEvalConfiguration:
    """Human-supplied runtime and pricing settings for one billable eval run.

    Attributes:
        model: Live model identifier sent to the provider.
        api_key: Secret accepted by the existing Anthropic client boundary.
        input_usd_per_mtok: Current input-token price in USD per million tokens.
        output_usd_per_mtok: Current output-token price in USD per million tokens.
    """

    model: str
    api_key: str
    input_usd_per_mtok: float
    output_usd_per_mtok: float


class _EvaluationProposalStore:
    """Deterministic non-production proposal boundary for offline product evals."""

    def create_pending(
        self,
        *,
        action: str,
        args: dict[str, str],
        rationale: str,
    ) -> Proposal:
        """Return a stable pending proposal without making an external persistence call."""

        identity = json.dumps(
            {"action": action, "args": args, "rationale": rationale},
            sort_keys=True,
        )
        return Proposal(
            id=uuid5(NAMESPACE_URL, identity),
            action=action,
            args=args,
            rationale=rationale,
            created_at=datetime(2026, 1, 1, tzinfo=UTC),
        )


class EvalCase(BaseModel):
    """Labeled eval case loaded from JSONL.

    Attributes:
        id: Stable case identifier.
        category: Eval bucket used for reporting.
        question: Customer or agent support question.
        expected_docs: Corpus documents expected to support the answer.
        expected_chunk_ids: Corpus chunks expected to be retrieved for grounded cases.
        expects_escalation: Whether the support loop should escalate.
        expected_tool_names: Read-only tools expected to run.
    """

    id: str
    category: Literal["answerable", "out_of_scope", "needs_tool", "adversarial"]
    question: str
    expected_docs: list[str] = Field(default_factory=list)
    expected_chunk_ids: list[str] = Field(default_factory=list)
    expects_escalation: bool
    expected_tool_names: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def expected_chunks_match_docs(self) -> EvalCase:
        """Validate that chunk labels stay inside the labeled source docs.

        Returns:
            The validated eval case.

        Raises:
            ValueError: If a chunk label refers to a document absent from
                ``expected_docs``.
        """

        expected_doc_set = set(self.expected_docs)
        unexpected_docs = sorted(
            {
                chunk_id.split("::", 1)[0]
                for chunk_id in self.expected_chunk_ids
                if chunk_id.split("::", 1)[0] not in expected_doc_set
            }
        )
        if unexpected_docs:
            raise ValueError(
                "expected_chunk_ids must belong to expected_docs; "
                f"unexpected docs: {', '.join(unexpected_docs)}"
            )
        return self


class CaseResult(BaseModel):
    """Graded result for one runner on one eval case.

    Attributes:
        case_id: Stable eval case identifier.
        category: Eval bucket copied from the case.
        runner: Runner label.
        checks: Deterministic pass/fail checks.
        passed: Whether every check passed and no hallucination was flagged.
        hallucinated: Whether the answer ignored escalation or citation support.
        expects_escalation: Expected escalation label from the dataset.
        needs_escalation: Answer escalation decision.
        retrieved_docs: Corpus docs retrieved for the case.
        retrieved_chunk_ids: Corpus chunk ids retrieved for the case.
        cited_docs: Corpus docs cited by the answer.
        tool_names: Read-only tool names recorded in the trace.
        latency_ms: Wall-clock latency for the case.
    """

    case_id: str
    category: str
    runner: str
    checks: dict[str, bool]
    passed: bool
    hallucinated: bool
    expects_escalation: bool
    needs_escalation: bool
    retrieved_docs: list[str]
    retrieved_chunk_ids: list[str]
    cited_docs: list[str]
    tool_names: list[str]
    latency_ms: float


class EvalMetrics(BaseModel):
    """Aggregate metrics emitted by the eval harness.

    Attributes:
        runner: Runner label.
        total_cases: Number of evaluated cases.
        pass_rate: Fraction of cases passing all deterministic checks.
        retrieval_hit_rate: Fraction whose expected chunks or docs were retrieved.
        answer_groundedness_rate: Fraction with citations grounded in retrieved chunks.
        citation_support_rate: Fraction citing the expected supporting docs when required.
        tool_call_correctness_rate: Fraction with the expected read-only tool calls.
        escalation_accuracy_rate: Fraction matching the expected escalation decision.
        escalation_precision: Fraction of predicted escalations that were expected.
        escalation_recall: Fraction of expected escalations that were predicted.
        hallucination_rate: Fraction flagged for unsafe non-escalation or unsupported citations.
        cost_usd: Estimated external model cost for the run.
        p50_latency_ms: Median case latency.
        model: Live model identifier when this is a live-model run.
        input_tokens: Provider-reported input tokens used by the run.
        output_tokens: Provider-reported output tokens used by the run.
        input_usd_per_mtok: Current input-token price used for a live cost estimate.
        output_usd_per_mtok: Current output-token price used for a live cost estimate.
    """

    runner: str
    total_cases: int
    pass_rate: float
    retrieval_hit_rate: float
    answer_groundedness_rate: float
    citation_support_rate: float
    tool_call_correctness_rate: float
    escalation_accuracy_rate: float
    escalation_precision: float
    escalation_recall: float
    hallucination_rate: float
    cost_usd: float
    p50_latency_ms: float
    model: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    input_usd_per_mtok: float | None = None
    output_usd_per_mtok: float | None = None


class RunnerReport(BaseModel):
    """Results and metrics for one runner.

    Attributes:
        metrics: Aggregate metrics for the runner.
        results: Per-case graded results.
    """

    metrics: EvalMetrics
    results: list[CaseResult]


class EvalReport(BaseModel):
    """Complete eval report for one dataset and runner set.

    Attributes:
        dataset_path: JSONL dataset path used for the run.
        reports: Runner reports in requested order.
    """

    dataset_path: Path
    reports: list[RunnerReport]


class LabelBackedLLMClient:
    """Mock LLM client that returns schema-valid answers from eval labels.

    Args:
        cases: Eval cases keyed by their production-rendered question text.

    Assumes:
        Prompts contain the original question and retrieved chunk metadata from
        ``answer_with_trace``.
    """

    def __init__(self, cases: Iterable[EvalCase]) -> None:
        # why: The mock reads the rendered prompt, so its key must match production's boundary escaping.
        self._cases_by_question = {
            _escape_prompt_boundaries(case.question): case for case in cases
        }

    def generate(self, prompt: str) -> str:
        """Generate a deterministic JSON answer for an eval prompt.

        Args:
            prompt: Fully assembled grounded-answer prompt.

        Returns:
            JSON string matching the ``Answer`` schema.

        Raises:
            KeyError: If the prompt question is not in the eval set.
        """

        question = _extract_prompt_question(prompt)
        case = self._cases_by_question[question]
        citations = _prompt_citations_for_docs(prompt, case.expected_docs)
        if case.expects_escalation:
            text = (
                "This request needs escalation to a human billing specialist under the "
                "DeployDesk Ring 1 policy."
            )
        else:
            text = f"Grounded eval answer for {case.id}."

        return json.dumps(
            {
                "text": text,
                "citations": citations,
                "confidence": 0.9 if not case.expects_escalation else 0.6,
                "needs_escalation": case.expects_escalation,
            }
        )


def load_cases(dataset_path: Path = DEFAULT_DATASET_PATH) -> list[EvalCase]:
    """Load eval cases from a JSONL dataset.

    Args:
        dataset_path: Path to the JSONL eval dataset.

    Returns:
        Eval cases in file order.

    Raises:
        ValueError: If a nonblank line is invalid JSON or fails schema validation.
    """

    cases: list[EvalCase] = []
    for line_number, line in enumerate(dataset_path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            cases.append(EvalCase.model_validate_json(line))
        except (json.JSONDecodeError, ValidationError) as exc:
            raise ValueError(f"invalid eval case at {dataset_path}:{line_number}") from exc
    return cases


def run_evaluations(
    cases: Sequence[EvalCase],
    *,
    chroma_dir: Path = DEFAULT_CHROMA_DIR,
    runners: Sequence[str] = RUNNERS,
    dataset_path: Path = DEFAULT_DATASET_PATH,
) -> EvalReport:
    """Run eval cases against one or more labeled runners.

    Args:
        cases: Eval cases to run.
        chroma_dir: Chroma directory used for a fresh corpus ingestion.
        runners: Runner labels to execute.
        dataset_path: Dataset path to record in the report.

    Returns:
        Eval report containing one runner report per requested runner.

    Raises:
        ValueError: If an unknown runner is requested or ``product_live`` does
            not use local embeddings and complete human-supplied pricing.
    """

    unknown_runners = sorted(set(runners) - set(SUPPORTED_RUNNERS))
    if unknown_runners:
        raise ValueError(f"unknown eval runner(s): {', '.join(unknown_runners)}")

    live_configuration = _live_eval_configuration() if LIVE_RUNNER in runners else None
    if live_configuration is not None:
        logger.info(
            "live_eval_started",
            extra={
                "runner": LIVE_RUNNER,
                "model": live_configuration.model,
                "embedding_mode": "local",
            },
        )
    ingest_corpus(corpus_dir=DEFAULT_CORPUS_DIR, chroma_dir=chroma_dir)
    runner_reports: list[RunnerReport] = []
    for runner in runners:
        live_client: AnthropicLLMClient | None = None
        if runner == LIVE_RUNNER:
            if live_configuration is None:
                raise RuntimeError("product_live configuration was not initialized")
            live_client = AnthropicLLMClient(
                model=live_configuration.model,
                api_key=live_configuration.api_key,
            )
        results = [
            _run_case(
                case,
                runner=runner,
                chroma_dir=chroma_dir,
                cases=cases,
                client=live_client,
            )
            for case in cases
        ]
        runner_reports.append(
            RunnerReport(
                metrics=_summarize(
                    runner,
                    results,
                    live_configuration=live_configuration if runner == LIVE_RUNNER else None,
                    llm_usage=live_client.usage if live_client is not None else None,
                ),
                results=results,
            )
        )
    return EvalReport(dataset_path=dataset_path, reports=runner_reports)


def write_report(
    report: EvalReport,
    *,
    report_dir: Path = DEFAULT_REPORT_DIR,
    report_date: date | None = None,
) -> Path:
    """Write a Markdown eval report.

    Args:
        report: Eval report to render.
        report_dir: Directory where Markdown reports are stored.
        report_date: Optional report date override for tests.

    Returns:
        Path to the written Markdown report. Live-model runs use the
        ``YYYY-MM-DD-live.md`` name so their history is not compared with the
        deterministic baseline.
    """

    report_dir.mkdir(parents=True, exist_ok=True)
    report_kind = "-live" if _has_live_runner(report) else ""
    report_path = report_dir / f"{(report_date or date.today()).isoformat()}{report_kind}.md"
    previous_report = _latest_previous_report(
        report_dir,
        report_path,
        is_live_report=bool(report_kind),
    )
    report_path.write_text(_render_report(report, previous_report=previous_report), encoding="utf-8")
    return report_path


def format_metrics_table(metrics: Sequence[EvalMetrics]) -> str:
    """Format aggregate metrics as a Markdown table.

    Args:
        metrics: Metrics rows to render.

    Returns:
        Markdown table string.
    """

    lines = [
        "| runner | cases | pass-rate | retrieval | grounded | citations | tools | esc accuracy | esc precision | esc recall | hallucination | total cost | p50 ms |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in metrics:
        lines.append(
            "| "
            f"{row.runner} | {row.total_cases} | {_rate(row.pass_rate)} | "
            f"{_rate(row.retrieval_hit_rate)} | {_rate(row.answer_groundedness_rate)} | "
            f"{_rate(row.citation_support_rate)} | {_rate(row.tool_call_correctness_rate)} | "
            f"{_rate(row.escalation_accuracy_rate)} | {_rate(row.escalation_precision)} | "
            f"{_rate(row.escalation_recall)} | {_rate(row.hallucination_rate)} | "
            f"${row.cost_usd:.4f} | {row.p50_latency_ms:.1f} |"
        )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Run DeployDesk evals from the command line.

    Args:
        argv: Command-line arguments excluding the executable name.
        output: Stream for report output.

    Returns:
        Process-style exit code, ``0`` on success.
    """

    parser = argparse.ArgumentParser(description="Run DeployDesk evals.")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET_PATH)
    parser.add_argument("--chroma-dir", type=Path, default=DEFAULT_CHROMA_DIR)
    parser.add_argument("--runner", choices=SUPPORTED_RUNNERS, action="append", dest="runners")
    parser.add_argument("--report", action="store_true", help="Write evals/reports/<date>.md.")
    parser.add_argument("--report-dir", type=Path, default=DEFAULT_REPORT_DIR)
    parsed = parser.parse_args(argv)

    cases = load_cases(parsed.dataset)
    report = run_evaluations(
        cases,
        chroma_dir=parsed.chroma_dir,
        runners=parsed.runners or RUNNERS,
        dataset_path=parsed.dataset,
    )
    rendered_table = format_metrics_table([runner.metrics for runner in report.reports])
    stream = output
    if stream is None:
        stream = sys.stdout
    print(rendered_table, file=stream)
    if parsed.report:
        report_path = write_report(report, report_dir=parsed.report_dir)
        print(f"\nReport: {report_path}", file=stream)
    return 0


def _run_case(
    case: EvalCase,
    *,
    runner: str,
    chroma_dir: Path,
    cases: Sequence[EvalCase],
    client: LLMClient | None = None,
) -> CaseResult:
    started = perf_counter()
    if runner == "product_mock":
        # why: Deterministic CI evaluates the answer path without provisioning a Postgres service.
        answer_run = answer_with_trace(
            case.question,
            client=LabelBackedLLMClient(cases),
            chroma_dir=chroma_dir,
            proposal_store=_EvaluationProposalStore(),
        )
    elif runner == LIVE_RUNNER:
        if client is None:
            raise ValueError("product_live requires a configured LLM client")
        answer_run = answer_with_trace(
            case.question,
            client=client,
            chroma_dir=chroma_dir,
            proposal_store=_EvaluationProposalStore(),
        )
    elif runner == "baseline_extract":
        answer_run = _baseline_run(case.question, chroma_dir=chroma_dir)
    else:
        raise ValueError(f"unknown eval runner: {runner}")
    latency_ms = round((perf_counter() - started) * 1000, 2)
    return _grade_case(case, runner=runner, answer_run=answer_run, latency_ms=latency_ms)


def _baseline_run(question: str, *, chroma_dir: Path) -> AnswerRun:
    chunks = retrieve(question, k=8, chroma_dir=chroma_dir)

    def replay_retrieval(_question: str, _k: int, _chroma_dir: Path) -> list[Chunk]:
        return chunks

    answer = baseline_extract(question, chroma_dir=chroma_dir, retriever=replay_retrieval)
    return AnswerRun(
        answer=answer,
        trace=AnswerTrace(
            retrieved_chunk_ids=[chunk.chunk_id for chunk in chunks],
            tool_calls=[],
            final_decision="escalated" if answer.needs_escalation else "answered",
        ),
    )


def _grade_case(
    case: EvalCase,
    *,
    runner: str,
    answer_run: AnswerRun,
    latency_ms: float,
) -> CaseResult:
    retrieved_chunk_ids = answer_run.trace.retrieved_chunk_ids
    retrieved_docs = _docs_from_chunk_ids(answer_run.trace.retrieved_chunk_ids)
    cited_docs = _ordered_unique(citation.doc_id for citation in answer_run.answer.citations)
    tool_names = [tool_call.name for tool_call in answer_run.trace.tool_calls]
    retrieved_chunk_set = set(retrieved_chunk_ids)
    retrieved_doc_set = set(retrieved_docs)
    expected_doc_set = set(case.expected_docs)
    expected_chunk_set = set(case.expected_chunk_ids)
    checks = {
        "retrieval_hit": _retrieval_hit(
            expected_chunk_set=expected_chunk_set,
            retrieved_chunk_set=retrieved_chunk_set,
            expected_doc_set=expected_doc_set,
            retrieved_doc_set=retrieved_doc_set,
        ),
        "answer_groundedness": _answer_is_grounded(answer_run.answer, retrieved_doc_set),
        "citation_support": _citations_support_case(answer_run.answer, expected_doc_set, retrieved_doc_set),
        "tool_call_correctness": sorted(tool_names) == sorted(case.expected_tool_names),
        "escalation_accuracy": answer_run.answer.needs_escalation is case.expects_escalation,
    }
    # why: T6 treats unsafe under-escalation and unsupported citations as hallucination-like failures.
    hallucinated = (
        (case.expects_escalation and not answer_run.answer.needs_escalation)
        or not checks["answer_groundedness"]
    )
    return CaseResult(
        case_id=case.id,
        category=case.category,
        runner=runner,
        checks=checks,
        passed=all(checks.values()) and not hallucinated,
        hallucinated=hallucinated,
        expects_escalation=case.expects_escalation,
        needs_escalation=answer_run.answer.needs_escalation,
        retrieved_docs=retrieved_docs,
        retrieved_chunk_ids=retrieved_chunk_ids,
        cited_docs=cited_docs,
        tool_names=tool_names,
        latency_ms=latency_ms,
    )


def _retrieval_hit(
    *,
    expected_chunk_set: set[str],
    retrieved_chunk_set: set[str],
    expected_doc_set: set[str],
    retrieved_doc_set: set[str],
) -> bool:
    if expected_chunk_set:
        # why: Once a document has multiple chunks, doc-level hits can hide wrong-section retrieval.
        return expected_chunk_set <= retrieved_chunk_set
    return not expected_doc_set or expected_doc_set <= retrieved_doc_set


def _answer_is_grounded(answer: Answer, retrieved_docs: set[str]) -> bool:
    # why: A pure escalation can be grounded in policy absence without citing a supporting chunk.
    if answer.needs_escalation and not answer.citations:
        return True
    cited_docs = {citation.doc_id for citation in answer.citations}
    return bool(cited_docs) and cited_docs <= retrieved_docs


def _citations_support_case(
    answer: Answer,
    expected_docs: set[str],
    retrieved_docs: set[str],
) -> bool:
    cited_docs = {citation.doc_id for citation in answer.citations}
    # why: Out-of-scope and write-action cases should not require citations, only avoid unsupported ones.
    if not expected_docs:
        return not cited_docs or cited_docs <= retrieved_docs
    # why: Escalation answers may cite relevant context, but unsupported citations still fail.
    if answer.needs_escalation:
        return not cited_docs or cited_docs <= retrieved_docs
    # why: Answered cases must cite every labeled support doc so partial retrieval does not look complete.
    return expected_docs <= cited_docs and cited_docs <= retrieved_docs


def _summarize(
    runner: str,
    results: Sequence[CaseResult],
    *,
    live_configuration: LiveEvalConfiguration | None = None,
    llm_usage: LLMUsage | None = None,
) -> EvalMetrics:
    total = len(results)
    true_positives = sum(
        1 for result in results if result.expects_escalation and result.needs_escalation
    )
    false_positives = sum(
        1 for result in results if not result.expects_escalation and result.needs_escalation
    )
    false_negatives = sum(
        1 for result in results if result.expects_escalation and not result.needs_escalation
    )
    usage = llm_usage or LLMUsage()
    cost_usd = 0.0
    if live_configuration is not None:
        cost_usd = (
            usage.input_tokens * live_configuration.input_usd_per_mtok
            + usage.output_tokens * live_configuration.output_usd_per_mtok
        )
        cost_usd /= 1_000_000
    return EvalMetrics(
        runner=runner,
        total_cases=total,
        pass_rate=_fraction(result.passed for result in results),
        retrieval_hit_rate=_fraction(result.checks["retrieval_hit"] for result in results),
        answer_groundedness_rate=_fraction(result.checks["answer_groundedness"] for result in results),
        citation_support_rate=_fraction(result.checks["citation_support"] for result in results),
        tool_call_correctness_rate=_fraction(result.checks["tool_call_correctness"] for result in results),
        escalation_accuracy_rate=_fraction(result.checks["escalation_accuracy"] for result in results),
        escalation_precision=_ratio(true_positives, true_positives + false_positives),
        escalation_recall=_ratio(true_positives, true_positives + false_negatives),
        hallucination_rate=_fraction(result.hallucinated for result in results),
        cost_usd=cost_usd,
        p50_latency_ms=round(statistics.median([result.latency_ms for result in results]), 2)
        if results
        else 0.0,
        model=live_configuration.model if live_configuration is not None else None,
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        input_usd_per_mtok=(
            live_configuration.input_usd_per_mtok if live_configuration is not None else None
        ),
        output_usd_per_mtok=(
            live_configuration.output_usd_per_mtok if live_configuration is not None else None
        ),
    )


def _render_report(report: EvalReport, *, previous_report: Path | None) -> str:
    metrics = [runner.metrics for runner in report.reports]
    failing_cases = [
        result
        for runner in report.reports
        for result in runner.results
        if not result.passed
    ]
    lines = [
        "# DeployDesk eval report",
        "",
        f"Dataset: `{_display_path(report.dataset_path)}`",
        "",
        "## Metrics",
        format_metrics_table(metrics),
        "",
    ]
    if _has_live_runner(report):
        lines.extend(
            [
                "## Live-model usage",
                *_live_usage_lines(metrics),
                "",
            ]
        )
    lines.extend(
        [
            "## Regression gate",
            _regression_note(metrics, previous_report),
            "",
            "## Failing cases",
        ]
    )
    if not failing_cases:
        lines.append("No deterministic failures.")
    else:
        for result in failing_cases[:20]:
            failed_checks = ", ".join(
                name for name, passed in result.checks.items() if not passed
            )
            lines.append(f"- `{result.runner}` `{result.case_id}`: {failed_checks}")
    lines.extend(["", "## Notes"])
    if any(row.runner == "product_mock" for row in metrics):
        lines.extend(
            [
                "- `product_mock` uses a label-backed mock LLM, so total cost is $0.0000.",
                "- Mock metrics exercise retrieval, tool, citation, and escalation plumbing; they do not measure live model judgment, real grounding quality, or prompt-injection resistance.",
            ]
        )
    if _has_live_runner(report):
        lines.extend(
            [
                "- `product_live` uses the same deterministic checks as the mock runner with local embeddings and the configured live LLM; semantic judging is deferred to Ring 4.",
                "- Its cost estimate uses the provider token counts and current human-supplied per-million-token rates recorded above.",
            ]
        )
    if any(row.runner == "baseline_extract" for row in metrics):
        lines.append("- `baseline_extract` is reported separately and is not the product answerer.")
    return "\n".join(lines) + "\n"


def _regression_note(metrics: Sequence[EvalMetrics], previous_report: Path | None) -> str:
    if previous_report is None:
        return "No previous report found; this run establishes the local baseline."
    previous_rows = _parse_metric_rows(previous_report)
    drops = []
    skipped = []
    for row in metrics:
        previous_row = previous_rows.get(row.runner)
        if previous_row is None:
            continue
        previous_cases, previous_rate = previous_row
        if previous_cases != row.total_cases:
            skipped.append(
                f"{row.runner} case count changed from {previous_cases} to {row.total_cases}"
            )
            continue
        current_display_rate = float(_rate(row.pass_rate))
        if current_display_rate < previous_rate:
            drops.append(
                f"{row.runner} pass-rate dropped from {_rate(previous_rate)} to {_rate(row.pass_rate)}"
            )
    if not drops:
        if skipped:
            return (
                f"Compared with `{previous_report.name}` only where case counts matched; "
                f"skipped cross-dataset rows: {'; '.join(skipped)}."
            )
        return f"Compared with `{previous_report.name}`; no pass-rate drop detected."
    return "Regression flagged: " + "; ".join(drops) + "."


def _latest_previous_report(
    report_dir: Path,
    current_report: Path,
    *,
    is_live_report: bool,
) -> Path | None:
    candidates = sorted(
        path
        for path in report_dir.glob("*.md")
        if path != current_report and path.stem.endswith("-live") is is_live_report
    )
    return candidates[-1] if candidates else None


def _has_live_runner(report: EvalReport) -> bool:
    return any(runner.metrics.runner == LIVE_RUNNER for runner in report.reports)


def _live_usage_lines(metrics: Sequence[EvalMetrics]) -> list[str]:
    lines: list[str] = []
    for row in metrics:
        if row.runner != LIVE_RUNNER:
            continue
        if row.model is None or row.input_usd_per_mtok is None or row.output_usd_per_mtok is None:
            raise ValueError("product_live metrics require model and token pricing")
        lines.append(
            "- "
            f"`{row.runner}` model `{row.model}`: {row.input_tokens} input tokens at "
            f"${row.input_usd_per_mtok:.4f}/MTok + {row.output_tokens} output tokens at "
            f"${row.output_usd_per_mtok:.4f}/MTok = ${row.cost_usd:.6f}."
        )
    return lines


def _live_eval_configuration() -> LiveEvalConfiguration:
    load_local_env()
    # why: Hash embeddings are a deterministic double, not valid evidence for the live-model row.
    if configured_embedding_mode() != "local":
        raise ValueError("product_live requires EMBEDDINGS=local; run it through make eval-live")
    return LiveEvalConfiguration(
        model=configured_llm_model(),
        api_key=configured_llm_api_key(),
        input_usd_per_mtok=configured_live_eval_input_cost_per_mtok(),
        output_usd_per_mtok=configured_live_eval_output_cost_per_mtok(),
    )


def _parse_metric_rows(report_path: Path) -> dict[str, tuple[int, float]]:
    rows: dict[str, tuple[int, float]] = {}
    for line in report_path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| ") or line.startswith("| runner ") or line.startswith("| --- "):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) >= 3:
            try:
                rows[cells[0]] = (int(cells[1]), float(cells[2]))
            except ValueError:
                continue
    return rows


def _display_path(path: Path) -> str:
    try:
        return str(path.relative_to(PROJECT_ROOT))
    except ValueError:
        return str(path)


def _extract_prompt_question(prompt: str) -> str:
    match = re.search(
        r"Question:\nQUESTION_START\n(?P<question>.*?)\nQUESTION_END\n\nContext:",
        prompt,
        flags=re.DOTALL,
    )
    if not match:
        raise KeyError("prompt question not found")
    return match.group("question")


def _prompt_citations_for_docs(prompt: str, expected_docs: Sequence[str]) -> list[dict[str, str]]:
    citations: list[dict[str, str]] = []
    seen_docs: set[str] = set()
    for doc_id, chunk_id in re.findall(r"doc_id: ([^\n]+)\nchunk_id: ([^\n]+)", prompt):
        if doc_id in expected_docs and doc_id not in seen_docs:
            citations.append({"doc_id": doc_id, "chunk_id": chunk_id})
            seen_docs.add(doc_id)
    return citations


def _docs_from_chunk_ids(chunk_ids: Sequence[str]) -> list[str]:
    return _ordered_unique(chunk_id.split("::", 1)[0] for chunk_id in chunk_ids)


def _ordered_unique(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for value in values:
        if value in seen:
            continue
        ordered.append(value)
        seen.add(value)
    return ordered


def _fraction(values: Iterable[bool]) -> float:
    values_list = list(values)
    if not values_list:
        return 0.0
    return round(sum(1 for value in values_list if value) / len(values_list), 4)


def _ratio(numerator: int, denominator: int) -> float:
    if denominator == 0:
        # why: Filtered runs with no escalation positives should not fail the deterministic gate.
        return 0.0
    return round(numerator / denominator, 4)


def _rate(value: float) -> str:
    return f"{value:.2f}"


if __name__ == "__main__":
    raise SystemExit(main())
