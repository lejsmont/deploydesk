"""Check which credentials the model that suggests prompt edits receives."""

import pytest

from prompt_loop.settings import configured_proposer_api_key


@pytest.mark.parametrize(
    "values, expected",
    [
        ({"PROPOSER_PROVIDER": "openai", "PROPOSER_API_KEY": " own ", "LLM_API_KEY": "shared", "ANTHROPIC_API_KEY": "legacy"}, "own"),
        ({"LLM_API_KEY": " shared ", "ANTHROPIC_API_KEY": "legacy"}, "shared"),
        ({"ANTHROPIC_API_KEY": " legacy "}, "legacy"),
        ({"PROPOSER_PROVIDER": " Anthropic ", "LLM_PROVIDER": "openai", "LLM_API_KEY": "shared"}, "shared"),
    ],
)
def test_proposer_key_uses_own_then_answer_then_legacy_key(
    values: dict[str, str], expected: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An explicit key wins; an Anthropic proposer may borrow the answer model's existing keys."""

    for name, value in values.items():
        monkeypatch.setenv(name, value)

    assert configured_proposer_api_key() == expected


@pytest.mark.parametrize("provider", ["anthropic", "openai"])
def test_proposer_key_rejects_missing_or_wrong_provider_key(
    provider: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A non-Anthropic proposer cannot borrow either shared key; no key must also stop Anthropic."""

    monkeypatch.setenv("PROPOSER_PROVIDER", provider)
    if provider == "openai":
        monkeypatch.setenv("LLM_API_KEY", "shared")
        monkeypatch.setenv("ANTHROPIC_API_KEY", "legacy")

    with pytest.raises(ValueError, match="PROPOSER_API_KEY"):
        configured_proposer_api_key()
