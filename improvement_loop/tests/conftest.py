"""Shared pytest fixtures that give every test the same environment."""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def isolate_vector_store_environment(
    monkeypatch: pytest.MonkeyPatch,
    request: pytest.FixtureRequest,
) -> None:
    """Clear ambient vector-store env unless a test explicitly opts in.

    Args:
        monkeypatch: Pytest fixture for isolated environment mutation.
        request: Current pytest request used to inspect test markers.

    Returns:
        None.
    """

    monkeypatch.delenv("VECTOR_STORE", raising=False)
    monkeypatch.delenv("EMBEDDINGS", raising=False)
    monkeypatch.delenv("EMBEDDING_MODEL_CACHE", raising=False)
    # why: loop tests point the loop dir at a tmp path; clear any ambient value so a test that
    # does not set it writes under the repository default rather than a developer's scratch dir.
    monkeypatch.delenv("IMPROVEMENT_LOOP_DIR", raising=False)
    if request.node.get_closest_marker("requires_database_url") is None:
        monkeypatch.delenv("DATABASE_URL", raising=False)
