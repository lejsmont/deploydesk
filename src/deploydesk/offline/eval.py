"""Evaluation harness for the DeployDesk support loop.

Default runners use a mock LLM or the extractor baseline, which calls no model, so the
CI gate stays local and needs no secrets. The human-run ``product_live`` mode uses local
embeddings and the same LLM client the product uses, then reports the tokens the provider
charged for and their cost, graded by the same code-based checks.
Question-only datasets instead save unscored answers for later human adjudication.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import re
import statistics
import subprocess
import sys
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from typing import Literal, TextIO
from uuid import NAMESPACE_URL, uuid5

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from deploydesk.answer import _escape_prompt_boundaries, answer_with_trace, baseline_extract
from deploydesk.config import (
    LLMSettings,
    configured_answerer_llm_settings,
    configured_database_url,
    configured_embedding_mode,
    configured_live_eval_input_cost_per_mtok,
    configured_live_eval_output_cost_per_mtok,
    configured_vector_store,
    load_local_env,
    project_root_from,
    safe_evidence_path,
)
from deploydesk.data_version import verified_data_version
from deploydesk.embeddings import configured_embedding_model
from deploydesk.ingest import (
    DEFAULT_CHROMA_DIR,
    DEFAULT_CORPUS_DIR,
    ingest_corpus,
    read_index_load_record,
)
from deploydesk.llm import LLMClient, LLMUsage, build_llm_client
from deploydesk.offline import FROZEN_QUESTIONS_PATH
from deploydesk.prompting import prompt_version
from deploydesk.retrieval.pgvector_store import PgvectorVectorStore
from deploydesk.retrieval.store import IndexLoadRecord
from deploydesk.retrieve import (
    Chunk,
    candidate_count,
    retrieval_step,
    retrieve,
    retrieve_candidate_pool,
)
from deploydesk.schema import (
    Answer,
    AnswerRun,
    AnswerTrace,
    CaseResult,
    Proposal,
    SavedAnswer,
    WantedChunkRank,
    escalation_direction,
    load_case_results,
)
from deploydesk.tools import DEFAULT_FIXTURES_DIR, resolve_tool_evidence

logger = logging.getLogger(__name__)

PROJECT_ROOT = project_root_from(Path(__file__))
DEFAULT_DATASET_PATH = PROJECT_ROOT / FROZEN_QUESTIONS_PATH
DEFAULT_REPORT_DIR = PROJECT_ROOT / "evals" / "reports"
DEFAULT_RESULTS_DIR = PROJECT_ROOT / "evals" / "results"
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
# why: Every eval runner uses the eight-chunk answer window measured against the frozen case set;
# remeasure wanted-chunk ranks and the answer path before changing this size.
EVAL_RETRIEVE_K = 8
REPORT_MARKER = "<!-- deploydesk-eval-report -->"
REPORT_FILENAME_PATTERN = re.compile(
    r"^(?P<timestamp>\d{4}-\d{2}-\d{2}T\d{6}\.\d{6}Z)"
    r"(?P<live>-live)?(?:-(?P<duplicate>[1-9]\d*))?\.md$"
)


class LoadedIndexConfigurationError(ValueError):
    """Raised when a loaded local index does not match the requested eval configuration."""


@dataclass(frozen=True)
class LiveEvalConfiguration:
    """Human-supplied runtime and pricing settings for one billable eval run.

    Attributes:
        settings: Selected provider, model, credentials, and request settings.
        input_usd_per_mtok: Current input-token price in USD per million tokens.
        output_usd_per_mtok: Current output-token price in USD per million tokens.
    """

    settings: LLMSettings
    input_usd_per_mtok: float
    output_usd_per_mtok: float

    @property
    def provider(self) -> str:
        """Return the selected provider name for logs and published metrics."""

        return self.settings.provider

    @property
    def model(self) -> str:
        """Return the selected model id for existing report renderers."""

        return self.settings.model


class _EvaluationProposalStore:
    """Stand-in proposal store for offline evals; it never touches a database."""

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


class EvalMetrics(BaseModel):
    """Aggregate metrics emitted by the eval harness.

    Attributes:
        runner: Runner label.
        total_cases: Number of evaluated cases.
        pass_rate: Fraction of cases passing every check.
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
        provider: Provider name when this is a live-model run.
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
    provider: str | None = None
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
        run_details: Runtime values that identify the run which produced the report.
    """

    dataset_path: Path
    reports: list[RunnerReport]
    run_details: EvalRunDetails | None = None


class EvalRunDetails(BaseModel):
    """Runtime values that let a Markdown report identify its eval run.

    Attributes:
        embedding_model: Embedding implementation that produced the index vectors.
        embedding_mode: Hash or local embedding mode used for the run.
        answer_window: Chunks passed to the answerer after ranking.
        candidate_fetch_count: Raw candidate request made for each retrieval.
        chunk_labeled_case_count: Eval cases that name at least one wanted chunk.
        wanted_chunk_count: Total wanted chunks across labeled eval cases.
        source_commit: Git commit checked out while the eval ran, when available.
        worktree_state: Whether source files matched that commit while the eval ran.
        prompt_version: ``prompting.prompt_version()`` when the run started.
        data_version: Matching local and indexed data files, or empty when they differ or are unknown.
        vector_store: Store selected for the run.
        chroma_dir: Local Chroma directory passed to the eval runner.
        load_record: Completed load details, or ``None`` when unavailable.
    """

    embedding_model: str
    embedding_mode: str
    answer_window: int
    candidate_fetch_count: int
    chunk_labeled_case_count: int
    wanted_chunk_count: int
    source_commit: str | None = None
    worktree_state: str | None = None
    prompt_version: str = ""
    data_version: str = ""
    vector_store: str
    chroma_dir: Path
    load_record: IndexLoadRecord | None = None


class AdjudicationCase(BaseModel):
    """Question and authoring tag only; reject gold labels and other extra fields."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: str = Field(min_length=1)
    question: str = Field(min_length=1)
    defect_class: str = Field(min_length=1)


class _AdjudicationReport(BaseModel):
    """Separate unscored observations from the labeled evaluation reports."""

    dataset_path: Path
    run_details: EvalRunDetails
    results: list[SavedAnswer]
    provider: str
    model: str
    usage: LLMUsage
    input_usd_per_mtok: float
    output_usd_per_mtok: float


class IncompleteEvalError(RuntimeError):
    """Expose completed records when a later case raises, without its error body.

    Attributes:
        results: Completed case records in run order; excludes the failed case.
        error_type: Original exception's class name, without its message or traceback.
    """

    def __init__(self, results: Sequence[BaseModel], error_type: str) -> None:
        """Copy completed records and name the interruption.

        Args:
            results: Completed case records to make available to the caller.
            error_type: Original exception's class name, safe to print and log.
        """
        self.results = list(results)
        self.error_type = error_type
        super().__init__(f"evaluation interrupted by {error_type}")


def _collect_case_results[T, R: BaseModel](
    cases: Sequence[T], produce: Callable[[T], R], *, retain_on_error: bool = True,
) -> list[R]:
    """Collect case records, optionally carrying completed records through a failure.

    Args:
        cases: Input cases to consume in order.
        produce: Called once per case until it raises or all cases are consumed.
        retain_on_error: If true, wrap producer exceptions with completed records.
            If false, re-raise the original exception unchanged.

    Returns:
        One produced record per case in input order, if every call succeeds.

    Raises:
        IncompleteEvalError: If a producer raises and retain_on_error is true.
            Carries completed records and only the original exception's class name.
        Exception: The original producer exception if retain_on_error is false.
    """

    results: list[R] = []
    for case in cases:
        try:
            results.append(produce(case))
        except Exception as exc:
            if not retain_on_error:
                raise
            # why: Provider exceptions may repeat private question text; carry only their type.
            raise IncompleteEvalError(results, type(exc).__name__) from None
    return results


