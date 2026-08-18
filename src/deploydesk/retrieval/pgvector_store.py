"""Postgres + pgvector implementation of the shared vector-store interface."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any, Protocol, cast

from deploydesk.config import EmbeddingMode, VectorStoreName
from deploydesk.retrieval.store import (
    Candidate,
    EmbeddingDimensionMismatchError,
    IndexLoadRecord,
    StoreNotIngestedError,
    coerce_document_status,
    coerce_replaced_by,
)

PGVECTOR_TABLE_NAME = "deploydesk_corpus_chunks"
# why: Tests compare derived names with these stated defaults; f-strings here would compare code
# with itself instead of detecting a changed suffix.
PGVECTOR_INDEX_NAME = "deploydesk_corpus_chunks_embedding_hnsw"
PGVECTOR_LOAD_RECORD_TABLE_NAME = "deploydesk_corpus_chunks_load_record"
IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
# why: PostgreSQL allows 63-byte identifiers and ``_embedding_hnsw`` uses 15 bytes; remeasure
# the longest derived companion suffix before changing this limit.
MAX_PGVECTOR_TABLE_NAME_LENGTH = 48


class PgvectorSchemaMigrationError(RuntimeError):
    """Raised when the existing pgvector table cannot receive its labels."""


class PsycopgConnection(Protocol):
    """The few connection methods the pgvector adapter needs."""

    def __enter__(self) -> PsycopgConnection:
        """Return the connection from its context manager."""

        ...

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        """Close or release the connection context."""

        ...

    def execute(self, query: str, params: Sequence[object] | None = None) -> Any:
        """Execute a SQL statement and return a cursor-like object."""

        ...


class PgvectorVectorStore:
    """Retrieve and replace corpus chunks in Postgres with pgvector."""

    def __init__(self, database_url: str, table_name: str = PGVECTOR_TABLE_NAME) -> None:
        """Configure the Postgres connection string and table.

        Args:
            database_url: Psycopg-compatible Postgres connection string.
            table_name: Table containing embedded corpus chunks.

        Raises:
            ValueError: If ``table_name`` is not a simple SQL identifier or leaves too little
                room for its load record and HNSW index names.
        """

        if not IDENTIFIER_PATTERN.fullmatch(table_name):
            raise ValueError("pgvector table_name must be a simple SQL identifier")
        if len(table_name) > MAX_PGVECTOR_TABLE_NAME_LENGTH:
            raise ValueError("pgvector table_name must leave room for its load record and HNSW index")
        self._database_url = database_url
        self._table_name = table_name
        self._load_record_table_name = f"{table_name}_load_record"
        self._index_name = f"{table_name}_embedding_hnsw"

    def query(self, embedding: Sequence[float], n_results: int) -> list[Candidate]:
        """Return pgvector candidates nearest to ``embedding``.

        Args:
            embedding: Query embedding produced by ``deploydesk.retrieve``.
            n_results: Maximum number of raw candidates requested.

        Returns:
            Up to ``n_results`` raw candidates. Empty tables return no candidates.

        Raises:
            StoreNotIngestedError: If the pgvector table has not been created yet.
            EmbeddingDimensionMismatchError: If the query vector has a different size.
        """

        if n_results <= 0:
            return []

        with self._connect() as connection:
            try:
                stored_dimension = self._stored_embedding_dimension(connection)
                if stored_dimension is None:
                    return []
                if stored_dimension != len(embedding):
                    raise EmbeddingDimensionMismatchError(
                        f"embedding dimension mismatch for pgvector table: expected {stored_dimension}, "
                        f"got {len(embedding)}; re-ingest with the selected EMBEDDINGS mode"
                    )
                rows = connection.execute(
                    f"""
                    SELECT doc_id, chunk_id, text, embedding <-> %s AS distance,
                           status, replaced_by
                    FROM {self._table_name}
                    ORDER BY distance
                    LIMIT %s
                    """,
                    (_as_pgvector(embedding), n_results),
                ).fetchall()
            except Exception as exc:
                if _is_missing_pgvector_setup_error(exc):
                    raise StoreNotIngestedError(
                        f"pgvector table {self._table_name!r} has not been created"
                    ) from exc
                raise

        return [
            Candidate(
                doc_id=str(row[0]),
                chunk_id=str(row[1]),
                text=str(row[2]),
                # why: Chroma's default l2 reports squared L2; pgvector <-> reports Euclidean L2.
                distance=float(row[3]) * float(row[3]),
                status=coerce_document_status(row[4] if len(row) > 4 else "active"),
                replaced_by=coerce_replaced_by(row[5] if len(row) > 5 else None),
            )
            for row in rows
        ]

    def replace_chunks(
        self,
        chunks: Sequence[Mapping[str, object]],
        embeddings: Sequence[Sequence[float]],
        *,
        embedding_dimension: int,
        load_record: IndexLoadRecord,
    ) -> int:
        """Replace all corpus rows with the provided chunks and embeddings.

        Args:
            chunks: Corpus chunks with text, source, and replacement-label keys.
            embeddings: Embeddings in the same order as ``chunks``.
            embedding_dimension: Fixed dimension declared by the active embedder.
            load_record: Details that identify these chunks. PostgreSQL records
                its completion time after it writes the chunk rows.

        Returns:
            Number of chunks written.

        Raises:
            ValueError: If chunk and embedding counts differ, embedding dimensions disagree,
                or the load record names another vector store.
        """

        if len(chunks) != len(embeddings):
            raise ValueError("chunk and embedding counts must match")
        actual_dimension = _embedding_dimension(embeddings)
        if embedding_dimension <= 0:
            raise ValueError("embedding dimension must be positive")
        if actual_dimension != embedding_dimension:
            raise ValueError(
                f"embedding output dimension {actual_dimension} does not match declared "
                f"dimension {embedding_dimension}"
            )
        if load_record.vector_store != "pgvector":
            raise ValueError("PostgreSQL load record must name the pgvector store")

        with self._connect() as connection:
            self._ensure_schema(connection, embedding_dimension)
            if chunks:
                for chunk, embedding in zip(chunks, embeddings, strict=True):
                    doc_id = _required_chunk_value(chunk, "doc_id")
                    chunk_id = _required_chunk_value(chunk, "chunk_id")
                    text = _required_chunk_value(chunk, "text")
                    status = coerce_document_status(chunk.get("status", "active"))
                    replaced_by = coerce_replaced_by(chunk.get("replaced_by"))
                    connection.execute(
                        f"""
                        INSERT INTO {self._table_name}
                            (doc_id, chunk_id, text, status, replaced_by, embedding)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        """,
                        (
                            doc_id,
                            chunk_id,
                            text,
                            status,
                            replaced_by,
                            _as_pgvector(embedding),
                        ),
                    )
            # why: A report must name when these durable rows succeeded, not when embedding began.
            completed_load_record = load_record.model_copy(
                update={"loaded_at": datetime.now(UTC)}
            )
            self._replace_load_record(connection, completed_load_record)
        return len(chunks)

    def read_load_record(self) -> IndexLoadRecord | None:
        """Read the completed record for the chunks this PostgreSQL store holds.

        Returns:
            Completed-load details, or ``None`` when no PostgreSQL load record
            has been written yet.

        Raises:
            RuntimeError: If PostgreSQL cannot be reached or pgvector is unavailable.
        """

        with self._connect() as connection:
            table = connection.execute(
                "SELECT to_regclass(%s)",
                (self._load_record_table_name,),
            ).fetchone()
            if table is None or table[0] is None:
                return None
            row = connection.execute(
                f"""
                SELECT load_name, extra_file_path, extra_file_sha256,
                       embedding_model, embedding_mode, vector_store, loaded_at
                FROM {self._load_record_table_name}
                WHERE load_key = TRUE
                """
            ).fetchone()
        if row is None:
            return None

        return IndexLoadRecord(
            load_name=str(row[0]),
            extra_file_path=str(row[1]) if row[1] is not None else None,
            extra_file_sha256=str(row[2]) if row[2] is not None else None,
            embedding_model=str(row[3]),
            embedding_mode=cast(EmbeddingMode, str(row[4])),
            vector_store=cast(VectorStoreName, str(row[5])),
            loaded_at=row[6],
        )

    def migrate_schema(self) -> None:
        """Add replacement labels to an existing pgvector table; safe to repeat.

        Raises:
            PgvectorSchemaMigrationError: If ingestion has not created the table.
        """

        with self._connect() as connection:
            table = connection.execute(
                "SELECT to_regclass(%s)",
                (self._table_name,),
            ).fetchone()
            if table is None or table[0] is None:
                raise PgvectorSchemaMigrationError(
                    f"pgvector table {self._table_name!r} has not been ingested"
                )
            connection.execute(
                f"""
                ALTER TABLE {self._table_name}
                ADD COLUMN IF NOT EXISTS status text NOT NULL DEFAULT 'active'
                """
            )
            connection.execute(
                f"""
                ALTER TABLE {self._table_name}
                ADD COLUMN IF NOT EXISTS replaced_by text
                """
            )
            constraint_name = f"{self._table_name}_status_check"
            connection.execute(
                f"""
                DO $$
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1
                        FROM pg_constraint
                        WHERE conname = '{constraint_name}'
                          AND conrelid = '{self._table_name}'::regclass
                    ) THEN
                        ALTER TABLE {self._table_name}
                        ADD CONSTRAINT {constraint_name}
                        CHECK (status IN ('active', 'replaced'));
                    END IF;
                END $$;
                """
            )

    def _ensure_schema(self, connection: PsycopgConnection, embedding_dimension: int) -> None:
        connection.execute("CREATE EXTENSION IF NOT EXISTS vector")
        # why: pgvector dimensions are fixed in DDL, so delete-and-reinsert cannot migrate modes.
        connection.execute(f"DROP TABLE IF EXISTS {self._table_name}")
        connection.execute(
            f"""
            CREATE TABLE {self._table_name} (
                chunk_id text PRIMARY KEY,
                doc_id text NOT NULL,
                text text NOT NULL,
                status text NOT NULL DEFAULT 'active',
                replaced_by text,
                embedding vector({embedding_dimension}) NOT NULL,
                CONSTRAINT {self._table_name}_status_check
                    CHECK (status IN ('active', 'replaced'))
            )
            """
        )
        connection.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {self._load_record_table_name} (
                load_key boolean PRIMARY KEY CHECK (load_key),
                load_name text NOT NULL,
                extra_file_path text,
                extra_file_sha256 text,
                embedding_model text NOT NULL,
                embedding_mode text NOT NULL,
                vector_store text NOT NULL CHECK (vector_store = 'pgvector'),
                loaded_at timestamptz NOT NULL,
                CHECK (
                    (extra_file_path IS NULL AND extra_file_sha256 IS NULL)
                    OR (extra_file_path IS NOT NULL AND extra_file_sha256 IS NOT NULL)
                )
            )
            """
        )
        connection.execute(
            f"""
            CREATE INDEX IF NOT EXISTS {self._index_name}
            ON {self._table_name}
            USING hnsw (embedding vector_l2_ops)
            """
        )

    def _replace_load_record(
        self,
        connection: PsycopgConnection,
        load_record: IndexLoadRecord,
    ) -> None:
        """Replace the one completed-load record in the chunk-write transaction.

        Args:
            connection: Active PostgreSQL transaction that just wrote the chunks.
            load_record: Details identifying the exact chunk text in this load.
        """

        connection.execute(
            f"""
            INSERT INTO {self._load_record_table_name} (
                load_key, load_name, extra_file_path, extra_file_sha256,
                embedding_model, embedding_mode, vector_store, loaded_at
            )
            VALUES (TRUE, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (load_key) DO UPDATE SET
                load_name = EXCLUDED.load_name,
                extra_file_path = EXCLUDED.extra_file_path,
                extra_file_sha256 = EXCLUDED.extra_file_sha256,
                embedding_model = EXCLUDED.embedding_model,
                embedding_mode = EXCLUDED.embedding_mode,
                vector_store = EXCLUDED.vector_store,
                loaded_at = EXCLUDED.loaded_at
            """,
            (
                load_record.load_name,
                load_record.extra_file_path,
                load_record.extra_file_sha256,
                load_record.embedding_model,
                load_record.embedding_mode,
                load_record.vector_store,
                load_record.loaded_at,
            ),
        )

    def _connect(self) -> PsycopgConnection:
        return _connect(self._database_url)

    def _stored_embedding_dimension(self, connection: PsycopgConnection) -> int | None:
        row = connection.execute(
            f"SELECT vector_dims(embedding) FROM {self._table_name} LIMIT 1"
        ).fetchone()
        if row is None:
            return None
        return int(row[0])


