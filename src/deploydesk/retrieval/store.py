"""Shared contracts and values for vector-store retrieval and completed loads."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol, TypedDict, cast

from pydantic import BaseModel

from deploydesk.config import EmbeddingMode, VectorStoreName

DocumentStatus = Literal["active", "replaced"]


class ChunkRecord(TypedDict):
    """One corpus chunk and the labels written beside its embedding."""

    doc_id: str
    chunk_id: str
    text: str
    status: DocumentStatus
    replaced_by: str | None


class IndexLoadRecord(BaseModel):
    """Details that identify the chunks written by one completed corpus load.

    Attributes:
        load_name: Human-readable name for the content loaded into the index.
        extra_file_path: Optional file added to the load.
        extra_file_sha256: SHA-256 of an optional file added to the load.
        embedding_model: Identifier of the embedding implementation that wrote vectors.
        embedding_mode: Configured hash or local embedding mode.
        vector_store: Store that received the chunks.
        loaded_at: UTC time when the store write completed.
        data_version: Hash of the load's policy, summary and account files; empty in older records.
    """

    load_name: str
    extra_file_path: str | None = None
    extra_file_sha256: str | None = None
    embedding_model: str
    embedding_mode: EmbeddingMode
    vector_store: VectorStoreName
    loaded_at: datetime
    data_version: str = ""


class EmbeddingDimensionMismatchError(ValueError):
    """Raised when a query vector cannot safely address stored corpus vectors."""


@dataclass(frozen=True)
class Candidate:
    """Raw vector-store candidate before DeployDesk reranking.

    Attributes:
        doc_id: Corpus document filename that produced the candidate.
        chunk_id: Stable chunk identifier unique within the corpus collection.
        text: Retrieved chunk body.
        distance: Lower-is-better vector distance from the query embedding.
        status: Whether the source document is active or has been replaced.
        replaced_by: The active document that replaces this source, when one exists.
    """

    doc_id: str
    chunk_id: str
    text: str
    distance: float
    status: DocumentStatus = "active"
    replaced_by: str | None = None


def coerce_document_status(value: object) -> DocumentStatus:
    """Validate one stored document-status value before ranking uses it.

    Args:
        value: Value read from Chroma metadata or a PostgreSQL row.

    Returns:
        ``"active"`` or ``"replaced"``.

    Raises:
        ValueError: If the stored value names another status.
    """

    if value in {"active", "replaced"}:
        return cast(DocumentStatus, value)
    raise ValueError(f"unknown corpus document status: {value!r}")


def coerce_replaced_by(value: object) -> str | None:
    """Turn an adapter's nullable replacement value into one Python shape.

    Args:
        value: Stored replacement id, empty Chroma metadata value, or null.

    Returns:
        A nonblank replacement id, or ``None`` when no replacement is stored.
    """

    if value is None:
        return None
    replacement = str(value).strip()
    return replacement or None


class StoreNotIngestedError(ValueError):
    """Raised when a vector store has not been populated yet."""


class VectorStore(Protocol):
    """The interface every vector store implements to return candidate chunks."""

    def query(self, embedding: Sequence[float], n_results: int) -> list[Candidate]:
        """Return raw candidates nearest to ``embedding``.

        Args:
            embedding: Query embedding produced by the retrieval layer.
            n_results: Maximum number of raw candidates requested.

        Returns:
            Up to ``n_results`` candidates. Empty stores return an empty list.

        Raises:
            StoreNotIngestedError: If the backing collection/table has not been created.
        """

        ...
