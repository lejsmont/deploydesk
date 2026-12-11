"""Build model clients and extract JSON object text from their replies.

The answerer, offline judge, standalone reviewer, and paid chunk-summary writer construct their
clients here. DeepSeek and Moonshot/Kimi accept OpenAI's request format, so
they use the openai builder with their own base URL rather than another builder.
Answer and judge callers share the same reply extraction rule.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Protocol, cast

import httpx

from deploydesk.config import (
    LLMSettings,
    LLMTimeoutSettings,
    configured_llm_api_key,
    configured_llm_timeouts,
    load_local_env,
)

# why: Provider stop and refusal codes are short; recheck real code lengths before raising this
# limit that keeps response text out of saved artifacts.
MAX_SAFE_PROVIDER_LABEL_CHARS = 64
# why: SDK extra_body overrides named arguments. Anthropic merges its output_config separately
# so extra settings can still supply effort while the adapter sets the reply format.
ANTHROPIC_ADAPTER_FIELDS = frozenset({"model", "max_tokens", "messages"})
# why: OpenAI-format endpoints name their reply cap. Only an endpoint that opts in reserves
# response_format, so other endpoints can still set it in extra_body.
OPENAI_ADAPTER_FIELDS = frozenset({"model", "messages"})


def extract_json_object(raw_response: str) -> str:
    """Extract JSON object text while ignoring surrounding text, including code fences.

    Args:
        raw_response: Complete text returned by a model client.

    Returns:
        Text from the first opening brace through the last closing brace.

    Raises:
        json.JSONDecodeError: If the reply lacks an opening or closing object brace.
    """

    stripped = raw_response.strip()
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise json.JSONDecodeError("no JSON object found", raw_response, 0)
    return stripped[start : end + 1]


@dataclass(frozen=True)
class LLMUsage:
    """Cumulative billed-token counts observed by one LLM client.

    Attributes:
        input_tokens: Provider-reported prompt tokens accepted by the model.
        output_tokens: Provider-reported completion tokens returned by the model.
    """

    input_tokens: int = 0
    output_tokens: int = 0


class LLMResponseError(RuntimeError):
    """An adapter-authored response error whose message is safe to save in an artifact."""


class LLMTruncationError(LLMResponseError):
    """The provider stopped at the reply limit; no partial answer is safe to return."""


class LLMClient(Protocol):
    """Minimal interface shared by model callers that need text and token accounting.

    Implementations accept a complete prompt, return raw response text, and
    retain cumulative provider token counts. The caller owns parsing and
    validation.
    """

    @property
    def usage(self) -> LLMUsage:
        """Return cumulative provider-reported billed tokens.

        Returns:
            Complete input and output totals for prior model calls.

        Raises:
            RuntimeError: If a reply omitted usage that this client cannot trust.
        """

        ...

    def generate(
        self, prompt: str, *, max_output_tokens: int | None = None,
        reply_schema: Mapping[str, object] | None = None,
    ) -> str:
        """Generate raw model output for a prompt.

        Args:
            prompt: Fully assembled prompt containing instructions and context.
            max_output_tokens: Reply limit for this call only; None keeps the client default.
            reply_schema: JSON schema to request from a compatible provider, or None.

        Returns:
            Raw model response text.

        Raises:
            LLMTruncationError: The provider stopped at its reply limit.
        """

        ...


class AnthropicLLMClient:
    """Anthropic Messages API adapter for production-style local runs.

    Args:
        model: Anthropic model identifier.
        api_key: Optional API key. Defaults to the configured live-answer key.
        base_url: Optional endpoint supplied for a compatible service.
        max_output_tokens: Reply limit sent to the provider.
        extra_params: Additional JSON request values sent in the SDK request body.
        timeouts: Optional shared network limits; otherwise read from the environment.
        require_finished_reply: Reject replies unless the provider reports a completed turn.
        reserve_reply_format: Keep extra settings from supplying the answer model's reply format.

    Raises:
        RuntimeError: If the required anthropic package is unavailable.
        ValueError: If extra parameters replace adapter fields or give invalid output_config
            while the reply format is reserved.

    Assumes:
        The runtime dependencies are installed and credentials are configured.
    """

    def __init__(
        self,
        model: str,
        api_key: str | None = None,
        # why: Existing answer runs use this reply room; remeasure the frozen eval set before
        # changing a direct adapter default that callers may still rely on.
        max_output_tokens: int = 700,
        base_url: str | None = None,
        extra_params: Mapping[str, object] | None = None,
        timeouts: LLMTimeoutSettings | None = None,
        require_finished_reply: bool = False,
        *,
        reserve_reply_format: bool = True,
    ) -> None:
        configured_extra_params = _configured_extra_params(
            extra_params,
            provider="Anthropic",
            adapter_fields=ANTHROPIC_ADAPTER_FIELDS,
        )
        if reserve_reply_format:
            _anthropic_output_config(configured_extra_params.get("output_config", {}))
        load_local_env()
        try:
            from anthropic import Anthropic, DefaultHttpxClient
        except ImportError as exc:
            raise RuntimeError(
                "anthropic is unavailable; reinstall the project dependencies to use AnthropicLLMClient"
            ) from exc

        client_kwargs: dict[str, object] = {"api_key": api_key or configured_llm_api_key()}
        if base_url is not None:
            client_kwargs["base_url"] = base_url
        self.timeouts = timeouts or configured_llm_timeouts()
        self.transport_attempts = 0
        client_kwargs.update(
            timeout=httpx.Timeout(self.timeouts.timeout_seconds, connect=self.timeouts.connect_seconds),
            max_retries=self.timeouts.max_retries,
            http_client=DefaultHttpxClient(event_hooks={"request": [self._record_transport_attempt]}),
        )
        self._model = model
        self._client = Anthropic(**cast(Any, client_kwargs))
        self._max_output_tokens = max_output_tokens
        self._extra_params = configured_extra_params
        self._input_tokens = 0
        self._output_tokens = 0
        self._usage_error: str | None = None
        self._require_finished_reply = require_finished_reply

    @property
    def max_output_tokens(self) -> int:
        """Return ordinary reply room so callers can check a proposed larger retry."""

        return self._max_output_tokens

    def _record_transport_attempt(self, request: httpx.Request) -> None:
        """Count HTTP sends, including SDK retries, without retaining request data."""

        self.transport_attempts += 1

    @property
    def usage(self) -> LLMUsage:
        """Return cumulative provider-reported token usage for this client.

        Returns:
            Token counts from successful model responses seen by this client.

        Raises:
            RuntimeError: If any response omitted or malformed its billed-token usage.

        Assumes:
            A provider error has no reliable billed-token usage to report.
        """

        if self._usage_error is not None:
            raise RuntimeError(self._usage_error)
        return LLMUsage(input_tokens=self._input_tokens, output_tokens=self._output_tokens)

    def generate(
        self, prompt: str, *, max_output_tokens: int | None = None,
        reply_schema: Mapping[str, object] | None = None,
    ) -> str:
        """Generate raw text from the configured Anthropic model.

        Args:
            prompt: Fully assembled prompt containing instructions and context.
            max_output_tokens: Reply room for this call only; None keeps the default.
            reply_schema: JSON schema sent with this request when supplied.

        Returns:
            Text content returned by the model.

        Raises:
            LLMTruncationError: The provider stopped at its reply limit, even with text.
            RuntimeError: If the provider call fails, returns no readable text, or
                omits valid input/output token usage. Also raised for an unfinished turn
                when require_finished_reply is enabled.
            ValueError: If extra output_config cannot be merged with a reply schema.
        """

        if self._usage_error is not None:
            raise RuntimeError(self._usage_error)
        extra_body = dict(self._extra_params)
        reply_options: dict[str, object] = {}
        if reply_schema is not None:
            # why: The SDK would replace the whole output_config if extra_body still had it.
            output_config = _anthropic_output_config(extra_body.pop("output_config", {}))
            reply_options["output_config"] = {
                **output_config,
                "format": {"type": "json_schema", "schema": dict(reply_schema)},
            }
        # why: Vendor settings have no shared SDK keyword list; extra_body preserves them as JSON.
        response = self._client.messages.create(
            model=self._model,
            max_tokens=self._max_output_tokens if max_output_tokens is None else max_output_tokens,
            messages=[{"role": "user", "content": prompt}],
            extra_body=cast(Any, extra_body or None),
            **cast(Any, reply_options),
        )
        self._record_usage(getattr(response, "usage", None))
        stop_reason = _safe_provider_label(getattr(response, "stop_reason", None))
        if stop_reason == "max_tokens":
            raise LLMTruncationError(f"Anthropic reply was cut off (stop_reason: {stop_reason})")
        # why: A reader test must not save a refusal or an unfinished turn as a completed reply.
        if self._require_finished_reply and stop_reason != "end_turn":
            raise LLMResponseError(f"Anthropic reply did not finish (stop_reason: {stop_reason})")
        response_content = getattr(response, "content", ())
        content = response_content if isinstance(response_content, list | tuple) else ()
        text_blocks: list[str] = []
        for block in content:
            if getattr(block, "type", None) != "text":
                continue
            text = getattr(block, "text", None)
            if isinstance(text, str):
                text_blocks.append(text)
        joined_text = "\n".join(text_blocks)
        if not joined_text.strip():
            # why: Provider block types can be free text, and this error is saved in request records.
            block_types = ", ".join(
                sorted({_safe_provider_label(getattr(block, "type", None)) or "unknown"
                        for block in content})
            ) or "no blocks"
            stop_details = getattr(response, "stop_details", None)
            if isinstance(stop_details, Mapping):
                category = stop_details.get("category")
            else:
                category = getattr(stop_details, "category", None)
            safe_category = _safe_provider_label(category)
            detail = f"; stop_details.category: {safe_category}" if safe_category is not None else ""
            raise LLMResponseError(
                "Anthropic response contained no readable text "
                f"(types: {block_types}; stop_reason: {stop_reason}{detail})"
            )
        return joined_text

    def _record_usage(self, usage: object) -> LLMUsage:
        """Add one billed Anthropic response to the cumulative client total."""

        try:
            response_usage = LLMUsage(
                input_tokens=_usage_token_count(usage, "input_tokens", provider="Anthropic"),
                output_tokens=_usage_token_count(usage, "output_tokens", provider="Anthropic"),
            )
        except LLMResponseError as exc:
            # why: A partial token total would understate a paid run after the graph catches the error.
            self._usage_error = str(exc)
            raise
        self._input_tokens += response_usage.input_tokens
        self._output_tokens += response_usage.output_tokens
        return response_usage


class OpenAILLMClient:
    """Chat-completions adapter for OpenAI and compatible model APIs.

    Args:
        model: Provider-specific model identifier.
        api_key: Optional API key. Defaults to the configured live-answer key.
        base_url: Optional endpoint for an OpenAI-compatible provider.
        max_output_tokens: Reply limit sent through ``output_token_parameter``.
        output_token_parameter: Provider request field that receives the reply limit.
        extra_params: Additional JSON request values sent in the SDK request body.
        timeouts: Optional shared network limits; otherwise read from the environment.
        send_reply_schema: Send the reply schema when the caller provides one.

    Raises:
        RuntimeError: If the required openai package is unavailable.
        ValueError: If the reply cap or extra parameters would replace adapter fields.

    Assumes:
        Compatible providers use the chat-completions request and usage fields.
        Their completion_tokens count already includes reasoning tokens.
    """

    def __init__(
        self,
        model: str,
        api_key: str | None = None,
        base_url: str | None = None,
        # why: Keep the direct adapter default aligned with existing answer callers until the
        # frozen eval set measures another reply limit.
        max_output_tokens: int = 700,
        extra_params: Mapping[str, object] | None = None,
        timeouts: LLMTimeoutSettings | None = None,
        *,
        output_token_parameter: str,
        send_reply_schema: bool = False,
    ) -> None:
        configured_output_token_parameter = output_token_parameter.strip()
        if not configured_output_token_parameter:
            raise ValueError("OpenAI output token parameter must not be blank")
        if configured_output_token_parameter in {"model", "messages"}:
            raise ValueError("OpenAI output token parameter must not replace model or messages")
        adapter_fields = OPENAI_ADAPTER_FIELDS | {configured_output_token_parameter}
        if send_reply_schema:
            if configured_output_token_parameter == "response_format":
                raise ValueError("OpenAI output token parameter must not replace response_format")
            adapter_fields |= {"response_format"}
        configured_extra_params = _configured_extra_params(
            extra_params,
            provider="OpenAI",
            adapter_fields=adapter_fields,
        )
        load_local_env()
        try:
            from openai import DefaultHttpxClient, OpenAI
        except ImportError as exc:
            raise RuntimeError(
                "openai is unavailable; reinstall the project dependencies to use OpenAILLMClient"
            ) from exc

        client_kwargs: dict[str, object] = {
            "api_key": api_key or configured_llm_api_key(provider="openai")
        }
        if base_url is not None:
            client_kwargs["base_url"] = base_url
        self.timeouts = timeouts or configured_llm_timeouts()
        self.transport_attempts = 0
        client_kwargs.update(
            timeout=httpx.Timeout(self.timeouts.timeout_seconds, connect=self.timeouts.connect_seconds),
            max_retries=self.timeouts.max_retries,
            http_client=DefaultHttpxClient(event_hooks={"request": [self._record_transport_attempt]}),
        )
        self._model = model
        self._client = OpenAI(**cast(Any, client_kwargs))
        self._max_output_tokens = max_output_tokens
        self._output_token_parameter = configured_output_token_parameter
        self._send_reply_schema = send_reply_schema
        self._extra_params = configured_extra_params
        self._input_tokens = 0
        self._output_tokens = 0
        self._usage_error: str | None = None

    @property
    def max_output_tokens(self) -> int:
        """Return ordinary reply room so callers can check a proposed larger retry."""

        return self._max_output_tokens

    def _record_transport_attempt(self, request: httpx.Request) -> None:
        """Count HTTP sends, including SDK retries, without retaining request data."""

        self.transport_attempts += 1

    @property
    def usage(self) -> LLMUsage:
        """Return cumulative provider-reported token usage for this client.

        Returns:
            Token counts from successful model responses seen by this client.

        Raises:
            RuntimeError: If any response omitted or malformed its billed-token usage.
        """

        if self._usage_error is not None:
            raise RuntimeError(self._usage_error)
        return LLMUsage(input_tokens=self._input_tokens, output_tokens=self._output_tokens)

    def generate(
        self, prompt: str, *, max_output_tokens: int | None = None,
        reply_schema: Mapping[str, object] | None = None,
    ) -> str:
        """Generate raw text from one OpenAI-format chat-completions request.

        Args:
            prompt: Fully assembled prompt containing instructions and context.
            max_output_tokens: Reply room for this call only; None keeps the default.
            reply_schema: JSON schema sent when this endpoint has opted in.

        Returns:
            Text content returned by the model.

        Raises:
            LLMTruncationError: The provider stopped at its reply limit, even with text.
            RuntimeError: If the provider call fails, returns no readable text, or
                omits valid input/output token usage.
        """

        if self._usage_error is not None:
            raise RuntimeError(self._usage_error)
        extra_body = dict(self._extra_params)
        extra_body[self._output_token_parameter] = (
            self._max_output_tokens if max_output_tokens is None else max_output_tokens
        )
        reply_options: dict[str, object] = {}
        if self._send_reply_schema and reply_schema is not None:
            reply_options["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "reply", "strict": True, "schema": dict(reply_schema)},
            }
        # why: Compatible endpoints name reply caps and reasoning settings differently, but the
        # SDK rejects those provider fields as Python keywords.
        response = self._client.chat.completions.create(
            model=self._model,
            messages=[{"role": "user", "content": prompt}],
            extra_body=cast(Any, extra_body),
            **cast(Any, reply_options),
        )
        self._record_usage(getattr(response, "usage", None))
        choices = getattr(response, "choices", ())
        choice = choices[0] if isinstance(choices, list | tuple) and choices else None
        finish_reason = _safe_provider_label(getattr(choice, "finish_reason", None))
        if finish_reason == "length":
            raise LLMTruncationError(f"OpenAI reply was cut off (finish_reason: {finish_reason})")
        message = getattr(choice, "message", None)
        content = getattr(message, "content", None)
        if isinstance(content, str) and content.strip():
            return content
        refusal = getattr(message, "refusal", None)
        # why: A refusal is provider response text, unlike the short finish code, so an artifact
        # must only reveal that it existed and never any part of its contents.
        detail = "; refusal: present" if refusal is not None else ""
        raise LLMResponseError(
            "OpenAI response contained no readable text "
            f"(finish_reason: {finish_reason}{detail})"
        )

    def _record_usage(self, usage: object) -> LLMUsage:
        """Add one billed OpenAI-format response to the cumulative client total."""

        try:
            response_usage = LLMUsage(
                input_tokens=_usage_token_count(usage, "prompt_tokens", provider="OpenAI"),
                # why: completion_tokens already includes any nested reasoning token count.
                output_tokens=_usage_token_count(usage, "completion_tokens", provider="OpenAI"),
            )
        except LLMResponseError as exc:
            # why: A partial total would make a paid comparison look cheaper than it was.
            self._usage_error = str(exc)
            raise
        self._input_tokens += response_usage.input_tokens
        self._output_tokens += response_usage.output_tokens
        return response_usage


ProviderBuilder = Callable[[LLMSettings], LLMClient]
_PROVIDER_BUILDERS: dict[str, ProviderBuilder] = {}


def register_provider(name: str, builder: ProviderBuilder) -> None:
    """Register one provider builder under its run-time configuration name.

    Args:
        name: Case-insensitive provider name read from the environment.
        builder: Function that turns settings into a client for that provider.

    Raises:
        ValueError: If the name is blank or has already been registered.
    """

    normalized_name = name.strip().lower()
    if not normalized_name:
        raise ValueError("LLM provider name must not be blank")
    if normalized_name in _PROVIDER_BUILDERS:
        raise ValueError(f"LLM provider is already registered: {normalized_name}")
    _PROVIDER_BUILDERS[normalized_name] = builder


def build_llm_client(settings: LLMSettings) -> LLMClient:
    """Build one configured client through the provider registry.

    Args:
        settings: Complete model-role configuration read at run time.

    Returns:
        The client returned by the selected provider builder.

    Raises:
        ValueError: If the selected provider is not registered.
    """

    provider_name = settings.provider.strip().lower()
    builder = _PROVIDER_BUILDERS.get(provider_name)
    if builder is None:
        registered = ", ".join(sorted(_PROVIDER_BUILDERS))
        raise ValueError(
            f"unknown LLM provider {settings.provider!r}; registered providers: {registered}"
        )
    return builder(settings)


def _build_anthropic_client(settings: LLMSettings) -> LLMClient:
    """Build an Anthropic adapter. Reserve the reply format for answer-model calls."""

    return AnthropicLLMClient(
        model=settings.model,
        api_key=settings.api_key,
        base_url=settings.base_url,
        max_output_tokens=settings.max_output_tokens,
        extra_params=settings.extra_params,
        reserve_reply_format=settings.role == "answerer",
    )


def _build_openai_client(settings: LLMSettings) -> LLMClient:
    """Build the OpenAI-format adapter with the endpoint's reply schema setting."""

    return OpenAILLMClient(
        model=settings.model,
        api_key=settings.api_key,
        base_url=settings.base_url,
        max_output_tokens=settings.max_output_tokens,
        output_token_parameter=_openai_output_token_parameter(settings),
        extra_params=settings.extra_params,
        send_reply_schema=settings.send_reply_schema,
    )


