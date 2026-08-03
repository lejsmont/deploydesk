"""The one place the product calls a model API.

Every model call for the answerer goes through this module, so tests can replace it with
a stand-in and production code has a single integration point to audit.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol, cast

from deploydesk.config import configured_llm_api_key, load_local_env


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


class LLMClient(Protocol):
    """Minimal interface required by the grounded answerer.

    Implementations accept a complete prompt and return the raw model response
    text. The caller owns parsing and validation.
    """

    def generate(self, prompt: str) -> str:
        """Generate raw model output for a prompt.

        Args:
            prompt: Fully assembled prompt containing instructions and context.

        Returns:
            Raw model response text.
        """

        ...


class AnthropicLLMClient:
    """Anthropic Messages API adapter for production-style local runs.

    Args:
        model: Anthropic model identifier.
        api_key: Optional API key. Defaults to the configured Anthropic API key
            from ``LLM_API_KEY`` or legacy ``ANTHROPIC_API_KEY``.
        max_output_tokens: Reply limit; the 700-token default fits answer JSON and citations.
        thinking: Optional Anthropic thinking setting sent with the request when supplied.

    Raises:
        RuntimeError: If the required ``anthropic`` package is unavailable.

    Assumes:
        The runtime dependencies are installed and credentials are configured.
    """

    def __init__(
        self,
        model: str,
        api_key: str | None = None,
        # why: Ring 1 answers are compact JSON over small retrieved context; 700 leaves room
        # for citations without inviting long prose.
        max_output_tokens: int = 700,
        thinking: Mapping[str, object] | None = None,
    ) -> None:
        load_local_env()
        try:
            from anthropic import Anthropic
        except ImportError as exc:
            raise RuntimeError(
                "anthropic is unavailable; reinstall the project dependencies to use AnthropicLLMClient"
            ) from exc

        self._model = model
        self._client = Anthropic(api_key=api_key or configured_llm_api_key())
        self._max_output_tokens = max_output_tokens
        self._thinking = thinking
        self._input_tokens = 0
        self._output_tokens = 0
        self._usage_error: str | None = None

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

    def generate(self, prompt: str) -> str:
        """Generate raw text from the configured Anthropic model.

        Args:
            prompt: Fully assembled prompt containing instructions and context.

        Returns:
            Text content returned by the model.

        Raises:
            RuntimeError: If the provider call fails, returns no readable text, or
                omits valid input/output token usage.
        """

        if self._usage_error is not None:
            raise RuntimeError(self._usage_error)
        request: dict[str, object] = {
            "model": self._model,
            "max_tokens": self._max_output_tokens,
            "messages": [{"role": "user", "content": prompt}],
        }
        if self._thinking is not None:
            request["thinking"] = self._thinking
        # why: Callers hold vendor-specific settings, while the Anthropic SDK accepts a
        # narrower TypedDict than the adapter's portable mapping contract.
        response = self._client.messages.create(**cast(Any, request))
        usage = getattr(response, "usage", None)
        try:
            response_usage = LLMUsage(
                input_tokens=_usage_token_count(usage, "input_tokens"),
                output_tokens=_usage_token_count(usage, "output_tokens"),
            )
        except RuntimeError as exc:
            # why: A partial token total would understate a paid run after the graph catches the error.
            self._usage_error = str(exc)
            raise
        self._input_tokens += response_usage.input_tokens
        self._output_tokens += response_usage.output_tokens
        content = response.content
        text_blocks: list[str] = []
        for block in content:
            if getattr(block, "type", None) != "text":
                continue
            text = getattr(block, "text", None)
            if isinstance(text, str):
                text_blocks.append(text)
        joined_text = "\n".join(text_blocks)
        if not joined_text.strip():
            block_types = ", ".join(
                sorted({str(getattr(block, "type", None)) for block in content})
            ) or "no blocks"
            stop_reason = getattr(response, "stop_reason", None)
            stop_details = getattr(response, "stop_details", None)
            if isinstance(stop_details, Mapping):
                category = stop_details.get("category")
                explanation = stop_details.get("explanation")
            else:
                category = getattr(stop_details, "category", None)
                explanation = getattr(stop_details, "explanation", None)
            detail = "".join(
                f"; stop_details.{name}: {value}"
                for name, value in (("category", category), ("explanation", explanation))
                if value is not None
            )
            raise LLMResponseError(
                "Anthropic response contained no readable text "
                f"(types: {block_types}; stop_reason: {stop_reason}{detail})"
            )
        return joined_text


def _usage_token_count(usage: object, name: str) -> int:
    value = getattr(usage, name, None)
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value
    raise LLMResponseError(f"Anthropic response did not report a valid {name} token count")
