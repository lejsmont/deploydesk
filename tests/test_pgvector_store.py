"""Tests for the pgvector vector-store adapter."""

from __future__ import annotations

import os
from collections.abc import Sequence
from typing import Any

import pytest
from pgvector import Vector

import deploydesk.retrieval.pgvector_store as pgvector_store_module
from deploydesk.embeddings import HASH_EMBEDDING_DIMENSIONS
from deploydesk.retrieval.pgvector_store import EmbeddingDimensionMismatchError, PgvectorVectorStore
from deploydesk.retrieval.store import StoreNotIngestedError


class FakeCursor:
    """Minimal cursor stub returning preconfigured rows."""

    def __init__(
        self,
        rows: list[tuple[object, ...]],
        embedding_dimension: int | None,
    ) -> None:
        """Store rows returned by ``fetchall``.

        Args:
            rows: Rows shaped like the pgvector candidate SELECT.
            embedding_dimension: Stored vector size, or ``None`` for an empty table.
        """

        self._rows = rows
        self._embedding_dimension = embedding_dimension

    def fetchall(self) -> list[tuple[object, ...]]:
        """Return fake query rows."""

        return self._rows

    def fetchone(self) -> tuple[int] | None:
        """Return the stored vector dimension when the table has rows."""

        if self._embedding_dimension is None:
            return None
        return (self._embedding_dimension,)


class FakeConnection:
    """Minimal connection stub recording executed SQL."""

    def __init__(
        self,
        rows: list[tuple[object, ...]] | None = None,
        embedding_dimension: int | None = None,
    ) -> None:
        """Configure fake rows and execution capture.

        Args:
            rows: Optional rows returned from SELECT statements.
            embedding_dimension: Stored vector size, or ``None`` for an empty table.
        """

        self.rows = rows or []
        self.embedding_dimension = embedding_dimension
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
        return FakeCursor(self.rows, self.embedding_dimension)


def test_pgvector_query_uses_l2_operator_and_squares_distance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert pgvector candidates match Chroma's squared-L2 distance scale.

    Args:
        monkeypatch: Pytest fixture for replacing the database connection.
    """

    connection = FakeConnection(
        rows=[
            (
                "refunds-policy.md",
                "refunds-policy.md::chunk-0",
                "Refunds are limited.",
                0.5,
            )
        ],
        embedding_dimension=2,
    )
    monkeypatch.setattr(pgvector_store_module, "_connect", lambda database_url: connection)

    candidates = PgvectorVectorStore("postgresql://example").query([0.1, 0.2], n_results=3)

    dimension_query, _dimension_params = connection.executed[0]
    query, params = connection.executed[1]
    assert "vector_dims(embedding)" in dimension_query
    assert "embedding <-> %s AS distance" in query
    assert "ORDER BY distance" in query
    assert isinstance(params, tuple)
    assert isinstance(params[0], Vector)
    assert params[0].to_list() == pytest.approx([0.1, 0.2])
    assert params[1] == 3
    assert candidates[0].distance == 0.25
    assert candidates[0].chunk_id == "refunds-policy.md::chunk-0"


def test_pgvector_query_reads_replacement_labels(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert pgvector returns stored status and replacement labels with candidates."""

    connection = FakeConnection(
        rows=[
            (
                "violet.md",
                "violet.md::chunk-0",
                "Former notice.",
                0.5,
                "replaced",
                "copper.md",
            )
        ],
        embedding_dimension=2,
    )
    monkeypatch.setattr(pgvector_store_module, "_connect", lambda database_url: connection)

    candidates = PgvectorVectorStore("postgresql://example").query([0.1, 0.2], n_results=1)

    assert candidates[0].status == "replaced"
    assert candidates[0].replaced_by == "copper.md"


def test_pgvector_replace_chunks_creates_l2_index_and_replaces_rows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert pgvector ingestion is repeatable and uses the l2 HNSW opclass.

    Args:
        monkeypatch: Pytest fixture for replacing the database connection.
    """

    connection = FakeConnection()
    monkeypatch.setattr(pgvector_store_module, "_connect", lambda database_url: connection)

    count = PgvectorVectorStore("postgresql://example").replace_chunks(
        [{"doc_id": "refunds.md", "chunk_id": "refunds.md::chunk-0", "text": "Refund policy."}],
        [[0.1, 0.2]],
        embedding_dimension=2,
    )

    rendered_sql = "\n".join(query for query, _params in connection.executed)
    assert count == 1
    assert "CREATE EXTENSION IF NOT EXISTS vector" in rendered_sql
    assert "DROP TABLE IF EXISTS deploydesk_corpus_chunks" in rendered_sql
    assert "embedding vector(2) NOT NULL" in rendered_sql
    assert "status text NOT NULL DEFAULT 'active'" in rendered_sql
    assert "replaced_by text" in rendered_sql
    assert "USING hnsw (embedding vector_l2_ops)" in rendered_sql
    assert "INSERT INTO deploydesk_corpus_chunks" in rendered_sql


def test_pgvector_replace_chunks_recreates_table_for_new_embedding_dimension(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a local-model re-ingest replaces the previous fixed-dimension table.

    Args:
        monkeypatch: Pytest fixture for replacing the database connection.
    """

    connection = FakeConnection()
    monkeypatch.setattr(pgvector_store_module, "_connect", lambda database_url: connection)
    store = PgvectorVectorStore("postgresql://example")
    chunks = [{"doc_id": "refunds.md", "chunk_id": "refunds.md::chunk-0", "text": "Refund."}]

    store.replace_chunks(chunks, [[0.1, 0.2]], embedding_dimension=2)
    store.replace_chunks(chunks, [[0.1, 0.2, 0.3]], embedding_dimension=3)

    rendered_sql = "\n".join(query for query, _params in connection.executed)
    assert rendered_sql.count("DROP TABLE IF EXISTS deploydesk_corpus_chunks") == 2
    assert "embedding vector(2) NOT NULL" in rendered_sql
    assert "embedding vector(3) NOT NULL" in rendered_sql


