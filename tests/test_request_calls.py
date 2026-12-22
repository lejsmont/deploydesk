"""Behavior tests for request-local model counts and known versus missing usage."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from deploydesk.answer import ANSWER_REPLY_SCHEMA, answer_with_trace
from deploydesk.llm import LLMUsage
from deploydesk.request_calls import RequestCalls
from deploydesk.retrieve import Chunk
from deploydesk.schema import AnswerTrace, ArrowTakenEvent, StepEvent


@pytest.mark.parametrize("usage", [{"input_tokens": 12}, object(), None,
                                  LLMUsage(input_tokens=-1, output_tokens=0),
                                  LLMUsage(input_tokens=True, output_tokens=0),
                                  LLMUsage(input_tokens=1.5, output_tokens=0),
                                  LLMUsage(input_tokens=0, output_tokens=-1)])
def test_request_calls_unrecognized_usage_is_counted_as_unknown(usage: object) -> None:
    """Return the answer while recording unusable provider counters as unknown."""

    client = Mock(usage=usage, transport_attempts=0)
    client.generate.return_value = "answer"
    calls = RequestCalls()
    assert calls.generate(client, "question", kind="draft") == "answer"
    totals = calls.totals["draft"]
    assert totals.application_calls == totals.unknown_usage_calls == 1
    assert totals.input_tokens == totals.output_tokens == 0


def test_request_calls_forwards_only_supplied_generation_options() -> None:
    """Pass the schema on the draft call and omit the keyword on the review call."""

    client = Mock(usage=LLMUsage())
    client.generate.return_value = "synthetic reply"
    calls = RequestCalls()
    assert calls.generate(client, "draft prompt", "draft", reply_schema=ANSWER_REPLY_SCHEMA) == "synthetic reply"
    client.generate.assert_called_once_with("draft prompt", reply_schema=ANSWER_REPLY_SCHEMA)

    client.generate.reset_mock()
    assert calls.generate(client, "review prompt", "review") == "synthetic reply"
    client.generate.assert_called_once_with("review prompt")


class CountingClient:
    """Return supplied responses and report paid tokens on every application call."""

    def __init__(self, responses: list[str]) -> None:
        """Start a spy with an ordered response list and no completed calls."""

        self.responses = iter(responses)
        self.prompts: list[str] = []
        self.transport_attempts = 0

    @property
    def usage(self) -> LLMUsage:
        """Return synthetic provider usage including any preceding response."""

        return LLMUsage(input_tokens=len(self.prompts) * 10, output_tokens=len(self.prompts) * 3)

    def generate(self, prompt: str, **_options: object) -> str:
        """Record one application call, representing one HTTP attempt, then reply."""

        self.prompts.append(prompt)
        self.transport_attempts += 1
        return next(self.responses)


@pytest.mark.parametrize("attempts", [1, 2])
def test_retried_call_reports_unknown_tokens(attempts):
    """Only a single attempt can report the complete call's token counts."""

    client = CountingClient(["answer"])
    generate = client.generate

    def reply(prompt, **options):
        result = generate(prompt, **options)
        client.transport_attempts += attempts - 1
        return result

    client.generate = reply
    calls = RequestCalls()
    reported = []
    calls.on_usage = lambda inputs, outputs: reported.append((inputs, outputs))
    assert calls.generate(client, "question", "draft") == "answer"
    totals = calls.totals["draft"]
    assert totals.transport_attempts == attempts
    if attempts == 2:
        assert reported == [(None, None)]
        assert totals.unknown_usage_calls == 1
        assert (totals.input_tokens, totals.output_tokens) == (0, 0)
    else:
        assert reported == [(10, 3)]
        assert totals.unknown_usage_calls == 0
        assert (totals.input_tokens, totals.output_tokens) == (10, 3)


def _reply(chunk_id: str) -> str:
    return json.dumps({"text": "Policy answer", "citations": [{"doc_id": "policy", "chunk_id": chunk_id}],
                       "needs_escalation": False})


def _retrieve(question: str, k: int, path: Path) -> list[Chunk]:
    return [Chunk(doc_id="policy", chunk_id="policy::part", text="Policy answer", score=1.0)]


