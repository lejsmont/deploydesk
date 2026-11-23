"""Retrieve ranked corpus chunks for billing support questions.

This module embeds the query, asks a vector store for raw candidates, and
reranks those candidates for grounded billing-support answers.
"""

from __future__ import annotations

import logging
import math
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import cast

from pydantic import BaseModel, Field

from deploydesk.config import VectorStoreName, configured_database_url, configured_vector_store
from deploydesk.embeddings import embed_text, tokenize
from deploydesk.ingest import DEFAULT_CHROMA_DIR
from deploydesk.retrieval.chroma_store import ChromaVectorStore
from deploydesk.retrieval.pgvector_store import PgvectorVectorStore
from deploydesk.retrieval.store import DocumentStatus, VectorStore
from deploydesk.schema import RetrievalStep, RetrievedChunk, SearchCandidateRank

logger = logging.getLogger(__name__)

# why: Reciprocal Rank Fusion uses k=60 in Cormack, Clarke, and Buettcher (SIGIR 2009);
# remeasure the frozen case set before changing this published-method constant.
RRF_K = 60
# why: scikit-learn's smoothed IDF is log((N + 1) / (df + 1)) + 1; remeasure term-ranking
# movement over the candidate pool before changing this weighting behavior.
IDF_SMOOTHING = 1.0
# why: scikit-learn's smoothed IDF adds 1 after smoothing; remeasure rare-word ordering over the
# candidate pool before changing this weighting behavior.
IDF_OFFSET = 1.0
# why: The local-model measurement needs 32 candidates behind its eight-chunk answer window;
# remeasure wanted-chunk ranks and query cost before changing this multiplier.
CANDIDATE_MULTIPLIER = 4


class Chunk(BaseModel):
    """Source-backed retrieval result.

    Attributes:
        doc_id: Corpus document filename that produced the chunk.
        chunk_id: Stable chunk identifier unique within the corpus collection.
        text: Retrieved chunk body.
        score: Non-negative reciprocal-rank fusion value: the sum of ``1 / (RRF_K + rank)``
            from the vector and rarity-weighted word rankings among the over-fetched candidates;
            ``RRF_K`` is the published constant in this module and higher values are more relevant.
        status: Whether the source document is active or has been replaced.
        replaced_by: The active document that replaces this source, when one exists.
        base_rank: Position before supersession ordering, or ``None`` for a hand-built chunk.
    """

    doc_id: str
    chunk_id: str
    text: str
    score: float = Field(ge=0.0)
    status: DocumentStatus = "active"
    replaced_by: str | None = None
    base_rank: int | None = Field(default=None, ge=1)


