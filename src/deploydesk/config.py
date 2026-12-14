"""Configuration helpers for local DeployDesk runtime.

The project keeps secrets out of source control. Local development may place
runtime environment variables in an ignored ``.env`` file at the repository
root.
"""

from __future__ import annotations

import json
import logging
import math
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, cast

ENV_NAME_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
CHROMA_TELEMETRY_LOGGER = "chromadb.telemetry.product.posthog"
VectorStoreName = Literal["chroma", "pgvector"]
TicketRequestStoreName = Literal["postgres", "none"]
EmbeddingMode = Literal["hash", "local"]
DEFAULT_VECTOR_STORE: VectorStoreName = "chroma"
DEFAULT_EMBEDDING_MODE: EmbeddingMode = "hash"
# why: The local-model measurement put the wanted refund chunk at rank 10 while this setting
# returns eight chunks. Re-run the frozen 53-case set before changing this load-bearing count.
DEFAULT_RETRIEVE_K = 8
# why: Agreed at kickoff on 2026-12-13. The cost reservation in dev/live-mode/inventory.md assumes
# a question of at most 500 characters; work it out again before raising this limit.
DEFAULT_QUESTION_MAX_CHARS = 500
# why: Re-measure the busiest legitimate request count per API key during one window and the
# rejected-request count before changing this limit.
DEFAULT_RATE_LIMIT_REQUESTS = 30
# why: Re-measure abusive burst length and how long a legitimate caller waits to retry before
# changing this duration.
DEFAULT_RATE_LIMIT_WINDOW_SECONDS = 60
# why: Re-measure request latency and how often DeployDesk declines before changing the time budget.
DEFAULT_REQUEST_DEADLINE_SECONDS = 120.0
# why: Re-measure how many questions need more account records and how long those look-ups take.
DEFAULT_MAX_LOOK_UPS = 3
# why: Re-measure how many failed drafts each repair recovers and what the extra calls cost.
DEFAULT_MAX_REPAIRS = 2
# why: Re-measure how often revisions improve checked drafts and what the extra calls cost.
DEFAULT_MAX_REVISIONS = 1
# why: The ceilings catch a mistyped setting. At these values, a question with answer review on
# makes at most 15 model calls: 3 drafts, each with 3 repairs, and 3 readings by answer review.
# Re-measure look-up time and the load on the account records before raising this ceiling.
DEFAULT_MAX_LOOK_UPS_CEILING = 10
# why: Re-measure calls, latency and cost for drafts that spend their full repair allowance.
DEFAULT_MAX_REPAIRS_CEILING = 3
# why: Re-measure calls, latency and cost for questions that spend their full revision allowance.
DEFAULT_MAX_REVISIONS_CEILING = 2
DEFAULT_LLM_PROVIDER = "anthropic"
# why: Preserve the reply limit used by existing answer runs until the frozen eval set measures
# a different answer shape or citation length.
DEFAULT_LLM_MAX_OUTPUT_TOKENS = 700
# why: Start with twice the ordinary reply room; remeasure cut-off frequency, latency,
# and billed output tokens before changing the retry limit.
DEFAULT_LLM_TRUNCATION_MAX_OUTPUT_TOKENS = 1_400
# why: Preserve the judge reply room measured for its JSON verdicts until parse failures and cost
# from another full judge pass show that it should change.
DEFAULT_JUDGE_MAX_OUTPUT_TOKENS = 2_000
# why: A review includes prose and JSON ids; remeasure cut-off replies and billed output
# tokens on the paired reviewer run before changing this initial reply room.
DEFAULT_REVIEWER_MAX_OUTPUT_TOKENS = 2_000
# why: Limit prose carried into revisions and saved records; remeasure lost critique details,
# revision input tokens, and page readability before changing this character count.
DEFAULT_REVIEWER_MAX_CRITIQUE_CHARS = 4_000


