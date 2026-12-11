"""Validated shapes for an answer, a trace, and a proposed account change.

It defines answer and trace records, proposal records, offline evaluation and
judge records, and shared record-loading rules. Callers can use these records
without knowing how answers were generated.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Literal, Self, cast
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from deploydesk.llm import LLMUsage
from deploydesk.retrieval.store import DocumentStatus

MISSING_GROUNDED_CITATIONS_ERROR = "grounded answers must include at least one citation"
# why: Saved answers can still record a search after a failed check or an answer-review verdict.
IterationCause = Literal["planner_fetch", "validator_rejection", "review_evidence_request"]
RetrievalScoreMethod = Literal["reciprocal_rank_fusion"]
ValidationVerdict = Literal["sufficient", "validator_rejection", "abstained"]
EscalationReason = Literal[
    "gate",
    "blank_question",
    "empty_search",
    "request_deadline_exhausted",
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
    "answer_truncated",
    "llm_client_error",
    "model_chosen",
    "review_rejected",
]
ToolOutcome = Literal["ok", "not_found", "ambiguous", "stale", "unavailable", "timeout"]
LookUpFailure = Literal["not_found", "ambiguous", "stale", "unavailable", "timeout"]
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


def escalation_direction(
    *,
    expects_escalation: bool,
    needs_escalation: bool,
) -> Literal["none", "missed", "over"]:
    """Classify the direction of one escalation mismatch.

    Args:
        expects_escalation: Human label for the eval case.
        needs_escalation: Escalation decision returned by the evaluated path.

    Returns:
        ``missed`` for an unsafe under-escalation, ``over`` for an unnecessary
        escalation, or ``none`` for a matching decision.
    """

    if expects_escalation and not needs_escalation:
        return "missed"
    if not expects_escalation and needs_escalation:
        return "over"
    return "none"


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
        needs_escalation: Whether a human billing specialist should handle the
            request.
        proposal_id: Persisted pending proposal created for a write request,
            when one exists.
    """

    # why: Saved answers from before 2026-12-11 hold "confidence", and a reply from the answer
    # model may still send it. Pydantic ignores a field that this class doesn't declare, so
    # both still load.
    text: str = Field(min_length=1)
    citations: list[Citation]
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


class ModelCallTokens(BaseModel):
    """Count one model call's reported tokens. Both are null when usage is unknown."""

    input_tokens: int | None
    output_tokens: int | None


class TicketRequestContent(BaseModel):
    """Show what a saved ticket request asks a billing specialist to approve."""

    action: str
    details: dict[str, str]


class LookUpRecord(BaseModel):
    """Carry the record returned by a successful look-up, with tool-specific keys."""

    data: dict[str, Any]


class SearchCandidateRank(BaseModel):
    """Explain one candidate's place before and after replaced chunks move down.

    Places start at one. Ties share a place in the meaning and rare-word rankings.
    """

    chunk_id: str
    doc_id: str
    status: DocumentStatus
    replaced_by: str | None
    place_by_meaning: int
    place_by_words: int
    base_rank: int
    rank: int


class DraftContent(BaseModel):
    """Carry a draft's parsed text, citations and handoff choice."""

    text: str
    citations: list[Citation]
    needs_handoff: bool


class DraftIssue(BaseModel):
    """Explain why the event has no parsed draft, using a fixed reason."""

    issue: Literal["unreadable", "cut_off", "missing_citations", "no_time_left", "model_call_failed"]


DraftReply = DraftContent | DraftIssue
RepairReason = Literal["unreadable", "cut_off", "unknown_citation", "missing_citations", "account_fact_mismatch"]
CheckHandoffReason = Literal["parse_budget_exhausted", "answer_truncated", "llm_client_error"]


class CheckedReply(BaseModel):
    """Show what the check did with one reply and the reasons that apply."""

    reply: DraftReply
    verdict: Literal["repair", "passed", "rejected", "no_time_left"]
    repair_reason: RepairReason | None = None
    handoff_reason: CheckHandoffReason | None = None


class StepResult(BaseModel):
    """Carry findings that the step itself can report to the player.

    A search without known rankings uses null. A search that found nothing uses an empty list.
    A finished check holds at least one reply. A recording made before ADR-0059 may hold an
    empty list.
    """

    ticket_request: TicketRequestContent | None = None
    look_up_record: LookUpRecord | None = None
    look_up_failure: LookUpFailure | None = None
    search_rankings: list[SearchCandidateRank] | None = None
    draft: DraftReply | None = None
    checked_replies: list[CheckedReply] | None = None
    review_on: bool | None = None


