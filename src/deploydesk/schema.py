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

from deploydesk.improvement_artifacts import changed_patch_paths, require_allowed_change_paths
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
ImprovementMetric = Literal[
    "passed",
    "check.answer_groundedness",
    "check.citation_support",
    "check.escalation_accuracy",
    "check.retrieval_hit",
    "check.tool_call_correctness",
]
ExpectedMetricEffect = Literal["increase", "decrease"]
LoopEventType = Literal["diagnosed", "proposed", "approved", "rejected", "retested"]
ImprovementEventType = Literal[
    "diagnosed",
    "recommendation_approved",
    "recommendation_rejected",
    "planned",
    "plan_approved",
    "plan_rejected",
    "implemented",
    "measured",
    "closing",
    "closed",
]
ReviewDecisionType = Literal["approved", "rejected"]
PROPOSAL_CHANGE_KINDS: tuple[ProposalChangeKind, ...] = get_args(ProposalChangeKind)
IMPROVEMENT_METRICS: tuple[ImprovementMetric, ...] = get_args(ImprovementMetric)
EXPECTED_METRIC_EFFECTS: tuple[ExpectedMetricEffect, ...] = get_args(ExpectedMetricEffect)
LOOP_EVENT_TYPES: tuple[LoopEventType, ...] = get_args(LoopEventType)
IMPROVEMENT_EVENT_TYPES: tuple[ImprovementEventType, ...] = get_args(ImprovementEventType)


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
        reviewer_answer_requirement: Sentence a reviewer supplied for a closed
            regression case. ``None`` means the source was the frozen comparison
            set or a case saved before regression cases carried this sentence.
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
    reviewer_answer_requirement: str | None = None