@dataclass(frozen=True)
class LLMTimeoutSettings:
    """Network inactivity limits in seconds and SDK retries for every model role.

    Values must be finite and positive; retries must be a nonnegative integer.
    These limits do not cancel a response that continues to deliver bytes.
    """

    # why: Re-measure provider response pauses before changing the proposed inactivity limit.
    timeout_seconds: float = 30.0
    # why: Re-measure connection establishment delays before changing this allowance.
    connect_seconds: float = 5.0
    # why: Re-measure transient failures and duplicate transport cost before adding retries.
    max_retries: int = 1

    def __post_init__(self) -> None:
        """Reject settings that would remove a finite network wait limit."""

        for value in (self.timeout_seconds, self.connect_seconds):
            if not math.isfinite(value) or value <= 0:
                raise ValueError("LLM timeouts must be finite positive seconds")
        if isinstance(self.max_retries, bool) or not isinstance(self.max_retries, int) or self.max_retries < 0:
            raise ValueError("LLM_MAX_RETRIES must be a nonnegative integer")


def configured_llm_timeouts() -> LLMTimeoutSettings:
    """Read shared optional SDK limits; raise ValueError for invalid numbers."""

    defaults = LLMTimeoutSettings()
    try:
        return LLMTimeoutSettings(
            timeout_seconds=float(os.environ.get("LLM_TIMEOUT_SECONDS", defaults.timeout_seconds)),
            connect_seconds=float(os.environ.get("LLM_CONNECT_TIMEOUT_SECONDS", defaults.connect_seconds)),
            max_retries=int(os.environ.get("LLM_MAX_RETRIES", defaults.max_retries)),
        )
    except (TypeError, ValueError) as exc:
        raise ValueError("Invalid LLM timeout or retry settings") from exc


def configured_request_deadline_seconds() -> float:
    """Return the request admission deadline in seconds; reject invalid values."""

    value = float(os.environ.get("REQUEST_DEADLINE_SECONDS", DEFAULT_REQUEST_DEADLINE_SECONDS))
    if not math.isfinite(value) or value <= 0:
        raise ValueError("REQUEST_DEADLINE_SECONDS must be finite positive seconds")
    return value


def _require_whole_number(setting: str, value: object) -> int:
    """Return a count from zero up, with an error that names the setting."""

    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{setting} must be a nonnegative integer")
    return value


@dataclass(frozen=True)
class AnswerLimits:
    """Hold look-ups and revisions per question and repairs per draft.

    Each count must be a nonnegative integer. Invalid counts raise ValueError.
    """

    look_ups: int = DEFAULT_MAX_LOOK_UPS
    repairs: int = DEFAULT_MAX_REPAIRS
    revisions: int = DEFAULT_MAX_REVISIONS

    def __post_init__(self) -> None:
        """Validate counts supplied directly by callers."""

        _require_whole_number("MAX_LOOK_UPS", self.look_ups)
        _require_whole_number("MAX_REPAIRS", self.repairs)
        _require_whole_number("MAX_REVISIONS", self.revisions)


def _configured_whole_number(setting: str, default: int) -> int:
    """Read an integer setting and reject negative or unreadable values."""

    try:
        value = int(os.environ.get(setting, default))
    except ValueError as exc:
        raise ValueError(f"{setting} must be a nonnegative integer") from exc
    return _require_whole_number(setting, value)


def _require_answer_limit(setting: str, value: int, ceiling_setting: str, ceiling: int) -> int:
    """Return the limit, or raise ValueError naming both settings when it is above its ceiling."""

    if value > ceiling:
        raise ValueError(f"{setting} is {value}, above {ceiling_setting} ({ceiling})")
    return value


def configured_answer_limits() -> AnswerLimits:
    """Read the three counts and their ceilings for one question.

    Raise ValueError naming an invalid setting, or both settings when a count exceeds its ceiling.
    """

    return AnswerLimits(
        look_ups=_require_answer_limit(
            "MAX_LOOK_UPS", _configured_whole_number("MAX_LOOK_UPS", DEFAULT_MAX_LOOK_UPS),
            "MAX_LOOK_UPS_CEILING", _configured_whole_number("MAX_LOOK_UPS_CEILING", DEFAULT_MAX_LOOK_UPS_CEILING),
        ),
        repairs=_require_answer_limit(
            "MAX_REPAIRS", _configured_whole_number("MAX_REPAIRS", DEFAULT_MAX_REPAIRS),
            "MAX_REPAIRS_CEILING", _configured_whole_number("MAX_REPAIRS_CEILING", DEFAULT_MAX_REPAIRS_CEILING),
        ),
        revisions=_require_answer_limit(
            "MAX_REVISIONS", _configured_whole_number("MAX_REVISIONS", DEFAULT_MAX_REVISIONS),
            "MAX_REVISIONS_CEILING", _configured_whole_number("MAX_REVISIONS_CEILING", DEFAULT_MAX_REVISIONS_CEILING),
        ),
    )


