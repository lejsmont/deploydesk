"""Configuration helpers for local DeployDesk runtime.

The project keeps secrets out of source control. Local development may place
runtime environment variables in an ignored ``.env`` file at the repository
root.
"""

from __future__ import annotations

import logging
import math
import os
import re
from pathlib import Path
from typing import Literal

ENV_NAME_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
CHROMA_TELEMETRY_LOGGER = "chromadb.telemetry.product.posthog"
VectorStoreName = Literal["chroma", "pgvector"]
EmbeddingMode = Literal["hash", "local"]
DEFAULT_VECTOR_STORE: VectorStoreName = "chroma"
DEFAULT_EMBEDDING_MODE: EmbeddingMode = "hash"
# why: The retrieval eval measures the wanted chunk's rank; with eight results, rank nine is one
# place outside the answer window. Re-run the frozen 53-case set before changing this count.
DEFAULT_RETRIEVE_K = 8
# why: Re-measure the busiest legitimate request count per API key during one window and the
# rejected-request count before changing this limit.
DEFAULT_RATE_LIMIT_REQUESTS = 30
# why: Re-measure abusive burst length and how long a legitimate caller waits to retry before
# changing this duration.
DEFAULT_RATE_LIMIT_WINDOW_SECONDS = 60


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
    return module_file.resolve().parents[2]


PROJECT_ROOT = project_root_from(Path(__file__))
DEFAULT_ENV_FILE = PROJECT_ROOT / ".env"


def load_local_env(env_file: Path = DEFAULT_ENV_FILE) -> set[str]:
    """Load local ``.env`` variables without overriding the process environment.

    Args:
        env_file: Path to a dotenv-style file containing ``KEY=VALUE`` lines.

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
        parsed = _parse_env_line(line)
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
        Product telemetry is not part of the Ring 1 local support-loop contract.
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

    model = os.environ.get("DEPLOYDESK_LLM_MODEL", "").strip()
    if not model:
        raise ValueError("DEPLOYDESK_LLM_MODEL is required for live LLM calls")
    return model


def configured_llm_api_key() -> str:
    """Return the configured Anthropic API key for live LLM calls.

    Returns:
        The nonblank ``LLM_API_KEY`` environment value, or the legacy
        ``ANTHROPIC_API_KEY`` value when present.

    Raises:
        ValueError: If neither supported API-key environment variable is set.
    """

    api_key = os.environ.get("LLM_API_KEY", "").strip()
    if api_key:
        return api_key

    legacy_api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if legacy_api_key:
        return legacy_api_key

    raise ValueError("LLM_API_KEY or ANTHROPIC_API_KEY is required for live LLM calls")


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


def _configured_positive_float(variable_name: str) -> float:
    raw_value = os.environ.get(variable_name, "").strip()
    try:
        value = float(raw_value)
    except ValueError as exc:
        raise ValueError(f"{variable_name} must be a positive number") from exc
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{variable_name} must be a positive number")
    return value


def _parse_env_line(line: str) -> tuple[str, str] | None:
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return None
    if stripped.startswith("export "):
        stripped = stripped.removeprefix("export ").strip()

    key, separator, value = stripped.partition("=")
    if separator != "=":
        return None

    key = key.strip()
    if not ENV_NAME_PATTERN.fullmatch(key):
        return None

    value = value.strip()
    # why: Local dotenv files commonly quote secrets or model ids; callers need the raw value.
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        value = value[1:-1]
    return key, value
