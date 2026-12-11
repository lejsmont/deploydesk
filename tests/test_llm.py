"""Tests for the one module that calls the model API."""

from __future__ import annotations

import inspect
import json
import sys
from collections.abc import Mapping
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from anthropic import DefaultHttpxClient as AnthropicHTTPClient
from openai import DefaultHttpxClient as OpenAIHTTPClient

import deploydesk.llm as llm
from deploydesk.answer import ANSWER_REPLY_SCHEMA
from deploydesk.config import LLMSettings
from deploydesk.llm import (
    AnthropicLLMClient,
    LLMResponseError,
    LLMUsage,
    OpenAILLMClient,
    build_llm_client,
    register_provider,
)


@pytest.mark.parametrize("name,message", [
    ("   ", "LLM provider name must not be blank"),
    ("ANTHROPIC", "LLM provider is already registered: anthropic"),
])
def test_provider_registration_refuses_blank_or_duplicate_names(name: str, message: str) -> None:
    """Refuse invalid registry names before invoking their builder."""

    builder = Mock()
    with pytest.raises(ValueError) as raised:
        register_provider(name, builder)
    assert str(raised.value) == message
    builder.assert_not_called()


def test_anthropic_blank_provider_labels_are_omitted(monkeypatch: pytest.MonkeyPatch) -> None:
    """Classify empty provider codes as absent in a saved response error."""

    sdk = Mock()
    sdk.messages.create.return_value = SimpleNamespace(
        content=[], stop_reason="   ", stop_details={"category": "   "},
        usage=SimpleNamespace(input_tokens=1, output_tokens=1),
    )
    import anthropic

    monkeypatch.setattr(anthropic, "Anthropic", Mock(return_value=sdk))
    client = AnthropicLLMClient(model="stand-in", api_key="test-key")
    with pytest.raises(LLMResponseError) as raised:
        client.generate("synthetic question")
    assert str(raised.value) == "Anthropic response contained no readable text (types: no blocks; stop_reason: None)"
    assert client.usage == LLMUsage(input_tokens=1, output_tokens=1)


def test_llm_response_error_remains_a_runtime_error() -> None:
    """Assert existing RuntimeError handlers still catch adapter response errors."""

    error = LLMResponseError("stop_reason: refusal")

    assert isinstance(error, RuntimeError)


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        ('{"status": "ok"}', '{"status": "ok"}'),
        ('```json\n{"status": "ok"}\n```', '{"status": "ok"}'),
        ('model preface {"status": "ok"} model suffix', '{"status": "ok"}'),
    ],
)
def test_extract_json_object_preserves_plain_and_fenced_replies(
    reply: str, expected: str,
) -> None:
    """Shared reply extraction keeps the same text for all three caller formats."""

    assert llm.extract_json_object(reply) == expected


def test_extract_json_object_rejects_reply_without_complete_object() -> None:
    """A reply without both braces raises the JSON error expected by callers."""

    with pytest.raises(json.JSONDecodeError, match="no JSON object found"):
        llm.extract_json_object("model preface {missing closing brace")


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

        def __init__(self, api_key: str | None = None, **_kwargs: object) -> None:
            captured["api_key"] = api_key

    def load_env_from_test() -> set[str]:
        monkeypatch.setenv("ANTHROPIC_API_KEY", "key-from-local-env")
        return {"ANTHROPIC_API_KEY"}

    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(llm, "load_local_env", load_env_from_test)
    monkeypatch.setitem(
        sys.modules,
        "anthropic",
        SimpleNamespace(Anthropic=FakeAnthropic, DefaultHttpxClient=AnthropicHTTPClient),
    )

    AnthropicLLMClient(model="claude-example")

    if captured["api_key"] != "key-from-local-env":
        pytest.fail("Anthropic client did not use the local API key.")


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

        def create(
            self,
            *,
            model: str,
            max_tokens: int,
            messages: list[dict[str, str]],
            extra_body: dict[str, object] | None = None,
        ) -> SimpleNamespace:
            """Capture request arguments and return a fake Anthropic response."""

            captured.update(
                {
                    "model": model,
                    "max_tokens": max_tokens,
                    "messages": messages,
                    "extra_body": extra_body,
                }
            )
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

        def __init__(self, api_key: str | None = None, **_kwargs: object) -> None:
            self.api_key = api_key
            self.messages = FakeMessages()

    monkeypatch.setattr(llm, "load_local_env", lambda: set())
    monkeypatch.setitem(
        sys.modules,
        "anthropic",
        SimpleNamespace(Anthropic=FakeAnthropic, DefaultHttpxClient=AnthropicHTTPClient),
    )

    client = AnthropicLLMClient(model="claude-example", api_key="test-key")

    assert client.generate("answer this") == "first\nsecond"
    assert captured["model"] == "claude-example"
    assert captured["max_tokens"] == 700
    assert captured["messages"] == [{"role": "user", "content": "answer this"}]
    assert captured["extra_body"] is None
    assert client.usage == LLMUsage(input_tokens=123, output_tokens=45)


