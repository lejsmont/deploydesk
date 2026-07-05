"""Tests for the LLM client boundary."""

from __future__ import annotations

import sys
from types import SimpleNamespace

import pytest

import deploydesk.llm as llm
from deploydesk.llm import AnthropicLLMClient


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
