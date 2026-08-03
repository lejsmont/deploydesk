"""Tests for the one module that calls the model API."""

from __future__ import annotations

import sys
from types import SimpleNamespace

import pytest

import deploydesk.llm as llm
from deploydesk.llm import AnthropicLLMClient, LLMResponseError, LLMUsage


def test_llm_response_error_remains_a_runtime_error() -> None:
    """Assert existing RuntimeError handlers still catch adapter response errors."""

    error = LLMResponseError("stop_reason: refusal")

    assert isinstance(error, RuntimeError)


def test_anthropic_client_loads_local_env_before_reading_api_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert dotenv-loaded API keys are visible when the Anthropic adapter starts.

    Args:
        monkeypatch: Pytest fixture for isolated imports and environment mutation.
    """

    captured: dict[str, str | None] = {}

    class FakeAnthropic:
        """Minimal Anthropic SDK stand-in that captures constructor inputs."""

        def __init__(self, api_key: str | None = None) -> None:
            captured["api_key"] = api_key

    def load_env_from_test() -> set[str]:
        monkeypatch.setenv("ANTHROPIC_API_KEY", "key-from-local-env")
        return {"ANTHROPIC_API_KEY"}

    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(llm, "load_local_env", load_env_from_test)
    monkeypatch.setitem(
        sys.modules,
        "anthropic",
        SimpleNamespace(Anthropic=FakeAnthropic),
    )

    AnthropicLLMClient(model="claude-example")

    assert captured["api_key"] == "key-from-local-env"


def test_anthropic_client_joins_text_blocks_and_skips_non_text_blocks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert Anthropic response extraction keeps only valid text blocks.

    Args:
        monkeypatch: Pytest fixture for isolated imports and environment mutation.
    """

    captured: dict[str, object] = {}

    class FakeMessages:
        """Minimal messages API stand-in that returns mixed content blocks."""

        def create(self, **kwargs: object) -> SimpleNamespace:
            """Capture request arguments and return a fake Anthropic response."""

            captured.update(kwargs)
            return SimpleNamespace(
                content=[
                    SimpleNamespace(type="text", text="first"),
                    SimpleNamespace(type="thinking", text=""),
                    SimpleNamespace(type="tool_use", text="skip tool payload"),
                    SimpleNamespace(type="text"),
                    SimpleNamespace(type="text", text=123),
                    SimpleNamespace(type="text", text="second"),
                ],
                usage=SimpleNamespace(input_tokens=123, output_tokens=45),
            )

    class FakeAnthropic:
        """Minimal Anthropic SDK stand-in exposing ``messages.create``."""

        def __init__(self, api_key: str | None = None) -> None:
            self.api_key = api_key
            self.messages = FakeMessages()

    monkeypatch.setattr(llm, "load_local_env", lambda: set())
    monkeypatch.setitem(
        sys.modules,
        "anthropic",
        SimpleNamespace(Anthropic=FakeAnthropic),
    )

    client = AnthropicLLMClient(model="claude-example", api_key="test-key")

    assert client.generate("answer this") == "first\nsecond"
    assert captured["model"] == "claude-example"
    assert captured["max_tokens"] == 700
    assert captured["messages"] == [{"role": "user", "content": "answer this"}]
    assert "thinking" not in captured
    assert client.usage == LLMUsage(input_tokens=123, output_tokens=45)