def test_anthropic_client_sends_caller_extra_settings_in_the_request_body(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a caller can pass its own reply and thinking settings unchanged.

    Args:
        monkeypatch: Pytest fixture for replacing the Anthropic SDK import.
    """

    captured: dict[str, object] = {}

    class FakeMessages:
        """Minimal messages API stand-in that records one request."""

        def create(
            self,
            *,
            model: str,
            max_tokens: int,
            messages: list[dict[str, str]],
            extra_body: dict[str, object] | None = None,
        ) -> SimpleNamespace:
            """Record request arguments and return one billed text response."""

            captured.update(
                {
                    "model": model,
                    "max_tokens": max_tokens,
                    "messages": messages,
                    "extra_body": extra_body,
                }
            )
            return SimpleNamespace(
                content=[SimpleNamespace(type="text", text="judge response")],
                usage=SimpleNamespace(input_tokens=100, output_tokens=20),
            )

    class FakeAnthropic:
        """Minimal Anthropic SDK stand-in exposing the fake messages API."""

        def __init__(self, api_key: str | None = None, **_kwargs: object) -> None:
            """Store the supplied key and expose request capture."""

            self.api_key = api_key
            self.messages = FakeMessages()

    monkeypatch.setattr(llm, "load_local_env", lambda: set())
    monkeypatch.setitem(sys.modules, "anthropic", SimpleNamespace(Anthropic=FakeAnthropic, DefaultHttpxClient=AnthropicHTTPClient))
    client = AnthropicLLMClient(
        model="claude-judge-example",
        api_key="test-key",
        max_output_tokens=2000,
        extra_params={"thinking": {"type": "adaptive", "display": "summarized"}},
    )

    client.generate("judge this saved result")

    assert captured["max_tokens"] == 2000
    assert captured["extra_body"] == {
        "thinking": {"type": "adaptive", "display": "summarized"}
    }


@pytest.mark.parametrize(
    (
        "content",
        "block_type",
        "stop_reason",
        "stop_details",
        "stop_details_category",
        "hidden_stop_details_explanation",
    ),
    [
        ([SimpleNamespace(type="refusal")], "refusal", "end_turn", None, None, None),
        ([SimpleNamespace(type="text", text="")], "text", "end_turn", None, None, None),
        ([SimpleNamespace(type="text", text="   ")], "text", "end_turn", None, None, None),
        ([SimpleNamespace(type="private question@example.com")], "present", "end_turn",
         None, None, None),
        ([SimpleNamespace(type="x" * 100)], "present", "end_turn", None, None, None),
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
    hidden_stop_details_explanation: str | None,
) -> None:
    """Assert an unreadable model reply names its blocks after billed usage is retained.

    Args:
        monkeypatch: Pytest fixture for replacing the Anthropic SDK import.
        content: Response blocks with no readable text.
        block_type: Name expected in the client-error message.
        stop_reason: Provider reason expected in the client-error message.
        stop_details: Optional provider refusal details.
        stop_details_category: Optional refusal category expected in that message.
        hidden_stop_details_explanation: Optional provider text that must stay out of the message.
    """

    class FakeMessages:
        """Minimal messages API stand-in that returns an unreadable reply."""

        def create(
            self,
            *,
            model: str,
            max_tokens: int,
            messages: list[dict[str, str]],
            extra_body: dict[str, object] | None = None,
        ) -> SimpleNamespace:
            """Return a billed reply without readable text."""

            _ = model, max_tokens, messages, extra_body
            return SimpleNamespace(
                content=content,
                stop_reason=stop_reason,
                stop_details=stop_details,
                usage=SimpleNamespace(input_tokens=123, output_tokens=5),
            )

    class FakeAnthropic:
        """Minimal Anthropic SDK stand-in exposing the unreadable response."""

        def __init__(self, api_key: str | None = None, **_kwargs: object) -> None:
            """Store the supplied key and expose the fake messages API."""

            self.api_key = api_key
            self.messages = FakeMessages()

    monkeypatch.setattr(llm, "load_local_env", lambda: set())
    monkeypatch.setitem(sys.modules, "anthropic", SimpleNamespace(Anthropic=FakeAnthropic, DefaultHttpxClient=AnthropicHTTPClient))
    client = AnthropicLLMClient(model="claude-example", api_key="test-key")

    with pytest.raises(RuntimeError) as raised:
        client.generate("judge this")

    message = str(raised.value)
    assert f"types: {block_type}" in message
    assert "private question@example.com" not in message
    assert "x" * 100 not in message
    assert f"stop_reason: {stop_reason}" in message
    if stop_details_category is not None:
        assert f"stop_details.category: {stop_details_category}" in message
    if hidden_stop_details_explanation is not None:
        assert hidden_stop_details_explanation not in message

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

        def create(
            self,
            *,
            model: str,
            max_tokens: int,
            messages: list[dict[str, str]],
            extra_body: dict[str, object] | None = None,
        ) -> SimpleNamespace:
            """Return the next response in the simulated retry sequence."""

            _ = model, max_tokens, messages, extra_body
            return next(responses)

    class FakeAnthropic:
        """Minimal Anthropic SDK stand-in exposing the sequence of responses."""

        def __init__(self, api_key: str | None = None, **_kwargs: object) -> None:
            self.api_key = api_key
            self.messages = FakeMessages()

    monkeypatch.setattr(llm, "load_local_env", lambda: set())
    monkeypatch.setitem(sys.modules, "anthropic", SimpleNamespace(Anthropic=FakeAnthropic, DefaultHttpxClient=AnthropicHTTPClient))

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

        def create(
            self,
            *,
            model: str,
            max_tokens: int,
            messages: list[dict[str, str]],
            extra_body: dict[str, object] | None = None,
        ) -> SimpleNamespace:
            """Return a syntactically valid response without billed-token metadata."""

            _ = model, max_tokens, messages, extra_body
            return SimpleNamespace(content=[SimpleNamespace(type="text", text="answer")])

    class FakeAnthropic:
        """Minimal Anthropic SDK stand-in exposing the incomplete response."""

        def __init__(self, api_key: str | None = None, **_kwargs: object) -> None:
            self.api_key = api_key
            self.messages = FakeMessages()

    monkeypatch.setattr(llm, "load_local_env", lambda: set())
    monkeypatch.setitem(sys.modules, "anthropic", SimpleNamespace(Anthropic=FakeAnthropic, DefaultHttpxClient=AnthropicHTTPClient))

    client = AnthropicLLMClient(model="claude-example", api_key="test-key")

    with pytest.raises(LLMResponseError, match="input_tokens"):
        client.generate("answer this")
    with pytest.raises(RuntimeError, match="input_tokens"):
        _ = client.usage


def test_openai_client_returns_text_and_counts_completion_tokens_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert OpenAI-format usage keeps reasoning inside the completion total.

    Args:
        monkeypatch: Pytest fixture for replacing the OpenAI SDK import.
    """

    captured: dict[str, object] = {}

    class FakeCompletions:
        """Minimal completion API stand-in that captures a request."""

        def create(
            self,
            *,
            model: str,
            messages: list[dict[str, str]],
            extra_body: dict[str, object] | None = None,
        ) -> SimpleNamespace:
            """Return a billed text reply with a nested reasoning count."""

            captured.update(
                {
                    "model": model,
                    "messages": messages,
                    "extra_body": extra_body,
                }
            )
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        finish_reason="stop",
                        message=SimpleNamespace(content="openai reply", refusal=None),
                    )
                ],
                usage=SimpleNamespace(
                    prompt_tokens=120,
                    completion_tokens=45,
                    completion_tokens_details=SimpleNamespace(reasoning_tokens=30),
                ),
            )

    class FakeOpenAI:
        """Minimal SDK stand-in exposing a chat-completions client."""

        def __init__(self, *, api_key: str, base_url: str | None = None, **_kwargs: object) -> None:
            """Capture the configured credentials and endpoint."""

            captured["api_key"] = api_key
            captured["base_url"] = base_url
            self.chat = SimpleNamespace(completions=FakeCompletions())

    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(OpenAI=FakeOpenAI, DefaultHttpxClient=OpenAIHTTPClient))
    client = OpenAILLMClient(
        model="openai-example",
        api_key="test-key",
        base_url="https://vendor.example/v1",
        max_output_tokens=321,
        output_token_parameter="max_completion_tokens",
        extra_params={"reasoning_effort": "high", "vendor_setting": {"enabled": True}},
    )

    assert client.generate("answer this") == "openai reply"
    assert captured["api_key"] == "test-key"
    assert captured["base_url"] == "https://vendor.example/v1"
    assert captured["model"] == "openai-example"
    assert captured["messages"] == [{"role": "user", "content": "answer this"}]
    assert captured["extra_body"] == {
        "max_completion_tokens": 321,
        "reasoning_effort": "high",
        "vendor_setting": {"enabled": True},
    }
    # why: OpenAI-format completion_tokens already includes reasoning_tokens.
    assert client.usage == LLMUsage(input_tokens=120, output_tokens=45)


