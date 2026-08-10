"""Upgrade existing pgvector corpus rows with replacement labels."""

from __future__ import annotations

import sys
from collections.abc import Callable
from typing import TextIO

from deploydesk.config import configured_database_url, load_local_env
from deploydesk.retrieval.pgvector_store import (
    PgvectorSchemaMigrationError,
    PgvectorVectorStore,
)

SchemaInitializer = Callable[[], None]


def initialize_pgvector_schema(database_url: str | None = None) -> None:
    """Add replacement-label columns to the configured pgvector table.

    Args:
        database_url: Optional connection string override. The environment is
            used when it is omitted.

    Raises:
        PgvectorSchemaMigrationError: If the corpus table has not been ingested.
        ValueError: If the database URL is missing or invalid.
    """

    PgvectorVectorStore(database_url or configured_database_url()).migrate_schema()


def main(
    *,
    initializer: SchemaInitializer = initialize_pgvector_schema,
    output: TextIO | None = None,
    error: TextIO | None = None,
) -> int:
    """Run the pgvector label migration outside request handling.

    Args:
        initializer: Migration function, injectable for command tests.
        output: Stream for the success message.
        error: Stream for configuration or migration failures.

    Returns:
        ``0`` when the table is ready and ``1`` when migration fails.
    """

    load_local_env()
    out = output or sys.stdout
    err = error or sys.stderr
    try:
        initializer()
    except (PgvectorSchemaMigrationError, RuntimeError, ValueError) as exc:
        print(f"pgvector schema migration failed: {exc}", file=err)
        return 1

    print("pgvector schema is ready.", file=out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
