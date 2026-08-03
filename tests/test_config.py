"""Tests for local environment configuration loading."""

from __future__ import annotations

import logging
import os
from pathlib import Path

import pytest

from deploydesk.config import (
    CHROMA_TELEMETRY_LOGGER,
    configured_api_key,
    configured_database_url,
    configured_judge_input_cost_per_mtok,
    configured_judge_model,
    configured_judge_output_cost_per_mtok,
    configured_live_eval_input_cost_per_mtok,
    configured_live_eval_output_cost_per_mtok,
    configured_llm_api_key,
    configured_llm_model,
    configured_rate_limit_requests,
    configured_rate_limit_window_seconds,
    configured_retrieve_k,
    configured_vector_store,
    load_local_env,
    project_root_from,
    suppress_chroma_telemetry_logging,
)


def test_load_local_env_reads_values_without_overriding_existing_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert local ``.env`` values load only when the process has no value.

    Args:
        tmp_path: Pytest-managed directory for an isolated env file.
        monkeypatch: Pytest fixture for isolated environment mutation.
    """

    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "# local development only",
                "DEPLOYDESK_LLM_MODEL=claude-example",
                "export ANTHROPIC_API_KEY=from-file",
                "export DEPLOYDESK_EXPORTED_ONLY=loaded-from-export",
                'QUOTED_VALUE="kept without quotes"',
                "INVALID-NAME=ignored",
                "not-an-assignment",
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.delenv("DEPLOYDESK_LLM_MODEL", raising=False)
    monkeypatch.delenv("DEPLOYDESK_EXPORTED_ONLY", raising=False)
    monkeypatch.delenv("QUOTED_VALUE", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "from-shell")

    loaded = load_local_env(env_file)

    assert loaded == {
        "DEPLOYDESK_EXPORTED_ONLY",
        "DEPLOYDESK_LLM_MODEL",
        "QUOTED_VALUE",
    }
    assert os.environ["DEPLOYDESK_LLM_MODEL"] == "claude-example"
    assert os.environ["DEPLOYDESK_EXPORTED_ONLY"] == "loaded-from-export"
    assert os.environ["ANTHROPIC_API_KEY"] == "from-shell"
    assert os.environ["QUOTED_VALUE"] == "kept without quotes"
    assert "INVALID-NAME" not in os.environ


def test_load_local_env_ignores_missing_file(tmp_path: Path) -> None:
    """Assert missing local env files are treated as optional.

    Args:
        tmp_path: Pytest-managed directory with no env file.
    """

    assert load_local_env(tmp_path / ".env") == set()


def test_project_root_from_prefers_cwd_with_data_for_installed_container(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert installed-package runs can find data copied beside the workdir.

    Args:
        tmp_path: Pytest-managed directory that simulates ``/app``.
        monkeypatch: Pytest fixture for isolated working-directory mutation.
    """

    (tmp_path / "data" / "corpus").mkdir(parents=True)
    (tmp_path / "data" / "fixtures").mkdir(parents=True)
    monkeypatch.chdir(tmp_path)

    assert project_root_from(Path("/usr/local/lib/python3.12/site-packages/deploydesk/config.py")) == tmp_path


