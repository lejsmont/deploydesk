"""The one place the product calls a model API.

Every model call for the answerer goes through this module, so tests can replace it with
a stand-in and production code has a single integration point to audit.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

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

    Raises:
        RuntimeError: If the required ``anthropic`` package is unavailable.

    Assumes:
        The runtime dependencies are installed and credentials are configured.
    """

    def __init__(self, model: str, api_key: str | None = None) -> None:
        load_local_env()
        try:
            from anthropic import Anthropic
        except ImportError as exc:
            raise RuntimeError(
                "anthropic is unavailable; reinstall the project dependencies to use AnthropicLLMClient"
            ) from exc

        self._model = model
        self._client = Anthropic(api_key=api_key or configured_llm_api_key())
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
            RuntimeError: If the provider call fails or the response omits valid
                input/output token usage.
        """

        if self._usage_error is not None:
            raise RuntimeError(self._usage_error)
        response = self._client.messages.create(
            model=self._model,
            # why: Ring 1 answers are compact JSON over small retrieved context; 700 tokens leaves room for citations without inviting long prose.
            max_tokens=700,
            messages=[{"role": "user", "content": prompt}],
        )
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
        text_blocks: list[str] = []
        for block in response.content:
            if getattr(block, "type", None) != "text":
                continue
            text = getattr(block, "text", None)
            if isinstance(text, str):
                text_blocks.append(text)
        return "\n".join(text_blocks)


def _usage_token_count(usage: object, name: str) -> int:
    value = getattr(usage, name, None)
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value
    raise RuntimeError(f"Anthropic response did not report a valid {name} token count")