@dataclass(frozen=True)
class LLMSettings:
    """All run-time settings needed to build one model client.

    Attributes:
        provider: Registry name for the model API request format.
        model: Provider-specific model identifier.
        api_key: Secret used only by this client.
        base_url: Optional provider endpoint for an OpenAI-compatible service.
        max_output_tokens: Maximum reply size sent to the selected provider.
        output_token_parameter: Optional provider request field that receives the
            reply cap for an OpenAI-format endpoint.
        extra_params: JSON-object values sent to the provider request, except fields
            that would replace fields the adapter sets.
        role: Whether this client writes answers, judge verdicts, answer reviews, prompt edits,
            or chunk summaries.
        send_reply_schema: Whether to send the answer model's reply schema to an OpenAI-format
            endpoint, as LLM_JSON_SCHEMA says.

    Assumes:
        The provider builder owns its request format; this value object does not
        maintain a list of provider-specific setting names.
    """

    provider: str
    model: str
    api_key: str
    base_url: str | None
    max_output_tokens: int
    extra_params: Mapping[str, object]
    role: Literal["answerer", "judge", "reviewer", "proposer", "summary"] = "answerer"
    output_token_parameter: str | None = None
    send_reply_schema: bool = False


def project_root_from(module_file: Path) -> Path:
    """Return the runtime project root for source-tree or installed-package runs.

    Args:
        module_file: ``__file__`` path for a DeployDesk module.

    Returns:
        Directory containing the repository-style ``data`` folder, preferring
        the current working directory for installed container images.

    Assumes:
        Container images run from ``/app`` after copying public synthetic data there.
    """

    # why: Installed container images copy public data beside WORKDIR=/app, outside site-packages.
    cwd = Path.cwd()
    if (cwd / "data" / "corpus").is_dir() and (cwd / "data" / "fixtures").is_dir():
        return cwd
    # why: Offline modules now sit one directory deeper than request modules.
    for parent in module_file.resolve().parents:
        if (parent / "data" / "corpus").is_dir() and (parent / "data" / "fixtures").is_dir():
            return parent
    return module_file.resolve().parents[2]


PROJECT_ROOT = project_root_from(Path(__file__))
DEFAULT_ENV_FILE = PROJECT_ROOT / ".env"


def safe_evidence_path(path: Path, *, project_root: Path = PROJECT_ROOT) -> str:
    """Return a repository-relative evidence path without external directory names.

    Args:
        path: Evidence file selected with either a relative or absolute path.
        project_root: Root used to turn a repository file into a relative path.

    Returns:
        The path below the repository root, or only its file name when it is outside
        the repository.
    """

    try:
        return str(path.resolve().relative_to(project_root.resolve()))
    except ValueError:
        return path.name


def load_local_env(env_file: Path = DEFAULT_ENV_FILE, *, only: set[str] | None = None) -> set[str]:
    """Load local ``.env`` variables without overriding the process environment.

    Args:
        env_file: Path to a dotenv-style file containing ``KEY=VALUE`` lines.
        only: The names to load. The others stay in the file, so a command can leave out the
            secrets it doesn't need. ``None`` loads every name.

    Returns:
        Names loaded into ``os.environ``.

    Raises:
        OSError: If ``env_file`` exists but cannot be read.

    Assumes:
        The file contains simple single-line values; shell expansion and
        multiline dotenv syntax are intentionally unsupported.
    """

    if not env_file.exists():
        return set()

    loaded: set[str] = set()
    for line in env_file.read_text(encoding="utf-8").splitlines():
        parsed = _parse_env_line(line, only)
        if parsed is None:
            continue
        key, value = parsed
        # why: Explicit shell environment must win over local developer defaults.
        if key in os.environ:
            continue
        os.environ[key] = value
        loaded.add(key)
    return loaded