def test_graph_counts_drafts_repairs_and_http_attempts_at_six_call_limit() -> None:
    """Count the original draft and the revision, each with two repairs."""

    bad = _reply("unretrieved")
    client = CountingClient([bad, bad, _reply("policy::part"), bad, bad, bad])
    reviewer = CountingClient(['{"verdict":"revise","critique":"Check the policy again.","cited_chunk_ids":[]}'])
    events: list[StepEvent] = []
    run = answer_with_trace("What is the policy?", client=client, retriever=_retrieve,
                            reviewer_client=reviewer, listener=("draft-limit", events.append))

    assert len(client.prompts) == 6
    assert len(run.trace.retrieval_steps) == 1
    assert run.trace.act_observe_iterations == 1
    assert run.trace.iteration_causes == ["planner_fetch"]
    assert run.trace.final_decision == "abstained"
    assert run.trace.deficiency is not None
    assert run.trace.deficiency.kind == "missing_evidence"
    assert run.trace.validation_verdicts == ["sufficient", "validator_rejection", "abstained"]
    arrows = [event.arrow for event in events if isinstance(event, ArrowTakenEvent)]
    assert arrows == [
        "read-plan", "plan-search", "search-plan", "plan-draft",
        "draft-check", "check-repair", "check-repair", "check-review", "review-asks-revision",
        "draft-check", "check-repair", "check-repair", "check-decline",
    ]
    assert run.trace.model_calls is not None
    for kind, count in (("draft", 2), ("repair", 4), ("review", 1)):
        totals = run.trace.model_calls[kind]
        assert totals.application_calls == count
        assert totals.transport_attempts == count
        assert totals.input_tokens == count * 10
        assert totals.output_tokens == count * 3
        assert totals.unknown_usage_calls == 0


def test_completed_answer_counts_repair_and_resets_shared_client_per_request() -> None:
    """Token deltas exclude earlier requests that used the same client."""

    client = CountingClient(["invalid", _reply("policy::part"), _reply("policy::part")])
    first = answer_with_trace("What is the policy?", client=client, retriever=_retrieve)
    second = answer_with_trace("What is the policy?", client=client, retriever=_retrieve)
    assert first.trace.final_decision == second.trace.final_decision == "answered"
    assert first.trace.model_calls is not None and second.trace.model_calls is not None
    assert first.trace.model_calls["draft"].application_calls == 1
    assert first.trace.model_calls["repair"].application_calls == 1
    assert second.trace.model_calls["draft"].input_tokens == 10
    assert second.trace.model_calls["repair"].application_calls == 0


def test_client_failure_records_unknown_usage_without_saving_exception_text() -> None:
    """An unpaid-looking transport error must not imply zero billed tokens."""

    class FailingClient:
        """Raise before any provider usage is available."""

        usage = LLMUsage()

        def generate(self, prompt: str) -> str:
            """Fail with private-looking text which accounting must not retain."""

            raise RuntimeError("private payload")

    calls = RequestCalls()
    with pytest.raises(RuntimeError):
        calls.generate(FailingClient(), "private prompt", "review")
    total = calls.totals["review"]
    assert total.application_calls == 1
    assert total.unknown_usage_calls == 1
    assert total.transport_attempts is None
    assert "private" not in total.model_dump_json()


def test_old_trace_keeps_unknown_counts_after_round_trip() -> None:
    """A saved trace from before counting must not become a zero-call measurement."""

    trace = AnswerTrace.model_validate({"retrieved_chunk_ids": [], "tool_calls": [], "final_decision": "answered"})
    assert trace.model_calls is None
    assert AnswerTrace.model_validate_json(trace.model_dump_json()).model_calls is None


@pytest.mark.parametrize("phase", ["draft", "repair"])
def test_graph_deadline_stops_before_call_through_terminal_abstain(
    monkeypatch: pytest.MonkeyPatch, phase: str,
) -> None:
    """Deadline exhaustion must reach abstain without another model or evidence call."""

    import deploydesk.request_calls as calls_module

    now = [0.0]
    monkeypatch.setattr(calls_module, "monotonic", lambda: now[0])
    client = CountingClient(["invalid"])

    def slow_retrieve(question: str, k: int, path: Path) -> list[Chunk]:
        now[0] = 91.0 if phase == "draft" else 0.0
        return _retrieve(question, k, path)

    original = client.generate

    def slow_draft(prompt: str, **options: object) -> str:
        result = original(prompt, **options)
        now[0] = 91.0
        return result

    monkeypatch.setattr(client, "generate", slow_draft)
    run = answer_with_trace("What is the policy?", client=client, retriever=slow_retrieve)
    assert len(client.prompts) == (0 if phase == "draft" else 1)
    assert run.trace.final_decision == "abstained"
    assert run.trace.deficiency.kind == "request_deadline_exhausted"
    assert run.trace.validation_verdicts[-1] == "abstained"
    assert run.trace.escalation_reason == "request_deadline_exhausted"
    assert run.trace.act_observe_iterations == 1


