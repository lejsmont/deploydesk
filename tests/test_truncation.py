"""Give a cut-off reply one larger repair if time and tries remain.

A second cut-off declines with the reason `answer_truncated`.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from deploydesk.answer import answer_with_trace
from deploydesk.config import configured_llm_truncation_max_output_tokens
from deploydesk.llm import (
    AnthropicLLMClient,
    LLMClient,
    LLMTruncationError,
    LLMUsage,
    OpenAILLMClient,
)
from deploydesk.obs import log_request_trace
from deploydesk.offline.eval import (
    DEFAULT_DATASET_PATH,
    EvalCase,
    load_case_results,
    run_evaluations,
    write_results,
)
from deploydesk.request_calls import RequestCalls
from deploydesk.retrieve import Chunk


def _client(
    monkeypatch: pytest.MonkeyPatch, provider: str, replies: list[tuple[str, str]],
    *, ordinary_limit: int = 700,
) -> tuple[LLMClient, Mock]:
    responses = []
    for text, reason in replies:
        if provider == "anthropic":
            responses.append(SimpleNamespace(
                content=[SimpleNamespace(type="text", text=text)], stop_reason=reason,
                usage=SimpleNamespace(input_tokens=10, output_tokens=700),
            ))
        else:
            responses.append(SimpleNamespace(
                choices=[SimpleNamespace(
                    message=SimpleNamespace(content=text, refusal=None), finish_reason=reason,
                )], usage=SimpleNamespace(prompt_tokens=10, completion_tokens=700),
            ))
    create = Mock(side_effect=responses)
    if provider == "anthropic":
        monkeypatch.setattr("anthropic.Anthropic", Mock(return_value=SimpleNamespace(
            messages=SimpleNamespace(create=create),
        )))
        client = AnthropicLLMClient(model="test-model", api_key="test-key", max_output_tokens=ordinary_limit)
    else:
        monkeypatch.setattr("openai.OpenAI", Mock(return_value=SimpleNamespace(
            chat=SimpleNamespace(completions=SimpleNamespace(create=create)),
        )))
        client = OpenAILLMClient(
            model="test-model", api_key="test-key", output_token_parameter="max_completion_tokens",
            max_output_tokens=ordinary_limit,
        )
    return client, create


def _reply() -> str:
    return json.dumps({
        "text": "The policy answer in full.", "citations": [{"doc_id": "policy", "chunk_id": "policy::part"}],
        "confidence": 0.8, "needs_escalation": False,
    })


def _retrieve(question: str, k: int, path: Path) -> list[Chunk]:
    return [Chunk(doc_id="policy", chunk_id="policy::part", text="The policy answer in full.", score=1.0)]


@pytest.mark.parametrize(("provider", "reason"), [("anthropic", "max_tokens"), ("openai", "length")])
@pytest.mark.parametrize("text", ["partial answer", ""])
def test_adapter_cut_off_reply_raises_named_error_and_keeps_billed_usage(
    monkeypatch: pytest.MonkeyPatch, provider: str, reason: str, text: str,
) -> None:
    """Reject cut-off replies with or without text, while retaining the provider's usage."""

    client, _ = _client(monkeypatch, provider, [(text, reason)])
    with pytest.raises(LLMTruncationError, match=reason):
        client.generate("question")
    assert client.usage == LLMUsage(input_tokens=10, output_tokens=700)


@pytest.mark.parametrize(("provider", "reason"), [("anthropic", "end_turn"), ("openai", "stop")])
def test_adapter_ordinary_reply_and_per_call_limit_leave_next_call_unchanged(
    monkeypatch: pytest.MonkeyPatch, provider: str, reason: str,
) -> None:
    """Return ordinary text verbatim and restore the default cap on the next call."""

    text = " full answer\nwith formatting "
    client, create = _client(monkeypatch, provider, [(text, reason)] * 2)
    assert client.generate("question", max_output_tokens=1400) == text
    assert client.generate("next question") == text
    limits = [
        call.kwargs["max_tokens"] if provider == "anthropic"
        else call.kwargs["extra_body"]["max_completion_tokens"]
        for call in create.call_args_list
    ]
    assert limits == [1400, 700]


@pytest.mark.parametrize(("provider", "cutoff", "stop"), [
    ("anthropic", "max_tokens", "end_turn"), ("openai", "length", "stop"),
])
@pytest.mark.parametrize("retry_limit", [1400, 1600])
def test_graph_cut_off_draft_spends_existing_repair_call_and_delivers_full_answer(
    monkeypatch: pytest.MonkeyPatch, provider: str, cutoff: str, stop: str, retry_limit: int,
) -> None:
    """The second call repeats the whole task with the configured larger reply limit."""

    monkeypatch.setenv("LLM_TRUNCATION_MAX_OUTPUT_TOKENS", str(retry_limit))
    client, create = _client(monkeypatch, provider, [("partial", cutoff), (_reply(), stop)])
    run = answer_with_trace("What is the policy?", client=client, retriever=_retrieve)
    assert run.answer.text == "The policy answer in full."
    assert run.trace.final_decision == "answered"
    assert create.call_count == 2
    assert create.call_args_list[0].kwargs["messages"] == create.call_args_list[1].kwargs["messages"]
    retry = create.call_args_list[1].kwargs
    assert (retry["max_tokens"] if provider == "anthropic" else retry["extra_body"]["max_completion_tokens"]) == retry_limit
    assert run.trace.model_calls is not None
    assert run.trace.model_calls["draft"].application_calls == 1
    assert run.trace.model_calls["repair"].application_calls == 1
    assert run.trace.model_calls["repair"].expanded_reply_calls == 1
    assert run.trace.model_calls["draft"].expanded_reply_calls == 0
    assert run.trace.model_calls["repair"].output_tokens == 700
    assert run.trace.model_calls["draft"].unknown_usage_calls == 0


