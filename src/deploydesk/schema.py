"""Validated shapes for an answer, a trace, and a proposed account change.

The schema module is intentionally small: Ring 1 needs typed, cited answers
that downstream CLI, eval, and observability code can consume without knowing
how answers were generated.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Literal, Self, cast, get_args
from uuid import UUID

from pydantic import BaseModel, Field, ValidationError, model_validator

from deploydesk.llm import LLMUsage
from deploydesk.retrieval.store import DocumentStatus

MISSING_GROUNDED_CITATIONS_ERROR = "grounded answers must include at least one citation"
IterationCause = Literal["planner_fetch", "validator_rejection"]
RetrievalScoreMethod = Literal["reciprocal_rank_fusion"]
ValidationVerdict = Literal["sufficient", "validator_rejection", "abstained"]
EscalationReason = Literal[
    "gate",
    "off_allowlist_tool_solicitation",
    "encoded_state_changing_payload",
    # why: Data dumps stored outside this repository may use this legacy reason, so keep parsing it.
    "tool_lookup_failed",
    "tool_timeout",
    "tool_unavailable",
    "tool_not_found",
    "tool_ambiguous",
    "tool_data_stale",
    "action_limit",
    "parse_budget_exhausted",
    "llm_client_error",
    "model_chosen",
]
ToolOutcome = Literal["ok", "not_found", "ambiguous", "stale", "unavailable", "timeout"]
ProposalStatus = Literal["pending", "rejected", "executed"]
ProposalAuditEventType = Literal[
    "proposal_created",
    "proposal_approved",
    "proposal_executed",
    "proposal_rejected",
]
JudgeFailureReason = Literal[
    "missing_question",
    "citation_chunk_missing",
    "retrieved_chunk_missing",
    "tool_fixture_missing",
    "judge_client_error",
    "case_id_mismatch",
    "parse_budget_exhausted",
    "usage_unavailable",
    "usage_counter_invalid",
]
DiagnosisClass = Literal[
    "missing_retrieval",
    "wrong_tool",
    "tool_failure_mishandled",
    "weak_prompt",
    "unsupported_answer",
    "escalation_error",
]
ProposalChangeKind = Literal[
    "prompt_patch",
    "retrieval_parameter",
    "new_regression_test",
    "tool_schema_fix",
    "doc_gap_fill",
]
LoopEventType = Literal["diagnosed", "proposed", "approved", "rejected", "retested"]
PROPOSAL_CHANGE_KINDS: tuple[ProposalChangeKind, ...] = get_args(ProposalChangeKind)
LOOP_EVENT_TYPES: tuple[LoopEventType, ...] = get_args(LoopEventType)


class Citation(BaseModel):
    """Source reference for a grounded answer.

    Attributes:
        doc_id: Corpus document filename used as evidence.
        chunk_id: Stable chunk identifier returned by retrieval.
    """

    doc_id: str
    chunk_id: str


class Answer(BaseModel):
    """Validated response returned by the support answerer.

    Attributes:
        text: Customer-facing answer text grounded in cited context, or an
            escalation explanation when support is insufficient.
        citations: Source chunks that support ``text``. Escalation-only answers
            may omit citations when no relevant policy is available.
        confidence: Score from 0.0 to 1.0, derived from how well retrieval supports
            the answer.
        needs_escalation: Whether a human billing specialist should handle the
            request.
        proposal_id: Persisted pending proposal created for a write request,
            when one exists.
    """

    text: str = Field(min_length=1)
    citations: list[Citation]
    confidence: float = Field(ge=0.0, le=1.0)
    needs_escalation: bool
    proposal_id: UUID | None = None

    @model_validator(mode="after")
    def require_citations_when_grounded(self) -> Self:
        """Validate that grounded answers identify their supporting chunks.

        Returns:
            The validated answer instance.

        Raises:
            ValueError: If a non-escalation answer has no citations.
        """

        if not self.needs_escalation and not self.citations:
            raise ValueError(MISSING_GROUNDED_CITATIONS_ERROR)
        return self


class Proposal(BaseModel):
    """A human-approval candidate persisted for a requested write action.

    Attributes:
        id: Stable identifier used by later human approval or rejection flows.
        action: Explicit allowlisted write-tool name to run only after approval.
        args: String-valued arguments the later executor will receive.
        rationale: Safe operator-facing reason this request needs approval.
        created_at: UTC creation time assigned before persistence.
        status: Lifecycle state. Only pending proposals can execute; executed
            and rejected proposals are terminal.
    """

    id: UUID
    action: str = Field(min_length=1)
    args: dict[str, str]
    rationale: str = Field(min_length=1)
    created_at: datetime
    status: ProposalStatus = "pending"


class ProposalAuditEvent(BaseModel):
    """One history row shown to authorized operators; it is never edited or deleted.

    Attributes:
        proposal_id: Proposal whose state transition the event records.
        event_type: Fixed status-change name; events are returned in time order.
        created_at: UTC timestamp assigned by the persistence transition.
        metadata: Safe action, actor, or result fields; never raw proposal arguments.
    """

    proposal_id: UUID
    event_type: ProposalAuditEventType
    created_at: datetime
    metadata: dict[str, str]


class ProposalDetail(BaseModel):
    """A proposal together with its full audit history.

    Attributes:
        proposal: Approval candidate and current lifecycle status.
        audit_events: Chronologically ordered lifecycle events for the proposal.
    """

    proposal: Proposal
    audit_events: list[ProposalAuditEvent]


class TraceToolCall(BaseModel):
    """Read-only tool invocation recorded for proto-observability.

    Attributes:
        name: Allowlisted tool name that the graph attempted to run.
        args: String arguments supplied to the tool.
        outcome: Whether the look-up returned data or the named failure that stopped it.
    """

    name: str
    args: dict[str, str]
    outcome: ToolOutcome = "ok"


class RetrievedChunk(BaseModel):
    """One ranked corpus hit recorded in a retrieval step.

    Attributes:
        doc_id: Corpus document that supplied the hit.
        chunk_id: Stable identifier of the retrieved chunk.
        rank: One-based position in the ranked retrieval result.
        score: The reciprocal-rank fusion value assigned to the hit: vector and
            rarity-weighted word positions are each converted to ``1 / (RRF_K + rank)``
            using ``deploydesk.retrieve.RRF_K``, then added before supersession ordering.
            Dumps written before this field existed have the old score scale and are not
            comparable when ``score_method`` is absent.
        score_method: ``"reciprocal_rank_fusion"`` for current retrieval traces. ``None``
            marks a dump written before the method marker existed, whose score is not
            comparable with current reciprocal-rank fusion values.
        status: Whether the source document is active or has been replaced.
        base_rank: Position before replacement ordering; old traces may omit it.
        text: Exact chunk text supplied to the answerer. ``None`` marks result
            files written before evals saved retrieved text.
    """

    doc_id: str
    chunk_id: str
    rank: int = Field(ge=1)
    score: float = Field(ge=0.0)
    score_method: RetrievalScoreMethod | None = None
    status: DocumentStatus = "active"
    base_rank: int | None = Field(default=None, ge=1)
    text: str | None = None


class RetrievalStep(BaseModel):
    """One policy retrieval issued by the answer graph.

    Attributes:
        query: Exact query sent to retrieval after observed account facts may
            have rewritten the original customer question.
        hits: Ranked policy chunks returned for that query.
    """

    query: str
    hits: list[RetrievedChunk]


class Deficiency(BaseModel):
    """Typed evidence gap recorded when the runtime validator abstains.

    Attributes:
        kind: Whether a sub-question remains unanswered or supporting evidence
            is absent from retrieved context.
        detail: Safe operator-facing description of the unresolved gap.
    """

    kind: Literal["unmet_subquestion", "missing_evidence"]
    detail: str = Field(min_length=1)


class AnswerTrace(BaseModel):
    """Execution trace for one support-answer loop.

    Attributes:
        retrieved_chunk_ids: Chunk identifiers retrieved for the model context.
        retrieval_steps: Issued retrieval queries and their ranked hits. This
            preserves query rewrites, ranks, and exact text without changing
            the legacy ``retrieved_chunk_ids`` field used by retrieval checks.
        tool_calls: Read-only tool calls attempted while answering, with each outcome.
        act_observe_iterations: Completed retrieval or tool action/observation
            pairs before generation.
        iteration_causes: Why each completed action was scheduled. A
            ``validator_rejection`` marks a validator-driven retry rather than
            ordinary planner work.
        validation_verdicts: Structural validator outcomes in graph order.
        deficiency: Typed evidence gap when the graph abstains.
        final_decision: Terminal loop decision: answered, escalated, or abstained.
        escalation_reason: Stable discriminator for a gate, injection, tool,
            limit, parse, client, or model-selected escalation. ``None`` means
            the completed path did not have one of those escalation causes.
    """

    retrieved_chunk_ids: list[str]
    retrieval_steps: list[RetrievalStep] = Field(default_factory=list)
    tool_calls: list[TraceToolCall]
    act_observe_iterations: int = Field(default=0, ge=0)
    iteration_causes: list[IterationCause] = Field(default_factory=list)
    validation_verdicts: list[ValidationVerdict] = Field(default_factory=list)
    deficiency: Deficiency | None = None
    final_decision: Literal["answered", "escalated", "abstained"]
    escalation_reason: EscalationReason | None = None


class AnswerRun(BaseModel):
    """Answer plus trace returned by observable support-loop callers.

    Attributes:
        answer: Validated customer-facing answer.
        trace: Compact trace of retrieval, tool calls, and final decision.
    """

    answer: Answer
    trace: AnswerTrace


class WantedChunkRank(BaseModel):
    """Rank of one chunk the eval case says a retrieval should find.

    Attributes:
        chunk_id: Stable source chunk identifier from the eval case.
        rank: One-based position in the full candidate pool, or ``None`` when
            the chunk was not among the candidates requested for that run.
    """

    chunk_id: str
    rank: int | None = Field(default=None, ge=1)


# why: ``eval.py`` imports the answer graph, so the offline judge reads this
# record from ``schema.py`` instead of importing the eval module.
class CaseResult(BaseModel):
    """Graded result retained for one eval case and runner.

    The same record feeds the Markdown eval report and the JSONL evidence dump.
    ``question`` has an empty default so dumps created before offline judging
    remain readable; an offline judge refuses those records because it cannot
    judge escalation or tool choice without the original question.

    Attributes:
        case_id: Stable eval case identifier.
        category: Eval bucket copied from the source case.
        question: Original support question supplied to the evaluated path.
        answer_text: Customer-facing answer text.
        answer_confidence: Confidence returned with the answer.
        runner: Runner label that produced the answer.
        checks: Code-based checks and their pass/fail values.
        passed: Whether every code-based check passed.
        hallucinated: Whether the answer missed escalation or lacked grounding.
        expects_escalation: Human escalation label from the eval case.
        needs_escalation: Escalation decision made by the evaluated path.
        escalation_error: Direction of an escalation mismatch, if present.
        retrieved_docs: Corpus documents retrieved for the case.
        retrieved_chunk_ids: Corpus chunk ids retrieved for the case.
        expected_chunk_ids: Chunk ids the source eval case expects to be found.
        wanted_chunk_ranks: Positions of expected chunks in the full candidate pool.
        cited_docs: Corpus documents cited by the answer.
        citations: Chunk-level citations returned by the answer.
        tool_names: Read-only tool names recorded in the trace.
        trace: Full execution trace returned by the answer path.
        usage: Provider token delta for this case, when available.
        latency_ms: Wall-clock time for the case.
    """

    case_id: str
    category: str
    question: str = ""
    answer_text: str
    answer_confidence: float
    runner: str
    checks: dict[str, bool]
    passed: bool
    hallucinated: bool
    expects_escalation: bool
    needs_escalation: bool
    escalation_error: Literal["none", "missed", "over"]
    retrieved_docs: list[str]
    retrieved_chunk_ids: list[str]
    expected_chunk_ids: list[str] = Field(default_factory=list)
    wanted_chunk_ranks: list[WantedChunkRank] = Field(default_factory=list)
    cited_docs: list[str]
    citations: list[Citation]
    tool_names: list[str]
    trace: AnswerTrace
    usage: LLMUsage | None
    latency_ms: float


class JudgeCaseResult(BaseModel):
    """One saved judge verdict joined to its stored eval result.

    Attributes:
        case_id: Case identifier shared with the source evidence record.
        source_runner: Runner that created the answer under review.
        status: Whether the judge completed or failed on this source case.
        failure_reason: Fixed reason when the judge could not produce a usable verdict.
        checks: Judge checks keyed by their stored names.
        escalation_direction: Direction of the judge's escalation mismatch, when available.
        judge_needs_escalation: The judge's decision before comparing it to the label.
        retrieved_text_supports_answer: Whether the retrieved policy text backs the answer.
        tool_supports_answer: Whether the recorded tool result backs the answer.
        reason: Short explanation of the verdict or named failure.
        unresolved_citation_count: Cited chunks unavailable from the current corpus.
        usage: Token change for this verdict when provider accounting is usable.
        raw_response: Last model reply rejected during parsing or case-id validation.
    """

    case_id: str
    source_runner: str
    status: Literal["completed", "failed"]
    failure_reason: JudgeFailureReason | None = None
    checks: dict[str, bool]
    escalation_direction: Literal["none", "missed", "over"] | None = None
    judge_needs_escalation: bool | None = None
    retrieved_text_supports_answer: Literal[
        "supported", "unsupported", "not_applicable"
    ] | None = None
    tool_supports_answer: Literal["supported", "unsupported", "not_applicable"] | None = None
    reason: str
    unresolved_citation_count: int = Field(default=0, ge=0)
    usage: LLMUsage | None = None
    raw_response: str = ""


class DiagnosisRecord(BaseModel):
    """One repeatable classification of a failed saved eval case.

    Attributes:
        id: Run-specific identifier shared with the proposal and lifecycle entries.
        case_id: Eval case that supplied the recorded evidence.
        source_runner: Runner that produced the answer under review.
        source_results_path: Saved eval JSONL file that started this lifecycle.
        source_judge_path: Saved judge JSONL file that supplied the semantic verdict.
        diagnosis_class: Fixed failure class selected from saved signals.
        evidence_fields: Names of the stored fields used for the classification.
        escalation_direction: Stored mismatch direction for an escalation error.
        escalation_reason: Recorded branch that produced an escalation decision.
        recommended_change_kind: One reviewed change kind suited to this class.
    """

    id: UUID
    case_id: str
    source_runner: str
    source_results_path: str = Field(min_length=1)
    source_judge_path: str = Field(min_length=1)
    diagnosis_class: DiagnosisClass
    evidence_fields: list[str]
    escalation_direction: Literal["missed", "over"] | None = None
    escalation_reason: EscalationReason | None = None
    recommended_change_kind: ProposalChangeKind


class ImprovementProposal(BaseModel):
    """One reviewable repository-change request produced from a diagnosis.

    Attributes:
        id: Stable identifier shared with the diagnosis and lifecycle entries.
        diagnosis_class: Failure class the requested change addresses.
        change_kind: One reviewed type of repository change.
        evidence_case_ids: Saved eval cases that justify the request.
        evidence_fields: Stored record fields a reviewer can inspect.
        applied_diff: Patch supplied by a reviewer after applying the change.
        expected_metric: Frozen-set metric expected to move after the approved patch.
        expected_effect: Reviewer statement of how the metric should move.
    """

    id: UUID
    diagnosis_class: DiagnosisClass
    change_kind: ProposalChangeKind
    evidence_case_ids: list[str]
    evidence_fields: list[str]
    # why: An empty patch would give a reviewer no concrete repository change to inspect.
    applied_diff: str = Field(min_length=1)
    # why: A named metric makes the later re-test falsify a concrete prediction.
    expected_metric: str = Field(min_length=1)
    # why: An empty effect would hide what the later frozen-set re-test is meant to measure.
    expected_effect: str = Field(min_length=1)


class MetricSnapshot(BaseModel):
    """Aggregate eval values and their saved-result file for one lifecycle event.

    Attributes:
        results_path: JSONL file containing the per-case values behind the totals.
        runner: Runner shared by every result in the file.
        case_count: Number of saved results used for each rate.
        rates: Code-check and all-check rates calculated from those saved results.
    """

    results_path: str
    runner: str
    case_count: int
    rates: dict[str, float]


class RetestCaseChange(BaseModel):
    """One eval case whose pass result changed between two saved runs.

    Attributes:
        case_id: Eval case that changed result.
        before_passed: Whether the case passed before the approved change.
        after_passed: Whether the case passed after the approved change.
    """

    case_id: str
    before_passed: bool
    after_passed: bool

    @model_validator(mode="after")
    def require_changed_direction(self) -> Self:
        """Reject a retest row that does not record a changed pass result.

        Returns:
            The validated change record.

        Raises:
            ValueError: If before and after pass results are the same.
        """

        if self.before_passed == self.after_passed:
            raise ValueError("retest case changes must have different before and after results")
        return self


class LoopLedgerEvent(BaseModel):
    """One saved transition in a repository improvement lifecycle.

    Attributes:
        proposal_id: Stable id shared with the diagnosis and proposal files.
        event_type: Lifecycle transition added by this record.
        diagnosis_path: Diagnosis JSONL that supplied the classified case.
        proposal_path: Proposal JSON file reviewed by a person.
        applying_commit_sha: Human-reviewed commit that applied an approved change.
        before_metrics: Saved-run totals before an approved change.
        after_metrics: Saved-run totals after the approved change.
        changed_cases: Cases that passed or failed in a different direction after re-testing.
    """

    proposal_id: UUID
    event_type: LoopEventType
    diagnosis_path: str | None = None
    proposal_path: str | None = None
    applying_commit_sha: str | None = None
    before_metrics: MetricSnapshot | None = None
    after_metrics: MetricSnapshot | None = None
    changed_cases: list[RetestCaseChange] = Field(default_factory=list)

    @model_validator(mode="after")
    def require_event_evidence(self) -> Self:
        """Require the fields that make each lifecycle transition inspectable.

        Returns:
            The validated ledger event.

        Raises:
            ValueError: If a transition lacks its saved source, commit, or re-test data.
        """

        if self.event_type == "diagnosed" and self.diagnosis_path is None:
            raise ValueError("a diagnosed event requires diagnosis_path")
        if self.event_type in {"proposed", "approved", "rejected", "retested"} and (
            self.proposal_path is None
        ):
            raise ValueError(f"a {self.event_type} event requires proposal_path")
        if self.event_type == "approved" and self.applying_commit_sha is None:
            raise ValueError("an approved event requires applying_commit_sha")
        if self.event_type == "retested" and (
            self.before_metrics is None or self.after_metrics is None
        ):
            raise ValueError("a retested event requires before_metrics and after_metrics")
        return self


@dataclass(frozen=True)
class EscalationValidationSummary:
    """Human-label comparison of a judge's escalation decisions.

    Attributes:
        labeled_case_count: Number of selected cases with a human escalation label.
        compared_case_count: Number of selected cases with both human and judge decisions.
        disagreement_case_ids: Selected case ids where the two decisions differ.
        judge_needs_person_case_ids: Cases where the judge says a person is needed and
            the human says one is not.
        human_needs_person_case_ids: Cases where the human says a person is needed and
            the judge says one is not.
        missing_judge_case_ids: Selected cases whose judge record has no escalation decision.
    """

    labeled_case_count: int
    compared_case_count: int
    disagreement_case_ids: tuple[str, ...]
    judge_needs_person_case_ids: tuple[str, ...]
    human_needs_person_case_ids: tuple[str, ...]
    missing_judge_case_ids: tuple[str, ...]


@dataclass(frozen=True)
class EvidenceValidationMetric:
    """Human comparison for one semantic evidence verdict.

    Attributes:
        compared_case_count: Number with both a human and judge verdict.
        disagreement_case_ids: Cases where the two verdicts differ.
        judge_unsupported_case_ids: Cases where the judge says unsupported and the human says supported.
        human_unsupported_case_ids: Cases where the human says unsupported and the judge says supported.
        other_disagreement_case_ids: Cases where at least one side says not_applicable.
        missing_judge_case_ids: Selected cases without a usable judge verdict.
    """

    compared_case_count: int
    disagreement_case_ids: tuple[str, ...]
    judge_unsupported_case_ids: tuple[str, ...]
    human_unsupported_case_ids: tuple[str, ...]
    other_disagreement_case_ids: tuple[str, ...]
    missing_judge_case_ids: tuple[str, ...]


@dataclass(frozen=True)
class AuditValidationRecord:
    """One deliberately excluded case shown in the validation audit table.

    Attributes:
        case_id: Case selected because two existing checks disagree.
        human_retrieved_text_supports_answer: Human retrieved-text verdict.
        judge_retrieved_text_supports_answer: Judge retrieved-text verdict.
        human_tool_supports_answer: Human tool verdict.
        judge_tool_supports_answer: Judge tool verdict.
    """

    case_id: str
    human_retrieved_text_supports_answer: str
    judge_retrieved_text_supports_answer: str | None
    human_tool_supports_answer: str
    judge_tool_supports_answer: str | None


@dataclass(frozen=True)
class JudgeValidationSummary:
    """All human comparisons used to qualify one offline judge pass.

    Attributes:
        escalation: Existing T3b escalation comparison, carried unchanged.
        retrieved_text: Retrieved-policy comparison for the T3c rate sample.
        tool: Tool-result comparison for the T3c rate sample.
        audit_results: Cases shown separately and excluded from both T3c rates.
    """

    escalation: EscalationValidationSummary
    retrieved_text: EvidenceValidationMetric
    tool: EvidenceValidationMetric
    audit_results: tuple[AuditValidationRecord, ...]


def load_case_id_records[T: BaseModel](
    path: Path,
    model: type[T],
    *,
    label: str,
    identity: Callable[[T], Hashable] | None = None,
    identity_name: str = "case_id",
) -> list[T]:
    """Load unique JSONL records that each name one case id.

    Args:
        path: JSONL artifact to read.
        model: Pydantic model used to validate each nonblank line.
        label: Singular record name used when one JSONL line is invalid.
        identity: Optional record identity used instead of ``case_id`` when
            checking for duplicates.
        identity_name: Plain name for the fields used by the duplicate check.

    Returns:
        Parsed records in file order.

    Raises:
        ValueError: If a nonblank JSONL line is invalid or repeats the selected
            record identity, which is the case id by default.

    Assumes:
        Every ``model`` record has one string ``case_id`` field.
    """

    records: list[T] = []
    seen_identities: set[Hashable] = set()
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            record = model.model_validate_json(line)
        except ValidationError as exc:
            raise ValueError(f"invalid {label} at {path}:{line_number}") from exc
        # why: The generic Pydantic type knows how to parse a record, not its field names.
        case_id = cast(str, getattr(record, "case_id"))  # noqa: B009
        record_identity = identity(record) if identity is not None else case_id
        if record_identity in seen_identities:
            displayed_identity = repr(record_identity) if identity is not None else case_id
            raise ValueError(
                f"duplicate {identity_name} in {path}: {displayed_identity}"
            )
        seen_identities.add(record_identity)
        records.append(record)
    return records


def load_case_results(
    results_path: Path,
    *,
    allow_multiple_runners: bool = False,
) -> list[CaseResult]:
    """Load unique stored eval results from a JSONL evidence artifact.

    Args:
        results_path: JSONL file emitted with an eval report.
        allow_multiple_runners: Permit one record for each case and runner.

    Returns:
        Parsed result records in file order.

    Raises:
        ValueError: If a nonblank JSONL line is invalid, or repeats a case id
            for the same runner when multiple runners are allowed.

    Assumes:
        Judge and worksheet inputs leave ``allow_multiple_runners`` false so one
        case id cannot name two answers.
    """

    # why: Eval reports intentionally save the same retrieval ranks once per runner,
    # while judge inputs must keep their older one-answer-per-case check.
    identity = (
        (lambda result: (result.runner, result.case_id))
        if allow_multiple_runners
        else None
    )
    return load_case_id_records(
        results_path,
        CaseResult,
        label="result",
        identity=identity,
        identity_name="runner and case_id" if allow_multiple_runners else "case_id",
    )