def _save_interrupted_run(
    error: IncompleteEvalError, *, results_path: Path | None, adjudicate: bool,
    save_results: bool, output: TextIO,
) -> int:
    """Print an interruption and optionally save its completed records.

    Args:
        error: Completed records and the exception class that interrupted the run.
        results_path: Chosen JSONL destination, or None for a dated incomplete filename.
        adjudicate: Whether the default filename names adjudication or labeled live mode.
        save_results: Write JSONL only when true and at least one record exists.
        output: Stream receiving the error type and the saved path, when written.

    Returns:
        Always 1, including when there are no records or saving is disabled.

    Raises:
        OSError: If writing the results file or output stream fails.
    """

    logger.error("eval_interrupted", extra={"error_type": error.error_type,
                                          "completed_cases": len(error.results)})
    print(str(error), file=output)
    if save_results and error.results:
        timestamp = _current_report_time().strftime("%Y-%m-%dT%H%M%S.%fZ")
        mode = "adjudication-live" if adjudicate else "live"
        results_path = results_path or _default_results_path(Path(f"{timestamp}-incomplete-{mode}.md"))
        results_path.parent.mkdir(parents=True, exist_ok=True)
        results_path.write_text(
            "".join(result.model_dump_json() + "\n" for result in error.results), encoding="utf-8",
        )
        print(f"Incomplete results: {results_path}", file=output)
    return 1