def test_pgvector_replace_chunks_rejects_provider_dimension_mismatch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert declared embedder dimensions constrain persisted pgvector schema.

    Args:
        monkeypatch: Pytest fixture for replacing the database connection.
    """

    connection = FakeConnection()
    monkeypatch.setattr(pgvector_store_module, "_connect", lambda database_url: connection)

    with pytest.raises(ValueError, match="does not match declared dimension 3"):
        PgvectorVectorStore("postgresql://example").replace_chunks(
            [{"doc_id": "refunds.md", "chunk_id": "refunds.md::chunk-0", "text": "Refund."}],
            [[0.1, 0.2]],
            embedding_dimension=3,
        )

    assert connection.executed == []


def test_pgvector_query_rejects_embedding_dimension_mismatch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert query vectors are never truncated or padded for a stored table.

    Args:
        monkeypatch: Pytest fixture for replacing the database connection.
    """

    connection = FakeConnection(embedding_dimension=3)
    monkeypatch.setattr(pgvector_store_module, "_connect", lambda database_url: connection)

    with pytest.raises(EmbeddingDimensionMismatchError, match="expected 3, got 2"):
        PgvectorVectorStore("postgresql://example").query([0.1, 0.2], n_results=1)

    assert len(connection.executed) == 1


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

    monkeypatch.setattr(pgvector_store_module, "_connect", lambda database_url: MissingTableConnection())
    monkeypatch.setattr(pgvector_store_module, "_is_missing_pgvector_setup_error", lambda exc: True)

    with pytest.raises(StoreNotIngestedError, match="has not been created"):
        PgvectorVectorStore("postgresql://example").query([0.1], n_results=1)


def test_connect_registers_pgvector_before_returning_connection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert every new psycopg connection has pgvector adaptation before callers use it."""

    import pgvector.psycopg
    import psycopg

    connection = FakeConnection()
    registered_connections: list[object] = []
    monkeypatch.setattr(psycopg, "connect", lambda database_url: connection)
    monkeypatch.setattr(
        pgvector.psycopg,
        "register_vector",
        lambda registered_connection: registered_connections.append(registered_connection),
    )

    connected = pgvector_store_module._connect("postgresql://example")

    assert connected is connection
    assert registered_connections == [connection]


def test_connect_creates_vector_extension_before_retrying_registration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a fresh database is bootstrapped before the connection reaches store code."""

    import pgvector.psycopg
    import psycopg

    connection = FakeConnection()
    registration_attempts = 0

    def register_vector(registered_connection: object) -> None:
        """Fail once to mirror pgvector's missing-type error on a fresh database."""

        nonlocal registration_attempts
        assert registered_connection is connection
        registration_attempts += 1
        if registration_attempts == 1:
            raise psycopg.ProgrammingError("vector type not found in the database")

    monkeypatch.setattr(psycopg, "connect", lambda database_url: connection)
    monkeypatch.setattr(pgvector.psycopg, "register_vector", register_vector)

    connected = pgvector_store_module._connect("postgresql://example")

    assert connected is connection
    assert registration_attempts == 2
    assert connection.executed == [("CREATE EXTENSION IF NOT EXISTS vector", None)]


@pytest.mark.skipif(
    not os.environ.get("DATABASE_URL", "").strip(),
    reason="DATABASE_URL is required for the docker-compose pgvector integration test",
)
@pytest.mark.requires_database_url
def test_pgvector_query_returns_candidates_against_live_compose_postgres() -> None:
    """Assert a real pgvector query adapts Python embeddings as SQL vector values.

    Requires the ``db`` service in ``docker-compose.yml`` through ``make test-pgvector``.
    """

    store = PgvectorVectorStore(os.environ["DATABASE_URL"])
    zero_embedding = [0.0] * HASH_EMBEDDING_DIMENSIONS
    one_embedding = [1.0] * HASH_EMBEDDING_DIMENSIONS
    store.replace_chunks(
        [
            {"doc_id": "refunds.md", "chunk_id": "refunds.md::chunk-0", "text": "Refunds."},
            {"doc_id": "dunning.md", "chunk_id": "dunning.md::chunk-0", "text": "Dunning."},
        ],
        [zero_embedding, one_embedding],
        embedding_dimension=HASH_EMBEDDING_DIMENSIONS,
    )

    candidates = store.query(zero_embedding, n_results=1)

    assert [(candidate.doc_id, candidate.chunk_id) for candidate in candidates] == [
        ("refunds.md", "refunds.md::chunk-0")
    ]
