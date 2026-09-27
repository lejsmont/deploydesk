"""Tests for rendering saved retrieved policy chunks in offline reports."""

from __future__ import annotations

from deploydesk.offline.cited_chunks import render_retrieved_chunks
from deploydesk.schema import Citation


def test_render_retrieved_chunks_lists_duplicate_chunk_id_once() -> None:
    """Repeated retrieval hits render once, in first-seen order, with citation marks."""

    rendered = render_retrieved_chunks(
        ["chunk-first", "chunk-first", "chunk-second"],
        citations=[Citation(doc_id="policy-first.md", chunk_id="chunk-first")],
        chunks_by_id={
            "chunk-first": ("policy-first.md", "First policy text."),
            "chunk-second": ("policy-second.md", "Second policy text."),
        },
    )

    assert rendered == (
        "[chunk-first]\n"
        "doc_id: policy-first.md\n"
        "cited_by_agent: yes\n"
        "text:\nFirst policy text.\n\n"
        "[chunk-second]\n"
        "doc_id: policy-second.md\n"
        "cited_by_agent: no\n"
        "text:\nSecond policy text."
    )