def load_adjudication_cases(dataset_path: Path) -> list[AdjudicationCase]:
    """Load a question set whose rows hold only ``id``, ``question`` and ``defect_class``.

    ``--adjudicate`` and the prompt loop's commands read these question sets, which have no
    answer key.

    Args:
        dataset_path: The JSONL question set.

    Returns:
        The questions in file order. The loader skips blank lines.

    Raises:
        ValueError: If the file is empty, a row is invalid JSON, a row violates
            the question-only schema, or two rows have the same case id.
        OSError: If the question-set file cannot be read.
    """

    rows: list[tuple[int, object]] = []
    for line_number, line in enumerate(dataset_path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append((line_number, json.loads(line)))
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid adjudication JSON at {dataset_path}:{line_number}") from exc
    if not rows:
        raise ValueError(f"empty adjudication dataset at {dataset_path}")
    cases: list[AdjudicationCase] = []
    seen_ids: set[str] = set()
    for line_number, row in rows:
        try:
            case = AdjudicationCase.model_validate(row)
        except ValidationError as exc:
            raise ValueError(f"invalid adjudication case at {dataset_path}:{line_number}") from exc
        if case.id in seen_ids:
            raise ValueError(f"duplicate adjudication case id at {dataset_path}:{line_number}")
        seen_ids.add(case.id)
        cases.append(case)
    return cases


def run_adjudication(
    cases: Sequence[AdjudicationCase],
    *,
    dataset_path: Path,
    chroma_dir: Path,
    load_corpus_before_run: bool,
) -> _AdjudicationReport:
    """Answer each question once with the paid answer model, and return the answers unscored.

    The function returns each answer with its evidence; the caller saves them to a file.

    Args:
        cases: Questions to answer, in order. A repeated question gets its own answer.
        dataset_path: The question set's path, recorded in the report.
        chroma_dir: The local search index folder.
        load_corpus_before_run: True loads the policy documents first. False checks that the
            index already loaded matches today's search settings.

    Returns:
        The saved answers, the run details, the provider's token counts and the prices.

    Raises:
        ValueError: If model, price, or search settings are invalid or missing.
        LoadedIndexConfigurationError: If the existing index does not match the search settings.
        IncompleteEvalError: If answering fails; carries completed answers and the error type.
        OSError: If loading the corpus or reading prompt files fails.
    """

    configuration = live_eval_configuration()
    logger.info(
        "adjudication_started",
        extra={"dataset": _display_path(dataset_path), "provider": configuration.provider,
               "model": configuration.model, "cases": len(cases)},
    )
    if load_corpus_before_run:
        ingest_corpus(corpus_dir=DEFAULT_CORPUS_DIR, chroma_dir=chroma_dir)
    # why: These questions have no expected chunks, so no wanted-rank search is appropriate.
    details = _run_details([], chroma_dir=chroma_dir)
    if not load_corpus_before_run:
        _validate_loaded_index_configuration(details)
    client = build_llm_client(configuration.settings)
    usage_reader = _live_usage_reader(client)
    def produce_result(case: AdjudicationCase) -> SavedAnswer:
        """Retain one answer's evidence and usage after the product path completes."""
        started = perf_counter()
        before = usage_reader()
        run = answer_with_trace(
            case.question, client=client, chroma_dir=chroma_dir,
            proposal_store=_EvaluationProposalStore(),
        )
        return SavedAnswer(
            case_id=case.id, defect_class=case.defect_class, question=case.question,
            answer=run.answer, trace=run.trace,
            prompt_version=details.prompt_version,
            data_version=details.data_version,
            answer_provider=configuration.provider,
            answer_model=configuration.model,
            # why: Fixtures are static during an eval; save their joined values before later edits.
            tool_evidence=resolve_tool_evidence(run.trace.tool_calls, fixtures_dir=DEFAULT_FIXTURES_DIR),
            usage=_usage_delta(before, usage_reader()),
            # why: perf_counter reports seconds; change this factor only if its units change.
            latency_ms=(perf_counter() - started) * 1000,
        )
    results = _collect_case_results(cases, produce_result)
    return _AdjudicationReport(
        dataset_path=dataset_path, run_details=details, results=results,
        provider=configuration.provider, model=configuration.model, usage=usage_reader(),
        input_usd_per_mtok=configuration.input_usd_per_mtok,
        output_usd_per_mtok=configuration.output_usd_per_mtok,
    )


def _render_adjudication_report(report: _AdjudicationReport) -> str:
    """Report runtime accounting without suggesting that unjudged answers passed."""

    # why: Prices are per million tokens; change this divisor only if the price units change.
    cost = (report.usage.input_tokens * report.input_usd_per_mtok
            + report.usage.output_tokens * report.output_usd_per_mtok) / 1_000_000
    latency = statistics.median(result.latency_ms for result in report.results)
    return "\n".join([
        "# DeployDesk adjudication run", "",
        "Answers await human judgment. No correctness scores or gold labels are supplied.",
        "", "## Run details", *_run_details_lines(report), "",
        f"- Provider: `{report.provider}`; model: `{report.model}`.",
        f"- Cases: {len(report.results)}; p50 latency: {latency:.1f} ms.",
        f"- Input tokens: {report.usage.input_tokens}; output tokens: {report.usage.output_tokens}.",
        f"- Input USD per million tokens: {report.input_usd_per_mtok}; "
        f"output USD per million tokens: {report.output_usd_per_mtok}.",
        f"- Total estimated cost: ${cost:.4f}.", "",
    ])


def _write_adjudication_outputs(
    report: _AdjudicationReport, *, report_dir: Path, results_path: Path | None,
) -> tuple[Path, Path]:
    """Write a dated report and ignored answer records, separate from scored reports."""

    timestamp = _current_report_time().strftime("%Y-%m-%dT%H%M%S.%fZ")
    report_path = report_dir / f"{timestamp}-adjudication-live.md"
    # why: The suffix keeps this report out of the labeled report's regression comparisons.
    results_path = results_path or _default_results_path(report_path)
    results_path.parent.mkdir(parents=True, exist_ok=True)
    results_path.write_text(
        "".join(result.model_dump_json() + "\n" for result in report.results), encoding="utf-8",
    )
    report_dir.mkdir(parents=True, exist_ok=True)
    report_path.write_text(_render_adjudication_report(report), encoding="utf-8")
    return report_path, results_path


@dataclass(frozen=True)
class WantedChunkRankSummary:
    """Aggregate wanted-chunk ranks read from saved per-case eval records.

    Attributes:
        chunk_labeled_case_count: Cases that name one or more wanted chunks.
        fully_ranked_case_count: Labeled cases with a rank for every wanted chunk.
        wanted_chunk_count: All wanted chunks named by the saved records.
        ranked_chunk_count: Wanted chunks present in the candidate pool.
        per_case_mean_rank: Mean of each fully ranked case's own mean rank.
        per_chunk_mean_rank: Mean rank across each individually ranked wanted chunk.
    """

    chunk_labeled_case_count: int
    fully_ranked_case_count: int
    wanted_chunk_count: int
    ranked_chunk_count: int
    per_case_mean_rank: float | None
    per_chunk_mean_rank: float | None


@dataclass(frozen=True)
class _PreviousRankEvidence:
    """Prior per-case records available to the Markdown report renderer.

    Attributes:
        path: Expected JSONL path paired with the previous Markdown report.
        results: Parsed records when that file was readable.
        problem: Plain explanation when no comparison can be made.
    """

    path: Path | None
    results: tuple[CaseResult, ...] | None
    problem: str | None


UsageReader = Callable[[], LLMUsage]


def _live_usage_reader(client: LLMClient) -> UsageReader:
    """Return the live client's cumulative provider-usage reader.

    Args:
        client: Configured production client for the billable eval runner.

    Returns:
        Callable that reads the client's complete cumulative usage.
    """

    def read_usage() -> LLMUsage:
        """Read the cumulative usage directly from the configured live client."""

        return client.usage

    return read_usage


class LabelBackedLLMClient:
    """Mock LLM client that returns schema-valid answers from eval labels.

    Args:
        cases: Eval cases keyed by their production-rendered question text.

    Assumes:
        Prompts contain the original question and retrieved chunk metadata from
        ``answer_with_trace``.
    """

    def __init__(self, cases: Iterable[EvalCase]) -> None:
        # why: The mock reads the rendered prompt, so its key must match how production escapes
        # the markers between prompt sections.
        self._cases_by_question = {
            _escape_prompt_boundaries(case.question): case for case in cases
        }

    @property
    def usage(self) -> LLMUsage:
        """Return zero provider usage because this labeled client makes no API call."""

        return LLMUsage()

    def generate(self, prompt: str, *, max_output_tokens: int | None = None) -> str:
        """Generate the same JSON answer every time for a given eval prompt.

        Args:
            prompt: The answer model's fully assembled prompt.
            max_output_tokens: Accepted for the client contract; this stand-in makes no paid call.

        Returns:
            JSON string matching the ``Answer`` schema.

        Raises:
            KeyError: If the prompt question is not in the eval set.
        """

        question = _extract_prompt_question(prompt)
        case = self._cases_by_question[question]
        citations = _prompt_citations_for_docs(prompt, case.expected_docs)
        if case.expects_escalation:
            text = "This request needs escalation to a human billing specialist."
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
    dataset_path: Path,
    load_corpus_before_run: bool = True,
) -> EvalReport:
    """Run eval cases against one or more labeled runners.

    Args:
        cases: Eval cases to run.
        chroma_dir: Chroma directory used for a fresh corpus ingestion.
        runners: Runner labels to execute.
        dataset_path: The question set file that ``cases`` came from. The report names it, and
            every scored row records its SHA-256. A later report or a retest compares only with
            runs that hold the same SHA-256. So this has no default: each caller names its own file.
        load_corpus_before_run: Whether to replace the selected index with its
            normal corpus load before scoring.

    Returns:
        Eval report containing one runner report per requested runner.

    Raises:
        ValueError: If an unknown runner is requested or ``product_live`` does
            not use local embeddings and complete human-supplied pricing.
        LoadedIndexConfigurationError: If an existing local index has no load
            record or was written with another embedding mode or model.
        IncompleteEvalError: If a case raises in an evaluation that includes a paid
            runner; completed records are available on the exception for the CLI
            to save, without a complete-run score.
        OSError: If the question set file cannot be read for its SHA-256.
    """

    unknown_runners = sorted(set(runners) - set(SUPPORTED_RUNNERS))
    if unknown_runners:
        raise ValueError(f"unknown eval runner(s): {', '.join(unknown_runners)}")

    dataset_sha256 = hashlib.sha256(dataset_path.read_bytes()).hexdigest()
    live_configuration = live_eval_configuration() if LIVE_RUNNER in runners else None
    if live_configuration is not None:
        logger.info(
            "live_eval_started",
            extra={
                "runner": LIVE_RUNNER,
                "provider": live_configuration.provider,
                "model": live_configuration.model,
                "embedding_mode": "local",
            },
        )
    if load_corpus_before_run:
        ingest_corpus(corpus_dir=DEFAULT_CORPUS_DIR, chroma_dir=chroma_dir)
    run_details = _run_details(cases, chroma_dir=chroma_dir)
    if not load_corpus_before_run:
        _validate_loaded_index_configuration(run_details)
    wanted_chunk_ranks = _wanted_chunk_ranks(cases, chroma_dir=chroma_dir)
    runner_reports: list[RunnerReport] = []
    for runner in runners:
        live_client: LLMClient | None = None
        if runner == LIVE_RUNNER:
            if live_configuration is None:
                raise RuntimeError("product_live configuration was not initialized")
            live_client = build_llm_client(live_configuration.settings)
        usage_reader: UsageReader | None = None
        if live_client is not None:
            # why: A billable live run must abort on unusable provider accounting, never report $0.
            usage_reader = _live_usage_reader(live_client)
        # why: Ruff's enabled B023 rule flags these loop variables despite the immediate call.
        # Bind them to this iteration so the lint gate passes without changing its rules.
        def produce_result(
            case: EvalCase, *, runner_name: str = runner,
            client: LLMClient | None = live_client, read_usage: UsageReader | None = usage_reader,
        ) -> CaseResult:
            """Grade one case and attach its previously measured retrieval ranks."""
            result = _run_case(
                case,
                runner=runner_name,
                chroma_dir=chroma_dir,
                cases=cases,
                client=client,
                usage_reader=read_usage,
            )
            return result.model_copy(
                update={"wanted_chunk_ranks": wanted_chunk_ranks[case.id],
                        "dataset_sha256": dataset_sha256,
                        "prompt_version": run_details.prompt_version,
                        "data_version": run_details.data_version,
                        "worktree_state": run_details.worktree_state,
                        "answer_provider": (
                            live_configuration.provider
                            if runner_name == LIVE_RUNNER and live_configuration is not None else ""
                        ),
                        "answer_model": (
                            live_configuration.model
                            if runner_name == LIVE_RUNNER and live_configuration is not None else ""
                        )},
            )
        try:
            results = _collect_case_results(cases, produce_result, retain_on_error=live_configuration is not None)
        except IncompleteEvalError as exc:
            # why: A later runner must not discard answers paid for by an earlier runner.
            exc.results[:0] = [record for report in runner_reports for record in report.results]
            raise
        runner_reports.append(
            RunnerReport(
                metrics=_summarize(
                    runner,
                    results,
                    live_configuration=live_configuration if runner == LIVE_RUNNER else None,
                    llm_usage=usage_reader() if usage_reader is not None else None,
                ),
                results=results,
            )
        )
    return EvalReport(
        dataset_path=dataset_path,
        reports=runner_reports,
        run_details=run_details,
    )


