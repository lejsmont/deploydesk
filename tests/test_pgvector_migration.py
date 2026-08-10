"""Tests for the explicit pgvector label migration command."""

from __future__ import annotations

from io import StringIO
from unittest.mock import Mock

import pytest

import deploydesk.pgvector_migration as migration_module
import deploydesk.retrieval.pgvector_store as pgvector_store_module
from deploydesk.pgvector_migration import main
from deploydesk.retrieval.pgvector_store import (
    PgvectorSchemaMigrationError,
    PgvectorVectorStore,
)


class MigrationCursor:
    """Cursor stub that reports whether the pgvector table exists."""

    def __init__(self, table_name: str | None) -> None:
        """Store the table name returned by ``to_regclass``."""

        self._table_name = table_name

    def fetchone(self) -> tuple[str] | None:
        """Return the fake ``to_regclass`` result."""

        if self._table_name is None:
            return None
        return (self._table_name,)


class MigrationConnection:
    """Connection stub that records the repeat-safe migration SQL."""

    def __init__(self, table_name: str | None = "deploydesk_corpus_chunks") -> None:
        """Start with an empty SQL record and a fake table lookup result."""

        self.table_name = table_name
        self.executed: list[tuple[str, object]] = []

    def __enter__(self) -> MigrationConnection:
        """Return the fake connection."""

        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        """Leave the fake connection context."""

        return None

    def execute(self, query: str, params: object = None) -> MigrationCursor:
        """Record SQL and return the fake table lookup cursor."""

        self.executed.append((query, params))
        return MigrationCursor(self.table_name)


def test_pgvector_migration_adds_labels_and_can_run_twice(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert the operator migration uses repeat-safe DDL for both labels."""

    connection = MigrationConnection()
    monkeypatch.setattr(pgvector_store_module, "_connect", lambda database_url: connection)
    store = PgvectorVectorStore("postgresql://example")

    store.migrate_schema()
    store.migrate_schema()

    sql = [query for query, _params in connection.executed]
    assert sum("ADD COLUMN IF NOT EXISTS status" in query for query in sql) == 2
    assert sum("ADD COLUMN IF NOT EXISTS replaced_by" in query for query in sql) == 2
    assert sum("CHECK (status IN ('active', 'replaced'))" in query for query in sql) == 2


def test_pgvector_migration_names_missing_table(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert migration reports an un-ingested database with a named error."""

    connection = MigrationConnection(table_name=None)
    monkeypatch.setattr(pgvector_store_module, "_connect", lambda database_url: connection)

    with pytest.raises(PgvectorSchemaMigrationError, match="has not been ingested"):
        PgvectorVectorStore("postgresql://example").migrate_schema()


def test_pgvector_command_reports_missing_table() -> None:
    """Assert the operator command returns one and prints the named migration error."""

    initializer = Mock(
        side_effect=PgvectorSchemaMigrationError(
            "pgvector table 'deploydesk_corpus_chunks' has not been ingested"
        )
    )
    error = StringIO()

    exit_code = main(initializer=initializer, output=StringIO(), error=error)

    assert exit_code == 1
    assert error.getvalue() == (
        "pgvector schema migration failed: pgvector table 'deploydesk_corpus_chunks' "
        "has not been ingested\n"
    )


def test_pgvector_command_calls_one_explicit_initializer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert the operator command loads local settings and runs its initializer once."""

    load_local_env = Mock()
    initializer = Mock()
    output = StringIO()
    monkeypatch.setattr(migration_module, "load_local_env", load_local_env)

    exit_code = main(initializer=initializer, output=output, error=StringIO())

    assert exit_code == 0
    assert output.getvalue() == "pgvector schema is ready.\n"
    load_local_env.assert_called_once_with()
    initializer.assert_called_once_with()
