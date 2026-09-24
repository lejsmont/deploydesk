"""Check that loop tests cannot read a developer's runtime settings."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest

import deploydesk.config as config_module


@pytest.fixture(scope="module")
def fake_developer_environment(tmp_path_factory: pytest.TempPathFactory) -> Iterator[None]:
    """Provide a fake env file and process setting before per-test cleanup runs."""

    env_file = tmp_path_factory.mktemp("developer-env") / ".env"
    env_file.write_text("JUDGE_MODEL=fake-local-judge\n", encoding="utf-8")
    patch = pytest.MonkeyPatch()
    # why: Module setup runs before the shared function fixture; the fixture must clear
    # both settings even when a developer has them before a loop test starts.
    patch.setattr(config_module.load_local_env, "__defaults__", (env_file,))
    patch.setenv("JUDGE_API_KEY", "fake-ambient-key")
    try:
        yield
    finally:
        patch.undo()


@pytest.mark.usefixtures("fake_developer_environment")
def test_loop_environment_does_not_load_local_env() -> None:
    """Keep tracked runtime settings and the developer's env file out of loop tests."""

    env_example = Path(__file__).resolve().parents[2] / ".env.example"
    runtime_names = {
        line.partition("=")[0].removeprefix("export ").strip()
        for line in env_example.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#") and "=" in line
    }

    assert config_module.load_local_env() == set()
    assert not runtime_names.intersection(os.environ)
