"""Send storyboard events as the answer graph runs."""

from __future__ import annotations

import logging
from collections import Counter
from collections.abc import Callable
from time import monotonic_ns
from typing import TYPE_CHECKING, TypedDict

from langgraph.graph import END, START

from deploydesk.schema import (
    ArrowTakenEvent,
    CheckedReply,
    ModelCallTokens,
    RepairReason,
    StepEvent,
    StepFinishedEvent,
    StepResult,
    StepStartedEvent,
)

if TYPE_CHECKING:
    from deploydesk.answer import _AnswerGraphState

logger = logging.getLogger(__name__)

# why: The player reads whole milliseconds. Check its playback times before changing the unit.
_NANOSECONDS_PER_MILLISECOND = 1_000_000
_SKIP_STEP = "skip step"
NEVER_TAKEN = "never taken"

StepEventListener = tuple[str, Callable[[StepEvent], None]]
_RouteEvent = str | tuple[str, str] | None


class _Storyboard(TypedDict):
    """Map compiled nodes, routes and the repair to the demo storyboard."""

    nodes: dict[str, str | None]
    routes: dict[tuple[str, str], _RouteEvent | dict[str | None, _RouteEvent]]
    repair: str


class _EventStamp(TypedDict):
    """Fields that place every event within one question's run."""

    question_id: str
    sequence: int
    at: int


# why: The app ships without dev/. Tests compare these ids with storyboard.toml.
STORYBOARD: _Storyboard = {
    "nodes": {
        START: None,
        "gate": "read",
        "plan": "plan",
        "act_tool": "account",
        "act_retrieve": "search",
        "observe": None,
        "generate": "draft",
        "validate": "check",
        "review": "review",
        "abstain": "decline",
        END: None,
    },
    "routes": {
        (START, "gate"): None,
        ("gate", "plan"): "read-plan",
        ("gate", "validate"): _SKIP_STEP,
        ("plan", "act_tool"): "plan-account",
        ("plan", "act_retrieve"): "plan-search",
        ("plan", "generate"): "plan-draft",
        ("plan", "validate"): _SKIP_STEP,
        # why: Send these after observation counts the finished look-up or search.
        ("act_tool", "observe"): "account-plan",
        ("act_retrieve", "observe"): "search-plan",
        ("observe", "plan"): None,
        ("act_tool", "validate"): "account-check",
        ("act_retrieve", "validate"): NEVER_TAKEN,
        ("generate", "validate"): "draft-check",
        ("validate", "plan"): "check-plan",
        ("validate", "abstain"): {None: "check-decline", "request_deadline_exhausted": "no-time-left"},
        ("validate", "review"): "check-review",
        # why: Pair each last arrow with its end step. Read and plan stops reach this route too.
        ("validate", END): {
            None: ("check-handoff", "handoff"),
            "ticket": ("read-ticket", "ticket"),
            "gate": ("blank-question", "handoff"),
            "off_allowlist_tool_solicitation": ("tool-it-lacks", "handoff"),
            "encoded_state_changing_payload": ("encoded-change", "handoff"),
            "action_limit": ("fourth-look-up", "handoff"),
        },
        ("review", END): {None: ("review-answer", "answer"), "review_skipped": ("review-fails", "answer")},
        ("review", "generate"): "review-asks-revision",
        ("review", "plan"): "review-asks-evidence",
        ("review", "abstain"): "review-decline",
        ("abstain", END): None,
    },
    "repair": "check-repair",
}


def _route_choice(source: str, target: str, state: _AnswerGraphState) -> str | None:
    """Read the graph's reason when one route represents several storyboard paths."""

    if target == "abstain":
        deficiency = state["deficiency"]
        if deficiency is None:
            raise RuntimeError("decline route did not receive a check deficiency")
        return deficiency.kind
    run = state["run"]
    if run is None:
        raise RuntimeError("end route did not receive an answer run")
    if source == "review":
        return "review_skipped" if run.trace.review_skipped else None
    if run.answer.proposal_id is not None:
        return "ticket"
    return run.trace.escalation_reason


