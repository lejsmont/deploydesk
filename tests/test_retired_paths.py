"""Prove live repository text uses current paths and the scan detects retired spellings."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import pytest

from tests._repo_files import PROJECT_ROOT, repo_text_files

# why: AGENTS.md keeps a list in code when adding an item must receive a reviewed diff.
RETIRED_PATHS = {
    # why: The current architecture guide replaces the deleted archive.
    "docs/ARCHITECTURE-old.md": "docs/ARCHITECTURE.md",
    # why: ADR-0028 moved the loop's working records into its separate top-level package.
    "dev/loop": "improvement_loop/data/loop",
    # why: ADR-0028 moved proposed fixes beside the loop's other data.
    "dev/proposals": "improvement_loop/data/proposals",
}

# why: These records preserve what was true when written, including paths since retired.
HISTORICAL_TREES = ("docs/adr", "dev/milestones", "improvement_loop/data")
EXCLUDED_FILES = {"LEARNINGS.md", Path(__file__).relative_to(PROJECT_ROOT).as_posix()}


def _retired_path_references(paths: Iterable[Path], root: Path) -> list[str]:
    """Return file, line, old path, and replacement for each match outside saved history."""

    found = []
    for path in paths:
        relative = path.relative_to(root).as_posix()
        if relative in EXCLUDED_FILES or any(
            relative.startswith(f"{tree}/") for tree in HISTORICAL_TREES
        ):
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            for retired, current in RETIRED_PATHS.items():
                # why: A bare path catches prose as well as ignore patterns ending in a slash.
                if retired in line:
                    found.append(f"{relative}:{number}: {retired} -> {current}")
    return found


def test_live_text_uses_current_paths() -> None:
    """Every tracked or new live text file must be free of the reviewed retired paths."""

    references = _retired_path_references(repo_text_files(), PROJECT_ROOT)
    assert not references, "retired paths in live files:\n" + "\n".join(references)


@pytest.mark.parametrize("retired,current", RETIRED_PATHS.items())
@pytest.mark.parametrize("filename,suffix", [(".env.example", ""), (".gitignore", "/briefs/")])
def test_scan_flags_retired_path_in_stand_in_file(
    tmp_path: Path, retired: str, current: str, filename: str, suffix: str
) -> None:
    """Both bare prose paths and slash-suffixed ignore paths produce a useful failure location."""

    path = tmp_path / filename
    path.write_text(f"use {retired}{suffix}\n", encoding="utf-8")
    assert _retired_path_references([path], tmp_path) == [f"{filename}:1: {retired} -> {current}"]
    path.write_text(f"use {current}{suffix}\n", encoding="utf-8")
    assert _retired_path_references([path], tmp_path) == []


@pytest.mark.parametrize(
    "filename",
    [*(f"{tree}/record.txt" for tree in HISTORICAL_TREES), *sorted(EXCLUDED_FILES)],
)
def test_scan_preserves_historical_records_and_its_own_list(tmp_path: Path, filename: str) -> None:
    """Historical records and this test's reviewed list may retain every retired spelling."""

    path = tmp_path / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(RETIRED_PATHS), encoding="utf-8")
    assert _retired_path_references([path], tmp_path) == []