def test_repairs_and_injected_review_share_deadline_and_counts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Spend one deadline across two repairs and a review, then refuse the next call."""

    import deploydesk.answer as answer_module
    import deploydesk.request_calls as calls_module

    now = [0.0]
    monkeypatch.setattr(calls_module, "monotonic", lambda: now[0])
    client = CountingClient(["invalid", _reply("absent"), _reply("policy::part"), "accept"])
    generate = client.generate

    def timed_generate(prompt: str, **options: object) -> str:
        response = generate(prompt, **options)
        now[0] += 20.0
        return response

    monkeypatch.setattr(client, "generate", timed_generate)
    validate = answer_module._validate_generated_answer

    def validate_then_review(**kwargs: object) -> object:
        result = validate(**kwargs)
        if result["deficiency"] is None:
            calls = kwargs["calls"]
            assert calls.generate(client, "synthetic review", "review") == "accept"
            calls.generate(client, "second synthetic review", "review")
        return result

    monkeypatch.setattr(answer_module, "_validate_generated_answer", validate_then_review)
    run = answer_with_trace("What is the policy?", client=client, retriever=_retrieve)
    assert now[0] == 80.0 < 120.0
    assert len(client.prompts) == 4
    assert run.trace.iteration_causes == ["planner_fetch"]
    assert run.trace.final_decision == "abstained"
    assert run.trace.deficiency.kind == "request_deadline_exhausted"
    assert run.trace.model_calls["draft"].application_calls == 1
    assert run.trace.model_calls["repair"].application_calls == 2
    assert run.trace.model_calls["review"].application_calls == 1
    assert run.trace.model_calls["review"].input_tokens == 10


def test_deadline_allows_exact_remaining_allowance(monkeypatch: pytest.MonkeyPatch) -> None:
    """The specified greater-than check allows a call at exact equality."""

    import deploydesk.request_calls as calls_module

    now = [0.0]
    monkeypatch.setattr(calls_module, "monotonic", lambda: now[0])
    calls = RequestCalls()
    now[0] = 60.0
    assert calls.generate(CountingClient(["ok"]), "prompt", "draft") == "ok"


def test_deadline_uses_injected_clients_actual_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    """Direct adapter overrides must determine the allowance used before starting a call."""

    import deploydesk.request_calls as calls_module
    from deploydesk.config import LLMTimeoutSettings
    from deploydesk.request_calls import RequestDeadlineExceeded

    now = [0.0]
    monkeypatch.setattr(calls_module, "monotonic", lambda: now[0])
    calls = RequestCalls()
    client = CountingClient(["ok"])
    client.timeouts = LLMTimeoutSettings(timeout_seconds=50)
    now[0] = 80.0
    with pytest.raises(RequestDeadlineExceeded):
        calls.generate(client, "prompt", "draft")
    assert not client.prompts


@pytest.mark.parametrize("value", ["0", "-1", "nan", "inf", "invalid"])
def test_invalid_request_deadline_is_rejected(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    """An invalid deadline must not allow unlimited calls."""

    monkeypatch.setenv("REQUEST_DEADLINE_SECONDS", value)
    with pytest.raises(ValueError):
        RequestCalls()


@pytest.mark.parametrize("injected", [False, True])
@pytest.mark.parametrize("retries,elapsed,allowed", [
    (0, 89.0, True), (1, 89.0, False), (1, 60.0, True), (1, 60.01, False),
    (2, 30.0, True), (2, 30.01, False),
])
def test_deadline_reserves_all_attempts(
    monkeypatch: pytest.MonkeyPatch, injected: bool, retries: int, elapsed: float, allowed: bool,
) -> None:
    """Reserve retries from either actual client settings or the environment fallback."""

    import deploydesk.request_calls as calls_module
    from deploydesk.config import LLMTimeoutSettings
    from deploydesk.request_calls import RequestDeadlineExceeded

    now = [0.0]
    monkeypatch.setattr(calls_module, "monotonic", lambda: now[0])
    monkeypatch.setenv("LLM_MAX_RETRIES", str(0 if injected else retries))
    calls = RequestCalls()
    client = CountingClient(["ok"])
    if injected:
        client.timeouts = LLMTimeoutSettings(timeout_seconds=30, max_retries=retries)
    now[0] = elapsed
    if allowed:
        assert calls.generate(client, "prompt", "draft") == "ok"
        assert len(client.prompts) == 1
    else:
        with pytest.raises(RequestDeadlineExceeded):
            calls.generate(client, "prompt", "draft")
        assert not client.prompts
        assert calls.totals["draft"].application_calls == 0


@pytest.mark.parametrize("timeout,retries,deadline", [(61, 1, 120), (30, 4, 120), (30, 1, 59)])
def test_request_settings_reject_allowance_larger_than_deadline(
    monkeypatch: pytest.MonkeyPatch, timeout: int, retries: int, deadline: int,
) -> None:
    """Individually valid settings must leave room for at least one application call."""

    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", str(timeout))
    monkeypatch.setenv("LLM_MAX_RETRIES", str(retries))
    monkeypatch.setenv("REQUEST_DEADLINE_SECONDS", str(deadline))
    with pytest.raises(ValueError) as raised:
        RequestCalls()
    for setting in ("LLM_TIMEOUT_SECONDS", "LLM_MAX_RETRIES", "REQUEST_DEADLINE_SECONDS"):
        assert setting in str(raised.value)


def test_request_settings_allow_reservation_equal_to_deadline(monkeypatch: pytest.MonkeyPatch) -> None:
    """An exact fit is valid configuration even though elapsed work can consume its room."""

    import deploydesk.request_calls as calls_module

    monkeypatch.setattr(calls_module, "monotonic", lambda: 0.0)
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "60")
    calls = RequestCalls()
    client = CountingClient(["ok"])
    assert calls.generate(client, "prompt", "draft") == "ok"
    assert len(client.prompts) == 1