def test_load_local_env_supports_export_prefix_for_unset_variable(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert ``export KEY=VALUE`` lines load when the key is unset.

    Args:
        tmp_path: Pytest-managed directory for an isolated env file.
        monkeypatch: Pytest fixture for isolated environment mutation.
    """

    env_file = tmp_path / ".env"
    env_file.write_text(
        "export DEPLOYDESK_EXPORTED_ONLY=loaded-from-export\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("DEPLOYDESK_EXPORTED_ONLY", raising=False)

    loaded = load_local_env(env_file)

    assert loaded == {"DEPLOYDESK_EXPORTED_ONLY"}
    assert os.environ["DEPLOYDESK_EXPORTED_ONLY"] == "loaded-from-export"


def test_suppress_chroma_telemetry_logging_raises_logger_threshold() -> None:
    """Assert Chroma telemetry errors are filtered from local CLI output."""

    logger = logging.getLogger(CHROMA_TELEMETRY_LOGGER)
    previous_level = logger.level
    try:
        logger.setLevel(logging.NOTSET)

        suppress_chroma_telemetry_logging()

        assert logger.level == logging.CRITICAL
    finally:
        logger.setLevel(previous_level)


def test_configured_vector_store_defaults_to_chroma(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert Chroma remains the default adapter unless env config opts into pgvector.

    Args:
        monkeypatch: Pytest fixture for isolated environment mutation.
    """

    monkeypatch.delenv("VECTOR_STORE", raising=False)

    assert configured_vector_store() == "chroma"


def test_configured_vector_store_accepts_pgvector(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert pgvector can be selected through the documented env var.

    Args:
        monkeypatch: Pytest fixture for isolated environment mutation.
    """

    monkeypatch.setenv("VECTOR_STORE", "pgvector")

    assert configured_vector_store() == "pgvector"


def test_configured_vector_store_rejects_unknown_value(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert an unsupported adapter name stops startup instead of guessing.

    Args:
        monkeypatch: Pytest fixture for isolated environment mutation.
    """

    monkeypatch.setenv("VECTOR_STORE", "memory")

    with pytest.raises(ValueError, match="VECTOR_STORE"):
        configured_vector_store()


def test_configured_database_url_requires_nonblank_value(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert pgvector retrieval cannot proceed without DATABASE_URL.

    Args:
        monkeypatch: Pytest fixture for isolated environment mutation.
    """

    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(ValueError, match="DATABASE_URL"):
        configured_database_url()


def test_configured_database_url_returns_env_value(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert the Postgres URL is read from environment only.

    Args:
        monkeypatch: Pytest fixture for isolated environment mutation.
    """

    monkeypatch.setenv("DATABASE_URL", "postgresql://deploydesk:deploydesk@localhost/deploydesk")

    assert configured_database_url() == "postgresql://deploydesk:deploydesk@localhost/deploydesk"


def test_configured_llm_model_requires_nonblank_value(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert live model selection is explicit environment config."""

    monkeypatch.delenv("DEPLOYDESK_LLM_MODEL", raising=False)

    with pytest.raises(ValueError, match="DEPLOYDESK_LLM_MODEL"):
        configured_llm_model()


def test_configured_llm_model_returns_env_value(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert the live model id is read from environment only."""

    monkeypatch.setenv("DEPLOYDESK_LLM_MODEL", "claude-example")

    assert configured_llm_model() == "claude-example"


def test_configured_llm_api_key_prefers_generic_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert container-facing LLM_API_KEY is the primary secret name."""

    monkeypatch.setenv("LLM_API_KEY", "generic-key")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "legacy-key")

    assert configured_llm_api_key() == "generic-key"


def test_configured_llm_api_key_accepts_legacy_anthropic_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert existing local Anthropic env files keep working during the rename."""

    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "legacy-key")

    assert configured_llm_api_key() == "legacy-key"


def test_configured_llm_api_key_requires_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert live LLM calls cannot start without an API key."""

    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    with pytest.raises(ValueError, match="LLM_API_KEY or ANTHROPIC_API_KEY"):
        configured_llm_api_key()


def test_configured_live_eval_prices_require_positive_finite_values(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a billable live run cannot use absent, invalid, or deceptive pricing.

    Args:
        monkeypatch: Pytest fixture for isolated environment mutation.
    """

    for value in ("", "0", "-1", "not-a-number", "nan", "inf"):
        monkeypatch.setenv("LIVE_EVAL_INPUT_USD_PER_MTOK", value)
        with pytest.raises(ValueError, match="LIVE_EVAL_INPUT_USD_PER_MTOK"):
            configured_live_eval_input_cost_per_mtok()

    monkeypatch.setenv("LIVE_EVAL_INPUT_USD_PER_MTOK", "1.25")
    monkeypatch.setenv("LIVE_EVAL_OUTPUT_USD_PER_MTOK", "6.5")

    assert configured_live_eval_input_cost_per_mtok() == 1.25
    assert configured_live_eval_output_cost_per_mtok() == 6.5


def test_configured_judge_model_and_prices_require_separate_valid_values(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert judge runs cannot reuse absent or invalid product-eval settings.

    Args:
        monkeypatch: Pytest fixture for isolated environment mutation.
    """

    monkeypatch.delenv("JUDGE_MODEL", raising=False)
    with pytest.raises(ValueError, match="JUDGE_MODEL"):
        configured_judge_model()

    for variable_name, reader in (
        ("JUDGE_INPUT_USD_PER_MTOK", configured_judge_input_cost_per_mtok),
        ("JUDGE_OUTPUT_USD_PER_MTOK", configured_judge_output_cost_per_mtok),
    ):
        for value in ("", "0", "-1", "not-a-number", "nan", "inf"):
            monkeypatch.setenv(variable_name, value)
            with pytest.raises(ValueError, match=variable_name):
                reader()

    monkeypatch.setenv("JUDGE_MODEL", "claude-judge-example")
    monkeypatch.setenv("JUDGE_INPUT_USD_PER_MTOK", "2.5")
    monkeypatch.setenv("JUDGE_OUTPUT_USD_PER_MTOK", "12")

    assert configured_judge_model() == "claude-judge-example"
    assert configured_judge_input_cost_per_mtok() == 2.5
    assert configured_judge_output_cost_per_mtok() == 12.0


def test_configured_api_key_requires_nonblank_value(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert HTTP authentication rejects every request when its secret is absent."""

    monkeypatch.delenv("API_KEY", raising=False)

    with pytest.raises(ValueError, match="API_KEY"):
        configured_api_key()


def test_configured_api_key_returns_env_value(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert the HTTP API key is read from environment configuration."""

    monkeypatch.setenv("API_KEY", "test-api-key")

    assert configured_api_key() == "test-api-key"


def test_configured_retrieve_k_defaults_to_ring_value(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert retrieval context size defaults to the existing Ring 1 value."""

    monkeypatch.delenv("RETRIEVE_K", raising=False)

    assert configured_retrieve_k() == 8


def test_configured_retrieve_k_returns_positive_env_value(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert retrieval context size can be tuned from environment."""

    monkeypatch.setenv("RETRIEVE_K", "5")

    assert configured_retrieve_k() == 5


def test_configured_rate_limit_values_default_to_safe_http_limits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert rate limiting has fixed defaults when no override is set."""

    monkeypatch.delenv("RATE_LIMIT_REQUESTS", raising=False)
    monkeypatch.delenv("RATE_LIMIT_WINDOW_SECONDS", raising=False)

    assert configured_rate_limit_requests() == 30
    assert configured_rate_limit_window_seconds() == 60


@pytest.mark.parametrize("value", ["0", "-1", "not-int"])
def test_configured_rate_limit_requests_rejects_nonpositive_values(
    value: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert invalid request limits cannot silently disable throttling."""

    monkeypatch.setenv("RATE_LIMIT_REQUESTS", value)

    with pytest.raises(ValueError, match="RATE_LIMIT_REQUESTS"):
        configured_rate_limit_requests()


@pytest.mark.parametrize("value", ["0", "-1", "not-int"])
def test_configured_rate_limit_window_rejects_nonpositive_values(
    value: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert invalid rate-limit windows cannot silently disable throttling."""

    monkeypatch.setenv("RATE_LIMIT_WINDOW_SECONDS", value)

    with pytest.raises(ValueError, match="RATE_LIMIT_WINDOW_SECONDS"):
        configured_rate_limit_window_seconds()


@pytest.mark.parametrize("value", ["0", "-1", "not-int"])
def test_configured_retrieve_k_rejects_invalid_value(
    value: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert an invalid retrieval size stops startup instead of guessing."""

    monkeypatch.setenv("RETRIEVE_K", value)

    with pytest.raises(ValueError, match="RETRIEVE_K"):
        configured_retrieve_k()
