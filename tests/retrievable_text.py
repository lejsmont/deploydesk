"""Shared assertions for text that a retrieval model or answer model can read."""

from __future__ import annotations

import re

PROHIBITED_EDITORIAL_TERMS = (
    "evaluation",
    "distractor",
    "fictional",
    "near-miss",
    "retrieval trap",
)
EDITORIAL_STATUS_PATTERN = re.compile(r"^\*\*status:", flags=re.MULTILINE)


def assert_no_editorial_metadata(text: str, *, label: str) -> None:
    """Assert retrieved text does not disclose how the material is tested.

    Args:
        text: Lowercase policy or summary text that a model can retrieve.
        label: File or record name shown when the assertion fails.
    """

    assert not any(term in text for term in PROHIBITED_EDITORIAL_TERMS), label
    assert EDITORIAL_STATUS_PATTERN.search(text) is None, label
