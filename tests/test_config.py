"""Tests for local environment configuration loading."""

from __future__ import annotations

import logging
import os
from pathlib import Path

import pytest

from deploydesk.config import (
    CHROMA_TELEMETRY_LOGGER,
    LLMSettings,
    configured_answerer_llm_settings,
    configured_api_key,
    configured_database_url,
    configured_improvement_loop_dir,
    configured_judge_api_key,
    configured_judge_input_cost_per_mtok,
    configured_judge_llm_settings,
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


def test_configured_improvement_loop_dir_uses_an_env_path_or_the_repository_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert scratch improvement files can move without changing command code.

    Args:
        monkeypatch: Pytest fixture for isolated environment mutation.
    """

    monkeypatch.delenv("IMPROVEMENT_LOOP_DIR", raising=False)
    assert configured_improvement_loop_dir() == Path(__file__).resolve().parents[1] / "dev" / "loop"

    monkeypatch.setenv("IMPROVEMENT_LOOP_DIR", "/tmp/deploydesk-improvement/loop")
    assert configured_improvement_loop_dir() == Path("/tmp/deploydesk-improvement/loop")


@pytest.mark.parametrize("directory", ("src/improvement", "evals/datasets/improvement", "dev/scratch"))
def test_configured_improvement_loop_dir_refuses_nondefault_repository_locations(
    monkeypatch: pytest.MonkeyPatch,
    directory: str,
) -> None:
    """Assert a configuration value cannot turn repository files into scratch artifacts.

    Args:
        monkeypatch: Pytest fixture for isolated environment mutation.
        directory: Repository-relative directory other than the normal loop directory.
    """

    monkeypatch.setenv("IMPROVEMENT_LOOP_DIR", directory)

    with pytest.raises(ValueError, match="must be dev/loop"):
        configured_improvement_loop_dir()


def test_configured_improvement_loop_dir_refuses_a_scratch_proposals_symlink(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a scratch loop cannot reach source through its sibling proposals path.

    Args:
        tmp_path: Pytest-managed external directory for the scratch loop.
        monkeypatch: Pytest fixture for isolated environment mutation.
    """

    scratch_root = tmp_path / "scratch"
    scratch_root.mkdir()
    (scratch_root / "proposals").symlink_to(Path(__file__).resolve().parents[1] / "src")
    monkeypatch.setenv("IMPROVEMENT_LOOP_DIR", str(scratch_root / "loop"))

    with pytest.raises(ValueError, match="must be dev/loop"):
        configured_improvement_loop_dir()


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


def test_answerer_settings_preserve_the_legacy_anthropic_defaults(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert an existing answerer environment keeps its provider, key, and reply limit."""

    for variable_name in (
        "LLM_PROVIDER",
        "LLM_BASE_URL",
        "LLM_MAX_OUTPUT_TOKENS",
        "LLM_OUTPUT_TOKEN_PARAMETER",
        "LLM_EXTRA_PARAMS",
        "LLM_API_KEY",
    ):
        monkeypatch.delenv(variable_name, raising=False)
    monkeypatch.setenv("DEPLOYDESK_LLM_MODEL", "claude-example")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "legacy-key")

    assert configured_answerer_llm_settings() == LLMSettings(
        provider="anthropic",
        model="claude-example",
        api_key="legacy-key",
        base_url=None,
        max_output_tokens=700,
        extra_params={},
    )


def test_answerer_rejects_the_legacy_anthropic_key_for_another_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert an OpenAI-format answerer cannot accidentally use an Anthropic key.

    Args:
        monkeypatch: Pytest fixture for isolated environment mutation.
    """

    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("DEPLOYDESK_LLM_MODEL", "compatible-model")
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "legacy-key")

    with pytest.raises(ValueError, match="LLM_API_KEY is required when LLM_PROVIDER is not anthropic"):
        configured_answerer_llm_settings()


def test_answerer_and_judge_settings_are_independent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert each model call path reads its own provider, key, endpoint, and request values."""

    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("DEPLOYDESK_LLM_MODEL", "answerer-model")
    monkeypatch.setenv("LLM_API_KEY", "answerer-key")
    monkeypatch.setenv("LLM_BASE_URL", "https://answerer.example/v1")
    monkeypatch.setenv("LLM_MAX_OUTPUT_TOKENS", "321")
    monkeypatch.setenv("LLM_OUTPUT_TOKEN_PARAMETER", "max_completion_tokens")
    monkeypatch.setenv("LLM_EXTRA_PARAMS", '{"vendor_flag": true}')
    monkeypatch.setenv("JUDGE_PROVIDER", "openai")
    monkeypatch.setenv("JUDGE_MODEL", "judge-model")
    monkeypatch.setenv("JUDGE_API_KEY", "judge-key")
    monkeypatch.setenv("JUDGE_BASE_URL", "https://judge.example/v1")
    monkeypatch.setenv("JUDGE_MAX_OUTPUT_TOKENS", "654")
    monkeypatch.setenv("JUDGE_OUTPUT_TOKEN_PARAMETER", "max_tokens")
    monkeypatch.setenv("JUDGE_EXTRA_PARAMS", '{"reasoning_effort": "high"}')

    assert configured_answerer_llm_settings() == LLMSettings(
        provider="openai",
        model="answerer-model",
        api_key="answerer-key",
        base_url="https://answerer.example/v1",
        max_output_tokens=321,
        extra_params={"vendor_flag": True},
        output_token_parameter="max_completion_tokens",
    )
    assert configured_judge_llm_settings() == LLMSettings(
        provider="openai",
        model="judge-model",
        api_key="judge-key",
        base_url="https://judge.example/v1",
        max_output_tokens=654,
        extra_params={"reasoning_effort": "high"},
        output_token_parameter="max_tokens",
        role="judge",
    )


def test_judge_key_falls_back_only_for_existing_anthropic_runs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert the judge prefers its key but keeps the old shared-key configuration usable."""

    monkeypatch.delenv("JUDGE_PROVIDER", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "legacy-key")
    monkeypatch.delenv("JUDGE_API_KEY", raising=False)

    assert configured_judge_api_key() == "legacy-key"

    monkeypatch.setenv("JUDGE_API_KEY", "judge-key")

    assert configured_judge_api_key() == "judge-key"

    monkeypatch.delenv("JUDGE_API_KEY", raising=False)
    monkeypatch.setenv("JUDGE_PROVIDER", "openai")

    with pytest.raises(ValueError, match="JUDGE_API_KEY"):
        configured_judge_api_key()


@pytest.mark.parametrize("value", ("not-json", "[]", '"text"'))
def test_model_extra_settings_require_a_json_object(
    monkeypatch: pytest.MonkeyPatch,
    value: str,
) -> None:
    """Assert malformed pass-through values stop before a provider client is built."""

    monkeypatch.setenv("DEPLOYDESK_LLM_MODEL", "answerer-model")
    monkeypatch.setenv("LLM_API_KEY", "answerer-key")
    monkeypatch.setenv("LLM_EXTRA_PARAMS", value)

    with pytest.raises(ValueError, match="LLM_EXTRA_PARAMS must be a JSON object"):
        configured_answerer_llm_settings()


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