def suppress_chroma_telemetry_logging() -> None:
    """Suppress Chroma/PostHog telemetry errors caused by dependency mismatch.

    Returns:
        None. The Chroma telemetry logger level is raised to ``CRITICAL``.

    Assumes:
        The local support loop does not promise product telemetry.
    """

    logging.getLogger(CHROMA_TELEMETRY_LOGGER).setLevel(logging.CRITICAL)


def configured_vector_store() -> VectorStoreName:
    """Return the configured vector-store adapter name.

    Returns:
        ``"chroma"`` unless ``VECTOR_STORE`` selects another supported adapter.

    Raises:
        ValueError: If ``VECTOR_STORE`` is set to an unsupported value.
    """

    value = os.environ.get("VECTOR_STORE", DEFAULT_VECTOR_STORE).strip().lower()
    if value == "chroma":
        return "chroma"
    if value == "pgvector":
        return "pgvector"
    raise ValueError("VECTOR_STORE must be one of: chroma, pgvector")


def configured_ticket_request_store() -> TicketRequestStoreName:
    """Return which store keeps the web service's ticket requests.

    Returns:
        ``none`` when ``TICKET_REQUEST_STORE`` says so, ignoring case and surrounding spaces, for
        the live service. Otherwise ``postgres``, the default.

    Raises:
        ValueError: If ``TICKET_REQUEST_STORE`` names an unsupported store.
    """

    value = os.environ.get("TICKET_REQUEST_STORE", "postgres").strip().lower()
    if value == "postgres":
        return "postgres"
    if value == "none":
        return "none"
    raise ValueError("TICKET_REQUEST_STORE must be one of: postgres, none")


def configured_embedding_mode() -> EmbeddingMode:
    """Return the configured text-embedding provider mode.

    Returns:
        ``"hash"`` for the offline provider whose vectors never change, or ``"local"`` for
        the cached CPU ONNX provider.

    Raises:
        ValueError: If ``EMBEDDINGS`` names an unsupported provider.

    Assumes:
        Model download is an ingestion concern; retrieval loads local artifacts
        from the configured cache only.
    """

    value = os.environ.get("EMBEDDINGS", DEFAULT_EMBEDDING_MODE).strip().lower()
    if value == "hash":
        return "hash"
    if value == "local":
        return "local"
    raise ValueError("EMBEDDINGS must be one of: hash, local")


def configured_embedding_model_cache() -> Path:
    """Return the directory used to cache local ONNX model artifacts.

    Returns:
        ``EMBEDDING_MODEL_CACHE`` when set, otherwise the ignored repository
        ``.fastembed`` cache directory.

    Assumes:
        The cache is writable during local ingestion and is shared with later
        cache-only retrieval processes.
    """

    configured_path = os.environ.get("EMBEDDING_MODEL_CACHE", "").strip()
    if configured_path:
        return Path(configured_path).expanduser()
    return PROJECT_ROOT / ".fastembed"


def configured_database_url() -> str:
    """Return the configured Postgres connection string for persisted features.

    Returns:
        The nonblank ``DATABASE_URL`` environment value.

    Raises:
        ValueError: If ``DATABASE_URL`` is unset or blank when pgvector retrieval
            or a proposed account change needs PostgreSQL.
    """

    database_url = os.environ.get("DATABASE_URL", "").strip()
    if not database_url:
        raise ValueError("DATABASE_URL is required for PostgreSQL-backed features")
    return database_url


def configured_llm_model() -> str:
    """Return the configured model identifier for live LLM calls.

    Returns:
        The nonblank ``DEPLOYDESK_LLM_MODEL`` environment value.

    Raises:
        ValueError: If ``DEPLOYDESK_LLM_MODEL`` is unset or blank.
    """

    return _configured_model("DEPLOYDESK_LLM_MODEL")


