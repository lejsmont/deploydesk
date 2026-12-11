"""Tests for shared answer and evaluation schema rules."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from deploydesk.schema import (
    AnswerTrace,
    CaseResult,
    SavedAnswer,
    escalation_direction,
    load_case_results,
)


def test_case_result_loader_skips_blank_lines(tmp_path: Path) -> None:
    """Ignore whitespace records while retaining the adjacent saved answer."""

    sample = Path(__file__).resolve().parents[1] / "evals/results/sample-case-result.jsonl"
    path = tmp_path / "results.jsonl"
    path.write_text("\n  \n" + sample.read_text() + "\n \n")
    expected = load_case_results(sample)
    assert load_case_results(path) == expected


def test_case_result_loads_an_old_score_with_answer_confidence() -> None:
    """Keep reading the sample result and omit its retired field when writing it again."""

    sample = Path(__file__).resolve().parents[1] / "evals/results/sample-case-result.jsonl"
    raw = json.loads(sample.read_text())
    assert "answer_confidence" in raw

    result, = load_case_results(sample)

    assert isinstance(result, CaseResult)
    assert result.case_id == raw["case_id"]
    assert result.answer_text == raw["answer_text"]
    assert "answer_confidence" not in result.model_dump()


def test_answer_trace_loads_with_and_without_review_failure_errors() -> None:
    """Read an older trace and keep the error kinds and fields in a newer one."""

    old = {
        "retrieved_chunk_ids": [], "tool_calls": [], "final_decision": "answered",
        "review_skipped": True, "review_failure_reason": "invalid_reply",
    }
    trace = AnswerTrace.model_validate_json(json.dumps(old))
    assert trace.review_failure_errors is None
    assert "review_failure_errors" not in json.loads(trace.model_dump_json())

    errors = [{"kind": "missing", "field": "critique"}, {"kind": "extra_forbidden", "field": None}]
    trace = AnswerTrace.model_validate_json(json.dumps({**old, "review_failure_errors": errors}))
    assert json.loads(trace.model_dump_json())["review_failure_errors"] == errors
    assert AnswerTrace.model_validate_json(trace.model_dump_json()) == trace


@pytest.mark.parametrize("retry_cause", ["review_evidence_request", "validator_rejection"])
def test_saved_answer_loads_old_search_retries(retry_cause: str) -> None:
    """Read both searches and their causes from a saved answer written before the route changed."""

    question = "When is payment due?"
    saved = SavedAnswer.model_validate_json(json.dumps({
        "case_id": "payment_deadline",
        "defect_class": "example",
        "question": question,
        "answer": {"text": "A billing specialist can help.", "citations": [],
                   "needs_escalation": True},
        "trace": {
            "retrieved_chunk_ids": [],
            "retrieval_steps": [{"query": question, "hits": []}] * 2,
            "tool_calls": [],
            "iteration_causes": ["planner_fetch", retry_cause],
            "act_observe_iterations": 2,
            "final_decision": "abstained",
        },
        "tool_evidence": [],
        "usage": {},
        "latency_ms": 0,
    }))

    assert saved.trace.iteration_causes == ["planner_fetch", retry_cause]
    assert [step.query for step in saved.trace.retrieval_steps] == [question, question]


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