def retrieval_step(query: str, chunks: Sequence[Chunk]) -> RetrievalStep:
    """Record the ranked chunks returned for one issued retrieval query.

    Args:
        query: Exact text sent to the retrieval layer.
        chunks: Retrieved chunks in their returned ranking order.

    Returns:
        A trace-ready retrieval step with one-based ranks, reciprocal-rank
        fusion scores, and the exact text supplied to the answerer.
    """

    return RetrievalStep(
        query=query,
        hits=[
            RetrievedChunk(
                doc_id=chunk.doc_id,
                chunk_id=chunk.chunk_id,
                rank=rank,
                score=chunk.score,
                score_method="reciprocal_rank_fusion",
                status=chunk.status,
                base_rank=chunk.base_rank,
                text=chunk.text,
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
    *,
    rankings: list[SearchCandidateRank] | None = None,
) -> list[Chunk]:
    """Return the highest-ranked chunks for a natural-language support query.

    Args:
        query: Customer or agent question to search for. Blank queries return no chunks.
        k: Maximum number of chunks to return. Non-positive values return no chunks.
        chroma_dir: Directory containing the persisted local Chroma collection.
        vector_store: Optional adapter override. Defaults to ``VECTOR_STORE``.
        database_url: Optional Postgres URL override for pgvector retrieval.
        rankings: Optional list to extend with the full pool's rankings in final order.

    Returns:
        Up to ``k`` chunks sorted by descending relevance score.

    Raises:
        ValueError: If the vector-store collection has not been created yet.

    Assumes:
        The corpus was previously ingested into the selected vector store.
    """

    return _retrieve(
        query,
        k,
        chroma_dir=chroma_dir,
        vector_store=vector_store,
        database_url=database_url,
        return_full_pool=False,
        rankings=rankings,
    )


def candidate_count(window_size: int) -> int:
    """Return the raw vector-candidate request size for one answer window.

    Args:
        window_size: Number of ranked chunks the caller will return to the answerer.

    Returns:
        The larger of ``window_size`` and the over-fetched candidate count.
    """

    return max(window_size * CANDIDATE_MULTIPLIER, window_size)


def retrieve_candidate_pool(
    query: str,
    k: int = 4,
    chroma_dir: Path = DEFAULT_CHROMA_DIR,
    vector_store: VectorStoreName | None = None,
    database_url: str | None = None,
) -> list[Chunk]:
    """Return every reranked candidate considered for one answer window.

    Args:
        query: Customer or agent question to search for. Blank queries return no chunks.
        k: Number of chunks the answerer would receive from this candidate pool.
        chroma_dir: Directory containing the persisted local Chroma collection.
        vector_store: Optional adapter override. Defaults to ``VECTOR_STORE``.
        database_url: Optional Postgres URL override for pgvector retrieval.

    Returns:
        Up to ``candidate_count(k)`` chunks in the exact order before the
        answer-window slice. The evaluator records ranks from this list; the
        regular ``retrieve`` function still returns only ``k`` chunks.

    Raises:
        ValueError: If the vector-store collection has not been created yet.
    """

    return _retrieve(
        query,
        k,
        chroma_dir=chroma_dir,
        vector_store=vector_store,
        database_url=database_url,
        return_full_pool=True,
    )


def _retrieve(
    query: str,
    k: int,
    *,
    chroma_dir: Path,
    vector_store: VectorStoreName | None,
    database_url: str | None,
    return_full_pool: bool,
    rankings: list[SearchCandidateRank] | None = None,
) -> list[Chunk]:
    """Run one retrieval request with either answer-window or candidate-pool output."""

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
        return_full_pool=return_full_pool,
        rankings=rankings,
    )


def _retrieve_from_store(
    query: str,
    k: int,
    store: VectorStore,
    *,
    vector_store_name: VectorStoreName,
    chroma_dir: Path,
    return_full_pool: bool = False,
    rankings: list[SearchCandidateRank] | None = None,
) -> list[Chunk]:
    """Return reranked chunks from a raw vector-store candidate query."""

    candidate_request_count = candidate_count(k)
    embedding = embed_text(query)
    candidates = store.query(embedding, candidate_request_count)
    if not candidates:
        return []

    vector_scores = [_vector_score(candidate.distance) for candidate in candidates]
    lexical_scores = _lexical_scores(query, [candidate.text for candidate in candidates])
    vector_ranks = _rank_positions(vector_scores)
    lexical_ranks = _rank_positions(lexical_scores)
    chunks: list[Chunk] = []
    for candidate_index, candidate in enumerate(candidates):
        chunks.append(
            Chunk(
                doc_id=candidate.doc_id,
                chunk_id=candidate.chunk_id,
                text=candidate.text,
                score=_combined_score(
                    vector_rank=vector_ranks[candidate_index],
                    lexical_rank=lexical_ranks[candidate_index],
                ),
                status=candidate.status,
                replaced_by=candidate.replaced_by,
            )
        )
    # why: Equal fused values must not inherit adapter return order; stable chunk ids keep the
    # same candidates in the same order across Chroma and pgvector.
    base_ranked_chunks = sorted(chunks, key=lambda chunk: (-chunk.score, chunk.chunk_id))
    ranked_with_base_rank = [
        chunk.model_copy(update={"base_rank": base_rank})
        # why: The persisted retrieval trace uses one-based positions for people reading it.
        for base_rank, chunk in enumerate(base_ranked_chunks, start=1)
    ]
    ranked_chunks = _apply_supersession_order(ranked_with_base_rank)
    returned_chunks = ranked_chunks if return_full_pool else ranked_chunks[:k]
    if rankings is not None:
        # why: The two rankings are in the store's order. Match them to the final order by id.
        places = {
            (candidate.doc_id, candidate.chunk_id): (meaning, words)
            for candidate, meaning, words in zip(candidates, vector_ranks, lexical_ranks, strict=True)
        }
        # why: Final places count from 1, like the saved hits' ranks, and include the candidates
        # outside the answer window. Check the player's places and the hits' ranks to change it.
        for rank, chunk in enumerate(ranked_chunks, start=1):
            meaning, words = places[chunk.doc_id, chunk.chunk_id]
            rankings.append(SearchCandidateRank(
                chunk_id=chunk.chunk_id, doc_id=chunk.doc_id, status=chunk.status,
                replaced_by=chunk.replaced_by, place_by_meaning=meaning, place_by_words=words,
                # why: Every chunk got a base rank above, so the cast holds.
                base_rank=cast(int, chunk.base_rank), rank=rank,
            ))
    log_extra: dict[str, object] = {
        "requested_k": k,
        "candidate_count": len(candidates),
        "returned_count": len(returned_chunks),
        "candidate_pool_count": len(ranked_chunks),
        "vector_store": vector_store_name,
    }
    if vector_store_name == "chroma":
        log_extra["chroma_dir"] = str(chroma_dir)
    logger.info(
        "retrieval_completed",
        extra=log_extra,
    )
    return returned_chunks


def _apply_supersession_order(chunks: Sequence[Chunk]) -> list[Chunk]:
    """Move replaced chunks below their available active replacements.

    Args:
        chunks: Chunks in score order before this ordering rule.

    Returns:
        Chunks in stable order, with only replaced documents whose replacement
        is present moved after the other chunks.
    """

    available_documents = {chunk.doc_id for chunk in chunks}
    pushed_down = [
        chunk
        for chunk in chunks
        if chunk.status == "replaced" and chunk.replaced_by in available_documents
    ]
    if not pushed_down:
        return list(chunks)

    pushed_down_keys = {(chunk.doc_id, chunk.chunk_id) for chunk in pushed_down}
    remaining = [
        chunk
        for chunk in chunks
        if (chunk.doc_id, chunk.chunk_id) not in pushed_down_keys
    ]
    return [*remaining, *pushed_down]


def _default_store(
    vector_store_name: VectorStoreName,
    *,
    chroma_dir: Path,
    database_url: str | None,
) -> VectorStore:
    if vector_store_name == "pgvector":
        return PgvectorVectorStore(database_url or configured_database_url())
    return ChromaVectorStore(chroma_dir)


def _combined_score(*, vector_rank: int, lexical_rank: int) -> float:
    """Score one candidate from its positions in the two ranking lists.

    Args:
        vector_rank: One-based position in descending vector-score order.
        lexical_rank: One-based position in descending rarity-weighted word-match order.

    Returns:
        Reciprocal-rank fusion value used as ``Chunk.score``.
    """

    return (
        1.0 / (RRF_K + vector_rank)
        + 1.0 / (RRF_K + lexical_rank)
    )


def _vector_score(distance: float) -> float:
    """Convert a lower-is-better vector distance into a higher-is-better score."""

    # why: Chroma returns lower-is-better distances, while the first ranking list is descending.
    return 1.0 / (1.0 + max(distance, 0.0))


def _lexical_scores(query: str, texts: Sequence[str]) -> list[float]:
    """Score every candidate by query-word matches weighted by candidate-pool rarity.

    Args:
        query: Search text whose normalized words are matched.
        texts: Candidate texts returned for the over-fetched ranking pool.

    Returns:
        One word-match score per text, in the same order as ``texts``. A word's
        weight falls as more candidate texts contain it.
    """

    query_terms = tokenize(query)
    if not query_terms:
        return [0.0] * len(texts)

    tokenized_texts = [tokenize(text) for text in texts]
    document_frequency = Counter(
        term
        for text_terms in tokenized_texts
        for term in set(text_terms)
    )
    document_count = len(tokenized_texts)
    return [
        sum(
            # why: Sublinear term frequency keeps repetition from overpowering corpus rarity;
            # remeasure the frozen retrieval set before changing this tradeoff.
            math.log1p(text_terms.count(term)) * _inverse_document_frequency(
                document_count=document_count,
                document_frequency=document_frequency[term],
            )
            for term in query_terms
        )
        / len(query_terms)
        for text_terms in tokenized_texts
    ]


def _inverse_document_frequency(*, document_count: int, document_frequency: int) -> float:
    """Return the smoothed rarity weight for one normalized word."""

    return math.log(
        (document_count + IDF_SMOOTHING)
        / (document_frequency + IDF_SMOOTHING)
    ) + IDF_OFFSET


def _rank_positions(scores: Sequence[float]) -> list[int]:
    """Return descending positions, giving equal scores the same one-based position."""

    if not scores:
        return []
    ranked_indices = sorted(range(len(scores)), key=scores.__getitem__, reverse=True)
    positions = [0] * len(scores)
    last_score = scores[ranked_indices[0]]
    tie_position = 1
    for position, index in enumerate(ranked_indices, start=1):
        if scores[index] != last_score:
            tie_position = position
            last_score = scores[index]
        positions[index] = tie_position
    return positions
