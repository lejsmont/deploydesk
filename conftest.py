"""Shared pytest fixtures that give every test the same environment."""

from __future__ import annotations

import os
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

import deploydesk.config as config_module


def _local_runtime_environment_variable_names() -> frozenset[str]:
    """Return setting names declared by the tracked local environment template.

    Returns:
        Every valid dotenv name in ``.env.example``.
    """

    env_example = Path(__file__).parent / ".env.example"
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


@pytest.fixture
def load_test_env() -> Iterator[Callable[..., set[str]]]:
    """Provide the real env loader, then remove only the keys it wrote once the test ends.

    The returned callable accepts an optional file path, like ``load_local_env``.
    """

    loaded_names: set[str] = set()

    def load(env_file: Path | None = None) -> set[str]:
        """Load the chosen file and track the keys written by the real loader."""

        loaded = config_module.load_local_env() if env_file is None else config_module.load_local_env(env_file)
        loaded_names.update(loaded)
        return loaded

    try:
        yield load
    finally:
        # why: An absent-key delenv call registers no cleanup; the loader reports its own writes.
        for name in loaded_names:
            os.environ.pop(name, None)


@pytest.fixture(autouse=True)
def isolate_runtime_environment(
    monkeypatch: pytest.MonkeyPatch,
    request: pytest.FixtureRequest,
    tmp_path: Path,
) -> None:
    """Clear local runtime settings unless a database test explicitly opts in.

    Args:
        monkeypatch: Pytest fixture for isolated environment mutation.
        request: Current pytest request used to inspect test markers.
        tmp_path: Empty directory used in place of the developer's local env file.

    Returns:
        None.

    Assumes:
        Tests marked ``requires_database_url`` provide the database URL they need.
    """

    needs_database_url = request.node.get_closest_marker("requires_database_url") is not None
    # why: Clearing process values is not enough when application entry points reload .env.
    # Every imported alias points at this same function object, so changing its default keeps
    # local credentials and optional models out of tests that exercise those entry points.
    monkeypatch.setattr(config_module.load_local_env, "__defaults__", (tmp_path / ".env",))
    for variable_name in LOCAL_RUNTIME_ENVIRONMENT_VARIABLES:
        if variable_name == "DATABASE_URL" and needs_database_url:
            continue
        monkeypatch.delenv(variable_name, raising=False)