@pytest.mark.parametrize(("provider", "cutoff"), [("anthropic", "max_tokens"), ("openai", "length")])
@pytest.mark.parametrize("max_steps", [1, 3])
def test_graph_two_cut_off_replies_keep_decline_reason_in_saved_case_and_logs(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture,
    provider: str, cutoff: str, max_steps: int,
) -> None:
    """A larger cut-off reply ends in a decline, with its cause saved and logged."""

    caplog.set_level("INFO", logger="deploydesk.answer")
    client, create = _client(monkeypatch, provider, [("partial", cutoff)] * 2)
    run = answer_with_trace(
        "What is the policy?", client=client, retriever=_retrieve, max_parse_attempts=4,
        max_steps=max_steps,
    )
    assert create.call_count == 2
    assert run.answer.needs_escalation is True
    assert "too long to return in full" in run.answer.text
    assert run.trace.final_decision == "abstained"
    assert run.trace.escalation_reason == "answer_truncated"
    assert run.trace.deficiency is not None
    assert run.trace.deficiency.kind == "no_readable_reply"
    assert run.trace.model_calls["repair"].expanded_reply_calls == 1
    assert run.trace.validation_verdicts == ["validator_rejection", "abstained"]
    assert any(
        record.message == "answer_declined"
        and record.reason == "answer_truncated"
        and record.levelname == "INFO"
        for record in caplog.records
    )
    caplog.set_level("INFO", logger="deploydesk.obs")
    log_request_trace(query="What is the policy?", run=run, latency_ms=1.0,
                      request_id="test-request", prompt_version="test-version",
                      answer_provider="", answer_model="")
    log = json.loads(caplog.records[-1].message)
    assert log["escalation_reason"] == "answer_truncated"
    assert log["model_calls"]["repair"]["expanded_reply_calls"] == 1

    # why: Use the eval writer with the actual graph result, without generating a measurement.
    monkeypatch.setattr("deploydesk.offline.eval.answer_with_trace", Mock(return_value=run))
    case = EvalCase(id="cut-off", category="answerable", question="What is the policy?",
                    expected_docs=["policy"], expects_escalation=False)
    report = run_evaluations([case], dataset_path=DEFAULT_DATASET_PATH, runners=["product_mock"], chroma_dir=tmp_path / "chroma")
    path = write_results(report, results_path=tmp_path / "cases.jsonl")
    saved = load_case_results(path)[0]
    assert saved.trace.escalation_reason == "answer_truncated"
    assert saved.trace.model_calls["repair"].expanded_reply_calls == 1


@pytest.mark.parametrize("responses", [
    ["invalid", "invalid"], [LLMTruncationError("cut off"), "invalid"],
])
def test_unusable_output_keeps_parse_exhaustion_apart_from_cut_off_answer(responses: list) -> None:
    """An unusable completed reply still ends with the existing parse failure reason."""

    client = Mock()
    client.generate.side_effect = responses
    run = answer_with_trace("What is the policy?", client=client, retriever=_retrieve, max_parse_attempts=2)
    assert run.trace.escalation_reason == "parse_budget_exhausted"
    assert client.generate.call_count == 2


@pytest.mark.parametrize("max_parse_attempts", [1, 2, 3])
def test_cut_off_reply_without_remaining_repair_call_declines(max_parse_attempts: int) -> None:
    """A cut-off initial reply or final repair cannot add a call beyond its allowance."""

    client = Mock()
    client.generate.side_effect = ["invalid"] * (max_parse_attempts - 1) + [LLMTruncationError("cut off")]
    run = answer_with_trace(
        "What is the policy?", client=client, retriever=_retrieve,
        max_parse_attempts=max_parse_attempts,
    )
    assert run.trace.escalation_reason == "answer_truncated"
    assert client.generate.call_count == max_parse_attempts
    assert run.trace.model_calls["repair"].expanded_reply_calls == 0


