"""Tests for the self-improvement loop's directory configuration."""

from __future__ import annotations

from pathlib import Path

import pytest

from improvement_loop.config import configured_improvement_loop_dir

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_configured_improvement_loop_dir_uses_an_env_path_or_the_repository_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert scratch improvement files can move without changing command code.

    Args:
        monkeypatch: Pytest fixture for isolated environment mutation.
    """

    monkeypatch.delenv("IMPROVEMENT_LOOP_DIR", raising=False)
    assert configured_improvement_loop_dir() == REPO_ROOT / "improvement_loop" / "data" / "loop"

    monkeypatch.setenv("IMPROVEMENT_LOOP_DIR", "/tmp/deploydesk-improvement/loop")
    assert configured_improvement_loop_dir() == Path("/tmp/deploydesk-improvement/loop")


@pytest.mark.parametrize("directory", ("src/improvement", "evals/datasets/improvement", "dev/scratch"))
def test_configured_improvement_loop_dir_refuses_nondefault_repository_locations(
    monkeypatch: pytest.MonkeyPatch,
    directory: str,
) -> None:
    """Assert a configuration value cannot turn repository files into scratch artifacts.

    Args:
        monkeypatch: Pytest fixture for isolated environment mutation.
        directory: Repository-relative directory other than the normal loop directory.
    """

    monkeypatch.setenv("IMPROVEMENT_LOOP_DIR", directory)

    with pytest.raises(ValueError, match="must be improvement_loop/data/loop"):
        configured_improvement_loop_dir()


def test_configured_improvement_loop_dir_refuses_a_scratch_proposals_symlink(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a scratch loop cannot reach source through its sibling proposals path.

    Args:
        tmp_path: Pytest-managed external directory for the scratch loop.
        monkeypatch: Pytest fixture for isolated environment mutation.
    """

    scratch_root = tmp_path / "scratch"
    scratch_root.mkdir()
    (scratch_root / "proposals").symlink_to(REPO_ROOT / "src")
    monkeypatch.setenv("IMPROVEMENT_LOOP_DIR", str(scratch_root / "loop"))

    with pytest.raises(ValueError, match="must be improvement_loop/data/loop"):
        configured_improvement_loop_dir()