def _run_details(cases: Sequence[EvalCase], *, chroma_dir: Path) -> EvalRunDetails:
    """Capture the code and index values that identify one completed eval run.

    Args:
        cases: Eval cases used for this run.
        chroma_dir: Local Chroma directory passed to ingestion and retrieval.

    Returns:
        Values rendered in the report's run-details table.
    """

    chunk_labeled_cases = [case for case in cases if case.expected_chunk_ids]
    vector_store = configured_vector_store()
    load_record = (
        read_index_load_record(chroma_dir)
        if vector_store == "chroma"
        else PgvectorVectorStore(configured_database_url()).read_load_record()
    )
    return EvalRunDetails(
        data_version=verified_data_version(load_record),
        embedding_model=configured_embedding_model(),
        embedding_mode=configured_embedding_mode(),
        answer_window=EVAL_RETRIEVE_K,
        candidate_fetch_count=candidate_count(EVAL_RETRIEVE_K),
        chunk_labeled_case_count=len(chunk_labeled_cases),
        wanted_chunk_count=sum(len(case.expected_chunk_ids) for case in chunk_labeled_cases),
        source_commit=_source_commit(),
        worktree_state=_worktree_state(),
        prompt_version=prompt_version(),
        vector_store=vector_store,
        chroma_dir=chroma_dir,
        load_record=load_record,
    )


def _validate_loaded_index_configuration(details: EvalRunDetails) -> None:
    """Stop before retrieval when a loaded store was embedded another way.

    Args:
        details: Current eval settings plus the completed-store load record.

    Raises:
        LoadedIndexConfigurationError: If the load cannot be identified
            or its store, embedding mode, or embedding model differs.
    """

    record = details.load_record
    if record is None:
        raise LoadedIndexConfigurationError(
            f"loaded {details.vector_store} store has no completed load record; "
            "run src.ingest before using --use-loaded-index"
        )
    if record.vector_store != details.vector_store:
        raise LoadedIndexConfigurationError(
            f"eval configured vector store {details.vector_store!r}, but the loaded-index "
            f"record names {record.vector_store!r}"
        )
    if record.embedding_mode != details.embedding_mode:
        raise LoadedIndexConfigurationError(
            f"eval configured embedding mode {details.embedding_mode!r}, but the loaded index "
            f"was written with {record.embedding_mode!r}"
        )
    if record.embedding_model != details.embedding_model:
        raise LoadedIndexConfigurationError(
            f"eval configured embedding model {details.embedding_model!r}, but the loaded index "
            f"was written with {record.embedding_model!r}"
        )


def _source_commit() -> str | None:
    """Return the checked-out source commit without making a report depend on Git.

    Returns:
        The full Git commit hash, or ``None`` when the source directory has no
        readable Git metadata.
    """

    try:
        completed = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=PROJECT_ROOT,
            check=False,
            capture_output=True,
            text=True,
            # why: Commit lookup must not hold up an offline eval when Git metadata is unavailable.
            timeout=1,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("eval_commit_unavailable", extra={"error_type": type(exc).__name__})
        return None
    if completed.returncode != 0:
        logger.warning("eval_commit_unavailable", extra={"returncode": completed.returncode})
        return None
    commit = completed.stdout.strip()
    return commit or None