class StepEvents:
    """Track the storyboard for one question and deliver events to its listener."""

    def __init__(self, listener: StepEventListener) -> None:
        """Start the event clock at entry to `answer_with_trace`."""

        self._started_at = monotonic_ns()
        self._question_id, self._listener = listener
        self._node = START
        # why: The player starts both counts at one. Check its ordering and step counts if they change.
        self._sequence = 0
        self._passes: Counter[str] = Counter()
        self._tokens: list[ModelCallTokens] = []
        self.result = StepResult()

    def enter(self, node: str, state: _AnswerGraphState) -> str | None:
        """Send the incoming arrow and return the step to show, if this node has one."""

        source, self._node = self._node, node
        route = STORYBOARD["routes"][source, node]
        if isinstance(route, dict):
            route = route.get(_route_choice(source, node, state), route[None])
        if route == _SKIP_STEP:
            return None
        if route == NEVER_TAKEN:
            raise RuntimeError(f"Storyboard route is marked never taken: {source} to {node}")
        previous = self.result
        if isinstance(route, tuple):
            arrow, end_step = route
            self._arrow(arrow)
            # why: The ticket step shows the same request that Read saved.
            self.result = StepResult(ticket_request=previous.ticket_request)
            self.start(end_step)
            self.finish(end_step)
        elif route is not None:
            self._arrow(route)
        step = STORYBOARD["nodes"][node]
        if step is not None:
            self.result = StepResult(
                checked_replies=[] if step == "check" else None,
                loop_again_rule=previous.loop_again_rule if route == "check-plan" else None,
            )
        return step

    def start(self, step: str) -> None:
        """Mark a storyboard step running and start counting its model calls."""

        self._tokens = []
        # why: Check how the player pairs starts and finishes before changing the count.
        self._passes[step] += 1
        self._send(StepStartedEvent(
            **self._stamp(), event="step_started", step=step, **{"pass": self._passes[step]},
        ))

    def finish(self, step: str) -> None:
        """Send the findings and model calls for the step paired with `start`."""

        self._send(StepFinishedEvent(
            **self._stamp(), event="step_finished", step=step, tokens=self._tokens, result=self.result,
            **{"pass": self._passes[step]},
        ))

    def count_tokens(self, input_tokens: int | None, output_tokens: int | None) -> None:
        """Keep the next call's token counts, or two nulls for unknown usage."""

        self._tokens.append(ModelCallTokens(input_tokens=input_tokens, output_tokens=output_tokens))

    def checked(self, reply: CheckedReply) -> None:
        """Add one reply and its verdict to the current check's findings."""

        self.result.checked_replies = [*(self.result.checked_replies or []), reply]

    def repair(self, reason: RepairReason) -> None:
        """Send the repair arrow within the current check step."""

        self._send(ArrowTakenEvent(**self._stamp(), arrow=STORYBOARD["repair"], repair_reason=reason))

    def _arrow(self, arrow: str) -> None:
        result = self.result
        draft = result.draft
        if arrow == "check-review":
            # why: A successful repair gives answer review a different draft from the first one.
            draft = (result.checked_replies or [])[-1].reply
        self._send(ArrowTakenEvent(
            **self._stamp(), arrow=arrow,
            look_up_record=result.look_up_record if arrow == "account-plan" else None,
            draft=draft if arrow in {"draft-check", "check-review"} else None,
            loop_again_rule=result.loop_again_rule if arrow == "check-plan" else None,
        ))

    def _stamp(self) -> _EventStamp:
        now = monotonic_ns()
        at = (now - self._started_at) // _NANOSECONDS_PER_MILLISECOND
        self._sequence += 1  # why: The player expects consecutive places. Check playback if this changes.
        return {"question_id": self._question_id, "sequence": self._sequence, "at": at}

    def _send(self, event: StepEvent) -> None:
        try:
            # why: A deep copy keeps a listener's changes, even to a nested look-up record or
            # citation, out of the running question.
            self._listener(event.model_copy(deep=True))
        except Exception as error:
            logger.warning("step_event_listener_failed", extra={
                "error_type": type(error).__name__,
                "sequence": self._sequence,
            })