def test_anthropic_client_sends_caller_output_and_thinking_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a caller can request its own reply and thinking settings.

    Args:
        monkeypatch: Pytest fixture for replacing the Anthropic SDK import.
    """

    captured: dict[str, object] = {}

    class FakeMessages:
        """Minimal messages API stand-in that records one request."""

        def create(self, **kwargs: object) -> SimpleNamespace:
            """Record request arguments and return one billed text response."""

            captured.update(kwargs)
            return SimpleNamespace(
                content=[SimpleNamespace(type="text", text="judge response")],
                usage=SimpleNamespace(input_tokens=100, output_tokens=20),
            )

    class FakeAnthropic:
        """Minimal Anthropic SDK stand-in exposing the fake messages API."""

        def __init__(self, api_key: str | None = None) -> None:
            """Store the supplied key and expose request capture."""

            self.api_key = api_key
            self.messages = FakeMessages()

    monkeypatch.setattr(llm, "load_local_env", lambda: set())
    monkeypatch.setitem(sys.modules, "anthropic", SimpleNamespace(Anthropic=FakeAnthropic))
    client = AnthropicLLMClient(
        model="claude-judge-example",
        api_key="test-key",
        max_output_tokens=2000,
        thinking={"type": "adaptive", "display": "summarized"},
    )

    client.generate("judge this saved result")

    assert captured["max_tokens"] == 2000
    assert captured["thinking"] == {"type": "adaptive", "display": "summarized"}


@pytest.mark.parametrize(
    (
        "content",
        "block_type",
        "stop_reason",
        "stop_details",
        "stop_details_category",
        "stop_details_explanation",
    ),
    [
        ([SimpleNamespace(type="refusal")], "refusal", "end_turn", None, None, None),
        ([SimpleNamespace(type="text", text="")], "text", "end_turn", None, None, None),
        ([SimpleNamespace(type="text", text="   ")], "text", "end_turn", None, None, None),
        (
            [],
            "no blocks",
            "refusal",
            SimpleNamespace(category="cyber"),
            "cyber",
            None,
        ),
        (
            [],
            "no blocks",
            "refusal",
            {"category": "bio", "explanation": "The request matches a safety rule."},
            "bio",
            "The request matches a safety rule.",
        ),
    ],
)
def test_anthropic_client_rejects_an_unreadable_reply_after_recording_usage(
    monkeypatch: pytest.MonkeyPatch,
    content: list[SimpleNamespace],
    block_type: str,
    stop_reason: str,
    stop_details: object | None,
    stop_details_category: str | None,
    stop_details_explanation: str | None,
) -> None:
    """Assert an unreadable model reply names its blocks after billed usage is retained.

    Args:
        monkeypatch: Pytest fixture for replacing the Anthropic SDK import.
        content: Response blocks with no readable text.
        block_type: Name expected in the client-error message.
        stop_reason: Provider reason expected in the client-error message.
        stop_details: Optional provider refusal details.
        stop_details_category: Optional refusal category expected in that message.
        stop_details_explanation: Optional refusal explanation expected in that message.
    """

    class FakeMessages:
        """Minimal messages API stand-in that returns an unreadable reply."""

        def create(self, **_kwargs: object) -> SimpleNamespace:
            """Return a billed reply without readable text."""

            return SimpleNamespace(
                content=content,
                stop_reason=stop_reason,
                stop_details=stop_details,
                usage=SimpleNamespace(input_tokens=123, output_tokens=5),
            )

    class FakeAnthropic:
        """Minimal Anthropic SDK stand-in exposing the unreadable response."""

        def __init__(self, api_key: str | None = None) -> None:
            """Store the supplied key and expose the fake messages API."""

            self.api_key = api_key
            self.messages = FakeMessages()

    monkeypatch.setattr(llm, "load_local_env", lambda: set())
    monkeypatch.setitem(sys.modules, "anthropic", SimpleNamespace(Anthropic=FakeAnthropic))
    client = AnthropicLLMClient(model="claude-example", api_key="test-key")

    with pytest.raises(RuntimeError) as raised:
        client.generate("judge this")

    message = str(raised.value)
    assert f"types: {block_type}" in message
    assert f"stop_reason: {stop_reason}" in message
    if stop_details_category is not None:
        assert f"stop_details.category: {stop_details_category}" in message
    if stop_details_explanation is not None:
        assert f"stop_details.explanation: {stop_details_explanation}" in message

    assert client.usage == LLMUsage(input_tokens=123, output_tokens=5)


def test_anthropic_client_accumulates_usage_for_every_successful_generation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert an eval retry records every model response in its total cost.

    Args:
        monkeypatch: Pytest fixture for the Anthropic SDK call.
    """

    responses = iter(
        [
            SimpleNamespace(
                content=[SimpleNamespace(type="text", text="first")],
                usage=SimpleNamespace(input_tokens=100, output_tokens=20),
            ),
            SimpleNamespace(
                content=[SimpleNamespace(type="text", text="second")],
                usage=SimpleNamespace(input_tokens=120, output_tokens=30),
            ),
        ]
    )

    class FakeMessages:
        """Minimal messages API stand-in with two model responses."""

        def create(self, **_kwargs: object) -> SimpleNamespace:
            """Return the next response in the simulated retry sequence."""

            return next(responses)

    class FakeAnthropic:
        """Minimal Anthropic SDK stand-in exposing the sequence of responses."""

        def __init__(self, api_key: str | None = None) -> None:
            self.api_key = api_key
            self.messages = FakeMessages()

    monkeypatch.setattr(llm, "load_local_env", lambda: set())
    monkeypatch.setitem(sys.modules, "anthropic", SimpleNamespace(Anthropic=FakeAnthropic))

    client = AnthropicLLMClient(model="claude-example", api_key="test-key")

    assert client.generate("first prompt") == "first"
    assert client.generate("retry prompt") == "second"
    assert client.usage == LLMUsage(input_tokens=220, output_tokens=50)


def test_anthropic_client_rejects_response_without_billed_token_usage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert live evals cannot publish a zero-cost result when usage is missing.

    Args:
        monkeypatch: Pytest fixture for the Anthropic SDK call.
    """

    class FakeMessages:
        """Minimal messages API stand-in that omits provider usage metadata."""

        def create(self, **_kwargs: object) -> SimpleNamespace:
            """Return a syntactically valid response without billed-token metadata."""

            return SimpleNamespace(content=[SimpleNamespace(type="text", text="answer")])

    class FakeAnthropic:
        """Minimal Anthropic SDK stand-in exposing the incomplete response."""

        def __init__(self, api_key: str | None = None) -> None:
            self.api_key = api_key
            self.messages = FakeMessages()

    monkeypatch.setattr(llm, "load_local_env", lambda: set())
    monkeypatch.setitem(sys.modules, "anthropic", SimpleNamespace(Anthropic=FakeAnthropic))

    client = AnthropicLLMClient(model="claude-example", api_key="test-key")

    with pytest.raises(LLMResponseError, match="input_tokens"):
        client.generate("answer this")
    with pytest.raises(RuntimeError, match="input_tokens"):
        _ = client.usage
