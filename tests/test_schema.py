"""Tests for shared answer and evaluation schema rules."""

from __future__ import annotations

import pytest

from deploydesk.schema import escalation_direction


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
