"""Tests for the pgvector vector-store adapter."""

from __future__ import annotations

import os
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any
from unittest.mock import Mock

import psycopg
import pytest
from pgvector import Vector

import deploydesk.retrieval.pgvector_store as pgvector_store_module
from deploydesk.embeddings import HASH_EMBEDDING_DIMENSIONS
from deploydesk.retrieval.pgvector_store import EmbeddingDimensionMismatchError, PgvectorVectorStore
from deploydesk.retrieval.store import IndexLoadRecord, StoreNotIngestedError


def test_pgvector_invalid_table_identifier_refuses() -> None:
    """Reject SQL punctuation in a table name before any connection."""

    with pytest.raises(ValueError) as raised:
        PgvectorVectorStore("unused", table_name="chunks; DROP TABLE chunks")
    assert str(raised.value) == "pgvector table_name must be a simple SQL identifier"


def test_pgvector_nonpositive_query_limit_skips_connection(monkeypatch: pytest.MonkeyPatch) -> None:
    """Return no candidates when no result is requested."""

    connect = Mock()
    monkeypatch.setattr(pgvector_store_module, "_connect", connect)
    assert PgvectorVectorStore("unused").query([1.0], 0) == []
    connect.assert_not_called()


@pytest.mark.parametrize("chunks,vectors,dimension,message", [
    ([{"doc_id": "p", "chunk_id": "p::0", "text": "Policy"}], [], 1, "chunk and embedding counts must match"),
    ([], [], 1, "at least one embedding is required to create a pgvector table"),
    ([{"doc_id": "p", "chunk_id": "p::0", "text": "Policy"}], [[]], 1, "embedding dimension must be positive"),
    ([{"doc_id": "p", "chunk_id": "p::0", "text": "Policy"}], [[1.0]], 0, "embedding dimension must be positive"),
    ([{"doc_id": "p", "chunk_id": "p::0", "text": "Policy"}] * 2, [[1.0], [1.0, 2.0]], 1, "all embeddings must have the same dimension"),
])
def test_pgvector_invalid_chunk_vectors_refuse_before_connecting(
    monkeypatch: pytest.MonkeyPatch, chunks: list[dict[str, str]], vectors: list[list[float]],
    dimension: int, message: str,
) -> None:
    """Reject count and dimension errors without starting a database write."""

    connect = Mock()
    monkeypatch.setattr(pgvector_store_module, "_connect", connect)
    with pytest.raises(ValueError) as raised:
        PgvectorVectorStore("unused").replace_chunks(chunks, vectors, embedding_dimension=dimension, load_record=_load_record())
    assert str(raised.value) == message
    connect.assert_not_called()


@pytest.mark.parametrize("field,value", [("doc_id", ""), ("chunk_id", None), ("text", 7)])
def test_pgvector_invalid_chunk_text_refuses(monkeypatch: pytest.MonkeyPatch, field: str, value: object) -> None:
    """Name the malformed required field instead of inserting its value."""

    connection = FakeConnection()
    monkeypatch.setattr(pgvector_store_module, "_connect", lambda url: connection)
    chunk: dict[str, object] = {"doc_id": "p", "chunk_id": "p::0", "text": "Policy"}
    chunk[field] = value
    with pytest.raises(ValueError) as raised:
        PgvectorVectorStore("unused").replace_chunks([chunk], [[1.0]], embedding_dimension=1, load_record=_load_record())
    assert str(raised.value) == f"chunk field {field!r} must be a nonblank string"
    assert not any(f"INSERT INTO {pgvector_store_module.PGVECTOR_TABLE_NAME}\n" in query for query, _ in connection.executed)


def test_pgvector_registration_other_error_is_reraised(monkeypatch: pytest.MonkeyPatch) -> None:
    """Preserve a registration error that does not mean the extension is absent."""

    connection = FakeConnection()
    error = psycopg.ProgrammingError("different registration error")
    monkeypatch.setattr(psycopg, "connect", Mock(return_value=connection))
    monkeypatch.setattr(pgvector_store_module, "_register_vector", Mock(side_effect=error))
    with pytest.raises(psycopg.ProgrammingError) as raised:
        PgvectorVectorStore("unused").query([1.0], 1)
    assert raised.value is error
    assert connection.executed == []


@pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="Use make test-pgvector for local PostgreSQL")
@pytest.mark.requires_database_url
def test_pgvector_empty_table_returns_no_candidates_and_load_record() -> None:
    """Read emptied local tables without inventing candidates or a completed load."""

    from uuid import uuid4

    table = f"due_{uuid4().hex[:12]}"
    store = PgvectorVectorStore(os.environ["DATABASE_URL"], table_name=table)
    try:
        assert store.read_load_record() is None
        store.replace_chunks([{"doc_id": "p", "chunk_id": "p::0", "text": "Policy"}], [[1.0]],
                             embedding_dimension=1, load_record=_load_record())
        with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
            connection.execute(f"DELETE FROM {table}")
            connection.execute(f"DELETE FROM {table}_load_record")
        assert store.query([1.0], 1) == []
        assert store.read_load_record() is None
    finally:
        with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
            connection.execute(f"DROP TABLE IF EXISTS {table}")
            connection.execute(f"DROP TABLE IF EXISTS {table}_load_record")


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


def _load_record() -> IndexLoadRecord:
    """Return PostgreSQL metadata for one completed test corpus load.

    Returns:
        Load details that identify the chunks supplied to a store test.
    """

    return IndexLoadRecord(
        load_name="plain",
        embedding_model="deploydesk-token-hash-v1",
        embedding_mode="hash",
        vector_store="pgvector",
        loaded_at=datetime(2026, 8, 17, 12, 30, tzinfo=UTC),
    )


@pytest.mark.requires_database_url
def test_pgvector_old_load_record_reads_empty_version_and_next_load_adds_column() -> None:
    """Read the pre-version table, then upgrade it while replacing its chunks."""
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        pytest.skip("DATABASE_URL not configured")
    table = "test_old_data_version"
    store = PgvectorVectorStore(database_url, table_name=table)
    with psycopg.connect(database_url) as connection:
        connection.execute(f"DROP TABLE IF EXISTS {table}_load_record")
        connection.execute(f"""CREATE TABLE {table}_load_record (
            load_key boolean PRIMARY KEY CHECK (load_key), load_name text NOT NULL,
            extra_file_path text, extra_file_sha256 text, embedding_model text NOT NULL,
            embedding_mode text NOT NULL, vector_store text NOT NULL, loaded_at timestamptz NOT NULL
        )""")
        connection.execute(f"""INSERT INTO {table}_load_record VALUES
            (TRUE, 'old', NULL, NULL, 'deploydesk-token-hash-v1', 'hash', 'pgvector', now())""")
    try:
        assert store.read_load_record().data_version == ""
        record = _load_record().model_copy(update={"data_version": "today"})
        store.replace_chunks([{"doc_id": "p", "chunk_id": "p::0", "text": "Policy"}],
                             [[1.0]], embedding_dimension=1, load_record=record)
        assert store.read_load_record().data_version == "today"
    finally:
        with psycopg.connect(database_url) as connection:
            connection.execute(f"DROP TABLE IF EXISTS {table}")
            connection.execute(f"DROP TABLE IF EXISTS {table}_load_record")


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
                "active",
                None,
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
        load_record=_load_record(),
    )

    rendered_sql = "\n".join(query for query, _params in connection.executed)
    assert count == 1
    assert "CREATE EXTENSION IF NOT EXISTS vector" in rendered_sql
    assert "DROP TABLE IF EXISTS deploydesk_corpus_chunks" in rendered_sql
    assert "embedding vector(2) NOT NULL" in rendered_sql
    assert "status text NOT NULL DEFAULT 'active'" in rendered_sql
    assert "replaced_by text" in rendered_sql
    assert "CREATE TABLE IF NOT EXISTS deploydesk_corpus_chunks_load_record" in rendered_sql
    assert "USING hnsw (embedding vector_l2_ops)" in rendered_sql
    assert "INSERT INTO deploydesk_corpus_chunks" in rendered_sql
    assert "INSERT INTO deploydesk_corpus_chunks_load_record" in rendered_sql
    assert "CREATE INDEX IF NOT EXISTS deploydesk_corpus_chunks_embedding_hnsw" in rendered_sql
    assert "ON CONFLICT (load_key) DO UPDATE" in rendered_sql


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

    store.replace_chunks(chunks, [[0.1, 0.2]], embedding_dimension=2, load_record=_load_record())
    store.replace_chunks(
        chunks,
        [[0.1, 0.2, 0.3]],
        embedding_dimension=3,
        load_record=_load_record(),
    )

    rendered_sql = "\n".join(query for query, _params in connection.executed)
    assert rendered_sql.count("DROP TABLE IF EXISTS deploydesk_corpus_chunks") == 2
    assert "embedding vector(2) NOT NULL" in rendered_sql
    assert "embedding vector(3) NOT NULL" in rendered_sql


def test_pgvector_rejects_table_name_without_room_for_companion_names() -> None:
    """Assert PostgreSQL names cannot truncate a load table or HNSW index into a collision."""

    with pytest.raises(ValueError, match="must leave room for its load record and HNSW index"):
        PgvectorVectorStore("postgresql://example", table_name="a" * 49)