def _worktree_state() -> str | None:
    """Say whether any file outside ``evals/reports/`` differs from the checked-out commit.

    A changed file counts, and so does a new file Git doesn't track yet. A rename
    or copy counts when either of its paths is outside that folder. Reports don't
    count, because DeployDesk never reads them to answer a question: only the
    report comparison does.

    Returns:
        ``"modified"`` when any change counts, ``"clean"`` when none does, or
        ``None`` when Git can't answer.
    """

    try:
        completed = subprocess.run(
            ["git", "status", "--porcelain", "-z", "--untracked-files=all"],
            cwd=PROJECT_ROOT,
            check=False,
            capture_output=True,
            text=True,
            # why: With -z, Git prints each path's raw bytes, which may not be valid UTF-8.
            # Keeping them lets the path check still run instead of failing.
            encoding="utf-8",
            errors="surrogateescape",
            # why: Worktree inspection must not hold up an offline eval when Git metadata is unavailable.
            timeout=1,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("eval_worktree_unavailable", extra={"error_type": type(exc).__name__})
        return None
    if completed.returncode != 0:
        logger.warning("eval_worktree_unavailable", extra={"returncode": completed.returncode})
        return None
    entries = iter(completed.stdout.split("\0"))
    for entry in entries:
        if not entry:
            continue
        # why: Porcelain v1 puts two status letters and a space before each path.
        # Change these offsets only if the requested Git format changes.
        status, path = entry[:2], entry[3:]
        paths = [path]
        if "R" in status or "C" in status:
            # why: With -z, the next record holds the original path, without status characters.
            paths.append(next(entries))
        if any(not path.startswith("evals/reports/") for path in paths):
            return "modified"
    return "clean"


def _wanted_chunk_ranks(
    cases: Sequence[EvalCase],
    *,
    chroma_dir: Path,
) -> dict[str, list[WantedChunkRank]]:
    """Rank each labeled case's wanted chunks within its full candidate pool.

    Args:
        cases: Eval cases whose expected chunks supply the rank targets.
        chroma_dir: Local Chroma directory containing the loaded corpus.

    Returns:
        Wanted-chunk rank records keyed by eval case id.
    """

    ranks_by_case: dict[str, list[WantedChunkRank]] = {}
    for case in cases:
        if not case.expected_chunk_ids:
            ranks_by_case[case.id] = []
            continue
        ranked_candidates = retrieve_candidate_pool(
            case.question,
            k=EVAL_RETRIEVE_K,
            chroma_dir=chroma_dir,
        )
        ranks_by_chunk = {
            chunk.chunk_id: rank for rank, chunk in enumerate(ranked_candidates, start=1)
        }
        ranks_by_case[case.id] = [
            WantedChunkRank(chunk_id=chunk_id, rank=ranks_by_chunk.get(chunk_id))
            for chunk_id in case.expected_chunk_ids
        ]
    return ranks_by_case


def _usage_delta(before: LLMUsage, after: LLMUsage) -> LLMUsage:
    """Return the token delta across one live eval case.

    Args:
        before: Cumulative usage observed before the case.
        after: Cumulative usage observed after the case.

    Returns:
        Per-case provider usage.

    Raises:
        RuntimeError: If a cumulative counter moves backwards.
    """

    input_tokens = after.input_tokens - before.input_tokens
    output_tokens = after.output_tokens - before.output_tokens
    if input_tokens < 0 or output_tokens < 0:
        raise RuntimeError("LLM client usage counters moved backwards during an eval run")
    return LLMUsage(input_tokens=input_tokens, output_tokens=output_tokens)


def _prepare_report_path(
    report: EvalReport,
    *,
    report_dir: Path,
    report_at: datetime,
) -> Path:
    """Choose an unused report path after validating its supplied UTC time."""

    if report_at.tzinfo is None:
        raise ValueError("report_at must include a timezone")
    return _new_report_path(
        report_dir,
        report,
        report_at=report_at.astimezone(UTC),
    )


def _write_report_at_path(
    report: EvalReport,
    report_path: Path,
    *,
    results_dir: Path = DEFAULT_RESULTS_DIR,
) -> Path:
    """Render one prepared report path after evidence has been saved."""

    report_path.parent.mkdir(parents=True, exist_ok=True)
    hashes = {row.dataset_sha256 for runner in report.reports for row in runner.results}
    # why: Compare the hash saved at scoring time, even if the question set file changed afterwards.
    dataset_sha256 = next(iter(hashes)) if len(hashes) == 1 and "" not in hashes else None
    versions = {row.data_version for runner in report.reports for row in runner.results}
    # why: Mixing data versions could make a policy or account change look like a change in
    # answer quality.
    version = next(iter(versions)) if len(versions) == 1 and "" not in versions else None
    previous_report = _latest_previous_report(
        report_path.parent,
        report_path,
        is_live_report=_has_live_runner(report),
        results_dir=results_dir,
        dataset_sha256=dataset_sha256,
        data_version=version,
    )
    previous_rank_evidence = _load_previous_rank_evidence(previous_report, results_dir)
    report_path.write_text(
        _render_report(
            report,
            previous_report=previous_report,
            previous_rank_evidence=previous_rank_evidence,
        ),
        encoding="utf-8",
    )
    return report_path


def _load_previous_rank_evidence(
    previous_report: Path | None,
    results_dir: Path,
) -> _PreviousRankEvidence:
    """Read the JSONL file paired by name with the previous Markdown report."""

    if previous_report is None:
        return _PreviousRankEvidence(
            path=None,
            results=None,
            problem="no earlier report scored the same question set file",
        )
    results_path = results_dir / previous_report.with_suffix(".jsonl").name
    try:
        results = tuple(load_case_results(results_path, allow_multiple_runners=True))
    except (OSError, ValueError) as exc:
        return _PreviousRankEvidence(
            path=results_path,
            results=None,
            problem=(
                f"{safe_evidence_path(results_path, project_root=PROJECT_ROOT)} could not be read: "
                f"{type(exc).__name__}"
            ),
        )
    return _PreviousRankEvidence(path=results_path, results=results, problem=None)


def _new_report_path(
    report_dir: Path,
    report: EvalReport,
    *,
    report_at: datetime,
) -> Path:
    """Choose a timestamped report path without replacing an earlier run.

    Args:
        report_dir: Directory where Markdown reports are stored.
        report: Completed report whose runner set decides the live suffix.
        report_at: Time for the report filename, normalized to UTC by the caller.

    Returns:
        An unused path that follows the evaluator's report filename pattern.
    """

    report_kind = "-live" if _has_live_runner(report) else ""
    stem = f"{report_at.strftime('%Y-%m-%dT%H%M%S.%fZ')}{report_kind}"
    report_path = report_dir / f"{stem}.md"
    # why: A second same-microsecond run starts at 2 so the first path keeps the plain timestamp.
    duplicate_number = 2
    while report_path.exists():
        report_path = report_dir / f"{stem}-{duplicate_number}.md"
        duplicate_number += 1
    return report_path


def write_results(report: EvalReport, *, results_path: Path) -> Path:
    """Write one JSONL evidence record for each evaluated case and runner.

    Args:
        report: Completed eval report containing per-case graded results.
        results_path: Exact JSONL destination for the diagnostic artifact.

    Returns:
        The written JSONL path.
    """

    results_path.parent.mkdir(parents=True, exist_ok=True)
    rendered_records: list[str] = []
    for runner_report in report.reports:
        for result in runner_report.results:
            rendered_records.append(json.dumps(result.model_dump(mode="json")))
    # why: Gitignored synthetic-case artifacts retain raw traces for offline diagnosis, unlike logs.
    results_path.write_text(
        "\n".join(rendered_records) + ("\n" if rendered_records else ""),
        encoding="utf-8",
    )
    return results_path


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
        Process-style exit code, ``0`` on success or ``1`` for an interrupted paid run.
    """

    parser = argparse.ArgumentParser(description="Run DeployDesk evals.")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET_PATH)
    parser.add_argument("--chroma-dir", type=Path, default=DEFAULT_CHROMA_DIR)
    parser.add_argument("--runner", choices=SUPPORTED_RUNNERS, action="append", dest="runners")
    parser.add_argument(
        "--adjudicate", action="store_true",
        help="Collect question-only cases for human review instead of grading labeled cases; requires --report.",
    )
    parser.add_argument(
        "--report",
        action="store_true",
        help="Write the Markdown report and per-case JSONL evidence.",
    )
    parser.add_argument("--report-dir", type=Path, default=DEFAULT_REPORT_DIR)
    parser.add_argument(
        "--results-json",
        type=Path,
        help="Write per-case JSONL evidence here when --report is selected.",
    )
    parser.add_argument(
        "--use-loaded-index",
        action="store_true",
        help=(
            "Score the index already in place after checking its embedding model and mode, "
            "instead of replacing it with the normal load for that store."
        ),
    )
    parsed = parser.parse_args(argv)
    stream = output if output is not None else sys.stdout
    if parsed.results_json is not None and not parsed.report:
        parser.error("--results-json requires --report")

    if parsed.results_json is not None and parsed.results_json.resolve() == parsed.dataset.resolve():
        parser.error("--results-json must not overwrite the input dataset")
    if parsed.adjudicate:
        if parsed.runners != [LIVE_RUNNER]:
            parser.error("adjudication questions require --runner product_live; no label-backed mock")
        if not parsed.report:
            parser.error("--adjudicate requires --report to retain the answers")
        adjudication_cases = load_adjudication_cases(parsed.dataset)
        try:
            adjudication_report = run_adjudication(
                adjudication_cases, dataset_path=parsed.dataset, chroma_dir=parsed.chroma_dir,
                load_corpus_before_run=not parsed.use_loaded_index,
            )
        except IncompleteEvalError as exc:
            return _save_interrupted_run(exc, results_path=parsed.results_json, adjudicate=True,
                                         save_results=True, output=stream)
        report_path, results_path = _write_adjudication_outputs(
            adjudication_report, report_dir=parsed.report_dir, results_path=parsed.results_json,
        )
        print(_render_adjudication_report(adjudication_report), file=stream)
        print(f"Report: {report_path}\nResults: {results_path}", file=stream)
        return 0

    cases = load_cases(parsed.dataset)
    try:
        report = run_evaluations(
            cases,
            chroma_dir=parsed.chroma_dir,
            runners=parsed.runners or RUNNERS,
            dataset_path=parsed.dataset,
            load_corpus_before_run=not parsed.use_loaded_index,
        )
    except IncompleteEvalError as exc:
        return _save_interrupted_run(exc, results_path=parsed.results_json, adjudicate=False,
                                     save_results=parsed.report, output=stream)
    rendered_table = format_metrics_table([runner.metrics for runner in report.reports])
    print(rendered_table, file=stream)
    if parsed.report:
        report_at = _current_report_time()
        report_path = _prepare_report_path(report, report_dir=parsed.report_dir, report_at=report_at)
        results_path = parsed.results_json or _default_results_path(report_path)
        write_results(report, results_path=results_path)
        _write_report_at_path(report, report_path, results_dir=results_path.parent)
        print(f"\nReport: {report_path}", file=stream)
        print(f"Results: {results_path}", file=stream)
    return 0


def _current_report_time() -> datetime:
    """Return the UTC time shared by one report and its paired results filename."""

    return datetime.now(UTC)


def _run_case(
    case: EvalCase,
    *,
    runner: str,
    chroma_dir: Path,
    cases: Sequence[EvalCase],
    client: LLMClient | None = None,
    usage_reader: UsageReader | None = None,
) -> CaseResult:
    started = perf_counter()
    usage: LLMUsage | None = None
    if runner == "product_mock":
        # why: CI evaluates the answer path without standing up a Postgres service.
        answer_run = answer_with_trace(
            case.question,
            client=LabelBackedLLMClient(cases),
            chroma_dir=chroma_dir,
            proposal_store=_EvaluationProposalStore(),
        )
    elif runner == LIVE_RUNNER:
        if client is None or usage_reader is None:
            raise ValueError("product_live requires a configured LLM client and usage reader")
        usage_before = usage_reader()
        answer_run = answer_with_trace(
            case.question,
            client=client,
            chroma_dir=chroma_dir,
            proposal_store=_EvaluationProposalStore(),
        )
        usage = _usage_delta(usage_before, usage_reader())
    elif runner == "baseline_extract":
        answer_run = _baseline_run(case.question, chroma_dir=chroma_dir)
    else:
        raise ValueError(f"unknown eval runner: {runner}")
    latency_ms = round((perf_counter() - started) * 1000, 2)
    return _grade_case(
        case,
        runner=runner,
        answer_run=answer_run,
        latency_ms=latency_ms,
        usage=usage,
    )


def _baseline_run(question: str, *, chroma_dir: Path) -> AnswerRun:
    chunks = retrieve(question, k=EVAL_RETRIEVE_K, chroma_dir=chroma_dir)

    def replay_retrieval(_question: str, _k: int, _chroma_dir: Path) -> list[Chunk]:
        return chunks

    answer = baseline_extract(question, chroma_dir=chroma_dir, retriever=replay_retrieval)
    return AnswerRun(
        answer=answer,
        trace=AnswerTrace(
            retrieved_chunk_ids=[chunk.chunk_id for chunk in chunks],
            retrieval_steps=[retrieval_step(question, chunks)],
            tool_calls=[],
            final_decision="escalated" if answer.needs_escalation else "answered",
        ),
    )


def score_checks(checks: dict[str, bool], *, expects_escalation: bool,
                 needs_escalation: bool) -> tuple[bool, bool]:
    """Return whether an answer passes, and whether it counts as hallucinated.

    ``checks`` holds the five code checks. Its handoff check must already use ``expects_escalation``.
    Both eval runs and prompt-loop retests pass the answer key's value.
    """
    # why: A missed handoff counts as hallucinated. So does an answer without a handoff that cites
    # nothing, and any answer citing a document the search didn't find.
    hallucinated = (expects_escalation and not needs_escalation) or not checks["answer_groundedness"]
    return all(checks.values()) and not hallucinated, hallucinated


def _grade_case(
    case: EvalCase,
    *,
    runner: str,
    answer_run: AnswerRun,
    latency_ms: float,
    usage: LLMUsage | None = None,
) -> CaseResult:
    retrieved_chunk_ids = answer_run.trace.retrieved_chunk_ids
    retrieved_docs = _docs_from_chunk_ids(answer_run.trace.retrieved_chunk_ids)
    cited_docs = _ordered_unique(citation.doc_id for citation in answer_run.answer.citations)
    tool_names = [tool_call.name for tool_call in answer_run.trace.tool_calls]
    retrieved_chunk_set = set(retrieved_chunk_ids)
    retrieved_doc_set = set(retrieved_docs)
    expected_doc_set = set(case.expected_docs)
    expected_chunk_set = set(case.expected_chunk_ids)
    check_values = {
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
    if set(check_values) != set(CHECK_NAMES):
        raise RuntimeError("CHECK_NAMES must exactly match the grading checks")
    checks = {name: check_values[name] for name in CHECK_NAMES}
    passed, hallucinated = score_checks(checks, expects_escalation=case.expects_escalation,
                                        needs_escalation=answer_run.answer.needs_escalation)
    return CaseResult(
        case_id=case.id,
        category=case.category,
        runner=runner,
        checks=checks,
        passed=passed,
        hallucinated=hallucinated,
        expects_escalation=case.expects_escalation,
        needs_escalation=answer_run.answer.needs_escalation,
        escalation_error=escalation_direction(
            expects_escalation=case.expects_escalation,
            needs_escalation=answer_run.answer.needs_escalation,
        ),
        question=case.question,
        answer_text=answer_run.answer.text,
        answer_confidence=answer_run.answer.confidence,
        retrieved_docs=retrieved_docs,
        retrieved_chunk_ids=retrieved_chunk_ids,
        expected_chunk_ids=case.expected_chunk_ids,
        cited_docs=cited_docs,
        citations=answer_run.answer.citations,
        tool_names=tool_names,
        trace=answer_run.trace,
        usage=usage,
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
    check_rates = {
        name: _fraction(result.checks[name] for result in results)
        for name in CHECK_NAMES
    }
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
        retrieval_hit_rate=check_rates["retrieval_hit"],
        answer_groundedness_rate=check_rates["answer_groundedness"],
        citation_support_rate=check_rates["citation_support"],
        tool_call_correctness_rate=check_rates["tool_call_correctness"],
        escalation_accuracy_rate=check_rates["escalation_accuracy"],
        escalation_precision=_ratio(true_positives, true_positives + false_positives),
        escalation_recall=_ratio(true_positives, true_positives + false_negatives),
        hallucination_rate=_fraction(result.hallucinated for result in results),
        cost_usd=cost_usd,
        p50_latency_ms=round(statistics.median([result.latency_ms for result in results]), 2)
        if results
        else 0.0,
        model=live_configuration.model if live_configuration is not None else None,
        provider=live_configuration.provider if live_configuration is not None else None,
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        input_usd_per_mtok=(
            live_configuration.input_usd_per_mtok if live_configuration is not None else None
        ),
        output_usd_per_mtok=(
            live_configuration.output_usd_per_mtok if live_configuration is not None else None
        ),
    )


def _render_report(
    report: EvalReport,
    *,
    previous_report: Path | None,
    previous_rank_evidence: _PreviousRankEvidence,
) -> str:
    current_results = [
        result
        for runner_report in report.reports
        for result in runner_report.results
    ]
    metrics = [runner.metrics for runner in report.reports]
    wanted_rank_summary = _wanted_chunk_rank_summary(current_results)
    failing_cases = [
        result
        for runner in report.reports
        for result in runner.results
        if not result.passed
    ]
    lines = [
        "# DeployDesk eval report",
        REPORT_MARKER,
        "",
        "## Run details",
        *_run_details_lines(report),
        "",
        "## Metrics",
        format_metrics_table(metrics),
        "",
        "## Wanted chunk ranks",
        *_wanted_chunk_rank_lines(wanted_rank_summary),
        *_wanted_rank_shape_lines(
            current_results,
            previous_rank_evidence=previous_rank_evidence,
            answer_window=(
                report.run_details.answer_window if report.run_details is not None else None
            ),
        ),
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
        lines.append("No failed checks.")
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
                "- `product_live` uses the same code-based checks as the mock runner with "
                "local embeddings and the configured live LLM; these checks do not read "
                "what the answer means, so run `python3 -m src.judge` on the saved results "
                "to grade that.",
                "- Its cost estimate uses the provider token counts and current human-supplied per-million-token rates recorded above.",
            ]
        )
    if any(row.runner == "baseline_extract" for row in metrics):
        lines.append("- `baseline_extract` is reported separately and is not the product answerer.")
    return "\n".join(lines) + "\n"


def _run_details_lines(report: EvalReport | _AdjudicationReport) -> list[str]:
    """Format the values that identify the run behind one Markdown report.

    Args:
        report: Completed report containing captured run details when available.

    Returns:
        Markdown table lines whose unknown fields make missing evidence explicit.
    """

    details = report.run_details
    load_record = details.load_record if details is not None else None
    lines = [
        "| Field | Value |",
        "| --- | --- |",
        f"| Embedding model | `{details.embedding_model if details is not None else 'unknown'}` |",
        f"| Embedding mode | `{details.embedding_mode if details is not None else 'unknown'}` |",
        f"| Answer window | {_count_or_unknown(details.answer_window if details is not None else None, 'chunks')} |",
        f"| Candidate fetch | {_count_or_unknown(details.candidate_fetch_count if details is not None else None, 'requested per query')} |",
        f"| Chunk-labeled cases | {_count_or_unknown(details.chunk_labeled_case_count if details is not None else None, 'cases')} |",
        f"| Wanted chunks | {_count_or_unknown(details.wanted_chunk_count if details is not None else None, 'chunks')} |",
        f"| Dataset | `{_display_path(report.dataset_path)}` |",
        f"| Commit | `{details.source_commit if details is not None and details.source_commit else 'unknown'}` |",
        f"| Worktree | `{details.worktree_state if details is not None and details.worktree_state else 'unknown'}` |",
        f"| Vector store | `{details.vector_store if details is not None else 'unknown'}` |",
    ]
    if details is not None and details.vector_store == "chroma":
        lines.append(f"| Index directory | `{_display_path(details.chroma_dir)}` |")
    lines.extend(
        [
            f"| Load | `{load_record.load_name if load_record is not None else 'unknown'}` |",
            f"| Load extra file | `{_load_file(load_record)}` |",
            f"| Load extra-file SHA-256 | `{_load_hash(load_record)}` |",
            f"| Load embedding model | `{load_record.embedding_model if load_record is not None else 'unknown'}` |",
            f"| Load time | `{_load_time(load_record)}` |",
        ]
    )
    return lines


def _count_or_unknown(value: int | None, unit: str) -> str:
    """Format a run count without inventing a value when metadata is absent."""

    if value is None:
        return "unknown"
    return f"{value} {unit}"


def _load_hash(load_record: IndexLoadRecord | None) -> str:
    """Return a recorded added-file hash, or state why no hash exists."""

    if load_record is None:
        return "unknown"
    return load_record.extra_file_sha256 or "none"


def _load_file(load_record: IndexLoadRecord | None) -> str:
    """Return a load file name safe for a report, or state why no name exists."""

    if load_record is None:
        return "unknown"
    if not load_record.extra_file_path:
        return "none"
    return safe_evidence_path(Path(load_record.extra_file_path), project_root=PROJECT_ROOT)


def _load_time(load_record: IndexLoadRecord | None) -> str:
    """Return the recorded completed-load time in UTC, or ``unknown``."""

    if load_record is None:
        return "unknown"
    return load_record.loaded_at.astimezone(UTC).isoformat()


def _wanted_chunk_rank_summary(results: Iterable[CaseResult]) -> WantedChunkRankSummary:
    """Recompute wanted-chunk rank means from the per-case records an eval writes.

    Args:
        results: Case records from one report or its paired JSONL artifact.

    Returns:
        Counts and mean ranks. Either mean is unavailable when any wanted chunk
        is absent from the candidate pool, so a missing chunk cannot improve it.

    Raises:
        ValueError: If runner records disagree about rank evidence or a record's
            wanted ranks do not match its expected chunks.
    """

    records_by_case = _wanted_rank_records_by_case(results)

    all_chunk_ranks: list[int] = []
    case_mean_ranks: list[float] = []
    for result in records_by_case.values():
        case_ranks = [rank.rank for rank in result.wanted_chunk_ranks]
        present_ranks = [rank for rank in case_ranks if rank is not None]
        all_chunk_ranks.extend(present_ranks)
        if len(present_ranks) == len(case_ranks):
            case_mean_ranks.append(statistics.mean(present_ranks))

    return WantedChunkRankSummary(
        chunk_labeled_case_count=len(records_by_case),
        fully_ranked_case_count=len(case_mean_ranks),
        wanted_chunk_count=sum(len(result.expected_chunk_ids) for result in records_by_case.values()),
        ranked_chunk_count=len(all_chunk_ranks),
        per_case_mean_rank=(
            statistics.mean(case_mean_ranks)
            if case_mean_ranks and len(case_mean_ranks) == len(records_by_case)
            else None
        ),
        per_chunk_mean_rank=(
            statistics.mean(all_chunk_ranks)
            if all_chunk_ranks
            and len(all_chunk_ranks)
            == sum(len(result.expected_chunk_ids) for result in records_by_case.values())
            else None
        ),
    )


def _wanted_rank_records_by_case(results: Iterable[CaseResult]) -> dict[str, CaseResult]:
    """Return one checked wanted-rank record per chunk-labeled case."""

    records_by_case: dict[str, CaseResult] = {}
    for result in results:
        if not result.expected_chunk_ids:
            continue
        expected_chunk_ids = tuple(result.expected_chunk_ids)
        if tuple(rank.chunk_id for rank in result.wanted_chunk_ranks) != expected_chunk_ids:
            raise ValueError(f"wanted chunk ranks do not match expected chunks for {result.case_id}")
        existing = records_by_case.get(result.case_id)
        if existing is None:
            records_by_case[result.case_id] = result
            continue
        if _wanted_rank_signature(existing) != _wanted_rank_signature(result):
            raise ValueError(f"wanted chunk ranks disagree between runners for {result.case_id}")
    return records_by_case


def _wanted_rank_signature(result: CaseResult) -> tuple[tuple[str, ...], tuple[tuple[str, int | None], ...]]:
    """Return the rank evidence that must match across runner records for one case."""

    return (
        tuple(result.expected_chunk_ids),
        tuple((rank.chunk_id, rank.rank) for rank in result.wanted_chunk_ranks),
    )


def _wanted_chunk_rank_lines(summary: WantedChunkRankSummary) -> list[str]:
    """Format rank means and coverage for a Markdown report."""

    return [
        "- Per-case mean rank (the measure used to adopt one-line chunk summaries, "
        "ADR-0019): "
        f"{_mean_or_unavailable(summary.per_case_mean_rank)} across "
        f"{summary.fully_ranked_case_count}/{summary.chunk_labeled_case_count} "
        "chunk-labeled cases with every wanted rank.",
        "- Per-chunk mean rank: "
        f"{_mean_or_unavailable(summary.per_chunk_mean_rank)} across "
        f"{summary.ranked_chunk_count}/{summary.wanted_chunk_count} wanted chunks in the candidate pool.",
        "- Both means are recomputed from `expected_chunk_ids` and `wanted_chunk_ranks` in the paired per-case JSONL file.",
    ]


def _wanted_rank_shape_lines(
    current_results: Iterable[CaseResult],
    *,
    previous_rank_evidence: _PreviousRankEvidence,
    answer_window: int | None,
) -> list[str]:
    """Format per-case movement and wanted chunks near or past the answer window."""

    current_by_case = _wanted_rank_records_by_case(current_results)
    lines = ["", "### Per-case rank movement"]
    previous_results = previous_rank_evidence.results
    if previous_results is None:
        lines.append(
            "- Movement is not available because "
            f"{previous_rank_evidence.problem or 'the prior per-case records are unavailable'}."
        )
    else:
        previous_by_case = _wanted_rank_records_by_case(previous_results)
        lines.extend(
            _rank_movement_lines(
                current_by_case,
                previous_by_case,
                previous_rank_evidence.path,
            )
        )
    lines.extend(["", "### Answer-window edge"])
    lines.extend(_answer_window_rank_lines(current_by_case, answer_window))
    return lines


def _rank_movement_lines(
    current_by_case: dict[str, CaseResult],
    previous_by_case: dict[str, CaseResult],
    previous_results_path: Path | None,
) -> list[str]:
    """Count and name changes between matching saved case-rank records."""

    if current_by_case.keys() != previous_by_case.keys():
        return [
            "- Movement is not available because the two result files name different "
            "chunk-labeled cases."
        ]
    changed_labels = [
        case_id
        for case_id in current_by_case
        if current_by_case[case_id].expected_chunk_ids
        != previous_by_case[case_id].expected_chunk_ids
    ]
    if changed_labels:
        return [
            "- Movement is not available because wanted chunk ids changed for: "
            + ", ".join(f"`{case_id}`" for case_id in sorted(changed_labels))
            + "."
        ]

    movements: list[tuple[str, float, float]] = []
    missing_ranks: list[str] = []
    for case_id in sorted(current_by_case):
        previous_mean = _complete_case_mean_rank(previous_by_case[case_id])
        current_mean = _complete_case_mean_rank(current_by_case[case_id])
        if previous_mean is None or current_mean is None:
            missing_ranks.append(case_id)
            continue
        movements.append((case_id, previous_mean, current_mean))
    if missing_ranks:
        return [
            "- Movement is not available because a wanted chunk is absent from the candidate "
            "pool for: "
            + ", ".join(f"`{case_id}`" for case_id in missing_ranks)
            + "."
        ]

    improved = [move for move in movements if move[2] < move[1]]
    stayed_level = [move for move in movements if move[2] == move[1]]
    got_worse = [move for move in movements if move[2] > move[1]]
    lines = [
        f"Compared with `{previous_results_path.name if previous_results_path else 'unknown'}`.",
        "",
        "| Movement | Cases |",
        "| --- | ---: |",
        f"| Improved | {len(improved)} |",
        f"| Stayed level | {len(stayed_level)} |",
        f"| Got worse | {len(got_worse)} |",
    ]
    lines.append(_largest_rank_move_line("Largest improvement", improved, improvement=True))
    lines.append(_largest_rank_move_line("Largest loss", got_worse, improvement=False))
    return lines


def _complete_case_mean_rank(result: CaseResult) -> float | None:
    """Return one case's mean wanted rank only when every wanted chunk has a rank."""

    ranks = [wanted.rank for wanted in result.wanted_chunk_ranks]
    if not ranks or any(rank is None for rank in ranks):
        return None
    return statistics.mean(rank for rank in ranks if rank is not None)


def _largest_rank_move_line(
    label: str,
    movements: Sequence[tuple[str, float, float]],
    *,
    improvement: bool,
) -> str:
    """Name the case with the largest change in one direction."""

    if not movements:
        return f"- {label}: none."
    ordered = sorted(
        movements,
        key=lambda move: (
            move[2] - move[1] if improvement else move[1] - move[2],
            move[0],
        ),
    )
    case_id, previous_mean, current_mean = ordered[0]
    return (
        f"- {label}: `{case_id}` moved from {previous_mean:.6f} to {current_mean:.6f}."
    )


def _answer_window_rank_lines(
    current_by_case: dict[str, CaseResult],
    answer_window: int | None,
) -> list[str]:
    """List wanted chunks in the last two answer positions or outside the window."""

    if answer_window is None:
        return ["- Wanted chunk positions are not available because the window size is unknown."]
    near_edge: list[tuple[str, WantedChunkRank]] = []
    outside: list[tuple[str, WantedChunkRank]] = []
    first_edge_rank = max(1, answer_window - 1)
    for case_id in sorted(current_by_case):
        for wanted_rank in current_by_case[case_id].wanted_chunk_ranks:
            if wanted_rank.rank is None or wanted_rank.rank > answer_window:
                outside.append((case_id, wanted_rank))
            elif wanted_rank.rank >= first_edge_rank:
                near_edge.append((case_id, wanted_rank))
    return [
        f"- Wanted chunks at ranks {first_edge_rank} or {answer_window}: "
        + _rank_location_list(near_edge)
        + ".",
        f"- Wanted chunks outside the window of {answer_window}: "
        + _rank_location_list(outside)
        + ".",
    ]


def _rank_location_list(locations: Sequence[tuple[str, WantedChunkRank]]) -> str:
    """Format case and chunk names for answer-window inspection."""

    if not locations:
        return "none"
    return ", ".join(
        f"`{wanted.chunk_id}` in `{case_id}` "
        f"({'not in the candidate pool' if wanted.rank is None else f'rank {wanted.rank}'})"
        for case_id, wanted in locations
    )


def _mean_or_unavailable(value: float | None) -> str:
    """Format a rank mean without treating an absent rank as a measured value."""

    return f"{value:.6f}" if value is not None else "not available"


def _regression_note(metrics: Sequence[EvalMetrics], previous_report: Path | None) -> str:
    if previous_report is None:
        return "No earlier report scored the same question set file and data version; no comparison was made."
    previous_rows = _parse_metric_rows(previous_report)
    drops = []
    skipped = []
    compared_runner_count = 0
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
        compared_runner_count += 1
        current_display_rate = float(_rate(row.pass_rate))
        if current_display_rate < previous_rate:
            drops.append(
                f"{row.runner} pass-rate dropped from {_rate(previous_rate)} to {_rate(row.pass_rate)}"
            )
    if compared_runner_count == 0:
        skipped_note = f" Skipped rows: {'; '.join(skipped)}." if skipped else ""
        return f"No comparable runner rows in `{previous_report.name}`; no comparison was made.{skipped_note}"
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
    results_dir: Path,
    dataset_sha256: str | None,
    data_version: str | None,
) -> Path | None:
    current_sort_key = _report_sort_key(current_report)
    if current_sort_key is None or not dataset_sha256 or not data_version:
        return None
    candidates: list[tuple[tuple[str, int], Path]] = []
    for path in report_dir.glob("*.md"):
        if not _is_eval_report(path, is_live_report=is_live_report):
            continue
        path_sort_key = _report_sort_key(path)
        if path_sort_key is not None and path_sort_key < current_sort_key:
            candidates.append((path_sort_key, path))
    for _, path in sorted(candidates, key=lambda candidate: candidate[0], reverse=True):
        evidence = _load_previous_rank_evidence(path, results_dir)
        if evidence.results and all(row.dataset_sha256 == dataset_sha256
                                    and row.data_version == data_version for row in evidence.results):
            return path
    return None


