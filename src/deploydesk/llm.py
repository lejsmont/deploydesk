"""LLM client boundary for grounded answer generation.

All model calls for the product answerer go through this module so tests can
mock the boundary and production code has one integration point to audit.
"""

from __future__ import annotations

import os
from typing import Protocol

from deploydesk.config import load_local_env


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
        api_key: Optional API key. Defaults to ``ANTHROPIC_API_KEY``.

    Raises:
        RuntimeError: If the optional ``anthropic`` package is unavailable.

    Assumes:
        The caller has installed the optional SDK and configured credentials.
    """

    def __init__(self, model: str, api_key: str | None = None) -> None:
        load_local_env()
        try:
            from anthropic import Anthropic
        except ImportError as exc:
            raise RuntimeError(
                "anthropic is not installed; install the optional SDK to use AnthropicLLMClient"
            ) from exc

        self._model = model
        self._client = Anthropic(api_key=api_key or os.environ.get("ANTHROPIC_API_KEY"))

    def generate(self, prompt: str) -> str:
        """Generate raw text from the configured Anthropic model.

        Args:
            prompt: Fully assembled prompt containing instructions and context.

        Returns:
            Text content returned by the model.
        """

        response = self._client.messages.create(
            model=self._model,
            # why: Ring 1 answers are compact JSON over small retrieved context; 700 tokens leaves room for citations without inviting long prose.
            max_tokens=700,
            messages=[{"role": "user", "content": prompt}],
        )
        text_blocks: list[str] = []
        for block in response.content:
            if getattr(block, "type", None) != "text":
                continue
            text = getattr(block, "text", None)
            if isinstance(text, str):
                text_blocks.append(text)
        return "\n".join(text_blocks)
