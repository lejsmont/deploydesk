"""Retrieve ranked corpus chunks for billing support questions.

This module embeds the query, asks a vector store for raw candidates, and
reranks those candidates for Ring 1 grounded-answer workflows.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from pathlib import Path

from pydantic import BaseModel, Field

from deploydesk.config import VectorStoreName, configured_database_url, configured_vector_store
from deploydesk.embeddings import embed_text, tokenize
from deploydesk.ingest import DEFAULT_CHROMA_DIR
from deploydesk.retrieval.chroma_store import ChromaVectorStore
from deploydesk.retrieval.pgvector_store import PgvectorVectorStore
from deploydesk.retrieval.store import VectorStore
from deploydesk.schema import RetrievalStep, RetrievedChunk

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


def retrieval_step(query: str, chunks: Sequence[Chunk]) -> RetrievalStep:
    """Record the ranked chunks returned for one issued retrieval query.

    Args:
        query: Exact text sent to the retrieval layer.
        chunks: Retrieved chunks in their returned ranking order.

    Returns:
        A trace-ready retrieval step with one-based ranks and product scores.
    """

    return RetrievalStep(
        query=query,
        hits=[
            RetrievedChunk(
                doc_id=chunk.doc_id,
                chunk_id=chunk.chunk_id,
                rank=rank,
                score=chunk.score,
            )
            for rank, chunk in enumerate(chunks, start=1)
        ],
    )


def retrieve(
    query: str,
    k: int = 4,
    chroma_dir: Path = DEFAULT_CHROMA_DIR,
    vector_store: VectorStoreName | None = None,
    database_url: str | None = None,
) -> list[Chunk]:
    """Return the highest-ranked chunks for a natural-language support query.

    Args:
        query: Customer or agent question to search for. Blank queries return no chunks.
        k: Maximum number of chunks to return. Non-positive values return no chunks.
        chroma_dir: Directory containing the persisted local Chroma collection.
        vector_store: Optional adapter override. Defaults to ``VECTOR_STORE``.
        database_url: Optional Postgres URL override for pgvector retrieval.

    Returns:
        Up to ``k`` chunks sorted by descending relevance score.

    Raises:
        ValueError: If the vector-store collection has not been created yet.

    Assumes:
        The corpus was previously ingested into the selected vector store.
    """

    if not query.strip() or k <= 0:
        logger.info(
            "retrieval_skipped",
            extra={"reason": "blank_query_or_non_positive_k", "requested_k": k},
        )
        return []

    selected_store = vector_store or configured_vector_store()
    return _retrieve_from_store(
        query,
        k,
        _default_store(selected_store, chroma_dir=chroma_dir, database_url=database_url),
        vector_store_name=selected_store,
        chroma_dir=chroma_dir,
    )


def _retrieve_from_store(
    query: str,
    k: int,
    store: VectorStore,
    *,
    vector_store_name: VectorStoreName,
    chroma_dir: Path,
) -> list[Chunk]:
    """Return reranked chunks from a raw vector-store candidate query."""

    candidate_count = max(k * 4, k)
    embedding = embed_text(query)
    candidates = store.query(embedding, candidate_count)
    if not candidates:
        return []

    chunks: list[Chunk] = []
    for candidate in candidates:
        chunks.append(
            Chunk(
                doc_id=candidate.doc_id,
                chunk_id=candidate.chunk_id,
                text=candidate.text,
                score=_combined_score(query, candidate.text, candidate.distance),
            )
        )
    ranked_chunks = sorted(chunks, key=lambda chunk: chunk.score, reverse=True)[:k]
    log_extra: dict[str, object] = {
        "requested_k": k,
        "candidate_count": len(candidates),
        "returned_count": len(ranked_chunks),
        "vector_store": vector_store_name,
    }
    if vector_store_name == "chroma":
        log_extra["chroma_dir"] = str(chroma_dir)
    logger.info(
        "retrieval_completed",
        extra=log_extra,
    )
    return ranked_chunks


def _default_store(
    vector_store_name: VectorStoreName,
    *,
    chroma_dir: Path,
    database_url: str | None,
) -> VectorStore:
    if vector_store_name == "pgvector":
        return PgvectorVectorStore(database_url or configured_database_url())
    return ChromaVectorStore(chroma_dir)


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
