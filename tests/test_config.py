"""Tests for local environment configuration loading."""

from __future__ import annotations

import logging
import os
from collections.abc import Callable
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import conftest as shared_fixtures
from conftest import isolate_runtime_environment
from deploydesk.config import (
    CHROMA_TELEMETRY_LOGGER,
    AnswerLimits,
    LLMSettings,
    configured_answer_limits,
    configured_answerer_llm_settings,
    configured_api_key,
    configured_database_url,
    configured_embedding_model_cache,
    configured_judge_api_key,
    configured_judge_input_cost_per_mtok,
    configured_judge_llm_settings,
    configured_judge_model,
    configured_judge_output_cost_per_mtok,
    configured_live_eval_input_cost_per_mtok,
    configured_live_eval_output_cost_per_mtok,
    configured_llm_api_key,
    configured_llm_model,
    configured_question_max_chars,
    configured_rate_limit_requests,
    configured_rate_limit_window_seconds,
    configured_retrieve_k,
    configured_reviewer_llm_settings,
    configured_reviewer_max_critique_chars,
    configured_ticket_request_store,
    configured_vector_store,
    load_local_env,
    project_root_from,
    suppress_chroma_telemetry_logging,
)
from deploydesk.llm import build_llm_client


def test_answer_limit_settings_default() -> None:
    """Use three look-ups, two repairs and one revision when settings are absent."""

    assert configured_answer_limits() == AnswerLimits(look_ups=3, repairs=2, revisions=1)


@pytest.mark.parametrize(("setting", "field", "default_ceiling"), [
    ("MAX_LOOK_UPS", "look_ups", 10), ("MAX_REPAIRS", "repairs", 3), ("MAX_REVISIONS", "revisions", 2),
])
def test_answer_limit_settings_respect_default_and_configured_ceilings(
    monkeypatch: pytest.MonkeyPatch, setting: str, field: str, default_ceiling: int,
) -> None:
    """Accept the ceiling, reject one above it, and accept a ceiling raised to that value."""

    monkeypatch.setenv(setting, str(default_ceiling))
    assert getattr(configured_answer_limits(), field) == default_ceiling

    higher = default_ceiling + 1
    ceiling_setting = f"{setting}_CEILING"
    monkeypatch.setenv(setting, str(higher))
    with pytest.raises(ValueError) as raised:
        configured_answer_limits()
    assert str(raised.value) == f"{setting} is {higher}, above {ceiling_setting} ({default_ceiling})"

    monkeypatch.setenv(ceiling_setting, str(higher))
    assert getattr(configured_answer_limits(), field) == higher

    monkeypatch.setenv(setting, str(higher + 1))
    with pytest.raises(ValueError) as raised:
        configured_answer_limits()
    assert str(raised.value) == f"{setting} is {higher + 1}, above {ceiling_setting} ({higher})"


def test_answer_limit_settings_accept_zero_counts_and_ceilings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Allow a person to turn off look-ups, repairs and revisions with zero."""

    for setting in ("MAX_LOOK_UPS", "MAX_REPAIRS", "MAX_REVISIONS"):
        monkeypatch.setenv(setting, "0")
        monkeypatch.setenv(f"{setting}_CEILING", "0")
    assert configured_answer_limits() == AnswerLimits(look_ups=0, repairs=0, revisions=0)


@pytest.mark.parametrize("setting", [
    "MAX_LOOK_UPS", "MAX_REPAIRS", "MAX_REVISIONS",
    "MAX_LOOK_UPS_CEILING", "MAX_REPAIRS_CEILING", "MAX_REVISIONS_CEILING",
])
@pytest.mark.parametrize("value", ["-1", "1.5"])
def test_answer_limit_settings_reject_invalid_numbers(
    monkeypatch: pytest.MonkeyPatch, setting: str, value: str,
) -> None:
    """Name the setting when a count or ceiling is negative or fractional."""

    monkeypatch.setenv(setting, value)
    with pytest.raises(ValueError) as raised:
        configured_answer_limits()
    assert str(raised.value) == f"{setting} must be a nonnegative integer"


@pytest.mark.parametrize(("field", "setting"), [
    ("look_ups", "MAX_LOOK_UPS"), ("repairs", "MAX_REPAIRS"), ("revisions", "MAX_REVISIONS"),
])
@pytest.mark.parametrize("value", [True, -1, 1.5, "1"])
def test_answer_limits_reject_invalid_counts(field: str, setting: str, value: int | float | str) -> None:
    """Reject caller-supplied counts that are negative, fractional, text or booleans."""

    with pytest.raises(ValueError) as raised:
        AnswerLimits(**{field: value})  # type: ignore[arg-type]
    assert str(raised.value) == f"{setting} must be a nonnegative integer"


def test_project_root_without_data_uses_module_location(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Choose the module's third parent when neither location contains project data."""

    monkeypatch.chdir(tmp_path)
    module_path = tmp_path / "package" / "deploydesk" / "config.py"
    assert project_root_from(module_path) == tmp_path