def configured_llm_api_key(*, provider: str = DEFAULT_LLM_PROVIDER) -> str:
    """Return the configured API key for live answer-model calls.

    Args:
        provider: Provider selected for this answer-model request format.

    Returns:
        The nonblank ``LLM_API_KEY`` environment value, or the legacy
        ``ANTHROPIC_API_KEY`` value for an Anthropic request.

    Raises:
        ValueError: If no key is set, or a non-Anthropic provider tries to use
            the Anthropic-only legacy key.
    """

    api_key = os.environ.get("LLM_API_KEY", "").strip()
    if api_key:
        return api_key

    legacy_api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if legacy_api_key:
        if provider.strip().lower() != DEFAULT_LLM_PROVIDER:
            raise ValueError("LLM_API_KEY is required when LLM_PROVIDER is not anthropic")
        return legacy_api_key

    raise ValueError("LLM_API_KEY or ANTHROPIC_API_KEY is required for live LLM calls")


def configured_answerer_llm_settings(
    *, model_override: str | None = None, role: Literal["answerer", "summary"] = "answerer",
) -> LLMSettings:
    """Return all answer-model settings from the environment.

    Args:
        model_override: Optional CLI-supplied model id that takes precedence over
            ``DEPLOYDESK_LLM_MODEL`` for this process.
        role: Chunk summaries share the answer model's credentials and ignore LLM_JSON_SCHEMA.

    Returns:
        One complete answerer client configuration with optional provider values
        set to their defaults when they were not set.

    Raises:
        ValueError: If the selected model, key, reply limit, extra-parameter JSON,
            or LLM_JSON_SCHEMA value is invalid.

    Assumes:
        An unset provider keeps the existing Anthropic request format and key
        names so current local environments keep working.
    """

    model = _configured_model("DEPLOYDESK_LLM_MODEL", override=model_override)
    provider = configured_answerer_llm_provider()
    schema_setting = os.environ.get("LLM_JSON_SCHEMA", "").strip().lower() if role == "answerer" else ""
    if schema_setting not in {"", "true", "false"}:
        raise ValueError("LLM_JSON_SCHEMA must be true or false")
    return LLMSettings(
        provider=provider,
        model=model,
        api_key=configured_llm_api_key(provider=provider),
        base_url=_configured_optional_text("LLM_BASE_URL"),
        max_output_tokens=_configured_positive_int(
            "LLM_MAX_OUTPUT_TOKENS",
            DEFAULT_LLM_MAX_OUTPUT_TOKENS,
        ),
        output_token_parameter=_configured_optional_text("LLM_OUTPUT_TOKEN_PARAMETER"),
        extra_params=_configured_json_object("LLM_EXTRA_PARAMS"),
        role=role,
        send_reply_schema=schema_setting == "true",
    )


def configured_llm_truncation_max_output_tokens(*, ordinary_limit: int | None = None) -> int:
    """Read the optional reply limit for a cut-off answer's retry.

    Args:
        ordinary_limit: Injected adapter's ordinary cap, or None to read LLM_MAX_OUTPUT_TOKENS.

    Returns:
        Positive retry limit larger than the ordinary cap.

    Raises:
        ValueError: A setting is invalid or the retry limit does not exceed the ordinary cap.
    """

    retry_limit = _configured_positive_int(
        "LLM_TRUNCATION_MAX_OUTPUT_TOKENS", DEFAULT_LLM_TRUNCATION_MAX_OUTPUT_TOKENS,
    )
    limit_name = "the adapter's ordinary reply limit"
    if ordinary_limit is None:
        ordinary_limit = _configured_positive_int("LLM_MAX_OUTPUT_TOKENS", DEFAULT_LLM_MAX_OUTPUT_TOKENS)
        limit_name = "LLM_MAX_OUTPUT_TOKENS"
    if retry_limit <= ordinary_limit:
        raise ValueError(f"LLM_TRUNCATION_MAX_OUTPUT_TOKENS must exceed {limit_name} ({ordinary_limit})")
    return retry_limit


def configured_answerer_llm_provider() -> str:
    """Return the provider registry key selected for live answer-model calls.

    Returns:
        The lowercase LLM_PROVIDER value, or the established provider when
        the optional setting is absent.
    """

    return _configured_provider("LLM_PROVIDER")


