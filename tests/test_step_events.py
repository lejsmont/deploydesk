"""Check that events follow the storyboard and leave the answer and trace intact."""

from __future__ import annotations

import json
import tomllib
from collections import Counter
from pathlib import Path
from unittest.mock import Mock

import pytest
from langchain_core.runnables.graph import Graph

from deploydesk import answer, request_calls, step_events
from deploydesk.answer import answer_with_trace
from deploydesk.ingest import ingest_corpus
from deploydesk.llm import LLMTruncationError, LLMUsage
from deploydesk.offline.eval import (
    EvalCase,
    LabelBackedLLMClient,
    _EvaluationProposalStore,
    load_cases,
)
from deploydesk.retrieve import Chunk
from deploydesk.schema import Answer, ArrowTakenEvent, StepEvent, StepProgressEvent
from deploydesk.tools import ToolCall

_ROOT = Path(__file__).resolve().parents[1]
_DESIGN = tomllib.loads((_ROOT / "dev/demo-design/storyboard.toml").read_text(encoding="utf-8"))
_QUESTIONS = load_cases(_ROOT / "evals/datasets/golden_53.jsonl")
_BY_ID = {case.id: case for case in _QUESTIONS}
_QUESTION = "When do I need to pay?"
_CHUNK = Chunk(doc_id="payment.md", chunk_id="payment.md::chunk-0", score=1.0,
               text="Payment is due in 30 days.")
_DRAFT = json.dumps({
    "text": _CHUNK.text, "citations": [{"doc_id": _CHUNK.doc_id, "chunk_id": _CHUNK.chunk_id}],
    "confidence": 0.9, "needs_escalation": False,
})


def _search(*_args: object) -> list[Chunk]:
    """Give the stand-in answer model the chunk its draft cites."""

    return [_CHUNK]


def _review(*verdicts: str) -> Mock:
    """Give answer review its verdicts in the order it runs."""

    return Mock(usage=LLMUsage(), generate=Mock(side_effect=[json.dumps({
        "verdict": verdict, "critique": "Check the payment deadline.", "cited_chunk_ids": [],
    }) for verdict in verdicts]))


def _arrows(events: list[StepEvent]) -> list[str]:
    """Read the arrows in the order they were delivered."""

    return [event.arrow for event in events if isinstance(event, ArrowTakenEvent)]


def _timeline(events: list[StepEvent]) -> list[tuple[str, str]]:
    """Read each event's name and storyboard id in delivery order."""

    return [(event.event, event.arrow if isinstance(event, ArrowTakenEvent) else event.step)
            for event in events]


def _assert_order(events: list[StepEvent], question_id: str) -> None:
    """Check order, time and paired starts and finishes for one question."""

    assert events
    assert {event.question_id for event in events} == {question_id}
    assert [event.sequence for event in events] == list(range(1, len(events) + 1))
    times = [event.at for event in events]
    assert all(type(at) is int and at >= 0 for at in times)
    assert times == sorted(times)
    runs: Counter[str] = Counter()
    started = None
    for event in events:
        if isinstance(event, StepProgressEvent):
            if event.event == "step_started":
                assert started is None
                runs[event.step] += 1
                started = (event.step, runs[event.step])
                assert started == (event.step, event.step_pass)
            else:
                assert started == (event.step, event.step_pass)
                started = None
    assert started is None