def test_embedding_cache_expands_home_directory(monkeypatch: pytest.MonkeyPatch) -> None:
    """Resolve a configured home-relative cache path without writing files."""

    monkeypatch.setenv("EMBEDDING_MODEL_CACHE", "~/deploydesk-test-cache")
    assert configured_embedding_model_cache() == Path.home() / "deploydesk-test-cache"


def test_judge_missing_anthropic_keys_names_all_accepted_keys() -> None:
    """Refuse judge setup with the judge-specific credential guidance."""

    with pytest.raises(ValueError) as raised:
        configured_judge_api_key()
    assert str(raised.value) == "JUDGE_API_KEY or LLM_API_KEY or ANTHROPIC_API_KEY is required for offline judge runs"
    assert isinstance(raised.value.__cause__, ValueError)


@pytest.mark.parametrize("model", [None, "", "   "])
def test_reviewer_unset_model_ignores_other_settings(
    monkeypatch: pytest.MonkeyPatch, model: str | None,
) -> None:
    """Leave the reviewer absent even if unrelated reviewer values are invalid."""

    if model is not None:
        monkeypatch.setenv("REVIEWER_MODEL", model)
    monkeypatch.setenv("REVIEWER_MAX_OUTPUT_TOKENS", "bad")
    monkeypatch.setenv("REVIEWER_EXTRA_PARAMS", "not json")
    assert configured_reviewer_llm_settings() is None


def test_reviewer_settings_use_their_own_credentials_and_registry_role(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Carry every optional model setting without consulting answerer or judge keys."""

    monkeypatch.setenv("REVIEWER_MODEL", "review-example")
    monkeypatch.setenv("REVIEWER_API_KEY", "review-key")
    monkeypatch.setenv("REVIEWER_PROVIDER", " OPENAI ")
    monkeypatch.setenv("REVIEWER_BASE_URL", "https://example.invalid")
    monkeypatch.setenv("REVIEWER_MAX_OUTPUT_TOKENS", "1234")
    monkeypatch.setenv("REVIEWER_OUTPUT_TOKEN_PARAMETER", "provider_reply_cap")
    monkeypatch.setenv("REVIEWER_EXTRA_PARAMS", '{"temperature": 0.2}')
    monkeypatch.setenv("REVIEWER_MAX_CRITIQUE_CHARS", "1200")
    assert configured_reviewer_llm_settings() == LLMSettings(
        provider="openai", model="review-example", api_key="review-key",
        base_url="https://example.invalid", max_output_tokens=1234,
        output_token_parameter="provider_reply_cap", extra_params={"temperature": 0.2},
        role="reviewer",
    )
    assert configured_reviewer_max_critique_chars() == 1200


def test_reviewer_defaults_and_required_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Require an explicit reviewer key and retain initial reply and character limits."""

    monkeypatch.setenv("REVIEWER_MODEL", "review-example")
    monkeypatch.setenv("LLM_API_KEY", "answer-key")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "legacy-key")
    monkeypatch.setenv("JUDGE_API_KEY", "judge-key")
    with pytest.raises(ValueError, match="REVIEWER_API_KEY"):
        configured_reviewer_llm_settings()
    monkeypatch.setenv("REVIEWER_API_KEY", "review-key")
    settings = configured_reviewer_llm_settings()
    assert settings is not None
    assert settings.provider == "anthropic"
    assert settings.max_output_tokens == 2000
    assert settings.base_url is settings.output_token_parameter is None
    assert settings.extra_params == {}
    assert configured_reviewer_max_critique_chars() == 4000


@pytest.mark.parametrize("name,value", [
    ("REVIEWER_MAX_OUTPUT_TOKENS", "0"), ("REVIEWER_MAX_OUTPUT_TOKENS", "-1"),
    ("REVIEWER_MAX_OUTPUT_TOKENS", "1.5"), ("REVIEWER_EXTRA_PARAMS", "[]"),
    ("REVIEWER_EXTRA_PARAMS", "broken"),
])
def test_reviewer_invalid_model_settings_raise(
    monkeypatch: pytest.MonkeyPatch, name: str, value: str,
) -> None:
    """Reject invalid reply room and provider JSON before constructing a client."""

    monkeypatch.setenv("REVIEWER_MODEL", "review-example")
    monkeypatch.setenv("REVIEWER_API_KEY", "review-key")
    monkeypatch.setenv(name, value)
    with pytest.raises(ValueError, match=name):
        configured_reviewer_llm_settings()