def _openai_output_token_parameter(settings: LLMSettings) -> str:
    """Return the configured cap field required by one OpenAI-format endpoint."""

    if settings.output_token_parameter is not None:
        return settings.output_token_parameter
    variable_name = {
        "answerer": "LLM_OUTPUT_TOKEN_PARAMETER",
        "summary": "LLM_OUTPUT_TOKEN_PARAMETER",
        "judge": "JUDGE_OUTPUT_TOKEN_PARAMETER",
        "reviewer": "REVIEWER_OUTPUT_TOKEN_PARAMETER",
    }[settings.role]
    raise ValueError(f"{variable_name} is required for the openai provider")


def _anthropic_output_config(value: object) -> dict[str, object]:
    """Read extra Anthropic output settings that can share a request with the reply format."""

    if not isinstance(value, dict):
        raise ValueError("Anthropic extra parameter output_config must be a JSON object")
    if "format" in value:
        raise ValueError("Anthropic extra parameters must not replace adapter fields: output_config.format")
    return value


def _configured_extra_params(
    extra_params: Mapping[str, object] | None,
    *,
    provider: str,
    adapter_fields: frozenset[str],
) -> dict[str, object]:
    """Copy provider JSON after rejecting fields that would replace the adapter request.

    Args:
        extra_params: Optional vendor-specific request values from configuration.
        provider: Provider name used in a setup error.
        adapter_fields: Request fields assembled from the model-client settings.

    Returns:
        A copy of the optional provider JSON safe to send through ``extra_body``.

    Raises:
        ValueError: If extra JSON tries to replace a field set by the adapter.
    """

    configured = dict(extra_params or {})
    conflicting_fields = sorted(set(configured).intersection(adapter_fields))
    if conflicting_fields:
        fields = ", ".join(conflicting_fields)
        raise ValueError(f"{provider} extra parameters must not replace adapter fields: {fields}")
    return configured


def _usage_token_count(usage: object, name: str, *, provider: str) -> int:
    """Return one nonnegative provider usage field or name the missing field safely."""

    value = getattr(usage, name, None)
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value
    raise LLMResponseError(f"{provider} response did not report a valid {name} token count")


def _safe_provider_label(value: object) -> str | None:
    """Return a short provider code without copying free-form response text into an artifact."""

    if not isinstance(value, str):
        return None
    label = value.strip()
    if not label:
        return None
    if len(label) > MAX_SAFE_PROVIDER_LABEL_CHARS:
        return "present"
    if all(character.isascii() and (character.isalnum() or character in "_-") for character in label):
        return label
    return "present"


register_provider("anthropic", _build_anthropic_client)
register_provider("openai", _build_openai_client)
