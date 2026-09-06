"""Validated shapes for the offline self-improvement loop.

These records live outside ``deploydesk`` so the agent, its quality gate, and its
container never import loop code. The loop reuses the agent's answer, trace, and
eval records from ``deploydesk.schema`` and adds the diagnosis, proposal, review,
event, and measurement shapes the loop commands read and write.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self, get_args
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from deploydesk.schema import (
    AnswerTrace,
    CaseResult,
    Citation,
    EscalationReason,
    JudgeCaseResult,
    WantedChunkRank,
)
from improvement_loop.artifacts import changed_patch_paths, require_allowed_change_paths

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
        )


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


class LoopJudgeResult(BaseModel):
    """One paid-judge verdict for a closing answer-meaning regression case.

    The loop's own judge (``python -m improvement_loop.judge``) runs the agent's base
    judge for the escalation, retrieval, and tool checks, then adds whether the recorded
    answer meets the reviewer's required sentence. ``improve close --after-judge`` reads
    this record; the agent's ``JudgeCaseResult`` no longer carries the reviewer sentence.

    Attributes:
        case_id: Case identifier shared with the source evidence record.
        source_runner: Runner that produced the answer under review.
        status: Whether the loop judge completed or failed on this case.
        reviewer_answer_requirement: Sentence the reviewer required in the fixed answer.
        reviewer_answer_requirement_met: Whether the recorded answer meets that sentence,
            or ``None`` when the judge could not decide.
        reason: Short explanation tied to the recorded answer and the requirement.
    """

    case_id: str
    source_runner: str
    status: Literal["completed", "failed"]
    reviewer_answer_requirement: str = Field(min_length=1)
    reviewer_answer_requirement_met: bool | None = None
    reason: str = ""