@pytest.mark.parametrize("requires_database_url", [False, True])
def test_isolate_runtime_environment_clears_credentials(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    requires_database_url: bool,
) -> None:
    """Clear local credentials and schema settings even when a test keeps its database URL.

    Args:
        monkeypatch: Pytest fixture for synthetic runtime settings.
        tmp_path: Empty directory used for the fixture's replacement env-file path.
        requires_database_url: Whether the test request opts into a database URL.
    """

    credential_names = ("LLM_API_KEY", "ANTHROPIC_API_KEY")
    for variable_name in credential_names:
        monkeypatch.setenv(variable_name, "synthetic-test-value")
    monkeypatch.setenv("LLM_JSON_SCHEMA", "yes")
    monkeypatch.setenv("DATABASE_URL", "synthetic-test-value")
    request = SimpleNamespace(
        node=SimpleNamespace(
            get_closest_marker=lambda marker: (
                object() if requires_database_url and marker == "requires_database_url" else None
            )
        )
    )
    fixture_monkeypatch = pytest.MonkeyPatch()
    try:
        isolate_runtime_environment.__wrapped__(fixture_monkeypatch, request, tmp_path)
        remaining_credential_names = {
            variable_name
            for variable_name in credential_names
            if variable_name in os.environ
        }
        remaining_database_names = {"DATABASE_URL"} if "DATABASE_URL" in os.environ else set()

        assert remaining_credential_names == set()
        assert "LLM_JSON_SCHEMA" not in os.environ
        assert remaining_database_names == ({"DATABASE_URL"} if requires_database_url else set())
        assert load_local_env() == set()
    finally:
        fixture_monkeypatch.undo()


def test_load_local_env_reads_values_without_overriding_existing_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    load_test_env: Callable[..., set[str]],
) -> None:
    """Assert local ``.env`` values load only when the process has no value.

    Args:
        tmp_path: Pytest-managed directory for an isolated env file.
        monkeypatch: Pytest fixture for isolated environment mutation.
        load_test_env: Real loader with cleanup for the keys it writes.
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

    loaded = load_test_env(env_file)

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


def test_load_test_env_cleans_up_only_loaded_keys_after_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Remove file-loaded keys after a failed test without removing unrelated settings."""

    loaded_key = "DEPLOYDESK_CLEANUP_LOADED"
    shell_key = "DEPLOYDESK_CLEANUP_SHELL"
    library_key = "DEPLOYDESK_CLEANUP_LIBRARY"
    monkeypatch.delenv(loaded_key, raising=False)
    monkeypatch.setenv(shell_key, "from-shell")
    env_file = tmp_path / "cleanup.env"
    env_file.write_text(f"{loaded_key}=from-file\n{shell_key}=from-file\n", encoding="utf-8")

    with pytest.raises(RuntimeError, match="test failure"):
        with contextmanager(shared_fixtures.load_test_env.__wrapped__)() as load_env:
            assert load_env(env_file) == {loaded_key}
            assert load_env(env_file) == set()
            assert os.environ[loaded_key] == "from-file"
            monkeypatch.setenv(library_key, "from-library")
            raise RuntimeError("test failure")

    assert os.environ.get(loaded_key) is None
    assert os.environ[shell_key] == "from-shell"
    assert os.environ[library_key] == "from-library"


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


