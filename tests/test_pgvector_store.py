"""Tests for the pgvector vector-store adapter."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import pytest

import deploydesk.retrieval.pgvector_store as pgvector_store_module
from deploydesk.retrieval.pgvector_store import PgvectorVectorStore
from deploydesk.retrieval.store import StoreNotIngestedError


class FakeCursor:
    """Minimal cursor stub returning preconfigured rows."""

    def __init__(self, rows: list[tuple[str, str, str, float]]) -> None:
        """Store rows returned by ``fetchall``.

        Args:
            rows: Rows shaped like the pgvector candidate SELECT.
        """

        self._rows = rows

    def fetchall(self) -> list[tuple[str, str, str, float]]:
        """Return fake query rows."""

        return self._rows


class FakeConnection:
    """Minimal connection stub recording executed SQL."""

    def __init__(self, rows: list[tuple[str, str, str, float]] | None = None) -> None:
        """Configure fake rows and execution capture.

        Args:
            rows: Optional rows returned from SELECT statements.
        """

        self.rows = rows or []
        self.executed: list[tuple[str, Sequence[object] | None]] = []

    def __enter__(self) -> FakeConnection:
        """Return this fake connection."""

        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        """Leave the fake connection context."""

        return None

    def execute(self, query: str, params: Sequence[object] | None = None) -> FakeCursor:
        """Record SQL and return fake rows for SELECT statements."""

        self.executed.append((query, params))
        return FakeCursor(self.rows)


def test_pgvector_query_uses_l2_operator_and_squares_distance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert pgvector candidates match Chroma's squared-L2 distance scale.

    Args:
        monkeypatch: Pytest fixture for replacing database registration.
    """

    connection = FakeConnection(
        rows=[
            (
                "refunds-policy.md",
                "refunds-policy.md::chunk-0",
                "Refunds are limited.",
                0.5,
            )
        ]
    )
    monkeypatch.setattr(pgvector_store_module, "_register_vector", lambda connection: None)
    monkeypatch.setattr(pgvector_store_module, "_connect", lambda database_url: connection)

    candidates = PgvectorVectorStore("postgresql://example").query([0.1, 0.2], n_results=3)

    query, params = connection.executed[0]
    assert "embedding <-> %s AS distance" in query
    assert "ORDER BY distance" in query
    assert params == ([0.1, 0.2], 3)
    assert candidates[0].distance == 0.25
    assert candidates[0].chunk_id == "refunds-policy.md::chunk-0"


def test_pgvector_replace_chunks_creates_l2_index_and_replaces_rows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert pgvector ingestion is repeatable and uses the l2 HNSW opclass.

    Args:
        monkeypatch: Pytest fixture for replacing database registration.
    """

    connection = FakeConnection()
    monkeypatch.setattr(pgvector_store_module, "_register_vector", lambda connection: None)
    monkeypatch.setattr(pgvector_store_module, "_connect", lambda database_url: connection)

    count = PgvectorVectorStore("postgresql://example").replace_chunks(
        [{"doc_id": "refunds.md", "chunk_id": "refunds.md::chunk-0", "text": "Refund policy."}],
        [[0.1, 0.2]],
    )

    rendered_sql = "\n".join(query for query, _params in connection.executed)
    assert count == 1
    assert "CREATE EXTENSION IF NOT EXISTS vector" in rendered_sql
    assert "embedding vector(96) NOT NULL" in rendered_sql
    assert "USING hnsw (embedding vector_l2_ops)" in rendered_sql
    assert "DELETE FROM deploydesk_corpus_chunks" in rendered_sql
    assert "INSERT INTO deploydesk_corpus_chunks" in rendered_sql


def test_pgvector_query_missing_table_preserves_public_value_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert missing pgvector ingestion raises the store-not-ingested contract.

    Args:
        monkeypatch: Pytest fixture for replacing database behavior.
    """

    class MissingTableConnection(FakeConnection):
        """Connection stub that raises on SELECT."""

        def execute(self, query: str, params: Sequence[object] | None = None) -> Any:
            """Raise the fake missing-table error."""

            raise RuntimeError("undefined table")

    monkeypatch.setattr(pgvector_store_module, "_register_vector", lambda connection: None)
    monkeypatch.setattr(pgvector_store_module, "_connect", lambda database_url: MissingTableConnection())
    monkeypatch.setattr(pgvector_store_module, "_is_missing_pgvector_setup_error", lambda exc: True)

    with pytest.raises(StoreNotIngestedError, match="has not been created"):
        PgvectorVectorStore("postgresql://example").query([0.1], n_results=1)
