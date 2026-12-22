"""Check that completed milestone tasks have no unfinished checklist items."""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.plain_language_helpers import SEALED_MILESTONES

PROJECT_ROOT = Path(__file__).resolve().parents[1]
COMMIT_HASH = re.compile(r"(?<![A-Za-z0-9])[0-9a-fA-F]{7,40}(?![A-Za-z0-9])")
# why: These guides were created before the commit-evidence rule; newer guides must name hashes.
PRE_EVIDENCE_MILESTONES = frozenset(
    {
        "milestone-05-ring4-self-improvement-loop.md",
        "milestone-06-ring5-answer-review.md",
        "milestone-07-close-the-loop.md",
    }
)


def _lines_outside_code_fences(text: str) -> Iterator[tuple[int, str]]:
    """Yield numbered Markdown lines outside triple-backtick or tilde code blocks."""

    in_fence = False
    for number, line in enumerate(text.splitlines(), start=1):
        if line.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if not in_fence:
            yield number, line


def _completed_tasks_with_open_items(text: str) -> list[str]:
    """Return checked task headers containing an unchecked nested item.

    Args:
        text: Milestone Markdown using top-level task checkboxes.

    Returns:
        Task headers whose nested checklists still contain unfinished work.
    """
    failures: list[str] = []
    checked_task: str | None = None
    for _, line in _lines_outside_code_fences(text):
        if line.startswith(("- ", "#")):
            checked_task = line if re.match(r"- \[x\] \*\*", line) else None
        if checked_task and re.match(r"\s+- \[ \]", line):
            failures.append(checked_task)
            checked_task = None
    return failures


def _committed_ticks_without_hash(text: str) -> list[tuple[int, str]]:
    """Return ticked nested committed boxes lacking a hexadecimal commit id."""

    return [
        (number, line)
        for number, line in _lines_outside_code_fences(text)
        if re.match(r"\s+- \[x\] committed\b", line) and COMMIT_HASH.search(line) is None
    ]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("- [x] **T1 — Done**\n  - Done when:\n    - [ ] committed", ["- [x] **T1 — Done**"]),
        ("- [x] **T1 — Done**\n    - [x] committed", []),
        ("- [ ] **T1 — Open**\n    - [ ] committed", []),
        ("- [x] **T1 — Done**\n- [ ] **T2 — Open**\n    - [ ] committed", []),
        ("- [x] **T1 — Done**\n## Close checklist\n- [ ] tagged", []),
        ("- [x] **T1 — Done**\n    ```text\n    - [ ] example\n    ```", []),
    ],
)
def test_checkbox_check_detects_unfinished_tasks(text: str, expected: list[str]) -> None:
    """Distinguish unfinished task work from other Markdown checkboxes.

    Args:
        text: Stand-in milestone content.
        expected: Checked headers that must be reported.
    """
    assert _completed_tasks_with_open_items(text) == expected


def test_completed_milestone_tasks_have_no_open_checklist_items() -> None:
    """Check editable milestone files without rewriting sealed historical guides."""
    failures = [
        f"{path.name}: {header}"
        for path in sorted((PROJECT_ROOT / "dev/milestones").glob("*.md"))
        # why: Finished guides are historical records under AGENTS.md, not editable checklists.
        if path.name not in SEALED_MILESTONES
        for header in _completed_tasks_with_open_items(path.read_text(encoding="utf-8"))
    ]
    assert not failures, "\n".join(failures)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("    - [x] committed", [(1, "    - [x] committed")]),
        ("    - [x] committed — `abc1234`", []),
        ("    - [x] committed — abc1234, def5678", []),
        ("    - [ ] committed", []),
        ("```text\n    - [x] committed\n```", []),
    ],
)
def test_committed_tick_needs_a_commit_hash(
    text: str, expected: list[tuple[int, str]]
) -> None:
    """Check the saved hash format without asking Git to resolve it."""

    assert _committed_ticks_without_hash(text) == expected


def test_ticked_committed_boxes_name_a_commit() -> None:
    """Check guides written after the evidence rule for a hash beside each committed tick."""

    failures = [
        f"{path.name}:{number}: {line.strip()}"
        for path in sorted((PROJECT_ROOT / "dev/milestones").glob("*.md"))
        if path.name not in SEALED_MILESTONES and path.name not in PRE_EVIDENCE_MILESTONES
        for number, line in _committed_ticks_without_hash(path.read_text(encoding="utf-8"))
    ]
    assert not failures, "\n".join(failures)