def test_openai_client_uses_the_configured_output_cap_field(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a compatible endpoint can use a different field for the same reply cap.

    Args:
        monkeypatch: Pytest fixture for replacing the OpenAI SDK import.
    """

    captured: dict[str, object] = {}

    class FakeCompletions:
        """Minimal completion resource that records a compatible request."""

        def create(
            self,
            *,
            model: str,
            messages: list[dict[str, str]],
            extra_body: dict[str, object] | None = None,
        ) -> SimpleNamespace:
            """Save the request and return one normal billed response."""

            captured.update(
                {
                    "model": model,
                    "messages": messages,
                    "extra_body": extra_body,
                }
            )
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        finish_reason="stop",
                        message=SimpleNamespace(content="compatible reply", refusal=None),
                    )
                ],
                usage=SimpleNamespace(prompt_tokens=20, completion_tokens=4),
            )

    class FakeOpenAI:
        """Minimal SDK stand-in exposing the compatible completion resource."""

        def __init__(self, **_kwargs: object) -> None:
            """Expose the fake chat completion API."""

            self.chat = SimpleNamespace(completions=FakeCompletions())

    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(OpenAI=FakeOpenAI, DefaultHttpxClient=OpenAIHTTPClient))
    client = OpenAILLMClient(
        model="compatible-model",
        api_key="test-key",
        max_output_tokens=321,
        output_token_parameter="max_tokens",
    )

    assert client.generate("answer this") == "compatible reply"
    assert captured["extra_body"] == {"max_tokens": 321}


def test_openai_client_rejects_missing_usage_and_unreadable_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert OpenAI-format replies cannot hide unpriced or refused responses.

    Args:
        monkeypatch: Pytest fixture for replacing the OpenAI SDK import.
    """

    responses = iter(
        [
            SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        finish_reason="content_filter",
                        message=SimpleNamespace(content=None, refusal="safety"),
                    )
                ],
                usage=SimpleNamespace(prompt_tokens=20, completion_tokens=4),
            ),
            SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        finish_reason="stop",
                        message=SimpleNamespace(content="would be valid", refusal=None),
                    )
                ],
                usage=SimpleNamespace(prompt_tokens=20),
            ),
        ]
    )

    class FakeCompletions:
        """Minimal completion API stand-in with two invalid replies."""

        def create(
            self,
            *,
            model: str,
            messages: list[dict[str, str]],
            extra_body: dict[str, object] | None = None,
        ) -> SimpleNamespace:
            """Return the next invalid provider response."""

            _ = model, messages, extra_body
            return next(responses)

    class FakeOpenAI:
        """Minimal SDK stand-in exposing fake chat completions."""

        def __init__(self, **_kwargs: object) -> None:
            """Expose the one fake completion resource."""

            self.chat = SimpleNamespace(completions=FakeCompletions())

    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(OpenAI=FakeOpenAI, DefaultHttpxClient=OpenAIHTTPClient))
    refusal_client = OpenAILLMClient(
        model="openai-example",
        api_key="test-key",
        output_token_parameter="max_completion_tokens",
    )

    with pytest.raises(LLMResponseError, match="finish_reason: content_filter") as raised:
        refusal_client.generate("judge this")

    assert "refusal: present" in str(raised.value)
    assert "safety" not in str(raised.value)
    assert refusal_client.usage == LLMUsage(input_tokens=20, output_tokens=4)

    missing_usage_client = OpenAILLMClient(
        model="openai-example",
        api_key="test-key",
        output_token_parameter="max_completion_tokens",
    )
    with pytest.raises(LLMResponseError, match="completion_tokens"):
        missing_usage_client.generate("judge this")
    with pytest.raises(RuntimeError, match="completion_tokens"):
        _ = missing_usage_client.usage