def configured_live_eval_input_cost_per_mtok() -> float:
    """Return the current live-eval input-token price in USD per million tokens.

    Returns:
        Positive decimal from ``LIVE_EVAL_INPUT_USD_PER_MTOK``.

    Raises:
        ValueError: If the variable is blank, non-numeric, or non-positive.

    Assumes:
        The human running the billable eval supplies the rate for the selected
        model instead of relying on a hard-coded, potentially stale price.
    """

    return _configured_positive_float("LIVE_EVAL_INPUT_USD_PER_MTOK")


def configured_live_eval_output_cost_per_mtok() -> float:
    """Return the current live-eval output-token price in USD per million tokens.

    Returns:
        Positive decimal from ``LIVE_EVAL_OUTPUT_USD_PER_MTOK``.

    Raises:
        ValueError: If the variable is blank, non-numeric, or non-positive.

    Assumes:
        The human running the billable eval supplies the rate for the selected
        model instead of relying on a hard-coded, potentially stale price.
    """

    return _configured_positive_float("LIVE_EVAL_OUTPUT_USD_PER_MTOK")


def configured_judge_model() -> str:
    """Return the model identifier for an offline judge run.

    Returns:
        The nonblank ``JUDGE_MODEL`` environment value.

    Raises:
        ValueError: If ``JUDGE_MODEL`` is unset or blank.

    Assumes:
        The judge uses a different model from the product answerer so that one
        model does not grade its own answers.
    """

    model = os.environ.get("JUDGE_MODEL", "").strip()
    if not model:
        raise ValueError("JUDGE_MODEL is required for offline judge runs")
    return model


def configured_judge_api_key() -> str:
    """Return the API key selected for an offline judge run.

    Returns:
        ``JUDGE_API_KEY`` when set, otherwise the existing answerer key only
        for backward-compatible Anthropic judge runs.

    Raises:
        ValueError: If neither the judge key nor an existing answerer key is set.

    Assumes:
        A person sets ``JUDGE_API_KEY`` before comparing providers so the two
        runs use separate credentials.
    """

    api_key = os.environ.get("JUDGE_API_KEY", "").strip()
    if api_key:
        return api_key
    provider = _configured_provider("JUDGE_PROVIDER")
    if provider != DEFAULT_LLM_PROVIDER:
        raise ValueError(
            "JUDGE_API_KEY is required when JUDGE_PROVIDER is not anthropic"
        )
    try:
        return configured_llm_api_key(provider=provider)
    except ValueError as exc:
        raise ValueError(
            "JUDGE_API_KEY or LLM_API_KEY or ANTHROPIC_API_KEY is required for offline judge runs"
        ) from exc


def configured_judge_llm_settings() -> LLMSettings:
    """Return all offline-judge model settings from the environment.

    Returns:
        One complete judge configuration with its own provider, key, endpoint,
        reply cap, and extra request values.

    Raises:
        ValueError: If a required setting, positive reply limit, or JSON object
            is invalid.

    Assumes:
        The default judge provider may use the existing answerer-key fallback
        until a person supplies a judge-specific key.
    """

    provider = _configured_provider("JUDGE_PROVIDER")
    return LLMSettings(
        provider=provider,
        model=configured_judge_model(),
        api_key=configured_judge_api_key(),
        base_url=_configured_optional_text("JUDGE_BASE_URL"),
        max_output_tokens=_configured_positive_int(
            "JUDGE_MAX_OUTPUT_TOKENS",
            DEFAULT_JUDGE_MAX_OUTPUT_TOKENS,
        ),
        output_token_parameter=_configured_optional_text("JUDGE_OUTPUT_TOKEN_PARAMETER"),
        extra_params=_configured_json_object("JUDGE_EXTRA_PARAMS"),
        role="judge",
    )


