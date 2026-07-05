"""Regression tests for corpus ingestion and retrieval ranking."""

from pathlib import Path

import pytest

import deploydesk.retrieve as retrieve_module
from deploydesk.ingest import DEFAULT_CORPUS_DIR, chunk_document, ingest_corpus
from deploydesk.retrieve import retrieve


def test_chunk_document_returns_source_identifiers() -> None:
    """Assert chunking preserves stable source identifiers."""

    chunks = chunk_document(
        "refunds-policy.md",
        "# Refunds\n\nRefunds are limited.\n\nEscalate duplicate charges.",
        max_words=4,
    )

    assert [chunk["chunk_id"] for chunk in chunks] == [
        "refunds-policy.md::chunk-0",
        "refunds-policy.md::chunk-1",
        "refunds-policy.md::chunk-2",
    ]
    assert all(chunk["doc_id"] == "refunds-policy.md" for chunk in chunks)


def test_ingest_persists_and_refund_query_retrieves_refund_policy(tmp_path: Path) -> None:
    """Assert a refund query retrieves the refund policy after ingestion.

    Args:
        tmp_path: Pytest-managed temporary directory for an isolated Chroma store.
    """

    chroma_dir = tmp_path / "chroma"

    chunk_count = ingest_corpus(corpus_dir=DEFAULT_CORPUS_DIR, chroma_dir=chroma_dir)
    chunks = retrieve(
        "Can I get a refund after 40 days on a renewal?",
        k=3,
        chroma_dir=chroma_dir,
    )

    assert chunk_count >= 8
    assert chunks, "retrieval should return ranked chunks"
    assert chunks[0].doc_id == "refunds-policy.md"
    assert chunks[0].chunk_id.startswith("refunds-policy.md::chunk-")
    assert "refund" in chunks[0].text.lower()
    assert chunks[0].score >= chunks[-1].score


def test_ingest_replaces_existing_collection(tmp_path: Path) -> None:
    """Assert re-ingestion works when a Chroma collection already exists.

    Args:
        tmp_path: Pytest-managed temporary directory for an isolated Chroma store.
    """

    chroma_dir = tmp_path / "chroma"

    first_count = ingest_corpus(corpus_dir=DEFAULT_CORPUS_DIR, chroma_dir=chroma_dir)
    second_count = ingest_corpus(corpus_dir=DEFAULT_CORPUS_DIR, chroma_dir=chroma_dir)

    assert first_count == second_count


def test_retrieve_empty_query_returns_no_chunks(tmp_path: Path) -> None:
    """Assert blank retrieval queries short-circuit to no chunks.

    Args:
        tmp_path: Pytest-managed temporary directory for an isolated Chroma store.
    """

    ingest_corpus(corpus_dir=DEFAULT_CORPUS_DIR, chroma_dir=tmp_path / "chroma")

    assert retrieve("   ", chroma_dir=tmp_path / "chroma") == []


def test_retrieve_missing_collection_raises_value_error(tmp_path: Path) -> None:
    """Assert retrieval reports an uncreated corpus with the public exception contract.

    Args:
        tmp_path: Pytest-managed temporary directory for an empty Chroma store.
    """

    with pytest.raises(ValueError, match="has not been created"):
        retrieve("refund policy", chroma_dir=tmp_path / "chroma")


def test_retrieve_empty_collection_returns_no_chunks(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert empty Chroma collections short-circuit without querying.

    Args:
        tmp_path: Pytest-managed temporary directory for an unused Chroma path.
        monkeypatch: Pytest fixture for replacing the Chroma client.
    """

    class EmptyCollection:
        """Minimal Chroma collection stub with no stored rows."""

        def count(self) -> int:
            """Return the fake collection size."""

            return 0

        def query(self, **kwargs: object) -> dict[str, list[object]]:
            """Fail if retrieval tries to query an empty collection."""

            raise AssertionError("empty collections should not be queried")

    class FakeClient:
        """Minimal Chroma client stub returning the empty collection."""

        def get_collection(self, name: str) -> EmptyCollection:
            """Return the fake collection for any requested name."""

            return EmptyCollection()

    monkeypatch.setattr(retrieve_module.chromadb, "PersistentClient", lambda **kwargs: FakeClient())

    assert retrieve("refund policy", chroma_dir=tmp_path / "chroma") == []


def test_retrieve_clamps_chroma_query_to_stored_count(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert retrieval does not ask Chroma for more rows than exist.

    Args:
        tmp_path: Pytest-managed temporary directory for an unused Chroma path.
        monkeypatch: Pytest fixture for replacing the Chroma client.
    """

    captured: dict[str, int] = {}

    class SmallCollection:
        """Minimal Chroma collection stub with fewer rows than rerank candidates."""

        def count(self) -> int:
            """Return the fake collection size."""

            return 2

        def query(self, **kwargs: object) -> dict[str, list[object]]:
            """Capture query size and return two fake chunks."""

            captured["n_results"] = int(kwargs["n_results"])
            return {
                "documents": [["Refunds are limited.", "Cancellation stops renewal."]],
                "metadatas": [
                    [
                        {
                            "doc_id": "refunds-policy.md",
                            "chunk_id": "refunds-policy.md::chunk-0",
                        },
                        {
                            "doc_id": "cancellation.md",
                            "chunk_id": "cancellation.md::chunk-0",
                        },
                    ]
                ],
                "distances": [[0.1, 0.2]],
            }

    class FakeClient:
        """Minimal Chroma client stub returning a small collection."""

        def get_collection(self, name: str) -> SmallCollection:
            """Return the fake collection for any requested name."""

            return SmallCollection()

    monkeypatch.setattr(retrieve_module.chromadb, "PersistentClient", lambda **kwargs: FakeClient())

    chunks = retrieve("refund policy", k=8, chroma_dir=tmp_path / "chroma")

    assert captured["n_results"] == 2
    assert [chunk.doc_id for chunk in chunks] == ["refunds-policy.md", "cancellation.md"]
