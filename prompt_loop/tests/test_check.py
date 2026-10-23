"""Check missing settings, local-file loading, and a command that needs no network."""

from __future__ import annotations

import os
import runpy
import socket
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

import deploydesk.llm as llm_module
from prompt_loop import check

COMPLETE = {
    "LLM_PROVIDER": "openai",
    "DEPLOYDESK_LLM_MODEL": "answer-example",
    "LLM_API_KEY": "synthetic-answer-key",
    "LIVE_EVAL_INPUT_USD_PER_MTOK": "1",
    "LIVE_EVAL_OUTPUT_USD_PER_MTOK": "2",
    "JUDGE_PROVIDER": "openai",
    "JUDGE_MODEL": "judge-example",
    "JUDGE_API_KEY": "synthetic-judge-key",
    "JUDGE_INPUT_USD_PER_MTOK": "3",
    "JUDGE_OUTPUT_USD_PER_MTOK": "4",
    "PROPOSER_PROVIDER": "openai",
    "PROPOSER_MODEL": "proposer-example",
    "PROPOSER_API_KEY": "synthetic-proposer-key",
    "PROPOSER_INPUT_USD_PER_MTOK": "5",
    "PROPOSER_OUTPUT_USD_PER_MTOK": "6",
}
PROVIDERS = {name: value for name, value in COMPLETE.items() if name.endswith("_PROVIDER")}
REQUIRED = {name: value for name, value in COMPLETE.items() if name not in PROVIDERS}
PRICES = [name for name in REQUIRED if name.endswith("_USD_PER_MTOK")]


def _write_env(tmp_path: Path, values: dict[str, str]) -> None:
    (tmp_path / ".env").write_text(
        "".join(f"{name}='{value}'\n" for name, value in values.items()), encoding="utf-8",
    )


def _assert_available(output: str, names: set[str]) -> None:
    for name in names:
        status = COMPLETE[name] if name in PROVIDERS else "set"
        assert f"{name}: {status}" in output


