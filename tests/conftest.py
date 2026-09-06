"""Shared pytest fixtures that give every test the same environment."""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def isolate_runtime_environment(
    monkeypatch: pytest.MonkeyPatch,
    request: pytest.FixtureRequest,
) -> None:
    """Clear ambient logging and storage settings unless a test explicitly opts in.

    Args:
        monkeypatch: Pytest fixture for isolated environment mutation.
        request: Current pytest request used to inspect test markers.

    Returns:
        None.
    """

    monkeypatch.delenv("LOG_ANSWER_TEXT", raising=False)
    monkeypatch.delenv("VECTOR_STORE", raising=False)
    monkeypatch.delenv("EMBEDDINGS", raising=False)
    monkeypatch.delenv("EMBEDDING_MODEL_CACHE", raising=False)
    if request.node.get_closest_marker("requires_database_url") is None:
        monkeypatch.delenv("DATABASE_URL", raising=False)
