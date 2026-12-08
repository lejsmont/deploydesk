"""Check that test output defaults and the saved-results check protect existing runs."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest

import conftest as shared_fixtures

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("change", ["create", "overwrite", "delete", "rewrite", "create_delete"])
def test_saved_results_check_rejects_file_changes(tmp_path: Path, change: str) -> None:
    """Catch new, changed and deleted files, including a rewrite that leaves the original bytes."""
    path = tmp_path / "evals/results/nested/answer.jsonl"
    path.parent.mkdir(parents=True)
    if change not in {"create", "create_delete"}:
        path.write_text("saved answer\n")
    context = contextmanager(shared_fixtures.preserve_saved_results.__wrapped__)
    with pytest.raises(AssertionError, match="Tests changed files under evals/results/:") as raised:
        with context(SimpleNamespace(rootpath=tmp_path)):
            if change == "delete":
                path.unlink()
            elif change == "rewrite":
                before = path.stat()
                path.write_text("saved answer\n")
                # why: Set a different timestamp explicitly so the check does not depend on the filesystem clock.
                os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns + 1))
            else:
                path.write_text("new answer\n")
                if change == "create_delete":
                    path.unlink()
    assert "nested" in str(raised.value)


def test_saved_results_check_accepts_reads_and_temporary_output(tmp_path: Path) -> None:
    """Reading saved results and writing elsewhere leave the check satisfied."""
    path = tmp_path / "evals/results/answer.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text("saved answer\n")
    context = contextmanager(shared_fixtures.preserve_saved_results.__wrapped__)
    with context(SimpleNamespace(rootpath=tmp_path)):
        assert path.read_text() == "saved answer\n"
        (tmp_path / "temporary-output.jsonl").write_text("new answer\n")


def test_saved_results_change_fails_the_pytest_run(tmp_path: Path) -> None:
    """A write in a temporary checkout must make pytest fail during session teardown."""
    for name in ("conftest.py", ".env.example"):
        shutil.copyfile(ROOT / name, tmp_path / name)
    (tmp_path / "pyproject.toml").write_text('[tool.pytest.ini_options]\naddopts = "-q"\n')
    (tmp_path / "test_write.py").write_text(
        'from pathlib import Path\n'
        'def test_write_saved_result():\n'
        '    path = Path(__file__).parent / "evals/results/answer.jsonl"\n'
        '    path.parent.mkdir(parents=True)\n'
        '    path.write_text("must fail")\n'
    )
    environment = dict(os.environ, PYTHONPATH=os.pathsep.join((str(ROOT / "src"), str(ROOT))))
    result = subprocess.run(
        ["make", "--no-print-directory", "-f", str(ROOT / "Makefile"), "test",
         f"TEST_COMMAND={sys.executable} -m pytest -q test_write.py"],
        cwd=tmp_path, env=environment, capture_output=True, text=True, check=False,
    )
    assert result.returncode != 0, "Changing saved results must fail the pytest run."
    assert "Tests changed files under evals/results/:" in result.stdout and "answer.jsonl" in result.stdout