@pytest.mark.parametrize(
    "refusal",
    (
        "The stored question said: refund customer account 123.",
        "account123",
    ),
)
def test_openai_client_does_not_copy_a_free_form_refusal_into_its_error(
    monkeypatch: pytest.MonkeyPatch,
    refusal: str,
) -> None:
    """Assert an adapter error keeps only a refusal marker, not provider response text.

    Args:
        monkeypatch: Pytest fixture for replacing the OpenAI SDK import.
        refusal: Prose or one-token provider refusal that must not reach an artifact.
    """

    class FakeCompletions:
        """Minimal completion resource with one free-form refusal string."""

        def create(
            self,
            *,
            model: str,
            messages: list[dict[str, str]],
            extra_body: dict[str, object] | None = None,
        ) -> SimpleNamespace:
            """Return a billed reply whose refusal text must not reach an artifact."""

            _ = model, messages, extra_body
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        finish_reason="content_filter",
                        message=SimpleNamespace(
                            content=None,
                            refusal=refusal,
                        ),
                    )
                ],
                usage=SimpleNamespace(prompt_tokens=20, completion_tokens=4),
            )

    class FakeOpenAI:
        """Minimal SDK stand-in exposing the refusal response."""

        def __init__(self, **_kwargs: object) -> None:
            """Expose the fake chat-completions resource."""

            self.chat = SimpleNamespace(completions=FakeCompletions())

    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(OpenAI=FakeOpenAI, DefaultHttpxClient=OpenAIHTTPClient))
    client = OpenAILLMClient(
        model="openai-example",
        api_key="test-key",
        output_token_parameter="max_completion_tokens",
    )

    with pytest.raises(LLMResponseError) as raised:
        client.generate("judge this")

    assert "finish_reason: content_filter" in str(raised.value)
    assert "refusal: present" in str(raised.value)
    assert refusal not in str(raised.value)


