"""Chroma implementation of the shared vector-store interface."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any, cast

from deploydesk.config import suppress_chroma_telemetry_logging
from deploydesk.ingest import COLLECTION_NAME, DEFAULT_CHROMA_DIR
from deploydesk.retrieval.store import (
    Candidate,
    EmbeddingDimensionMismatchError,
    StoreNotIngestedError,
    coerce_document_status,
    coerce_replaced_by,
)


class ChromaVectorStore:
    """Retrieve raw candidates from a persisted local Chroma collection."""

    def __init__(self, chroma_dir: Path = DEFAULT_CHROMA_DIR) -> None:
        """Configure the Chroma persistence directory.

        Args:
            chroma_dir: Directory containing the persisted local Chroma collection.
        """

        self._chroma_dir = chroma_dir

    def query(self, embedding: Sequence[float], n_results: int) -> list[Candidate]:
        """Return Chroma candidates nearest to ``embedding``.

        Args:
            embedding: Query embedding produced by ``deploydesk.retrieve``.
            n_results: Maximum number of raw candidates requested.

        Returns:
            Up to ``n_results`` raw candidates. Empty collections return no candidates.

        Raises:
            StoreNotIngestedError: If the Chroma collection has not been created yet.
        """

        if n_results <= 0:
            return []

        # why: Reading the frozen questions for the demo export needs no search runtime.
        import chromadb
        from chromadb.config import Settings
        from chromadb.errors import InvalidCollectionException

        suppress_chroma_telemetry_logging()
        client = chromadb.PersistentClient(
            path=str(self._chroma_dir),
            settings=Settings(anonymized_telemetry=False),
        )
        try:
            collection = client.get_collection(COLLECTION_NAME)
        except InvalidCollectionException as exc:
            raise StoreNotIngestedError(
                f"Chroma collection {COLLECTION_NAME!r} has not been created in {self._chroma_dir}"
            ) from exc

        stored_count = collection.count()
        if stored_count <= 0:
            return []
        _validate_embedding_dimension(collection.metadata, len(embedding))

        result = collection.query(
            # why: Chroma accepts plain Python float vectors at runtime, but its stub prefers numpy.
            query_embeddings=cast(Any, [list(embedding)]),
            # why: Fetch extra vector candidates for reranking, but do not ask Chroma for more rows than exist.
            n_results=min(n_results, stored_count),
            include=cast(Any, ["documents", "metadatas", "distances"]),
        )

        documents = _first_result_list(result.get("documents"))
        metadatas = _first_result_list(result.get("metadatas"))
        distances = _first_result_list(result.get("distances"))

        return [
            Candidate(
                doc_id=str(metadata["doc_id"]),
                chunk_id=str(metadata["chunk_id"]),
                text=str(document),
                distance=float(distance),
                status=coerce_document_status(metadata.get("status", "active")),
                replaced_by=coerce_replaced_by(metadata.get("replaced_by")),
            )
            for document, metadata, distance in zip(documents, metadatas, distances, strict=True)
        ]


def _first_result_list(value: Any) -> list[Any]:
    if not value:
        return []
    return list(value[0])


def _validate_embedding_dimension(metadata: dict[str, Any] | None, query_dimension: int) -> None:
    """Reject Chroma queries whose vector size differs from the ingested collection."""

    stored_dimension = None if metadata is None else metadata.get("embedding_dimension")
    if not isinstance(stored_dimension, int) or stored_dimension <= 0:
        raise EmbeddingDimensionMismatchError(
            "Chroma collection has no valid embedding dimension metadata; re-ingest the corpus"
        )
    if stored_dimension != query_dimension:
        raise EmbeddingDimensionMismatchError(
            f"embedding dimension mismatch for Chroma collection: expected {stored_dimension}, "
            f"got {query_dimension}; re-ingest with the selected EMBEDDINGS mode"
        )
