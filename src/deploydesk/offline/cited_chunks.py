"""Select and render retrieved policy chunks for offline readers.

The judge and label worksheet prefer exact text saved by the eval and use the
plain corpus for older results. Each caller chooses whether its text needs escaping.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

from deploydesk.ingest import chunk_document, load_corpus_docs
from deploydesk.schema import CaseResult, Citation


def corpus_chunks_by_id(corpus_dir: Path) -> dict[str, tuple[str, str]]:
    """Rebuild a chunk-id lookup from one policy corpus directory.

    Args:
        corpus_dir: Directory containing the policy Markdown files.

    Returns:
        Each chunk id mapped to its document id and full policy text.

    Raises:
        ValueError: If the directory contains no policy Markdown files.
    """

    return {
        chunk["chunk_id"]: (chunk["doc_id"], chunk["text"])
        for doc_id, text in load_corpus_docs(corpus_dir).items()
        for chunk in chunk_document(doc_id, text)
    }


def evidence_chunks_by_id(
    result: CaseResult,
    *,
    corpus_chunks: dict[str, tuple[str, str]],
) -> dict[str, tuple[str, str]]:
    """Prefer exact saved retrieval text and use the corpus for older result files.

    Args:
        result: Stored eval result whose final retrieved ids identify the evidence.
        corpus_chunks: Current plain corpus text keyed by chunk id.

    Returns:
        Corpus text with each available final retrieved chunk replaced by the
        exact text stored in the eval trace.

    Assumes:
        The latest retrieval step containing an id is the text supplied to the
        answerer when a run retried retrieval.
    """

    chunks = dict(corpus_chunks)
    final_chunk_ids = set(result.retrieved_chunk_ids)
    saved_chunk_ids: set[str] = set()
    for step in reversed(result.trace.retrieval_steps):
        for hit in step.hits:
            if (
                hit.chunk_id in final_chunk_ids
                and hit.chunk_id not in saved_chunk_ids
                and hit.text is not None
            ):
                chunks[hit.chunk_id] = (hit.doc_id, hit.text)
                saved_chunk_ids.add(hit.chunk_id)
    return chunks


def render_cited_chunks(
    citations: Sequence[Citation],
    *,
    chunks_by_id: dict[str, tuple[str, str]],
    render_text: Callable[[str], str] | None = None,
) -> str:
    """Render cited chunk ids, document ids, and full text for one reader.

    Args:
        citations: Cited chunks to render in their stored order.
        chunks_by_id: Current policy chunks keyed by chunk id.
        render_text: Optional text change for a model prompt's reserved markers.

    Returns:
        The cited chunk ids, document ids, and full text.

    Raises:
        KeyError: If a cited chunk is absent from ``chunks_by_id``.
    """

    if not citations:
        return "(no cited policy chunks)"
    renderer = render_text or _identity
    rendered_chunks: list[str] = []
    for citation in citations:
        # why: Callers name missing citations before this helper asks for their text.
        _, text = chunks_by_id[citation.chunk_id]
        rendered_chunks.append(
            f"[{renderer(citation.chunk_id)}]\n"
            f"doc_id: {renderer(citation.doc_id)}\n"
            f"text:\n{renderer(text)}"
        )
    return "\n\n".join(rendered_chunks)


def render_retrieved_chunks(
    retrieved_chunk_ids: Sequence[str],
    *,
    citations: Sequence[Citation],
    chunks_by_id: dict[str, tuple[str, str]],
    render_text: Callable[[str], str] | None = None,
) -> str:
    """Render every retrieved chunk and mark the chunks the answer cited.

    Args:
        retrieved_chunk_ids: Chunks present in the agent's retrieved context, in rank order.
        citations: Chunks the saved answer named as support.
        chunks_by_id: Current policy chunks keyed by chunk id.
        render_text: Optional text change for a model prompt's reserved markers.

    Returns:
        The retrieved chunks with a ``cited_by_agent`` marker beside each one.

    Raises:
        KeyError: If a retrieved chunk is absent from ``chunks_by_id``.
    """

    if not retrieved_chunk_ids:
        return "(no retrieved policy chunks)"
    renderer = render_text or _identity
    cited_ids = {citation.chunk_id for citation in citations}
    rendered_chunks: list[str] = []
    seen_ids: set[str] = set()
    for chunk_id in retrieved_chunk_ids:
        if chunk_id in seen_ids:
            continue
        seen_ids.add(chunk_id)
        doc_id, text = chunks_by_id[chunk_id]
        rendered_chunks.append(
            f"[{renderer(chunk_id)}]\n"
            f"doc_id: {renderer(doc_id)}\n"
            f"cited_by_agent: {'yes' if chunk_id in cited_ids else 'no'}\n"
            f"text:\n{renderer(text)}"
        )
    return "\n\n".join(rendered_chunks)


def unresolved_citations(
    citations: Sequence[Citation],
    *,
    chunks_by_id: dict[str, tuple[str, str]],
) -> list[Citation]:
    """Return citations missing from this corpus or linked to another document.

    Args:
        citations: Stored citations to check against the current policy corpus.
        chunks_by_id: Current policy chunks keyed by chunk id.

    Returns:
        Citations whose chunk is absent or whose document id does not match.
    """

    unresolved: list[Citation] = []
    for citation in citations:
        chunk = chunks_by_id.get(citation.chunk_id)
        if chunk is None or chunk[0] != citation.doc_id:
            unresolved.append(citation)
    return unresolved


def _identity(value: str) -> str:
    """Return worksheet text without changing its characters."""

    return value
