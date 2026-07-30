"""Protocol and value objects for vector-store candidate retrieval."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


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
    """

    doc_id: str
    chunk_id: str
    text: str
    distance: float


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