def test_project_root_from_finds_data_above_offline_module(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Find checkout data when an offline command runs outside the checkout directory."""
    checkout = tmp_path / "checkout"
    (checkout / "data" / "corpus").mkdir(parents=True)
    (checkout / "data" / "fixtures").mkdir(parents=True)
    module = checkout / "src" / "deploydesk" / "offline" / "eval.py"
    module.parent.mkdir(parents=True)
    module.touch()
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    assert project_root_from(module) == checkout


def test_load_local_env_supports_export_prefix_for_unset_variable(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    load_test_env: Callable[..., set[str]],
) -> None:
    """Assert ``export KEY=VALUE`` lines load when the key is unset.

    Args:
        tmp_path: Pytest-managed directory for an isolated env file.
        monkeypatch: Pytest fixture for isolated environment mutation.
        load_test_env: Real loader with cleanup for the keys it writes.
    """

    env_file = tmp_path / ".env"
    env_file.write_text(
        "export DEPLOYDESK_EXPORTED_ONLY=loaded-from-export\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("DEPLOYDESK_EXPORTED_ONLY", raising=False)

    loaded = load_test_env(env_file)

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


def test_configured_ticket_request_store_defaults_to_postgres(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep ticket requests in PostgreSQL when the setting is absent."""

    monkeypatch.delenv("TICKET_REQUEST_STORE", raising=False)

    assert configured_ticket_request_store() == "postgres"


def test_configured_ticket_request_store_accepts_none(monkeypatch: pytest.MonkeyPatch) -> None:
    """Accept the demonstration setting with spaces and mixed case."""

    monkeypatch.setenv("TICKET_REQUEST_STORE", " None ")

    assert configured_ticket_request_store() == "none"


def test_configured_ticket_request_store_rejects_unknown_value(monkeypatch: pytest.MonkeyPatch) -> None:
    """Name the setting and allowed values when the service cannot select a store."""

    monkeypatch.setenv("TICKET_REQUEST_STORE", "mongo")

    with pytest.raises(ValueError, match=r"TICKET_REQUEST_STORE.*postgres, none"):
        configured_ticket_request_store()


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
        "LLM_JSON_SCHEMA",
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


@pytest.mark.parametrize(("value", "expected"), [
    (None, False), ("", False), ("false", False), (" TRUE ", True),
])
def test_answerer_reply_schema_setting_reaches_the_openai_client(
    monkeypatch: pytest.MonkeyPatch, value: str | None, expected: bool,
) -> None:
    """Use the opt-in only after reading an explicit true value for the answer model."""

    monkeypatch.setenv("DEPLOYDESK_LLM_MODEL", "answer-test")
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("LLM_OUTPUT_TOKEN_PARAMETER", "max_tokens")
    if value is None:
        monkeypatch.delenv("LLM_JSON_SCHEMA", raising=False)
    else:
        monkeypatch.setenv("LLM_JSON_SCHEMA", value)
    adapter = Mock()
    monkeypatch.setattr("deploydesk.llm.OpenAILLMClient", adapter)

    settings = configured_answerer_llm_settings()
    assert settings.send_reply_schema is expected
    assert build_llm_client(settings) is adapter.return_value
    assert adapter.call_args.kwargs["send_reply_schema"] is expected


def test_answerer_reply_schema_setting_rejects_non_boolean_value(monkeypatch: pytest.MonkeyPatch) -> None:
    """Reject other spellings and name the accepted values without echoing the setting."""

    monkeypatch.setenv("DEPLOYDESK_LLM_MODEL", "answer-test")
    monkeypatch.setenv("LLM_JSON_SCHEMA", "yes")
    with pytest.raises(ValueError, match="LLM_JSON_SCHEMA must be true or false"):
        configured_answerer_llm_settings()


def test_judge_and_answer_review_settings_ignore_answerer_schema_setting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Keep the answer-model opt-in out of the other model configurations."""

    monkeypatch.setenv("LLM_JSON_SCHEMA", "true")
    monkeypatch.setenv("JUDGE_MODEL", "judge-test")
    monkeypatch.setenv("JUDGE_API_KEY", "judge-key")
    monkeypatch.setenv("REVIEWER_MODEL", "review-test")
    monkeypatch.setenv("REVIEWER_API_KEY", "review-key")

    assert configured_judge_llm_settings().send_reply_schema is False
    review = configured_reviewer_llm_settings()
    assert review is not None
    assert review.send_reply_schema is False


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
    """Assert retrieval context size defaults to eight chunks."""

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


@pytest.mark.parametrize(("value", "expected"), [(None, 500), ("250", 250)])
def test_configured_question_max_chars_uses_default_or_setting(
    monkeypatch: pytest.MonkeyPatch, value: str | None, expected: int,
) -> None:
    """Use 500 code points by default and honor a valid override."""

    if value is None:
        monkeypatch.delenv("QUESTION_MAX_CHARS", raising=False)
    else:
        monkeypatch.setenv("QUESTION_MAX_CHARS", value)
    assert configured_question_max_chars() == expected


@pytest.mark.parametrize("value", ["0", "-1", "abc"])
def test_configured_question_max_chars_rejects_invalid_values(
    monkeypatch: pytest.MonkeyPatch, value: str,
) -> None:
    """Name the setting when its value is not a positive integer."""

    monkeypatch.setenv("QUESTION_MAX_CHARS", value)
    with pytest.raises(ValueError, match="QUESTION_MAX_CHARS"):
        configured_question_max_chars()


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
