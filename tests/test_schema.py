"""Tests for shared answer and evaluation schema rules."""

from __future__ import annotations

from pathlib import Path

import pytest

from deploydesk.schema import escalation_direction, load_case_results


def test_case_result_loader_skips_blank_lines(tmp_path: Path) -> None:
    """Ignore whitespace records while retaining the adjacent saved answer."""

    sample = Path(__file__).resolve().parents[1] / "evals/results/sample-case-result.jsonl"
    path = tmp_path / "results.jsonl"
    path.write_text("\n  \n" + sample.read_text() + "\n \n")
    expected = load_case_results(sample)
    assert load_case_results(path) == expected


@pytest.mark.parametrize(
    ("expects_escalation", "needs_escalation", "direction"),
    [
        (True, False, "missed"),
        (False, True, "over"),
        (True, True, "none"),
        (False, False, "none"),
    ],
)
def test_escalation_direction_names_both_mismatches(
    expects_escalation: bool, needs_escalation: bool, direction: str,
) -> None:
    """Shared grading names both mismatches and accepts both matching decisions."""

    assert escalation_direction(
        expects_escalation=expects_escalation,
        needs_escalation=needs_escalation,
    ) == direction
