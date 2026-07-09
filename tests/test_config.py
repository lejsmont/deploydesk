"""Tests for local environment configuration loading."""

from __future__ import annotations

import logging
import os
from pathlib import Path

import pytest

from deploydesk.config import (
    CHROMA_TELEMETRY_LOGGER,
    configured_database_url,
    configured_vector_store,
    load_local_env,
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
    """Assert unsupported adapter names fail closed during configuration.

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
