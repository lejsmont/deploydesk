"""Configuration helpers for local DeployDesk runtime.

The project keeps secrets out of source control. Local development may place
runtime environment variables in an ignored ``.env`` file at the repository
root.
"""

from __future__ import annotations

import logging
import os
import re
from pathlib import Path
from typing import Literal

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ENV_FILE = PROJECT_ROOT / ".env"
ENV_NAME_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
CHROMA_TELEMETRY_LOGGER = "chromadb.telemetry.product.posthog"
VectorStoreName = Literal["chroma", "pgvector"]
DEFAULT_VECTOR_STORE: VectorStoreName = "chroma"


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


def configured_database_url() -> str:
    """Return the configured Postgres connection string for pgvector.

    Returns:
        The nonblank ``DATABASE_URL`` environment value.

    Raises:
        ValueError: If ``DATABASE_URL`` is unset or blank.
    """

    database_url = os.environ.get("DATABASE_URL", "").strip()
    if not database_url:
        raise ValueError("DATABASE_URL is required when VECTOR_STORE=pgvector")
    return database_url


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