def test_pgvector_accepts_table_name_that_fits_companion_names(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert the longest fitting chunk table creates both complete companion names.

    Args:
        monkeypatch: Pytest fixture for replacing the database connection.
    """

    table_name = "a" * 48
    connection = FakeConnection()
    monkeypatch.setattr(pgvector_store_module, "_connect", lambda database_url: connection)

    PgvectorVectorStore("postgresql://example", table_name=table_name).replace_chunks(
        [{"doc_id": "refunds.md", "chunk_id": "refunds.md::chunk-0", "text": "Refund."}],
        [[0.1, 0.2]],
        embedding_dimension=2,
        load_record=_load_record(),
    )

    rendered_sql = "\n".join(query for query, _params in connection.executed)
    assert f"CREATE TABLE IF NOT EXISTS {table_name}_load_record" in rendered_sql
    assert f"CREATE INDEX IF NOT EXISTS {table_name}_embedding_hnsw" in rendered_sql


def test_pgvector_load_record_uses_the_chunk_write_completion_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a PostgreSQL record is dated after its chunk rows have been written.

    Args:
        monkeypatch: Pytest fixture for replacing the PostgreSQL connection and clock.
    """

    completion_time = datetime(2026, 8, 17, 12, 31, tzinfo=UTC)

    class CompletionClock:
        """Return the known completion time for the PostgreSQL write."""

        @staticmethod
        def now(timezone: object) -> datetime:
            """Return the fixed time after checking that PostgreSQL asks for UTC.

            Args:
                timezone: Time zone requested by the PostgreSQL adapter.

            Returns:
                The completed PostgreSQL write time.
            """

            assert timezone is UTC
            return completion_time

    connection = FakeConnection()
    monkeypatch.setattr(pgvector_store_module, "_connect", lambda database_url: connection)
    monkeypatch.setattr(pgvector_store_module, "datetime", CompletionClock)

    PgvectorVectorStore("postgresql://example").replace_chunks(
        [{"doc_id": "refunds.md", "chunk_id": "refunds.md::chunk-0", "text": "Refund."}],
        [[0.1, 0.2]],
        embedding_dimension=2,
        load_record=_load_record(),
    )

    load_record_params = next(
        params
        for query, params in connection.executed
        if "INSERT INTO deploydesk_corpus_chunks_load_record" in query
    )

    assert load_record_params is not None
    assert load_record_params[-1] == completion_time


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
            load_record=_load_record(),
        )

    assert connection.executed == []