def configured_reviewer_llm_settings() -> LLMSettings | None:
    """Read optional reviewer settings without borrowing the answerer's credentials.

    Returns:
        None when REVIEWER_MODEL is blank, otherwise settings for the provider registry.

    Raises:
        ValueError: A selected reviewer has no key, invalid reply room, or invalid JSON.

    Assumes:
        The graph reads these settings after a draft passes its checks, unless its caller skips
        answer review. The streaming route reads them before a run that asks for answer review.
    """

    if not _configured_optional_text("REVIEWER_MODEL"):
        return None
    api_key = _configured_optional_text("REVIEWER_API_KEY")
    if api_key is None:
        raise ValueError("REVIEWER_API_KEY is required when REVIEWER_MODEL is set")
    return LLMSettings(
        provider=_configured_provider("REVIEWER_PROVIDER"),
        model=_configured_model("REVIEWER_MODEL"),
        api_key=api_key,
        base_url=_configured_optional_text("REVIEWER_BASE_URL"),
        max_output_tokens=_configured_positive_int(
            "REVIEWER_MAX_OUTPUT_TOKENS", DEFAULT_REVIEWER_MAX_OUTPUT_TOKENS,
        ),
        output_token_parameter=_configured_optional_text("REVIEWER_OUTPUT_TOKEN_PARAMETER"),
        extra_params=_configured_json_object("REVIEWER_EXTRA_PARAMS"),
        role="reviewer",
    )


def configured_reviewer_max_critique_chars() -> int:
    """Return the positive character cap used to keep the beginning of a critique.

    Raises:
        ValueError: REVIEWER_MAX_CRITIQUE_CHARS is not a positive integer.
    """

    return _configured_positive_int(
        "REVIEWER_MAX_CRITIQUE_CHARS", DEFAULT_REVIEWER_MAX_CRITIQUE_CHARS,
    )


def configured_reviewer_input_cost_per_mtok() -> float:
    """Return the answer-review model's input price in USD per million tokens.

    Raise ValueError when the price is missing or is not a finite positive number.
    """

    return _configured_positive_float("REVIEWER_INPUT_USD_PER_MTOK")


def configured_reviewer_output_cost_per_mtok() -> float:
    """Return the answer-review model's output price in USD per million tokens.

    Raise ValueError when the price is missing or is not a finite positive number.
    """

    return _configured_positive_float("REVIEWER_OUTPUT_USD_PER_MTOK")


def configured_judge_input_cost_per_mtok() -> float:
    """Return the current input-token price for an offline judge run.

    Returns:
        Positive decimal from ``JUDGE_INPUT_USD_PER_MTOK``.

    Raises:
        ValueError: If the variable is blank, non-numeric, or non-positive.

    Assumes:
        A human supplies the selected judge model's current price before a
        paid run, rather than relying on a stored price that can age out.
    """

    return _configured_positive_float("JUDGE_INPUT_USD_PER_MTOK")


def configured_judge_output_cost_per_mtok() -> float:
    """Return the current output-token price for an offline judge run.

    Returns:
        Positive decimal from ``JUDGE_OUTPUT_USD_PER_MTOK``.

    Raises:
        ValueError: If the variable is blank, non-numeric, or non-positive.

    Assumes:
        A human supplies the selected judge model's current price before a
        paid run, rather than relying on a stored price that can age out.
    """

    return _configured_positive_float("JUDGE_OUTPUT_USD_PER_MTOK")


def configured_api_key() -> str:
    """Return the API key that protects HTTP query and mutation routes.

    Returns:
        The nonblank ``API_KEY`` environment value.

    Raises:
        ValueError: If ``API_KEY`` is unset or blank.
    """

    api_key = os.environ.get("API_KEY", "").strip()
    if not api_key:
        raise ValueError("API_KEY is required for protected HTTP routes")
    return api_key


def configured_rate_limit_requests() -> int:
    """Return the maximum protected requests per key in one rate-limit window.

    Returns:
        Positive integer from ``RATE_LIMIT_REQUESTS``, defaulting to 30.

    Raises:
        ValueError: If ``RATE_LIMIT_REQUESTS`` is not a positive integer.
    """

    return _configured_positive_int("RATE_LIMIT_REQUESTS", DEFAULT_RATE_LIMIT_REQUESTS)


def configured_question_max_chars() -> int:
    """Return the longest question the streaming route accepts, in Unicode code points.

    Returns:
        Positive integer from ``QUESTION_MAX_CHARS``, defaulting to 500.

    Raises:
        ValueError: If ``QUESTION_MAX_CHARS`` is not a positive integer.
    """

    return _configured_positive_int("QUESTION_MAX_CHARS", DEFAULT_QUESTION_MAX_CHARS)