def _has_live_runner(report: EvalReport) -> bool:
    return any(runner.metrics.runner == LIVE_RUNNER for runner in report.reports)


def _is_eval_report(path: Path, *, is_live_report: bool) -> bool:
    """Return whether ``path`` has the evaluator's name and marker.

    Args:
        path: Markdown file considered for a previous-run comparison.
        is_live_report: Whether the current report is a paid-model run.

    Returns:
        ``True`` only for a timestamped report written by this evaluator with
        the matching live-run suffix.
    """

    filename_match = REPORT_FILENAME_PATTERN.fullmatch(path.name)
    if filename_match is None or bool(filename_match.group("live")) != is_live_report:
        return False
    try:
        header_lines = path.read_text(encoding="utf-8").splitlines()[:3]
    except OSError:
        return False
    return REPORT_MARKER in header_lines


def _report_sort_key(path: Path) -> tuple[str, int] | None:
    """Return the evaluator filename's time and duplicate order for comparison."""

    filename_match = REPORT_FILENAME_PATTERN.fullmatch(path.name)
    if filename_match is None:
        return None
    return filename_match.group("timestamp"), int(filename_match.group("duplicate") or "1")


def _default_results_path(report_path: Path) -> Path:
    """Return the paired JSONL artifact path for one written Markdown report.

    Args:
        report_path: Prepared Markdown report path paired with the JSONL artifact.

    Returns:
        Timestamp- and runner-kind-specific JSONL path under ``evals/results``.
    """

    return DEFAULT_RESULTS_DIR / report_path.with_suffix(".jsonl").name