def test_provider_builders_pass_configured_request_settings_without_adding_defaults(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert each builder sends only configured request settings in ``extra_body``.

    Args:
        monkeypatch: Pytest fixture for replacing both provider SDK imports.
    """

    anthropic_requests: list[dict[str, object]] = []
    openai_requests: list[dict[str, object]] = []

    class FakeMessages:
        """Minimal Anthropic messages resource that records one request."""

        def create(
            self,
            *,
            model: str,
            max_tokens: int,
            messages: list[dict[str, str]],
            extra_body: dict[str, object] | None = None,
        ) -> SimpleNamespace:
            """Return one valid billed reply after storing the request."""

            anthropic_requests.append(
                {
                    "model": model,
                    "max_tokens": max_tokens,
                    "messages": messages,
                    "extra_body": extra_body,
                }
            )
            return SimpleNamespace(
                content=[SimpleNamespace(type="text", text="anthropic reply")],
                usage=SimpleNamespace(input_tokens=10, output_tokens=2),
            )

    class FakeAnthropic:
        """Minimal Anthropic SDK stand-in."""

        def __init__(self, **_kwargs: object) -> None:
            """Expose the fake messages resource."""

            self.messages = FakeMessages()

    class FakeCompletions:
        """Minimal OpenAI-format completion resource that records one request."""

        def create(
            self,
            *,
            model: str,
            messages: list[dict[str, str]],
            extra_body: dict[str, object] | None = None,
        ) -> SimpleNamespace:
            """Return one valid billed reply after storing the request."""

            openai_requests.append(
                {
                    "model": model,
                    "messages": messages,
                    "extra_body": extra_body,
                }
            )
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        finish_reason="stop",
                        message=SimpleNamespace(content="openai reply", refusal=None),
                    )
                ],
                usage=SimpleNamespace(prompt_tokens=10, completion_tokens=2),
            )

    class FakeOpenAI:
        """Minimal OpenAI SDK stand-in."""

        def __init__(self, **_kwargs: object) -> None:
            """Expose the fake chat completion resource."""

            self.chat = SimpleNamespace(completions=FakeCompletions())

    monkeypatch.setattr(llm, "load_local_env", lambda: set())
    monkeypatch.setitem(sys.modules, "anthropic", SimpleNamespace(Anthropic=FakeAnthropic, DefaultHttpxClient=AnthropicHTTPClient))
    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(OpenAI=FakeOpenAI, DefaultHttpxClient=OpenAIHTTPClient))

    anthropic_client = build_llm_client(
        LLMSettings(
            provider="anthropic",
            model="anthropic-example",
            api_key="anthropic-key",
            base_url=None,
            max_output_tokens=700,
            extra_params={
                "thinking": {"type": "adaptive", "display": "summarized"},
                "vendor_setting": {"kept": "as-is"},
            },
        )
    )
    openai_client = build_llm_client(
        LLMSettings(
            provider="openai",
            model="openai-example",
            api_key="openai-key",
            base_url=None,
            max_output_tokens=700,
            extra_params={"reasoning_effort": "high", "vendor_setting": {"kept": "as-is"}},
            output_token_parameter="max_completion_tokens",
        )
    )
    anthropic_judge_client = build_llm_client(
        LLMSettings(
            provider="anthropic",
            model="anthropic-judge-example",
            api_key="anthropic-judge-key",
            base_url=None,
            max_output_tokens=2_000,
            extra_params={},
            role="judge",
        )
    )
    anthropic_answerer_without_settings = build_llm_client(
        LLMSettings(
            provider="anthropic",
            model="anthropic-answerer-without-settings",
            api_key="anthropic-answerer-key",
            base_url=None,
            max_output_tokens=700,
            extra_params={},
        )
    )
    openai_client_without_settings = build_llm_client(
        LLMSettings(
            provider="openai",
            model="openai-without-settings",
            api_key="openai-without-settings-key",
            base_url=None,
            max_output_tokens=700,
            extra_params={},
            output_token_parameter="max_completion_tokens",
        )
    )

    assert anthropic_client.generate("one") == "anthropic reply"
    assert openai_client.generate("two") == "openai reply"
    assert anthropic_judge_client.generate("three") == "anthropic reply"
    assert anthropic_answerer_without_settings.generate("four") == "anthropic reply"
    assert openai_client_without_settings.generate("five") == "openai reply"
    assert anthropic_client.usage == LLMUsage(input_tokens=10, output_tokens=2)
    assert openai_client.usage == LLMUsage(input_tokens=10, output_tokens=2)
    assert anthropic_requests[0]["extra_body"] == {
        "thinking": {"type": "adaptive", "display": "summarized"},
        "vendor_setting": {"kept": "as-is"},
    }
    assert anthropic_requests[1]["extra_body"] is None
    assert anthropic_requests[2]["extra_body"] is None
    assert openai_requests[0]["extra_body"] == {
        "max_completion_tokens": 700,
        "reasoning_effort": "high",
        "vendor_setting": {"kept": "as-is"},
    }
    assert openai_requests[1]["extra_body"] == {"max_completion_tokens": 700}


def test_installed_model_sdks_accept_the_adapter_request_keywords() -> None:
    """Assert SDK upgrades cannot silently reject the adapter's named request fields."""

    from anthropic.resources.messages.messages import Messages
    from openai.resources.chat.completions.completions import Completions

    assert {"model", "max_tokens", "messages", "extra_body", "output_config"} <= set(
        inspect.signature(Messages.create).parameters
    )
    assert {"model", "messages", "extra_body", "response_format"} <= set(
        inspect.signature(Completions.create).parameters
    )


@pytest.mark.parametrize("extra_output_config", [None, {"effort": "low"}])
def test_anthropic_sends_reply_schema_and_keeps_caller_output_settings(
    monkeypatch: pytest.MonkeyPatch, extra_output_config: dict[str, object] | None,
) -> None:
    """Merge the format with any effort setting and leave later calls without a schema alone."""

    sdk = Mock()
    sdk.messages.create.return_value = SimpleNamespace(
        content=[SimpleNamespace(type="text", text="Reply")],
        usage=SimpleNamespace(input_tokens=2, output_tokens=1),
    )
    monkeypatch.setattr("anthropic.Anthropic", Mock(return_value=sdk))
    extra_params = {} if extra_output_config is None else {"output_config": extra_output_config}
    client = AnthropicLLMClient("test-model", api_key="test-key", extra_params=extra_params)

    assert client.generate("With schema", reply_schema=ANSWER_REPLY_SCHEMA) == "Reply"
    assert client.generate("Without schema") == "Reply"

    constrained, plain = [request.kwargs for request in sdk.messages.create.call_args_list]
    assert constrained["output_config"] == {
        **(extra_output_config or {}),
        "format": {"type": "json_schema", "schema": ANSWER_REPLY_SCHEMA},
    }
    assert "output_config" not in (constrained["extra_body"] or {})
    assert "output_config" not in plain
    assert plain["extra_body"] == (None if extra_output_config is None else {"output_config": {"effort": "low"}})


@pytest.mark.parametrize(("value", "message"), [
    ({"format": {"type": "json_schema", "schema": {}}}, r"output_config\.format"),
    ("low", "output_config must be a JSON object"),
])
def test_anthropic_rejects_invalid_extra_output_config_before_building_sdk(
    monkeypatch: pytest.MonkeyPatch, value: object, message: str,
) -> None:
    """Refuse an extra format or a value that cannot be merged as a JSON object."""

    sdk = Mock()
    monkeypatch.setattr("anthropic.Anthropic", sdk)
    with pytest.raises(ValueError, match=message):
        AnthropicLLMClient("test-model", api_key="test-key", extra_params={"output_config": value})
    sdk.assert_not_called()


@pytest.mark.parametrize("role", ["judge", "reviewer", "proposer", "summary"])
def test_anthropic_other_model_roles_keep_their_configured_reply_format(
    monkeypatch: pytest.MonkeyPatch, role: str,
) -> None:
    """Forward the role's existing format when the call supplies no answer schema."""

    sdk = Mock()
    sdk.messages.create.return_value = SimpleNamespace(
        content=[SimpleNamespace(type="text", text="Reply")],
        usage=SimpleNamespace(input_tokens=2, output_tokens=1),
    )
    monkeypatch.setattr("anthropic.Anthropic", Mock(return_value=sdk))
    extra_params = {"output_config": {"format": {"type": "json_schema", "schema": {"type": "string"}}}}
    client = build_llm_client(LLMSettings("anthropic", "test-model", "test-key", None, 700,
                                          extra_params, role=role))

    assert client.generate("Question") == "Reply"
    assert "output_config" not in sdk.messages.create.call_args.kwargs
    assert sdk.messages.create.call_args.kwargs["extra_body"] == extra_params


@pytest.mark.parametrize("send_reply_schema", [False, True])
def test_openai_sends_the_reply_schema_only_when_enabled_and_supplied(
    monkeypatch: pytest.MonkeyPatch, send_reply_schema: bool,
) -> None:
    """Request a strict JSON schema only for an endpoint that opts in and a call that supplies it."""

    sdk = Mock()
    sdk.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content="Reply"))],
        usage=SimpleNamespace(prompt_tokens=2, completion_tokens=1),
    )
    monkeypatch.setattr("openai.OpenAI", Mock(return_value=sdk))
    client = OpenAILLMClient("test-model", api_key="test-key", output_token_parameter="max_tokens",
                             send_reply_schema=send_reply_schema)

    assert client.generate("With schema", reply_schema=ANSWER_REPLY_SCHEMA) == "Reply"
    assert client.generate("Without schema") == "Reply"

    first, plain = [request.kwargs for request in sdk.chat.completions.create.call_args_list]
    if send_reply_schema:
        assert first["response_format"] == {
            "type": "json_schema",
            "json_schema": {"name": "reply", "strict": True, "schema": ANSWER_REPLY_SCHEMA},
        }
    else:
        assert "response_format" not in first
    assert "response_format" not in plain
    assert first["extra_body"] == plain["extra_body"] == {"max_tokens": 700}