def _connect(database_url: str) -> PsycopgConnection:
    try:
        import psycopg
    except ImportError as exc:
        raise RuntimeError(
            "psycopg is required for VECTOR_STORE=pgvector; install the project dependencies"
        ) from exc

    connection = cast(PsycopgConnection, psycopg.connect(database_url))
    # why: psycopg otherwise adapts Python float lists as float8[], which pgvector's <-> cannot use.
    try:
        _register_vector(connection)
    except psycopg.ProgrammingError as exc:
        if "vector type not found in the database" not in str(exc):
            raise
        # why: Fresh local databases need the extension before psycopg can discover its vector type.
        connection.execute("CREATE EXTENSION IF NOT EXISTS vector")
        _register_vector(connection)
    return connection


def _register_vector(connection: PsycopgConnection) -> None:
    try:
        from pgvector.psycopg import register_vector
    except ImportError as exc:
        raise RuntimeError(
            "pgvector is required for VECTOR_STORE=pgvector; install the project dependencies"
        ) from exc

    register_vector(cast(Any, connection))


def _as_pgvector(embedding: Sequence[float]) -> Any:
    """Wrap an embedding in pgvector's psycopg-adapted runtime value.

    Args:
        embedding: Query or corpus embedding from the selected provider.

    Returns:
        pgvector value registered on the active psycopg connection.

    Raises:
        RuntimeError: If pgvector is not installed.
    """

    try:
        from pgvector import Vector
    except ImportError as exc:
        raise RuntimeError(
            "pgvector is required for VECTOR_STORE=pgvector; install the project dependencies"
        ) from exc

    # why: register_vector adapts Vector, not a bare Python list, which psycopg treats as float8[].
    return Vector(list(embedding))


def _embedding_dimension(embeddings: Sequence[Sequence[float]]) -> int:
    """Validate one fixed vector dimension before creating a pgvector table."""

    if not embeddings:
        raise ValueError("at least one embedding is required to create a pgvector table")
    dimension = len(embeddings[0])
    if dimension <= 0:
        raise ValueError("embedding dimension must be positive")
    if any(len(embedding) != dimension for embedding in embeddings):
        raise ValueError("all embeddings must have the same dimension")
    return dimension


def _required_chunk_value(chunk: Mapping[str, object], field_name: str) -> str:
    """Read one required text field from a corpus record."""

    value = chunk.get(field_name)
    if not isinstance(value, str) or not value:
        raise ValueError(f"chunk field {field_name!r} must be a nonblank string")
    return value


def _is_missing_pgvector_setup_error(exc: Exception) -> bool:
    try:
        import psycopg
    except ImportError:
        return False

    return isinstance(exc, psycopg.errors.UndefinedTable | psycopg.errors.UndefinedObject)