def test_larger_reply_limit_is_used_only_once_across_draft_and_revision() -> None:
    """A revision that is cut off cannot spend a larger call already used for the draft."""

    client = Mock()
    client.generate.side_effect = [
        LLMTruncationError("cut off"), _reply(),
        LLMTruncationError("cut off again"),
    ]
    reviewer = Mock(
        usage=LLMUsage(input_tokens=10, output_tokens=3),
        generate=Mock(return_value='{"verdict":"revise","critique":"Check the policy.","cited_chunk_ids":[]}'),
    )
    run = answer_with_trace("What is the policy?", client=client, retriever=_retrieve, reviewer_client=reviewer)
    assert run.trace.escalation_reason == "answer_truncated"
    assert client.generate.call_count == 3
    assert run.trace.model_calls["draft"].application_calls == 2
    assert run.trace.model_calls["repair"].expanded_reply_calls == 1
    assert sum("max_output_tokens" in c.kwargs for c in client.generate.call_args_list) == 1


@pytest.mark.parametrize(("provider", "cutoff", "stop"), [
    ("anthropic", "max_tokens", "end_turn"), ("openai", "length", "stop"),
])
@pytest.mark.parametrize("retry_limit", [1400, 2100])
def test_direct_client_retry_cap_must_exceed_its_actual_ordinary_cap(
    monkeypatch: pytest.MonkeyPatch, provider: str, cutoff: str, stop: str, retry_limit: int,
) -> None:
    """An injected adapter with different reply room is never sent a smaller retry."""

    monkeypatch.setenv("LLM_TRUNCATION_MAX_OUTPUT_TOKENS", str(retry_limit))
    client, create = _client(monkeypatch, provider, [("partial", cutoff), (_reply(), stop)], ordinary_limit=2000)
    if retry_limit <= 2000:
        retriever = Mock(side_effect=_retrieve)
        with pytest.raises(ValueError, match="LLM_TRUNCATION_MAX_OUTPUT_TOKENS"):
            answer_with_trace("What is the policy?", client=client, retriever=retriever)
        assert create.call_count == 0
        retriever.assert_not_called()
    else:
        run = answer_with_trace("What is the policy?", client=client, retriever=_retrieve)
        assert run.answer.text == "The policy answer in full."
        assert create.call_count == 2
        retry = create.call_args_list[1].kwargs
        assert (retry["max_tokens"] if provider == "anthropic" else retry["extra_body"]["max_completion_tokens"]) == 2100


@pytest.mark.parametrize("kind", ["draft", "review"])
def test_nonrepair_expanded_call_cannot_spend_the_answer_retry(
    monkeypatch: pytest.MonkeyPatch, kind: str,
) -> None:
    """Shared accounting for another purpose leaves the answer's larger repair available."""

    client = Mock()
    client.generate.side_effect = ["other output", LLMTruncationError("cut off"), _reply()]

    def recorder_factory(*, client: object) -> RequestCalls:
        recorder = RequestCalls(client=client)
        recorder.generate(client, "other prompt", kind, max_output_tokens=1600)
        assert recorder.totals[kind].expanded_reply_calls == 1
        assert recorder.expanded_reply_used is False
        return recorder

    monkeypatch.setattr("deploydesk.answer.RequestCalls", recorder_factory)
    run = answer_with_trace("What is the policy?", client=client, retriever=_retrieve)
    assert run.answer.text == "The policy answer in full."
    assert client.generate.call_count == 3
    assert run.trace.model_calls["repair"].expanded_reply_calls == 1


def test_failed_larger_retry_keeps_client_error_and_started_call_accounting() -> None:
    """A started retry failure keeps its cause, larger-call count, and unknown usage."""

    client = Mock()
    client.usage = LLMUsage()
    client.generate.side_effect = [LLMTruncationError("cut off"), TimeoutError("private provider text")]
    run = answer_with_trace("What is the policy?", client=client, retriever=_retrieve)
    assert run.trace.escalation_reason == "llm_client_error"
    assert client.generate.call_count == 2
    assert run.trace.model_calls["repair"].expanded_reply_calls == 1
    assert run.trace.model_calls["repair"].application_calls == 1
    assert run.trace.model_calls["repair"].unknown_usage_calls == 1
    assert "private provider text" not in run.model_dump_json()


def test_larger_retry_rejected_by_deadline_counts_no_started_repair(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Admission stops the larger call at the real abstain node without counting it."""

    client = Mock()
    client.generate.side_effect = LLMTruncationError("cut off")
    monkeypatch.setattr("deploydesk.request_calls.monotonic", Mock(side_effect=[0.0, 0.0, 70.0]))
    run = answer_with_trace("What is the policy?", client=client, retriever=_retrieve)
    assert run.trace.final_decision == "abstained"
    assert run.trace.deficiency.kind == "request_deadline_exhausted"
    assert client.generate.call_count == 1
    assert run.trace.model_calls["repair"].expanded_reply_calls == 0
    assert run.trace.model_calls["repair"].application_calls == 0


@pytest.mark.parametrize("value", ["0", "-1", "invalid", "700", "600"])
def test_retry_reply_limit_must_be_positive_and_larger_than_ordinary_limit(
    monkeypatch: pytest.MonkeyPatch, value: str,
) -> None:
    """Reject settings that cannot give a cut-off answer more room."""

    monkeypatch.setenv("LLM_TRUNCATION_MAX_OUTPUT_TOKENS", value)
    with pytest.raises(ValueError, match="LLM_TRUNCATION_MAX_OUTPUT_TOKENS"):
        configured_llm_truncation_max_output_tokens()