def configured_rate_limit_window_seconds() -> int:
    """Return the duration of a protected-route rate-limit window in seconds.

    Returns:
        Positive integer from ``RATE_LIMIT_WINDOW_SECONDS``, defaulting to 60.

    Raises:
        ValueError: If ``RATE_LIMIT_WINDOW_SECONDS`` is not a positive integer.
    """

    return _configured_positive_int(
        "RATE_LIMIT_WINDOW_SECONDS",
        DEFAULT_RATE_LIMIT_WINDOW_SECONDS,
    )


def configured_log_answer_text() -> bool:
    """Return whether HTTP request logs include the full question and answer.

    Returns:
        True only for LOG_ANSWER_TEXT=true, ignoring case and surrounding
        whitespace. An unset or unrecognized value returns False.
    """

    return os.environ.get("LOG_ANSWER_TEXT", "").strip().lower() == "true"


def configured_retrieve_k() -> int:
    """Return the configured retrieval context size.

    Returns:
        Positive integer from ``RETRIEVE_K``, defaulting to 8.

    Raises:
        ValueError: If ``RETRIEVE_K`` is not a positive integer.
    """

    raw_value = os.environ.get("RETRIEVE_K", str(DEFAULT_RETRIEVE_K)).strip()
    try:
        retrieve_k = int(raw_value)
    except ValueError as exc:
        raise ValueError("RETRIEVE_K must be a positive integer") from exc
    if retrieve_k <= 0:
        raise ValueError("RETRIEVE_K must be a positive integer")
    return retrieve_k


def _configured_positive_int(variable_name: str, default: int) -> int:
    raw_value = os.environ.get(variable_name, str(default)).strip()
    try:
        value = int(raw_value)
    except ValueError as exc:
        raise ValueError(f"{variable_name} must be a positive integer") from exc
    if value <= 0:
        raise ValueError(f"{variable_name} must be a positive integer")
    return value


def _configured_model(variable_name: str, *, override: str | None = None) -> str:
    """Return one nonblank model id from an override or environment variable."""

    raw_value = override if override is not None else os.environ.get(variable_name, "")
    model = raw_value.strip()
    if not model:
        raise ValueError(f"{variable_name} is required for live LLM calls")
    return model


def _configured_provider(variable_name: str) -> str:
    """Return a provider registry key while leaving unknown names for the registry to reject."""

    return os.environ.get(variable_name, DEFAULT_LLM_PROVIDER).strip().lower() or DEFAULT_LLM_PROVIDER


def _configured_optional_text(variable_name: str) -> str | None:
    """Return a nonblank optional environment value, or ``None`` when it is absent."""

    value = os.environ.get(variable_name, "").strip()
    return value or None


def _configured_json_object(variable_name: str) -> dict[str, object]:
    """Return an optional JSON object without naming any provider-specific keys."""

    raw_value = os.environ.get(variable_name, "").strip()
    if not raw_value:
        return {}
    try:
        parsed = json.loads(raw_value)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{variable_name} must be a JSON object") from exc
    if not isinstance(parsed, dict):
        raise ValueError(f"{variable_name} must be a JSON object")
    return cast(dict[str, object], parsed)


def _configured_positive_float(variable_name: str) -> float:
    raw_value = os.environ.get(variable_name, "").strip()
    try:
        value = float(raw_value)
    except ValueError as exc:
        raise ValueError(f"{variable_name} must be a positive number") from exc
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{variable_name} must be a positive number")
    return value


def _parse_env_line(line: str, only: set[str] | None) -> tuple[str, str] | None:
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return None
    if stripped.startswith("export "):
        stripped = stripped.removeprefix("export ").strip()

    key, separator, value = stripped.partition("=")
    if separator != "=":
        return None

    key = key.strip()
    if (only is not None and key not in only) or not ENV_NAME_PATTERN.fullmatch(key):
        return None

    value = value.strip()
    # why: Local dotenv files commonly quote secrets or model ids; callers need the raw value.
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        value = value[1:-1]
    return key, value