def test_pgvector_replace_chunks_rejects_another_store_before_writing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert an incorrect store name cannot replace a corpus before it fails.

    Args:
        monkeypatch: Pytest fixture for replacing the database connection.
    """

    connection = FakeConnection()
    monkeypatch.setattr(pgvector_store_module, "_connect", lambda database_url: connection)
    invalid_record = _load_record().model_copy(update={"vector_store": "chroma"})

    with pytest.raises(ValueError, match="must name the pgvector store"):
        PgvectorVectorStore("postgresql://example").replace_chunks(
            [{"doc_id": "refunds.md", "chunk_id": "refunds.md::chunk-0", "text": "Refund."}],
            [[0.1, 0.2]],
            embedding_dimension=2,
            load_record=invalid_record,
        )

    assert connection.executed == []


@pytest.mark.parametrize(
    ("table_name", "expected_load_record_table", "expected_index_name"),
    [
        (
            pgvector_store_module.PGVECTOR_TABLE_NAME,
            "deploydesk_corpus_chunks_load_record",
            "deploydesk_corpus_chunks_embedding_hnsw",
        ),
        (
            "test_corpus_chunks",
            "test_corpus_chunks_load_record",
            "test_corpus_chunks_embedding_hnsw",
        ),
    ],
)
def test_pgvector_chunk_table_uses_matching_completed_load_and_index_names(
    monkeypatch: pytest.MonkeyPatch,
    table_name: str,
    expected_load_record_table: str,
    expected_index_name: str,
) -> None:
    """Assert each chunk table uses matching completed-load and HNSW index names.

    Args:
        monkeypatch: Pytest fixture for replacing the PostgreSQL connection.
        table_name: Chunk table selected for this parameterized case.
        expected_load_record_table: Completed-load table that must match ``table_name``.
        expected_index_name: HNSW index name that must match ``table_name``.
    """

    expected = _load_record()

    class LoadRecordCursor:
        """Return the one row selected by the PostgreSQL load-record reader."""

        def __init__(self, row: tuple[object, ...] | None) -> None:
            """Store the row returned by ``fetchone``.

            Args:
                row: Configured PostgreSQL row, or ``None`` for no row.
            """

            self._row = row

        def fetchone(self) -> tuple[object, ...] | None:
            """Return the configured row."""

            return self._row

    class LoadRecordConnection:
        """Return the table name and completed row needed by the record reader."""

        def __init__(self) -> None:
            """Start with no executed SQL statements."""

            self.executed: list[str] = []

        def __enter__(self) -> LoadRecordConnection:
            """Return this context-managed connection."""

            return self

        def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
            """Close no resources for the in-memory connection."""

            return None

        def execute(
            self,
            query: str,
            params: Sequence[object] | None = None,
        ) -> LoadRecordCursor:
            """Return a row that matches the reader's selected statement.

            Args:
                query: SQL statement submitted by the PostgreSQL store.
                params: Bound SQL values, recorded to prove the table lookup is parameterized.

            Returns:
                Cursor with the table name or the completed load row.
            """

            self.executed.append(query)
            if "to_regclass" in query:
                assert params == (expected_load_record_table,)
                return LoadRecordCursor((expected_load_record_table,))
            return LoadRecordCursor(
                (
                    expected.load_name,
                    expected.extra_file_path,
                    expected.extra_file_sha256,
                    expected.embedding_model,
                    expected.embedding_mode,
                    expected.vector_store,
                    expected.loaded_at,
                    expected.data_version,
                )
            )

    connection = LoadRecordConnection()
    monkeypatch.setattr(pgvector_store_module, "_connect", lambda database_url: connection)

    record = PgvectorVectorStore("postgresql://example", table_name=table_name).read_load_record()

    assert record == expected
    assert any("to_regclass" in query for query in connection.executed)
    assert any(f"FROM {expected_load_record_table}" in query for query in connection.executed)

    schema_connection = FakeConnection()
    monkeypatch.setattr(pgvector_store_module, "_connect", lambda database_url: schema_connection)
    PgvectorVectorStore("postgresql://example", table_name=table_name).replace_chunks(
        [{"doc_id": "refunds.md", "chunk_id": "refunds.md::chunk-0", "text": "Refund."}],
        [[0.1, 0.2]],
        embedding_dimension=2,
        load_record=_load_record(),
    )

    rendered_sql = "\n".join(query for query, _params in schema_connection.executed)
    assert f"CREATE TABLE IF NOT EXISTS {expected_load_record_table}" in rendered_sql
    assert f"INSERT INTO {expected_load_record_table}" in rendered_sql
    assert f"CREATE INDEX IF NOT EXISTS {expected_index_name}" in rendered_sql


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
        load_record=_load_record(),
    )

    candidates = store.query(zero_embedding, n_results=1)

    assert [(candidate.doc_id, candidate.chunk_id) for candidate in candidates] == [
        ("refunds.md", "refunds.md::chunk-0")
    ]


@pytest.mark.skipif(
    not os.environ.get("DATABASE_URL", "").strip(),
    reason="DATABASE_URL is required for the PostgreSQL load rollback integration test",
)
@pytest.mark.requires_database_url
def test_pgvector_failed_load_record_write_keeps_the_previous_chunks_and_record() -> None:
    """Assert PostgreSQL rolls back chunks when it cannot save their load record.

    Requires the ``db`` service in ``docker-compose.yml`` through ``make test-pgvector``.
    """

    store = PgvectorVectorStore(os.environ["DATABASE_URL"])
    first_record = _load_record().model_copy(update={"load_name": "first load"})
    zero_embedding = [0.0] * HASH_EMBEDDING_DIMENSIONS
    one_embedding = [1.0] * HASH_EMBEDDING_DIMENSIONS
    store.replace_chunks(
        [{"doc_id": "first.md", "chunk_id": "first.md::chunk-0", "text": "First."}],
        [zero_embedding],
        embedding_dimension=HASH_EMBEDDING_DIMENSIONS,
        load_record=first_record,
    )
    invalid_record = first_record.model_copy(
        update={
            "load_name": "second load",
            "extra_file_path": "summaries.jsonl",
            "extra_file_sha256": None,
        }
    )

    with pytest.raises(psycopg.errors.CheckViolation):
        store.replace_chunks(
            [{"doc_id": "second.md", "chunk_id": "second.md::chunk-0", "text": "Second."}],
            [one_embedding],
            embedding_dimension=HASH_EMBEDDING_DIMENSIONS,
            load_record=invalid_record,
        )

    preserved_record = store.read_load_record()
    preserved_chunks = store.query(zero_embedding, n_results=1)

    assert preserved_record is not None
    assert preserved_record.load_name == "first load"
    assert [(chunk.doc_id, chunk.chunk_id) for chunk in preserved_chunks] == [
        ("first.md", "first.md::chunk-0")
    ]
