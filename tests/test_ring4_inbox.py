"""Regression tests for the live-eval findings left for the self-improvement loop."""

from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RING4_INBOX = PROJECT_ROOT / "dev" / "milestones" / "ring4-inbox-live-eval-findings.md"


def test_ring4_inbox_leaves_only_unshipped_live_eval_work_open() -> None:
    """Assert completed publication and labelling work is not listed as remaining work."""

    text = RING4_INBOX.read_text(encoding="utf-8")

    assert "## F1 —" in text
    assert "## F2 —" in text
    assert "## F3 —" in text
    assert "**Remaining work:**" in text
    assert "| halluc | total cost | p50 ms |" in text
    assert "## F4 — Closed: total cost labels the whole run" in text
    assert "## F5 — Closed: the live row is published" in text
    assert "still unpublished" not in text