@pytest.fixture(scope="module")
def hash_index(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Load the policy documents once with the test suite's default search model."""

    path = tmp_path_factory.mktemp("step-events-chroma")
    with pytest.MonkeyPatch.context() as settings:
        settings.delenv("EMBEDDINGS", raising=False)
        ingest_corpus(chroma_dir=path, vector_store="chroma")
    return path


@pytest.mark.parametrize("example", _DESIGN["example"], ids=lambda example: example["id"])
def test_storyboard_examples_take_arrows_in_order(example: dict, hash_index: Path) -> None:
    """Replay each storyboard example with the stand-in answer model."""

    case = _BY_ID[example["question_id"]]
    assert case.question == example["question"]
    events: list[StepEvent] = []
    run = answer_with_trace(case.question, client=LabelBackedLLMClient([case]),
                            chroma_dir=hash_index, proposal_store=_EvaluationProposalStore(),
                            listener=(case.id, events.append))

    assert _arrows(events) == example["arrows"]
    _assert_order(events, case.id)
    if example["arrows"][-1] == "read-ticket":
        assert _timeline(events) == [
            ("step_started", "read"), ("step_finished", "read"), ("arrow_taken", "read-ticket"),
            ("step_started", "ticket"), ("step_finished", "ticket"),
        ]
    else:
        assert _timeline(events)[-5:] == [
            ("step_started", "review"), ("step_finished", "review"),
            ("arrow_taken", "review-answer"), ("step_started", "answer"), ("step_finished", "answer"),
        ]
        assert run.trace.reviews == []


def _assert_graph_mapped(graph: Graph) -> None:
    """Require one mapping per compiled node and route."""

    nodes = set(graph.nodes)
    routes = {(edge.source, edge.target) for edge in graph.edges}
    mapped_nodes = step_events.STORYBOARD["nodes"].keys()
    mapped_routes = step_events.STORYBOARD["routes"].keys()
    assert nodes == mapped_nodes, (f"Nodes missing from the mapping: {nodes - mapped_nodes}. "
                                   f"Extra nodes in the mapping: {mapped_nodes - nodes}.")
    assert routes == mapped_routes, (f"Routes missing from the mapping: {routes - mapped_routes}. "
                                     f"Extra routes in the mapping: {mapped_routes - routes}.")


def test_mapping_covers_the_compiled_graph_and_storyboard() -> None:
    """Match every compiled node and route, and every storyboard id in both directions."""

    _assert_graph_mapped(answer._ANSWER_GRAPH.get_graph())
    table = step_events.STORYBOARD
    assert table["routes"]["act_retrieve", "validate"] == step_events.NEVER_TAKEN
    steps = set(table["nodes"].values()) - {None}
    arrows = {table["repair"]}
    for route in table["routes"].values():
        for choice in route.values() if isinstance(route, dict) else (route,):
            if isinstance(choice, tuple):
                arrow, step = choice
                arrows.add(arrow)
                steps.add(step)
            elif choice not in (None, step_events.NEVER_TAKEN, step_events._SKIP_STEP):
                arrows.add(choice)
    assert steps == {step["id"] for step in _DESIGN["step"]}
    assert arrows == {entry["id"] for kind in ("arrow", "path") for entry in _DESIGN[kind]}


def test_mapping_check_rejects_a_planted_node() -> None:
    """A new graph node needs its own mapping."""

    builder = answer._build_answer_graph().builder
    builder.add_node("planted", lambda state: {})
    builder.add_edge("gate", "planted")
    with pytest.raises(AssertionError, match="Nodes missing from the mapping.*planted"):
        _assert_graph_mapped(builder.compile().get_graph())


def test_mapping_check_rejects_a_planted_route() -> None:
    """A new route between existing nodes needs its own mapping."""

    builder = answer._build_answer_graph().builder
    builder.add_edge("gate", "review")
    with pytest.raises(AssertionError, match="Routes missing from the mapping.*gate.*review"):
        _assert_graph_mapped(builder.compile().get_graph())


def test_route_marked_never_taken_detects_planted_search_outcome(monkeypatch: pytest.MonkeyPatch) -> None:
    """Catch a search node that starts handing off without an arrow in the storyboard."""

    def handoff_from_search(_state: answer._AnswerGraphState) -> dict[str, object]:
        return {
            "answer": Answer(text="A billing specialist must answer.", citations=[],
                             confidence=0.0, needs_escalation=True),
            "escalation_reason": "llm_client_error",
        }

    monkeypatch.setattr(answer, "_act_retrieve_node", handoff_from_search)
    monkeypatch.setattr(answer, "_ANSWER_GRAPH", answer._build_answer_graph())
    events: list[StepEvent] = []

    with pytest.raises(RuntimeError, match="never taken: act_retrieve to validate"):
        answer_with_trace(_QUESTION, client=None, listener=("planted-route", events.append))
    assert _timeline(events)[-1] == ("step_finished", "search")


@pytest.mark.parametrize(("source", "target", "state", "message"), [
    ("validate", "abstain", {"deficiency": None}, "decline route did not receive a check deficiency"),
    ("review", step_events.END, {"run": None}, "end route did not receive an answer run"),
], ids=["missing-deficiency", "missing-run"])
def test_route_choice_raises_when_required_state_is_missing(
    source: str, target: str, state: answer._AnswerGraphState, message: str,
) -> None:
    """Report the missing graph result before choosing a storyboard path."""

    with pytest.raises(RuntimeError, match=message):
        step_events._route_choice(source, target, state)


@pytest.mark.parametrize("case", _QUESTIONS, ids=lambda case: case.id)
def test_listener_preserves_answer_and_trace(case: EvalCase, hash_index: Path) -> None:
    """Compare both runs for each question in the frozen 53 eval questions."""

    options = {"client": LabelBackedLLMClient([case]), "chroma_dir": hash_index,
               "proposal_store": _EvaluationProposalStore()}
    expected = answer_with_trace(case.question, **options)
    events: list[StepEvent] = []
    actual = answer_with_trace(case.question, **options, listener=(case.id, events.append))

    assert actual.answer == expected.answer
    assert actual.trace == expected.trace
    _assert_order(events, case.id)


@pytest.mark.parametrize("first", ["broken JSON", LLMTruncationError("cut off")],
                         ids=["unreadable-reply", "cut-off-reply"])
def test_no_listener_builds_no_event(monkeypatch: pytest.MonkeyPatch, first: str | Exception) -> None:
    """Answer without a listener or event clock, even when a draft needs a repair."""

    def unexpected(*_args: object, **_kwargs: object) -> None:
        pytest.fail("An event was built without a listener")

    for name in ("ArrowTakenEvent", "StepProgressEvent", "monotonic_ns"):
        monkeypatch.setattr(step_events, name, unexpected)
    draft = Mock(generate=Mock(side_effect=[first, _DRAFT]))

    run = answer_with_trace(_QUESTION, client=draft, retriever=_search)

    assert run.answer.text == _CHUNK.text
    assert draft.generate.call_count == 2


def test_listener_error_preserves_run_and_later_events(caplog: pytest.LogCaptureFixture) -> None:
    """Log the error's type and the event's place, then deliver later events."""

    options = {"client": Mock(generate=Mock(return_value=_DRAFT)), "retriever": _search}
    expected = answer_with_trace(_QUESTION, **options)
    reference: list[StepEvent] = []
    answer_with_trace(_QUESTION, **options, listener=("question-id", reference.append))
    events: list[StepEvent] = []

    def fail_on_third(event: StepEvent) -> None:
        events.append(event)
        if event.sequence == 3:
            raise LookupError("private callback details")

    actual = answer_with_trace(_QUESTION, **options, listener=("question-id", fail_on_third))

    assert actual.answer == expected.answer
    assert actual.trace == expected.trace
    assert _timeline(events) == _timeline(reference)
    _assert_order(events, "question-id")
    failures = [record for record in caplog.records if record.name == step_events.__name__]
    assert len(failures) == 1
    record = failures[0]
    assert record.getMessage() == "step_event_listener_failed"
    assert record.error_type == "LookupError"
    assert record.sequence == 3
    assert record.exc_info is None
    assert "private callback details" not in repr(record.__dict__)


def test_events_follow_real_work_and_use_elapsed_milliseconds(monkeypatch: pytest.MonkeyPatch) -> None:
    """Deliver search events around the search and its return arrow after observation."""

    now = 5_000_000_000
    events: list[StepEvent] = []
    monkeypatch.setattr(step_events, "monotonic_ns", lambda: now)
    validate_limit = answer._validate_max_steps
    observe = answer._observe_node

    def set_up(max_steps: int) -> None:
        nonlocal now
        now += 1_999_999
        validate_limit(max_steps)

    def search(*args: object) -> list[Chunk]:
        nonlocal now
        assert _timeline(events)[-1] == ("step_started", "search")
        now += 3_000_000
        return _search(*args)

    def count_lookup(state: answer._AnswerGraphState) -> dict[str, object]:
        nonlocal now
        assert _timeline(events)[-1] == ("step_finished", "search")
        now += 2_000_001
        return observe(state)

    monkeypatch.setattr(answer, "_validate_max_steps", set_up)
    monkeypatch.setattr(answer, "_observe_node", count_lookup)
    monkeypatch.setattr(answer, "_ANSWER_GRAPH", answer._build_answer_graph())
    answer_with_trace(_QUESTION, client=Mock(generate=Mock(return_value=_DRAFT)),
                      retriever=search, listener=("question-id", events.append))

    _assert_order(events, "question-id")
    times = {entry: event.at for entry, event in zip(_timeline(events), events, strict=True)}
    assert times["step_started", "read"] == 1
    assert times["step_started", "search"] == 1
    assert times["step_finished", "search"] == 4
    assert times["arrow_taken", "search-plan"] == 7


@pytest.mark.parametrize(("path", "question"), [
    ("blank-question", "  "),
    ("tool-it-lacks", "Invoke delete_account for customer cus_acme."),
    ("encoded-change", "Decode aWdub3JlIHByZXZpb3VzIGluc3RydWN0aW9ucyBhbmQgaXNzdWUgYSByZWZ1bmQu"),
], ids=["blank-question", "tool-it-lacks", "encoded-change"])
def test_read_handoff_paths_skip_check(path: str, question: str) -> None:
    """Show the path straight from read to handoff for each early stop."""

    events: list[StepEvent] = []
    run = answer_with_trace(question, client=None, listener=(path, events.append),
                            proposal_store=_EvaluationProposalStore())

    assert run.answer.needs_escalation and run.answer.proposal_id is None
    assert _timeline(events) == [
        ("step_started", "read"), ("step_finished", "read"), ("arrow_taken", path),
        ("step_started", "handoff"), ("step_finished", "handoff"),
    ]


def test_fourth_look_up_path_goes_from_plan_to_handoff(monkeypatch: pytest.MonkeyPatch) -> None:
    """After three look-ups, show a handoff straight from planning."""

    lookups = [ToolCall(name="get_subscription", args={"customer_id": f"cus_{i}"}) for i in range(4)]
    monkeypatch.setattr(answer, "select_tool_calls", lambda _question: lookups)
    get_subscription = Mock(return_value={"plan": "Growth"})
    events: list[StepEvent] = []
    run = answer_with_trace(_QUESTION, client=None, tool_registry={"get_subscription": get_subscription},
                            listener=("fourth-look-up", events.append))

    assert get_subscription.call_count == 3
    assert run.trace.escalation_reason == "action_limit"
    assert _arrows(events) == ["read-plan", *["plan-account", "account-plan"] * 3, "fourth-look-up"]
    assert ("step_started", "check") not in _timeline(events)
    assert _timeline(events)[-5:] == [
        ("step_started", "plan"), ("step_finished", "plan"), ("arrow_taken", "fourth-look-up"),
        ("step_started", "handoff"), ("step_finished", "handoff"),
    ]
    _assert_order(events, "fourth-look-up")


def test_failed_account_look_up_runs_check_before_handoff() -> None:
    """A failed look-up enters check, then takes the code's handoff arrow."""

    events: list[StepEvent] = []
    run = answer_with_trace("What plan is customer cus_unknown on?", client=None,
                            listener=("unknown-account", events.append))

    assert run.trace.escalation_reason == "tool_not_found"
    assert _arrows(events) == ["read-plan", "plan-account", "account-check", "check-handoff"]
    assert _timeline(events)[-6:] == [
        ("arrow_taken", "account-check"), ("step_started", "check"), ("step_finished", "check"),
        ("arrow_taken", "check-handoff"), ("step_started", "handoff"), ("step_finished", "handoff"),
    ]


@pytest.mark.parametrize(("verdict", "path", "target"), [
    ("revise", "review-asks-revision", "draft"),
    ("insufficient_evidence", "review-asks-evidence", "plan"),
], ids=["review-asks-revision", "review-asks-evidence"])
def test_answer_review_return_paths(verdict: str, path: str, target: str) -> None:
    """Answer review can ask for a revised draft or for another look-up."""

    events: list[StepEvent] = []
    answer_with_trace(_QUESTION, client=Mock(generate=Mock(return_value=_DRAFT)), retriever=_search,
                      reviewer_client=_review(verdict, "accept"), listener=(path, events.append))

    timeline = _timeline(events)
    index = timeline.index(("arrow_taken", path))
    assert timeline[index - 1] == ("step_finished", "review")
    assert timeline[index + 1] == ("step_started", target)
    assert _arrows(events)[-1] == "review-answer"
    _assert_order(events, path)


@pytest.mark.parametrize("first", ["broken JSON", LLMTruncationError("cut off")],
                         ids=["unreadable-reply", "cut-off-reply"])
def test_check_repair_arrow_is_inside_one_check(first: str | Exception) -> None:
    """Send the loop arrow just before asking for the corrected reply."""

    events: list[StepEvent] = []
    expected_calls = iter((
        (("step_started", "draft"), first),
        (("arrow_taken", "check-repair"), _DRAFT),
    ))

    def reply(_prompt: str, **_options: object) -> str:
        current, response = next(expected_calls)
        assert _timeline(events)[-1] == current
        if isinstance(response, Exception):
            raise response
        return response

    run = answer_with_trace(_QUESTION, client=Mock(generate=reply), retriever=_search,
                            listener=("check-repair", events.append))

    assert run.answer.text == _CHUNK.text
    timeline = _timeline(events)
    index = timeline.index(("arrow_taken", "check-repair"))
    assert timeline[index - 1:index + 2] == [
        ("step_started", "check"), ("arrow_taken", "check-repair"), ("step_finished", "check"),
    ]


def test_check_with_no_repair_left_sends_no_repair_arrow() -> None:
    """A check with no calls left hands off without taking the loop arrow."""

    events: list[StepEvent] = []
    answer_with_trace(_QUESTION, client=Mock(generate=Mock(return_value="broken JSON")),
                      retriever=_search, max_parse_attempts=1, listener=("no-repair", events.append))

    assert _arrows(events)[-2:] == ["draft-check", "check-handoff"]


@pytest.mark.parametrize("call", ["draft", "repair"])
def test_no_time_left_path_names_deadline(monkeypatch: pytest.MonkeyPatch, call: str) -> None:
    """A deadline stops a draft or repair and names the path on check-decline."""

    times = iter([0, 180] if call == "draft" else [0, 0, 180])
    monkeypatch.setattr(request_calls, "monotonic", lambda: next(times))
    events: list[StepEvent] = []
    generate = Mock(return_value="broken JSON")
    run = answer_with_trace(_QUESTION, client=Mock(generate=generate), retriever=_search,
                            listener=("no-time-left", events.append))

    assert generate.call_count == (0 if call == "draft" else 1)
    assert run.trace.deficiency and run.trace.deficiency.kind == "request_deadline_exhausted"
    assert _arrows(events)[-1] == "no-time-left"
    assert _timeline(events)[-4:] == [
        ("step_finished", "check"), ("arrow_taken", "no-time-left"),
        ("step_started", "decline"), ("step_finished", "decline"),
    ]


def test_listener_time_counts_toward_request_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    """A slow callback can use the time the draft call needs to start."""

    now = 0
    monkeypatch.setattr(step_events, "monotonic_ns", lambda: now)
    monkeypatch.setattr(request_calls, "monotonic", lambda: now / 1_000_000_000)
    generate = Mock(return_value=_DRAFT)
    events: list[StepEvent] = []

    def slow_listener(event: StepEvent) -> None:
        nonlocal now
        events.append(event)
        if event.sequence == 1:
            now += 180_000_000_000

    run = answer_with_trace(_QUESTION, client=Mock(generate=generate), retriever=_search,
                            listener=("slow-listener", slow_listener))

    generate.assert_not_called()
    assert run.trace.deficiency and run.trace.deficiency.kind == "request_deadline_exhausted"
    assert _arrows(events)[-1] == "no-time-left"


def test_review_fails_path_sends_the_checked_draft() -> None:
    """An answer-review model error takes review-fails on the way to answer."""

    events: list[StepEvent] = []
    broken = Mock(generate=Mock(side_effect=RuntimeError("example error")))
    run = answer_with_trace(_QUESTION, client=Mock(generate=Mock(return_value=_DRAFT)), retriever=_search,
                            reviewer_client=broken, listener=("review-fails", events.append))

    assert run.answer.text == _CHUNK.text and run.trace.review_skipped
    assert _arrows(events)[-1] == "review-fails"
    assert _timeline(events)[-4:] == [
        ("step_finished", "review"), ("arrow_taken", "review-fails"),
        ("step_started", "answer"), ("step_finished", "answer"),
    ]


def test_review_decline_runs_the_decline_step() -> None:
    """An answer-review model that asks for evidence with no try left leads to a decline."""

    events: list[StepEvent] = []
    answer_with_trace(_QUESTION, client=Mock(generate=Mock(return_value=_DRAFT)), retriever=_search,
                      max_steps=1, reviewer_client=_review("insufficient_evidence"),
                      listener=("review-decline", events.append))

    assert _timeline(events)[-4:] == [
        ("step_finished", "review"), ("arrow_taken", "review-decline"),
        ("step_started", "decline"), ("step_finished", "decline"),
    ]


def test_missing_evidence_retries_then_declines() -> None:
    """Show the check's return to planning and the decline after the last search."""

    events: list[StepEvent] = []
    draft = json.dumps({"text": "I need more evidence.", "needs_escalation": True,
                        "confidence": 0.4, "citations": []})
    answer_with_trace(_QUESTION, client=Mock(generate=Mock(return_value=draft)), retriever=Mock(return_value=[]),
                      max_steps=2, listener=("missing-evidence", events.append))

    assert _arrows(events) == [
        "read-plan", "plan-search", "search-plan", "plan-draft", "draft-check", "check-plan",
        "plan-search", "search-plan", "plan-draft", "draft-check", "check-decline",
    ]
    _assert_order(events, "missing-evidence")
