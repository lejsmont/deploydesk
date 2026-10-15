"""Tests for document labels read from vector stores."""

import pytest

from deploydesk.retrieval.store import coerce_document_status


def test_document_status_refuses_unknown_label() -> None:
    """Reject a stored status that ranking cannot classify."""

    with pytest.raises(ValueError) as raised:
        coerce_document_status("retired")
    assert str(raised.value) == "unknown corpus document status: 'retired'"