class _StepEventFields(BaseModel):
    """Identify, order and time one event within the caller's question.

    Sequence starts at one. `at` counts whole milliseconds since `answer_with_trace` began.
    """

    question_id: str
    sequence: int
    at: int


class StepProgressEvent(_StepEventFields):
    """Identify one run of a storyboard step.

    Serialize with aliases so `step_pass` appears as `pass` in the event data.
    """

    model_config = ConfigDict(populate_by_name=True)

    step: str
    step_pass: int = Field(alias="pass")


class StepStartedEvent(StepProgressEvent):
    """Mark the start of a step so the player can show it running."""

    event: Literal["step_started"] = "step_started"


class StepFinishedEvent(StepProgressEvent):
    """Send the completed step's findings and its model calls in call order."""

    event: Literal["step_finished"] = "step_finished"
    tokens: list[ModelCallTokens]
    result: StepResult


class ArrowTakenEvent(_StepEventFields):
    """Mark a storyboard arrow or left-out path, with its value when the arrow carries one."""

    event: Literal["arrow_taken"] = "arrow_taken"
    arrow: str
    look_up_record: LookUpRecord | None = None
    look_up_failure: LookUpFailure | None = None
    draft: DraftReply | None = None
    repair_reason: RepairReason | None = None


StepEvent = StepStartedEvent | StepFinishedEvent | ArrowTakenEvent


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


DeficiencyKind = Literal[
    "unmet_subquestion", "missing_evidence", "request_deadline_exhausted",
    "account_record_unreadable", "account_fact_mismatch", "no_readable_reply", "action_limit", "blank_question",
]


class Deficiency(BaseModel):
    """Record why DeployDesk declined, with the kind and a readable explanation."""

    kind: DeficiencyKind
    detail: str = Field(min_length=1)


ModelCallClass = Literal["draft", "repair", "review"]


class ModelCallTotals(BaseModel):
    """Application calls and known provider usage for one purpose within a request.

    Unknown usage calls are counted separately; token totals cover known replies only.
    Transport attempts are None when an injected client cannot report HTTP sends.
    Expanded reply calls count larger cut-off retries; None means an older saved total.
    """

    application_calls: int = Field(default=0, ge=0)
    transport_attempts: int | None = Field(default=0, ge=0)
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    unknown_usage_calls: int = Field(default=0, ge=0)
    # why: Older traces did not count larger replies; preserve unknown rather than claim zero.
    expanded_reply_calls: int | None = Field(default=None, ge=0)


class ReviewReplyError(BaseModel):
    """Record why the answer-review model's reply failed, using only names from code.

    Attributes:
        kind: Error name from Pydantic or a check in DeployDesk.
        field: One of the reply's three fields, or None for any other place in the reply.
    """

    kind: str
    field: Literal["verdict", "critique", "cited_chunk_ids"] | None


class AnswerReview(BaseModel):
    """One review decision saved when the reviewer returns a checked verdict.

    Attributes:
        verdict: Verdict from the answer-review model for this draft.
        reason: Capped critique returned by the reviewer.
        reviewed_draft: Exact structured draft sent for review.
        revision_requested: Whether this verdict sent the graph to another draft.
        cited_chunk_ids: Retrieved chunks named in the critique.
        usage: Billed tokens for this review call.
    """

    verdict: Literal["accept", "revise", "insufficient_evidence"]
    reason: str
    reviewed_draft: Answer
    revision_requested: bool
    cited_chunk_ids: list[str]
    usage: LLMUsage


