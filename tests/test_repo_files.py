"""Prove repository inventories include live text and report Git failures consistently."""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from tests import _repo_files
from tests._repo_files import VENDORED, repo_text_files


@pytest.mark.parametrize("markdown_only", [False, True])
def test_file_inventory_includes_live_files_and_skips_ignored_deleted_binary_and_vendor_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, markdown_only: bool
) -> None:
    """Git discovery includes tracked/new UTF-8 files and omits ignored, deleted, or vendor files."""

    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    for filename in ("tracked.md", "deleted.md", "tracked-ignored.md"):
        (tmp_path / filename).write_text("tracked\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    (tmp_path / "deleted.md").unlink()
    (tmp_path / ".gitignore").write_text("ignored.md\ntracked-ignored.md\n", encoding="utf-8")
    for filename in (".env.example", "Makefile", "new.md", "ignored.md"):
        (tmp_path / filename).write_text("text\n", encoding="utf-8")
    (tmp_path / "binary.md").write_bytes(b"\xff\xfe")
    for tree in VENDORED:
        vendor = tmp_path / tree
        vendor.mkdir(parents=True)
        (vendor / "upstream.md").write_text("third-party text\n", encoding="utf-8")
    monkeypatch.setattr(_repo_files, "PROJECT_ROOT", tmp_path)

    inventory = _repo_files.repo_markdown if markdown_only else repo_text_files
    expected = {"new.md", "tracked.md"}
    if not markdown_only:
        expected |= {".gitignore", ".env.example", "Makefile"}
    assert {path.relative_to(tmp_path).as_posix() for path in inventory()} == expected


@pytest.mark.parametrize("inventory", [repo_text_files, _repo_files.repo_markdown])
@pytest.mark.parametrize("missing_git", [False, True])
def test_file_inventory_reports_git_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    inventory: Callable[[], list[Path]],
    missing_git: bool,
) -> None:
    """Both inventories raise when Git is unavailable or the directory is not a repository."""

    monkeypatch.setattr(_repo_files, "PROJECT_ROOT", tmp_path)
    if missing_git:
        monkeypatch.setenv("PATH", str(tmp_path))
    error = FileNotFoundError if missing_git else subprocess.CalledProcessError
    with pytest.raises(error):
        inventory()
