"""Rebuild and render cited policy chunks for offline readers.

The judge puts cited chunks in a model prompt. The label worksheet puts the
same chunks in Markdown. Each caller chooses whether its text needs escaping.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

from deploydesk.ingest import chunk_document, load_corpus_docs
from deploydesk.schema import Citation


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