class AnswerTrace(BaseModel):
    """Execution trace for one support-answer loop.

    Attributes:
        model_calls: Per-purpose counts and usage, or None for older saved traces.
        retrieved_chunk_ids: Chunk identifiers retrieved for the model context.
        retrieval_steps: Issued retrieval queries and their ranked hits. This
            preserves query rewrites, ranks, and exact text without changing
            the legacy ``retrieved_chunk_ids`` field used by retrieval checks.
        tool_calls: Read-only tool calls attempted while answering, with each outcome.
        act_observe_iterations: Completed retrieval or tool action/observation
            pairs before generation.
        iteration_causes: Why each completed action was scheduled. Current runs record
            ``planner_fetch``. Older runs may record ``validator_rejection`` or
            ``review_evidence_request`` for a repeat search.
        validation_verdicts: Structural validator outcomes in graph order.
        reviews: Checked reviewer verdicts in call order, including their drafts and usage.
        review_skipped: Whether an eligible draft finished after reviewer setup or a call
            failed, or the request clock refused a review call.
        review_failure_reason: Error type or checked cause for counting skipped reviews;
            ``request_deadline_exhausted`` names a review the request clock refused.
        review_failure_message: Full adapter-written error text, when present. Provider
            exception text is not saved.
        review_failure_errors: Each error's kind and field when DeployDesk's checks reject
            the answer-review model's reply. None for every other failure.
        unreviewed_after_revision: Whether a later checked draft was delivered after its
            second review failed or could not start.
        deficiency: The kind and explanation when DeployDesk declined.
        final_decision: Terminal loop decision: answered, escalated, or abstained.
        escalation_reason: Why the question ended in a handoff or a decline. Code names
            each decline's case and its own handoffs at the gate; ``model_chosen`` marks the
            answer model's handoff. In a trace from the request graph, ``None`` means DeployDesk
            answered. Traces saved before
            ADR-0059 also hold ``None`` for a decline after an empty search or with no time left.
    """

    # why: Old artifacts never counted calls; None must not be reported as zero paid work.
    model_calls: dict[ModelCallClass, ModelCallTotals] | None = None
    retrieved_chunk_ids: list[str]
    retrieval_steps: list[RetrievalStep] = Field(default_factory=list)
    tool_calls: list[TraceToolCall]
    act_observe_iterations: int = Field(default=0, ge=0)
    iteration_causes: list[IterationCause] = Field(default_factory=list)
    validation_verdicts: list[ValidationVerdict] = Field(default_factory=list)
    reviews: list[AnswerReview] = Field(default_factory=list)
    review_skipped: bool = False
    review_failure_reason: str | None = None
    # why: Existing traces have no adapter message and keep their prior saved JSON shape.
    review_failure_message: str | None = Field(default=None, exclude_if=lambda value: value is None)
    # why: Older traces and requests without these errors keep their saved JSON shape.
    review_failure_errors: list[ReviewReplyError] | None = Field(
        default=None, exclude_if=lambda value: value is None,
    )
    # why: Requests without a failed second look keep their prior saved JSON shape.
    unreviewed_after_revision: bool = Field(default=False, exclude_if=lambda value: value is False)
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


class SavedAnswer(BaseModel):
    """One saved answer with its evidence, and no answer key or score.

    Chunk text is in ``trace.retrieval_steps[].hits[].text``, and look-up results are in
    ``tool_evidence``. ``prompt_version`` comes from ``prompting.prompt_version``; records
    saved before it existed read as ``""``. ``source`` is ``"eval"`` for an eval run, and
    ``"log"`` for an answer read back from a request log line. Older records read as
    ``"eval"``. ``usage`` holds the provider's token counts, and ``latency_ms`` is wall-clock
    time in milliseconds.

    ``answer_provider`` and ``answer_model`` name the provider and the answer model that wrote
    the answer, such as ``anthropic`` and ``claude-sonnet-5-5``. Older records read as ``""``.
    ``data_version`` names matching local and indexed data; missing or mismatched versions read as ``""``.
    ``service_revision`` names the Cloud Run revision; Docker and older records read as ``""``.
    """

    case_id: str
    defect_class: str
    runner: Literal["product_live"] = "product_live"
    question: str
    answer: Answer
    trace: AnswerTrace
    tool_evidence: list[dict[str, Any]]
    usage: LLMUsage
    latency_ms: float
    prompt_version: str = ""
    data_version: str = ""
    source: Literal["eval", "log"] = "eval"
    answer_provider: str = ""
    answer_model: str = ""
    service_revision: str = ""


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
        prompt_version: ``prompting.prompt_version()`` when the run started; ``""`` in older
            files.
        worktree_state: ``"clean"`` or ``"modified"`` when the run started, as in the
            report's run details. ``None`` when Git can't tell, and in older files.
        answer_provider: The answer model's provider in a ``product_live`` row; ``""`` for
            ``product_mock`` and ``baseline_extract``, and in older files.
        answer_model: The answer model's name in a ``product_live`` row; ``""`` otherwise.
        data_version: Matching local and indexed data files; empty for unknown or different versions.
        dataset_sha256: SHA-256 of the question set's bytes when scoring started; empty in older files.
    """

    # why: Eval results from before 2026-12-11 hold "answer_confidence". Pydantic ignores a
    # field that this class doesn't declare, so they still load.
    case_id: str
    category: str
    question: str = ""
    answer_text: str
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
    prompt_version: str = ""
    data_version: str = ""
    worktree_state: str | None = None
    answer_provider: str = ""
    answer_model: str = ""
    dataset_sha256: str = ""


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
        escalation: Older escalation-only label comparison, carried unchanged.
        retrieved_text: Retrieved-policy comparison for the evidence-label rate sample.
        tool: Tool-result comparison for the evidence-label rate sample.
        audit_results: Cases shown separately and excluded from both evidence-label rates.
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