def _live_usage_lines(metrics: Sequence[EvalMetrics]) -> list[str]:
    lines: list[str] = []
    for row in metrics:
        if row.runner != LIVE_RUNNER:
            continue
        if (
            row.provider is None
            or row.model is None
            or row.input_usd_per_mtok is None
            or row.output_usd_per_mtok is None
        ):
            raise ValueError("product_live metrics require provider, model, and token pricing")
        lines.append(
            "- "
            f"`{row.runner}` provider `{row.provider}`, model `{row.model}`: "
            f"{row.input_tokens} input tokens at "
            f"${row.input_usd_per_mtok:.4f}/MTok + {row.output_tokens} output tokens at "
            f"${row.output_usd_per_mtok:.4f}/MTok = ${row.cost_usd:.6f}."
        )
    return lines


def live_eval_configuration() -> LiveEvalConfiguration:
    load_local_env()
    # why: Hash embeddings are a stand-in, not valid evidence for the live-model row.
    if configured_embedding_mode() != "local":
        raise ValueError("product_live requires EMBEDDINGS=local; run it through make eval-live")
    return LiveEvalConfiguration(
        settings=configured_answerer_llm_settings(),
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
        # why: A filtered run with no cases that should escalate must not fail the CI gate.
        return 0.0
    return round(numerator / denominator, 4)


def _rate(value: float) -> str:
    return f"{value:.2f}"


if __name__ == "__main__":
    raise SystemExit(main())
