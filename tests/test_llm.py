"""Tests for the one module that calls the model API."""

from __future__ import annotations

import sys
from types import SimpleNamespace

import pytest

import deploydesk.llm as llm
from deploydesk.llm import AnthropicLLMClient, LLMUsage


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
    assert client.usage == LLMUsage(input_tokens=123, output_tokens=45)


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

    with pytest.raises(RuntimeError, match="input_tokens"):
        client.generate("answer this")
    with pytest.raises(RuntimeError, match="input_tokens"):
        _ = client.usage
