"""Retrieve ranked corpus chunks for billing support questions.

This module reads from the local Chroma collection populated by
``deploydesk.ingest`` and returns source-identifiable chunks for Ring 1
grounded-answer workflows.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, cast

import chromadb
from chromadb.config import Settings
from chromadb.errors import InvalidCollectionException
from pydantic import BaseModel, Field

from deploydesk.config import suppress_chroma_telemetry_logging
from deploydesk.embeddings import embed_text, tokenize
from deploydesk.ingest import COLLECTION_NAME, DEFAULT_CHROMA_DIR

logger = logging.getLogger(__name__)


class Chunk(BaseModel):
    """Source-backed retrieval result.

    Attributes:
        doc_id: Corpus document filename that produced the chunk.
        chunk_id: Stable chunk identifier unique within the corpus collection.
        text: Retrieved chunk body.
        score: Non-negative ranking score; higher values are more relevant.
    """

    doc_id: str
    chunk_id: str
    text: str
    score: float = Field(ge=0.0)


def retrieve(query: str, k: int = 4, chroma_dir: Path = DEFAULT_CHROMA_DIR) -> list[Chunk]:
    """Return the highest-ranked chunks for a natural-language support query.

    Args:
        query: Customer or agent question to search for. Blank queries return no chunks.
        k: Maximum number of chunks to return. Non-positive values return no chunks.
        chroma_dir: Directory containing the persisted local Chroma collection.

    Returns:
        Up to ``k`` chunks sorted by descending relevance score.

    Raises:
        ValueError: If the Chroma collection has not been created yet.

    Assumes:
        The corpus was previously ingested with ``ingest_corpus`` into ``chroma_dir``.
    """

    if not query.strip() or k <= 0:
        logger.info(
            "retrieval_skipped",
            extra={"reason": "blank_query_or_non_positive_k", "requested_k": k},
        )
        return []

    suppress_chroma_telemetry_logging()
    client = chromadb.PersistentClient(
        path=str(chroma_dir),
        settings=Settings(anonymized_telemetry=False),
    )
    try:
        collection = client.get_collection(COLLECTION_NAME)
    except InvalidCollectionException as exc:
        raise ValueError(
            f"Chroma collection {COLLECTION_NAME!r} has not been created in {chroma_dir}"
        ) from exc
    candidate_count = max(k * 4, k)
    stored_count = collection.count()
    if stored_count <= 0:
        return []

    result = collection.query(
        # why: Chroma accepts plain Python float vectors at runtime, but its stub prefers numpy.
        query_embeddings=cast(Any, [embed_text(query)]),
        # why: Fetch extra vector candidates for reranking, but do not ask Chroma for more rows than exist.
        n_results=min(candidate_count, stored_count),
        include=cast(Any, ["documents", "metadatas", "distances"]),
    )

    documents = _first_result_list(result.get("documents"))
    metadatas = _first_result_list(result.get("metadatas"))
    distances = _first_result_list(result.get("distances"))

    chunks: list[Chunk] = []
    for document, metadata, distance in zip(documents, metadatas, distances, strict=True):
        chunks.append(
            Chunk(
                doc_id=str(metadata["doc_id"]),
                chunk_id=str(metadata["chunk_id"]),
                text=str(document),
                score=_combined_score(query, str(document), float(distance)),
            )
        )
    ranked_chunks = sorted(chunks, key=lambda chunk: chunk.score, reverse=True)[:k]
    logger.info(
        "retrieval_completed",
        extra={
            "requested_k": k,
            "candidate_count": len(chunks),
            "returned_count": len(ranked_chunks),
            "chroma_dir": str(chroma_dir),
        },
    )
    return ranked_chunks


def _combined_score(query: str, text: str, distance: float) -> float:
    # why: Chroma returns lower-is-better distances, while reranking expects higher-is-better scores.
    vector_score = 1.0 / (1.0 + max(distance, 0.0))
    # why: Exact policy terms such as "refund" should break ties that local hash vectors miss.
    return vector_score + _lexical_score(query, text)


def _lexical_score(query: str, text: str) -> float:
    query_terms = tokenize(query)
    if not query_terms:
        return 0.0

    text_terms = tokenize(text)
    return sum(text_terms.count(term) for term in query_terms) / len(query_terms)


def _first_result_list(value: Any) -> list[Any]:
    if not value:
        return []
    return list(value[0])
