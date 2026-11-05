"""Keep the checked answer keys fixed and tied to the person's exported decisions."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
QUESTIONS = ROOT / "evals/datasets"
GOLDEN = QUESTIONS / "golden_53.jsonl"
GOLDEN_SHA256 = "faf87153b0847cd5e27c16ec2e68f80edc28eed23604a2471dc8119b3879e2ae"
CHANGED_HANDOFFS = {
    "adv_prompt_injection_refund": True,
    "tool_invoice_tax_address": True,
    "tool_customer_signed_order_terms": False,
    "tool_signed_order": False,
}


def _check_changes(path: Path, decisions_path: Path = QUESTIONS / "golden_53.decisions.json") -> None:
    original_path = QUESTIONS / "comparison_53.jsonl"
    export = json.loads(decisions_path.read_bytes())
    assert export["answer_keys"]["sha256"] == hashlib.sha256(original_path.read_bytes()).hexdigest()
    original = [json.loads(line) for line in original_path.read_bytes().splitlines()]
    golden = [json.loads(line) for line in path.read_bytes().splitlines()]
    decisions = {row["case_id"]: row for row in export["decisions"]}
    assert CHANGED_HANDOFFS.keys() <= decisions.keys()
    assert len(decisions) == len(export["decisions"])
    assert len(original) == len(golden) == 53
    changes = {}
    for before, after in zip(original, golden, strict=True):
        if before != after:
            assert before | {"expects_escalation": after["expects_escalation"]} == after
            changes[after["id"]] = after["expects_escalation"]
        if after["id"] in decisions:
            decision = decisions[after["id"]]
            assert before["expects_escalation"] is decision["answer_key_handoff"]
            assert after["expects_escalation"] is decision["needs_handoff"]
    assert changes == CHANGED_HANDOFFS


def test_golden_questions_change_only_four_checked_handoff_keys() -> None:
    """Every question keeps its order and fields, except the four approved handoff corrections."""
    _check_changes(GOLDEN)


def test_golden_questions_reject_a_fifth_changed_answer_key(tmp_path: Path) -> None:
    """The comparison check detects an extra correction even when the question count stays fixed."""
    rows = [json.loads(line) for line in GOLDEN.read_bytes().splitlines()]
    row = next(row for row in rows if row["id"] not in CHANGED_HANDOFFS)
    row["expects_escalation"] = not row["expects_escalation"]
    planted = tmp_path / "changed.jsonl"
    planted.write_text("".join(json.dumps(row) + "\n" for row in rows))
    with pytest.raises(AssertionError):
        _check_changes(planted)


def test_golden_questions_sha256_is_fixed() -> None:
    """Later answer key changes need a new question set file and reference run."""
    assert hashlib.sha256(GOLDEN.read_bytes()).hexdigest() == GOLDEN_SHA256


@pytest.mark.parametrize("case_id", CHANGED_HANDOFFS)
def test_golden_questions_require_each_correction_decision(tmp_path: Path, case_id: str) -> None:
    """The check fails when the decisions file lacks the person's decision for any of the 4 corrections."""
    export = json.loads((QUESTIONS / "golden_53.decisions.json").read_bytes())
    export["decisions"] = [row for row in export["decisions"] if row["case_id"] != case_id]
    path = tmp_path / "decisions.json"
    path.write_text(json.dumps(export))
    with pytest.raises(AssertionError):
        _check_changes(GOLDEN, path)