class ObservedCase(BaseModel):
    """A saved support answer in the form used by the improvement loop.

    The eval conversion keeps every field the offline judge and diagnosis read.
    The later deployed-log importer uses the same shape; its eval-only fields are
    empty or ``None`` because deployed traffic has no frozen-dataset labels.

    Attributes:
        case_id: Stable identifier for this saved support interaction.
        source: Producer that supplied the saved interaction.
        source_runner: Eval runner name, or the importer name for service traffic.
        category: Eval category when the source supplied one.
        question: Original customer question saved for later review.
        answer_text: Customer-facing answer that the judge reviewed.
        answer_confidence: Confidence returned with the answer.
        expects_escalation: Human label from an eval case, absent for service traffic.
        needs_escalation: Whether the answer path sent the case to a person.
        escalation_error: Direction of an eval escalation mismatch.
        checks: Code-based eval checks used by diagnosis.
        passed: Whether every saved code-based eval check passed.
        retrieved_chunk_ids: Policy chunks available to the answer path.
        expected_chunk_ids: Eval chunks the source case expected retrieval to find.
        wanted_chunk_ranks: Saved ranks for expected chunks in the candidate list.
        citations: Chunks cited by the saved answer.
        tool_names: Read-only tool names recorded in the trace.
        trace: Saved retrieval and tool-call trace used by the judge.
        reviewer_answer_requirement: Sentence a reviewer supplied for a closed
            regression case, when the eval source carried one.
    """

    case_id: str
    source: Literal["eval", "traffic"]
    source_runner: str
    category: str | None = None
    question: str
    answer_text: str
    answer_confidence: float
    expects_escalation: bool | None = None
    needs_escalation: bool
    escalation_error: Literal["none", "missed", "over"] | None = None
    checks: dict[str, bool] = Field(default_factory=dict)
    passed: bool | None = None
    retrieved_chunk_ids: list[str]
    expected_chunk_ids: list[str] = Field(default_factory=list)
    wanted_chunk_ranks: list[WantedChunkRank] = Field(default_factory=list)
    citations: list[Citation]
    tool_names: list[str] = Field(default_factory=list)
    trace: AnswerTrace
    reviewer_answer_requirement: str | None = None

    @model_validator(mode="after")
    def require_source_specific_evidence(self) -> Self:
        """Require eval evidence only for records created from a graded eval run.

        Returns:
            The validated saved case.

        Raises:
            ValueError: If an eval record omits its grading evidence or a traffic
                record carries frozen-eval labels and checks.
        """

        if self.source == "eval":
            missing_fields = [
                field_name
                for field_name, value in (
                    ("expects_escalation", self.expects_escalation),
                    ("escalation_error", self.escalation_error),
                    ("checks", self.checks),
                    ("passed", self.passed),
                )
                if value is None or value == {}
            ]
            if missing_fields:
                raise ValueError(
                    "eval observed cases require: " + ", ".join(missing_fields)
                )
        else:
            carried_eval_fields = [
                field_name
                for field_name, value, empty_value in (
                    ("expects_escalation", self.expects_escalation, None),
                    ("escalation_error", self.escalation_error, None),
                    ("checks", self.checks, {}),
                    ("passed", self.passed, None),
                    ("expected_chunk_ids", self.expected_chunk_ids, []),
                    ("wanted_chunk_ranks", self.wanted_chunk_ranks, []),
                )
                if value != empty_value
            ]
            if carried_eval_fields:
                raise ValueError(
                    "traffic observed cases must not carry eval fields: "
                    + ", ".join(carried_eval_fields)
                )
        return self

    @classmethod
    def from_case_result(cls, result: CaseResult) -> ObservedCase:
        """Convert one graded eval row into the loop's shared input record.

        Args:
            result: Stored eval result that an offline judge can read.

        Returns:
            An eval-source record carrying the question, answer, escalation data,
            retrieved chunks, citations, and trace from ``result``.
        """

        return cls(
            case_id=result.case_id,
            source="eval",
            source_runner=result.runner,
            category=result.category,
            question=result.question,
            answer_text=result.answer_text,
            answer_confidence=result.answer_confidence,
            expects_escalation=result.expects_escalation,
            needs_escalation=result.needs_escalation,
            escalation_error=result.escalation_error,
            checks=result.checks,
            passed=result.passed,
            retrieved_chunk_ids=result.retrieved_chunk_ids,
            expected_chunk_ids=result.expected_chunk_ids,
            wanted_chunk_ranks=result.wanted_chunk_ranks,
            citations=result.citations,
            tool_names=result.tool_names,
            trace=result.trace,
            reviewer_answer_requirement=result.reviewer_answer_requirement,
        )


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
        reviewer_answer_requirement: Sentence the judge received from the saved regression case.
        reviewer_answer_requirement_met: Whether the answer met the sentence a reviewer
            supplied for a closed regression case, absent when there was no sentence.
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
    reviewer_answer_requirement: str | None = None
    reviewer_answer_requirement_met: bool | None = None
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
        proposed_change: Short description of the repository change to review.
        implementer_prompt: Words-only instruction for the later implementer.
        expected_metric: Frozen-set metric expected to move after the approved patch.
        expected_effect: Direction the planner expects the metric to move.
    """

    id: UUID
    diagnosis_class: DiagnosisClass
    change_kind: ProposalChangeKind
    evidence_case_ids: list[str]
    evidence_fields: list[str]
    # why: A proposal exists before code, so the reviewer needs its planned change in words.
    proposed_change: str = Field(min_length=1)
    # why: The later implementer needs the planner's exact words, not a new summary of them.
    implementer_prompt: str = Field(min_length=1)
    # why: A named metric makes the later re-test falsify a concrete prediction.
    expected_metric: ImprovementMetric
    # why: The direction makes the later frozen-set re-test check a specific prediction.
    expected_effect: ExpectedMetricEffect

    @model_validator(mode="before")
    @classmethod
    def read_patch_first_proposals(cls, value: object) -> object:
        """Give a saved patch-first proposal readable intent and a fallback prompt during parsing.

        Args:
            value: JSON object read from a proposal file.

        Returns:
            The original object, or a copy with intent and prompt added for an older proposal.
        """

        if not isinstance(value, dict):
            return value
        applied_diff = value.get("applied_diff")
        if not isinstance(applied_diff, str) or not applied_diff.strip():
            return value
        upgraded = dict(value)
        upgraded.setdefault("proposed_change", "Review the patch stored with this earlier proposal.")
        upgraded.setdefault(
            "implementer_prompt",
            "Review the patch stored with this earlier proposal before implementation.",
        )
        return upgraded


class AppliedChange(BaseModel):
    """Code returned by an implementer after a person approved a proposal.

    Attributes:
        change_kind: Approved kind of repository change that produced this patch.
        applied_diff: Exact patch produced on the approved branch.
        branch: Branch where the implementer made the change.
        changed_files: Repository-relative files named by the returned patch.
        make_check_passed: Whether the local ``ingest`` command observed a clean quality gate.
    """

    change_kind: ProposalChangeKind
    applied_diff: str = Field(min_length=1)
    branch: str = Field(min_length=1)
    changed_files: list[str] = Field(min_length=1)
    make_check_passed: bool

    @model_validator(mode="after")
    def reject_disallowed_changes(self) -> Self:
        """Reject returned patches that change frozen data or miss a required test.

        Returns:
            The validated implementer record.

        Raises:
            ValueError: If changed files or Git patch headers name ``evals/datasets/``,
                a regression-test change names no file under ``tests/``, or
                ``changed_files`` differs from the Git patch headers.
        """

        patch_paths = changed_patch_paths(self.applied_diff)
        if set(self.changed_files) != patch_paths:
            raise ValueError("changed_files must match the paths named by the applied diff")
        require_allowed_change_paths(
            patch_paths,
            change_kind=self.change_kind,
            record_name="applied changes",
        )
        return self


class ReviewDecisionDraft(BaseModel):
    """The four worksheet values the decision command reads.

    Attributes:
        case_id: Case id copied from the diagnosed event for a cross-check.
        proposal_id: Lifecycle id copied from the diagnosed event.
        decision: Approval or rejection choice, or the worksheet prompt.
        comment: Optional reviewer note about the change the planner should consider.
    """

    case_id: str = Field(min_length=1)
    proposal_id: UUID
    decision: str
    comment: str | None = None


class ReviewDecision(BaseModel):
    """A completed human review decision recorded in the event history.

    Attributes:
        decision: Whether the person approved or rejected the recommendation or plan.
        comment: Optional reviewer note kept with the dated decision.
        decided_at: UTC time assigned by the decision command.
    """

    decision: ReviewDecisionType
    comment: str | None = None
    decided_at: datetime


class ImprovementEvent(BaseModel):
    """One dated transition that the generated per-case view folds.

    Attributes:
        proposal_id: Stable lifecycle identifier from the diagnosis.
        case_id: Saved case whose improvement work this event records.
        event_type: One step in the saved improvement lifecycle.
        recorded_at: UTC time the command appended this event.
        observed_case: Saved eval or traffic data on a diagnosed event.
        judge_result: Offline judge verdict on a diagnosed event.
        diagnosis: Rule-based classification on a diagnosed event.
        proposal: Change intent on a planned event.
        decision: Human decision on a recommendation or plan review event.
        applied_change: Checked implementer result on an implemented event.
        measurement: Frozen-set comparison and free regression result on a measured event.
        reviewer_answer_requirement: Sentence supplied by a reviewer for a pending or closed case.
    """

    proposal_id: UUID
    case_id: str
    event_type: ImprovementEventType
    recorded_at: datetime
    observed_case: ObservedCase | None = None
    judge_result: JudgeCaseResult | None = None
    diagnosis: DiagnosisRecord | None = None
    proposal: ImprovementProposal | None = None
    decision: ReviewDecision | None = None
    applied_change: AppliedChange | None = None
    measurement: ImprovementMeasurement | None = None
    reviewer_answer_requirement: str | None = None

    @model_validator(mode="after")
    def require_event_data(self) -> Self:
        """Require the source data that makes each event readable by itself.

        Returns:
            The validated event.

        Raises:
            ValueError: If an event omits its required record or joins another case.
        """

        if self.event_type == "diagnosed":
            if self.observed_case is None or self.judge_result is None or self.diagnosis is None:
                raise ValueError("a diagnosed event requires observed_case, judge_result, and diagnosis")
        elif self.event_type == "planned" and self.proposal is None:
            raise ValueError("a planned event requires proposal")
        elif self.event_type == "implemented" and self.applied_change is None:
            raise ValueError("an implemented event requires applied_change")
        elif self.event_type == "measured" and self.measurement is None:
            raise ValueError("a measured event requires measurement")
        elif self.event_type in {"closing", "closed"}:
            if (
                self.reviewer_answer_requirement is None
                or not self.reviewer_answer_requirement.strip()
            ):
                raise ValueError(f"a {self.event_type} event requires the reviewer answer requirement")
        elif self.event_type in {
            "recommendation_approved",
            "recommendation_rejected",
            "plan_approved",
            "plan_rejected",
        }:
            if self.decision is None:
                raise ValueError(f"an {self.event_type} event requires decision")
            expected_decision = "approved" if self.event_type.endswith("approved") else "rejected"
            if self.decision.decision != expected_decision:
                raise ValueError("event type must match the review decision")
        for record_case_id in (
            self.observed_case.case_id if self.observed_case is not None else None,
            self.judge_result.case_id if self.judge_result is not None else None,
            self.diagnosis.case_id if self.diagnosis is not None else None,
        ):
            if record_case_id is not None and record_case_id != self.case_id:
                raise ValueError("event records must name the event case id")
        if self.diagnosis is not None and self.diagnosis.id != self.proposal_id:
            raise ValueError("diagnosed event proposal id must match its diagnosis id")
        if self.proposal is not None and self.proposal.id != self.proposal_id:
            raise ValueError("planned event proposal id must match its proposal id")
        return self


class CaseImprovementLifecycle(BaseModel):
    """One generated lifecycle within a per-case improvement record.

    Attributes:
        proposal_id: Lifecycle identifier shared by the event rows.
        observed_case: Saved answer the judge and diagnosis reviewed.
        judge_result: Offline verdict attached to the answer.
        diagnosis: Rule-based class and evidence fields.
        diagnosed_at: Time the diagnosis event was added.
        recommendation_decision: Human decision about whether a planner should act.
        recommendation_decided_at: Time the recommendation decision was added.
        proposal: Planned change when a planner has supplied one.
        planned_at: Time the planned event was added.
        plan_decision: Human decision about whether the planned change should proceed.
        plan_decided_at: Time the plan decision was added.
        applied_change: Checked patch returned by the implementer.
        implemented_at: Time the implementer returned the approved change.
        measurement: Frozen-set comparison recorded after implementation.
        measured_at: Time a frozen-set re-test was recorded.
        closing_at: Time a sentence was saved while a paid judge check is pending.
        reviewer_answer_requirement: Sentence the reviewer required in the fixed answer.
        closed_at: Time the lifecycle was closed.
    """

    proposal_id: UUID
    observed_case: ObservedCase
    judge_result: JudgeCaseResult
    diagnosis: DiagnosisRecord
    diagnosed_at: datetime
    recommendation_decision: ReviewDecision | None = None
    recommendation_decided_at: datetime | None = None
    proposal: ImprovementProposal | None = None
    planned_at: datetime | None = None
    plan_decision: ReviewDecision | None = None
    plan_decided_at: datetime | None = None
    applied_change: AppliedChange | None = None
    implemented_at: datetime | None = None
    measurement: ImprovementMeasurement | None = None
    measured_at: datetime | None = None
    closing_at: datetime | None = None
    reviewer_answer_requirement: str | None = None
    closed_at: datetime | None = None


class CaseImprovementRecord(BaseModel):
    """One generated view of every saved improvement lifecycle for one case.

    Attributes:
        case_id: Saved case represented by the folded event rows.
        lifecycles: Every run-specific lifecycle for this case in event-file order.
    """

    case_id: str
    lifecycles: list[CaseImprovementLifecycle] = Field(min_length=1)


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


class RegressionRun(BaseModel):
    """One free run of the closed-case regression file.

    Attributes:
        case_count: Number of regression cases run with the stand-in answerer.
        failed_case_ids: Case ids whose label-based checks failed in that run.
    """

    case_count: int = Field(ge=0)
    failed_case_ids: list[str] = Field(default_factory=list)


class ImprovementMeasurement(BaseModel):
    """Frozen-set before-and-after rates recorded for one implemented change.

    Attributes:
        runner: Eval runner shared by the two compared saved runs.
        case_count: Number of frozen cases in both compared runs.
        expected_metric: Rate the plan predicted would move.
        expected_effect: Direction the plan predicted for that rate.
        before_rates: The six rates from the run before implementation.
        after_rates: The six rates from the run after implementation.
        changed_cases: Cases whose whole-case pass result changed direction.
        regression_run: Result of the free regression-case run at measurement time.
    """

    runner: str = Field(min_length=1)
    case_count: int = Field(ge=1)
    expected_metric: ImprovementMetric
    expected_effect: ExpectedMetricEffect
    before_rates: dict[str, float]
    after_rates: dict[str, float]
    changed_cases: list[RetestCaseChange]
    regression_run: RegressionRun

    @model_validator(mode="after")
    def require_all_frozen_set_rates(self) -> Self:
        """Require exactly the six rates that every frozen-set run reports.

        Returns:
            The measurement after checking its rate names and range.

        Raises:
            ValueError: If either run omits, adds, or records an invalid rate.
        """

        expected_rates = set(IMPROVEMENT_METRICS)
        for label, rates in (("before", self.before_rates), ("after", self.after_rates)):
            if set(rates) != expected_rates:
                raise ValueError(f"{label} rates must name every frozen-set metric")
            invalid_rates = [
                metric for metric, value in rates.items() if value < 0.0 or value > 1.0
            ]
            if invalid_rates:
                raise ValueError(f"{label} rates must be between 0 and 1")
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
