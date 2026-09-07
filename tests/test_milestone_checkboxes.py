"""Check that completed milestone tasks have no unfinished checklist items."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests.test_plain_language import SEALED_MILESTONES

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _completed_tasks_with_open_items(text: str) -> list[str]:
    """Return checked task headers containing an unchecked nested item.

    Args:
        text: Milestone Markdown using top-level task checkboxes.

    Returns:
        Task headers whose nested checklists still contain unfinished work.
    """
    failures: list[str] = []
    checked_task: str | None = None
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if line.startswith(("- ", "#")):
            checked_task = line if re.match(r"- \[x\] \*\*", line) else None
        if checked_task and re.match(r"\s+- \[ \]", line):
            failures.append(checked_task)
            checked_task = None
    return failures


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
