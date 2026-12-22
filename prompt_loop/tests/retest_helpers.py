"""Grades and rule results for a retest with one target question and one held-out question."""

from __future__ import annotations

from prompt_loop import retest


def _grades(passes: int) -> list[dict[str, object]]:
    return [{"case_id": "example", "source_runner": "product_live", "status": "completed", "checks": {}, "escalation_direction": "none",
             "retrieved_text_supports_answer": "supported" if i < passes else "unsupported",
             "tool_supports_answer": "not_applicable", "reason": "Evidence."}
            for i in range(3)]

def _measure(target_before: int = 0, target_after: int = 3, held_before: int = 3,
             held_after: int = 3, retry: bool = True) -> dict:
    before = {"target": _grades(target_before), "held": _grades(held_before)}
    after = {"target": _grades(target_after), "held": _grades(held_after)}
    return retest.evaluate_rules(["target"], ["held"], before, after,
                                 {"comparison": True}, {"comparison": False}, {"comparison": retry})