def test_openai_extra_response_format_is_allowed_only_without_opt_in(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reserve response_format for the schema only on an endpoint that opts in."""

    sdk = Mock()
    sdk.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content="Reply"))],
        usage=SimpleNamespace(prompt_tokens=2, completion_tokens=1),
    )
    builder = Mock(return_value=sdk)
    monkeypatch.setattr("openai.OpenAI", builder)
    extra_params = {"response_format": {"type": "json_object"}}
    with pytest.raises(ValueError, match="adapter fields: response_format"):
        OpenAILLMClient("test-model", api_key="test-key", output_token_parameter="max_tokens",
                        extra_params=extra_params, send_reply_schema=True)
    builder.assert_not_called()

    client = OpenAILLMClient("test-model", api_key="test-key", output_token_parameter="max_tokens",
                             extra_params=extra_params)
    client.generate("Question", reply_schema=ANSWER_REPLY_SCHEMA)
    assert sdk.chat.completions.create.call_args.kwargs["extra_body"] == {**extra_params, "max_tokens": 700}


def test_openai_rejects_a_reply_cap_field_that_would_replace_the_schema() -> None:
    """Keep the reply cap from replacing the requested schema through extra_body."""

    with pytest.raises(ValueError, match="output token parameter must not replace response_format"):
        OpenAILLMClient("test-model", api_key="test-key", output_token_parameter="response_format",
                        send_reply_schema=True)


@pytest.mark.parametrize(
    ("settings", "field"),
    [
        pytest.param(
            LLMSettings(
                provider="anthropic",
                model="anthropic-model",
                api_key="test-key",
                base_url=None,
                max_output_tokens=700,
                extra_params={"model": "other-model"},
            ),
            "model",
            id="anthropic-model",
        ),
        pytest.param(
            LLMSettings(
                provider="anthropic",
                model="anthropic-model",
                api_key="test-key",
                base_url=None,
                max_output_tokens=700,
                extra_params={"messages": []},
            ),
            "messages",
            id="anthropic-messages",
        ),
        pytest.param(
            LLMSettings(
                provider="anthropic",
                model="anthropic-model",
                api_key="test-key",
                base_url=None,
                max_output_tokens=700,
                extra_params={"max_tokens": 1},
            ),
            "max_tokens",
            id="anthropic-reply-cap",
        ),
        pytest.param(
            LLMSettings(
                provider="openai",
                model="openai-model",
                api_key="test-key",
                base_url=None,
                max_output_tokens=700,
                extra_params={"model": "other-model"},
                output_token_parameter="max_completion_tokens",
            ),
            "model",
            id="openai-model",
        ),
        pytest.param(
            LLMSettings(
                provider="openai",
                model="openai-model",
                api_key="test-key",
                base_url=None,
                max_output_tokens=700,
                extra_params={"messages": []},
                output_token_parameter="max_completion_tokens",
            ),
            "messages",
            id="openai-messages",
        ),
        pytest.param(
            LLMSettings(
                provider="openai",
                model="openai-model",
                api_key="test-key",
                base_url=None,
                max_output_tokens=700,
                extra_params={"max_tokens": 1},
                output_token_parameter="max_tokens",
            ),
            "max_tokens",
            id="openai-reply-cap",
        ),
    ],
)
def test_provider_builders_reject_extra_fields_that_would_replace_adapter_settings(
    monkeypatch: pytest.MonkeyPatch,
    settings: LLMSettings,
    field: str,
) -> None:
    """Assert extra JSON cannot replace model-client settings before an SDK starts.

    Args:
        monkeypatch: Pytest fixture that makes premature SDK setup visible.
        settings: Provider settings containing one adapter-owned extra field.
        field: Adapter field expected in the setup error.
    """

    def unexpected_env_load() -> set[str]:
        """Fail if invalid extra JSON reaches any SDK setup work."""

        raise AssertionError("adapter-owned extra fields must stop before SDK setup")

    monkeypatch.setattr(llm, "load_local_env", unexpected_env_load)

    with pytest.raises(ValueError, match=f"adapter fields: {field}"):
        build_llm_client(settings)


def test_openai_builder_requires_an_environment_selected_output_cap_field() -> None:
    """Assert a compatible provider stops before its SDK starts without a cap field."""

    settings = LLMSettings(
        provider="openai",
        model="compatible-model",
        api_key="test-key",
        base_url="https://provider.example/v1",
        max_output_tokens=700,
        extra_params={},
    )

    with pytest.raises(ValueError, match="LLM_OUTPUT_TOKEN_PARAMETER"):
        build_llm_client(settings)


@pytest.mark.parametrize("output_token_parameter", ("", "model", "messages"))
def test_openai_client_rejects_an_output_cap_field_that_replaces_required_request_data(
    monkeypatch: pytest.MonkeyPatch,
    output_token_parameter: str,
) -> None:
    """Assert invalid reply-cap field names stop before an SDK client is built.

    Args:
        monkeypatch: Pytest fixture that makes premature dotenv loading visible.
        output_token_parameter: Blank or required request field chosen in invalid config.
    """

    def unexpected_env_load() -> set[str]:
        """Fail if invalid local config reaches any SDK setup work."""

        raise AssertionError("invalid reply-cap field must stop before SDK setup")

    monkeypatch.setattr(llm, "load_local_env", unexpected_env_load)

    with pytest.raises(ValueError, match="OpenAI output token parameter"):
        OpenAILLMClient(
            model="compatible-model",
            api_key="test-key",
            output_token_parameter=output_token_parameter,
        )


def test_registered_provider_builds_without_a_call_site_change(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a registry entry can supply a client without changing product modules."""

    received: list[LLMSettings] = []
    monkeypatch.setattr(llm, "_PROVIDER_BUILDERS", dict(llm._PROVIDER_BUILDERS))

    class FakeClient:
        """Minimal client returned by a test-only registered provider."""

        @property
        def usage(self) -> LLMUsage:
            """Return zero usage for the local test client."""

            return LLMUsage()

        def generate(
            self, _prompt: str, *, max_output_tokens: int | None = None,
            reply_schema: Mapping[str, object] | None = None,
        ) -> str:
            """Return a fixed answer without a network call."""

            return "test provider reply"

    def build_fake(settings: LLMSettings) -> FakeClient:
        """Record supplied settings and return the local test client."""

        received.append(settings)
        return FakeClient()

    register_provider("test-provider", build_fake)
    settings = LLMSettings(
        provider="test-provider",
        model="test-model",
        api_key="test-key",
        base_url="https://provider.example/v1",
        max_output_tokens=700,
        extra_params={"unlisted_setting": "kept"},
    )

    client = build_llm_client(settings)

    assert client.generate("question") == "test provider reply"
    assert received == [settings]


def test_unknown_provider_stops_before_any_provider_client_is_built(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a typo names the registered providers instead of silently choosing one.

    Args:
        monkeypatch: Pytest fixture that makes an accidental SDK construction visible.
    """

    class UnexpectedAnthropic:
        """SDK stand-in that proves no provider builder was selected."""

        def __init__(self, **_kwargs: object) -> None:
            """Fail when an unknown provider reaches an SDK constructor."""

            raise AssertionError("a provider client must not be built")

    monkeypatch.setitem(sys.modules, "anthropic", SimpleNamespace(Anthropic=UnexpectedAnthropic, DefaultHttpxClient=AnthropicHTTPClient))
    settings = LLMSettings(
        provider="unknown-provider",
        model="test-model",
        api_key="test-key",
        base_url=None,
        max_output_tokens=700,
        extra_params={},
    )

    with pytest.raises(ValueError, match="registered providers: anthropic, openai"):
        build_llm_client(settings)
