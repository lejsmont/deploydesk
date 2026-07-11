"""Postgres + pgvector implementation of the vector-store candidate seam."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any, Protocol, cast

from deploydesk.embeddings import EMBEDDING_DIMENSIONS
from deploydesk.retrieval.store import Candidate, StoreNotIngestedError

PGVECTOR_TABLE_NAME = "deploydesk_corpus_chunks"
PGVECTOR_INDEX_NAME = "deploydesk_corpus_chunks_embedding_hnsw"
IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class PsycopgConnection(Protocol):
    """Minimal connection surface used by the pgvector adapter."""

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
            ValueError: If ``table_name`` is not a simple SQL identifier.
        """

        if not IDENTIFIER_PATTERN.fullmatch(table_name):
            raise ValueError("pgvector table_name must be a simple SQL identifier")
        self._database_url = database_url
        self._table_name = table_name

    def query(self, embedding: Sequence[float], n_results: int) -> list[Candidate]:
        """Return pgvector candidates nearest to ``embedding``.

        Args:
            embedding: Query embedding produced by ``deploydesk.retrieve``.
            n_results: Maximum number of raw candidates requested.

        Returns:
            Up to ``n_results`` raw candidates. Empty tables return no candidates.

        Raises:
            StoreNotIngestedError: If the pgvector table has not been created yet.
        """

        if n_results <= 0:
            return []

        with self._connect() as connection:
            try:
                rows = connection.execute(
                    f"""
                    SELECT doc_id, chunk_id, text, embedding <-> %s AS distance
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
            )
            for row in rows
        ]

    def replace_chunks(self, chunks: Sequence[dict[str, str]], embeddings: Sequence[Sequence[float]]) -> int:
        """Replace all corpus rows with the provided chunks and embeddings.

        Args:
            chunks: Corpus chunks with ``doc_id``, ``chunk_id``, and ``text`` keys.
            embeddings: Embeddings in the same order as ``chunks``.

        Returns:
            Number of chunks written.

        Raises:
            ValueError: If chunk and embedding counts differ.
        """

        if len(chunks) != len(embeddings):
            raise ValueError("chunk and embedding counts must match")

        with self._connect() as connection:
            self._ensure_schema(connection)
            connection.execute(f"DELETE FROM {self._table_name}")
            if chunks:
                for chunk, embedding in zip(chunks, embeddings, strict=True):
                    connection.execute(
                        f"""
                        INSERT INTO {self._table_name} (doc_id, chunk_id, text, embedding)
                        VALUES (%s, %s, %s, %s)
                        """,
                        (
                            chunk["doc_id"],
                            chunk["chunk_id"],
                            chunk["text"],
                            _as_pgvector(embedding),
                        ),
                    )
        return len(chunks)

    def _ensure_schema(self, connection: PsycopgConnection) -> None:
        connection.execute("CREATE EXTENSION IF NOT EXISTS vector")
        connection.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {self._table_name} (
                chunk_id text PRIMARY KEY,
                doc_id text NOT NULL,
                text text NOT NULL,
                embedding vector({EMBEDDING_DIMENSIONS}) NOT NULL
            )
            """
        )
        connection.execute(
            f"""
            CREATE INDEX IF NOT EXISTS {PGVECTOR_INDEX_NAME}
            ON {self._table_name}
            USING hnsw (embedding vector_l2_ops)
            """
        )

    def _connect(self) -> PsycopgConnection:
        return _connect(self._database_url)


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
        embedding: Deterministic query or corpus embedding.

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


def _is_missing_pgvector_setup_error(exc: Exception) -> bool:
    try:
        import psycopg
    except ImportError:
        return False

    return isinstance(exc, psycopg.errors.UndefinedTable | psycopg.errors.UndefinedObject)
