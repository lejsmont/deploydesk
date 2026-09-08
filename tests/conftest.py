"""Shared pytest fixtures that give every test the same environment."""

from __future__ import annotations

from pathlib import Path

import pytest


def _local_runtime_environment_variable_names() -> frozenset[str]:
    """Return setting names declared by the tracked local environment template.

    Returns:
        Every valid dotenv name in ``.env.example``.
    """

    env_example = Path(__file__).parent.parent / ".env.example"
    names: set[str] = set()
    for line in env_example.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        name, separator, _ = stripped.removeprefix("export ").strip().partition("=")
        if separator:
            names.add(name.strip())
    return frozenset(names)


LOCAL_RUNTIME_ENVIRONMENT_VARIABLES = _local_runtime_environment_variable_names()


@pytest.fixture(autouse=True)
def isolate_runtime_environment(
    monkeypatch: pytest.MonkeyPatch,
    request: pytest.FixtureRequest,
) -> None:
    """Clear local runtime settings unless a database test explicitly opts in.

    Args:
        monkeypatch: Pytest fixture for isolated environment mutation.
        request: Current pytest request used to inspect test markers.

    Returns:
        None.

    Assumes:
        Tests marked ``requires_database_url`` provide the database URL they need.
    """

    needs_database_url = request.node.get_closest_marker("requires_database_url") is not None
    for variable_name in LOCAL_RUNTIME_ENVIRONMENT_VARIABLES:
        if variable_name == "DATABASE_URL" and needs_database_url:
            continue
        monkeypatch.delenv(variable_name, raising=False)