@pytest.mark.parametrize("name", REQUIRED)
def test_missing_required_setting_names_it_and_exits_one(
    name: str, tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    """Each absent setting must stop the command and identify what needs filling."""

    _write_env(tmp_path, {key: value for key, value in COMPLETE.items() if key != name})

    assert check.main() == 1
    assert f"{name}: missing" in capsys.readouterr().out


def test_complete_env_passes_without_a_model_client_or_network(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """A complete local file needs neither client construction nor any network connection."""

    _write_env(tmp_path, COMPLETE)
    blocked = Mock(side_effect=AssertionError("No model client or network allowed"))
    monkeypatch.setattr(llm_module, "build_llm_client", blocked)
    monkeypatch.setattr(llm_module, "AnthropicLLMClient", blocked)
    monkeypatch.setattr(llm_module, "OpenAILLMClient", blocked)
    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)

    assert check.main() == 0
    output = capsys.readouterr().out
    _assert_available(output, set(COMPLETE))
    for name, value in REQUIRED.items():
        if "KEY" in name:
            assert value not in output
    blocked.assert_not_called()


@pytest.mark.parametrize("name", REQUIRED)
def test_shell_blank_wins_over_complete_env(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """An explicitly empty shell value must not borrow the local file's value."""

    _write_env(tmp_path, COMPLETE)
    monkeypatch.setenv(name, "")

    assert check.main() == 1
    output = capsys.readouterr().out
    assert f"{name}: missing" in output
    assert os.environ[name] == ""
    _assert_available(output, COMPLETE.keys() - {name})


def test_shell_value_wins_over_blank_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A shell model selection must take precedence over a blank local selection."""

    _write_env(tmp_path, {**COMPLETE, "PROPOSER_MODEL": ""})
    monkeypatch.setenv("PROPOSER_MODEL", "shell-proposer")

    assert check.main() == 0
    assert os.environ["PROPOSER_MODEL"] == "shell-proposer"


@pytest.mark.parametrize("available", [False, True])
def test_optional_settings_report_status_without_failing(
    available: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Log tools and service settings inform the person without stopping local model steps."""

    _write_env(tmp_path, COMPLETE)
    monkeypatch.setattr("shutil.which", lambda name: f"/bin/{name}" if available else None)
    if available:
        monkeypatch.setenv("API_KEY", "synthetic-service-key")

    assert check.main() == 0
    output = capsys.readouterr().out
    status = "set" if available else "missing"
    assert f"API_KEY: {status}" in output
    assert "LOOP_SERVICE_URL" not in output
    command_status = "found" if available else "not found"
    for name in ("docker", "gcloud"):
        assert f"{name}: {command_status}" in output
    assert "synthetic-service-key" not in output
    assert "Docker logs" in output
    assert "Cloud Run" in output
    assert "loop-send" in output


@pytest.mark.parametrize("legacy", [False, True])
def test_anthropic_keys_use_existing_fallbacks(
    legacy: bool, tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    """Anthropic answer and judge checks keep the configuration helper's existing key fallbacks."""

    values = {**COMPLETE, **dict.fromkeys(PROVIDERS, "anthropic")}
    del values["JUDGE_API_KEY"]
    del values["PROPOSER_API_KEY"]
    if legacy:
        values["ANTHROPIC_API_KEY"] = values.pop("LLM_API_KEY")
    _write_env(tmp_path, values)

    assert check.main() == 0
    output = capsys.readouterr().out
    assert "LLM_API_KEY: set" in output
    assert "JUDGE_API_KEY: set" in output
    assert "PROPOSER_API_KEY: set" in output
    assert "synthetic-answer-key" not in output


def test_empty_setup_lists_every_setting(capsys: pytest.CaptureFixture[str]) -> None:
    """Missing keys must not stop the report before the remaining settings appear."""

    assert check.main() == 1
    output = capsys.readouterr().out
    for name in REQUIRED:
        assert f"{name}: missing" in output


@pytest.mark.parametrize("provider", [None, ""])
@pytest.mark.parametrize("name", PROVIDERS)
def test_missing_provider_uses_default_and_recognizes_legacy_key(
    provider: str | None, name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Absent and blank providers must use Anthropic without losing the shared key fallback."""

    values = {**COMPLETE, **dict.fromkeys(PROVIDERS, "anthropic"), "ANTHROPIC_API_KEY": "synthetic-legacy-key"}
    for key in ("LLM_API_KEY", "JUDGE_API_KEY", "PROPOSER_API_KEY", name):
        del values[key]
    # why: A blank shell value must win even when .env names a different provider.
    if provider is not None:
        values[name] = "openai"
        monkeypatch.setenv(name, provider)
    _write_env(tmp_path, values)

    assert check.main() == 0
    output = capsys.readouterr().out
    assert f"{name}: anthropic (default)" in output
    assert "LLM_API_KEY: set" in output
    assert "JUDGE_API_KEY: set" in output
    assert "PROPOSER_API_KEY: set" in output


@pytest.mark.parametrize("name", PRICES)
@pytest.mark.parametrize("value", ["", "abc", "0", "-1", "nan", "inf"])
def test_invalid_price_counts_as_missing(
    name: str, value: str, tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    """Every model's price must satisfy the same positive-number rule as its paid step."""

    _write_env(tmp_path, {**COMPLETE, name: value})

    assert check.main() == 1
    output = capsys.readouterr().out
    assert f"{name}: missing or not a positive number" in output
    assert output.splitlines()[-1] == "1 required setting is missing. Add them to .env, then run make loop-check again."


@pytest.mark.parametrize("missing", [0, 1, 2, 3])
def test_summary_counts_missing_settings(
    missing: int, tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    """The last line must state success or count only required settings that need fixing."""

    values = dict(COMPLETE)
    for name in list(REQUIRED)[:missing]:
        del values[name]
    _write_env(tmp_path, values)

    assert check.main() == int(missing > 0)
    last_line = capsys.readouterr().out.splitlines()[-1]
    if missing == 1:
        assert last_line == "1 required setting is missing. Add them to .env, then run make loop-check again."
    elif missing:
        assert last_line == f"{missing} required settings are missing. Add them to .env, then run make loop-check again."
    else:
        assert last_line == "All required settings are set."


def test_answer_model_rows_name_only_local_steps(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    """Sending questions to a service does not need local answer-model settings."""

    _write_env(tmp_path, COMPLETE)

    assert check.main() == 0
    for index, line in enumerate(capsys.readouterr().out.splitlines()[:5]):
        used_by = "loop-answer, loop-group, loop-retest" if index < 2 else "loop-answer, loop-retest"
        assert f"needed by {used_by}." in line


def test_example_copy_with_prices_still_requires_models_and_keys(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    """Filling prices alone must not make the example models and keys usable."""

    example = Path(__file__).resolve().parents[2] / ".env.example"
    contents = example.read_text(encoding="utf-8")
    for name in PRICES:
        contents = contents.replace(f"{name}=\n", f"{name}={COMPLETE[name]}\n")
    (tmp_path / ".env").write_text(contents, encoding="utf-8")

    assert check.main() == 1
    output = capsys.readouterr().out
    for name in (
        "DEPLOYDESK_LLM_MODEL", "JUDGE_MODEL", "PROPOSER_MODEL",
        "LLM_API_KEY", "JUDGE_API_KEY", "PROPOSER_API_KEY", "API_KEY",
    ):
        assert f"{name}: still the example value from .env.example" in output
    assert "replace-with-" not in output
    assert output.splitlines()[-1] == "6 required settings are missing. Add them to .env, then run make loop-check again."


@pytest.mark.parametrize("direction", ["input", "output"])
def test_proposer_prices_explain_which_model_they_price(
    direction: str, tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    """Each price row must explain which model receives the tokens."""

    _write_env(tmp_path, COMPLETE)

    assert check.main() == 0
    assert (
        f"PROPOSER_{direction.upper()}_USD_PER_MTOK: set — "
        f"price per million {direction} tokens for the model that suggests prompt edits; needed by loop-propose."
    ) in capsys.readouterr().out


def test_module_entrypoint_exits_one_when_settings_are_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    """The Make target's module entry point must carry the failing status to the shell."""

    monkeypatch.delitem(sys.modules, "prompt_loop.check")
    with pytest.raises(SystemExit) as raised:
        runpy.run_module("prompt_loop.check", run_name="__main__")
    assert raised.value.code == 1
