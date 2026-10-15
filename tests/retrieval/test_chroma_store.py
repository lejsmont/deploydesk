"""Tests for Chroma query limits and collection metadata."""

from pathlib import Path
from unittest.mock import Mock

import pytest

from deploydesk.retrieval import chroma_store
from deploydesk.retrieval.store import EmbeddingDimensionMismatchError


def test_chroma_nonpositive_limit_returns_no_candidates(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Skip storage access when the caller permits no results."""

    factory = Mock()
    monkeypatch.setattr(chroma_store.chromadb, "PersistentClient", factory)
    assert chroma_store.ChromaVectorStore(tmp_path).query([1.0], 0) == []
    factory.assert_not_called()


@pytest.mark.parametrize("metadata", [None, {"embedding_dimension": 0}, {"embedding_dimension": "1"}])
def test_chroma_invalid_dimension_metadata_refuses_query(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, metadata: object,
) -> None:
    """Reject collections without a positive stored dimension before asking for rows."""

    collection = Mock(metadata=metadata)
    collection.count.return_value = 1
    client = Mock()
    client.get_collection.return_value = collection
    monkeypatch.setattr(chroma_store.chromadb, "PersistentClient", Mock(return_value=client))
    with pytest.raises(EmbeddingDimensionMismatchError) as raised:
        chroma_store.ChromaVectorStore(tmp_path).query([1.0], 1)
    assert str(raised.value) == "Chroma collection has no valid embedding dimension metadata; re-ingest the corpus"
    collection.query.assert_not_called()
