"""Tests for saved improvement events and re-test record refusals."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest

from deploydesk.schema import JudgeCaseResult, load_case_id_records, load_case_results
from improvement_loop.diagnose import diagnose_cases
from improvement_loop.schema import (
    IMPROVEMENT_METRICS,
    ImprovementEvent,
    ImprovementMeasurement,
    ObservedCase,
    RegressionRun,
    RetestCaseChange,
)

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "diagnose"
RESULTS_PATH = FIXTURES_DIR / "six-class-results.jsonl"
JUDGE_PATH = FIXTURES_DIR / "six-class-judge.jsonl"


def _diagnosed_event_data() -> dict[str, object]:
    """Return valid event data with matching saved result, judge, and diagnosis."""

    results = load_case_results(RESULTS_PATH)
    judges = load_case_id_records(JUDGE_PATH, JudgeCaseResult, label="judge result")
    diagnosis = diagnose_cases(
        results,
        judges,
        source_results_path=RESULTS_PATH,
        source_judge_path=JUDGE_PATH,
    )[0]
    result = next(result for result in results if result.case_id == diagnosis.case_id)
    judge = next(judge for judge in judges if judge.case_id == diagnosis.case_id)
    return {
        "proposal_id": diagnosis.id,
        "case_id": diagnosis.case_id,
        "event_type": "diagnosed",
        "recorded_at": datetime(2026, 9, 30, tzinfo=UTC),
        "observed_case": ObservedCase.from_case_result(result),
        "judge_result": judge,
        "diagnosis": diagnosis,
    }


@pytest.mark.parametrize(
    "condition, message",
    (
        ("no_observed_case", "requires observed_case"),
        ("no_judge_result", "requires observed_case"),
        ("no_diagnosis", "requires observed_case"),
        ("no_proposal", "planned event requires proposal"),
        ("no_applied_change", "implemented event requires applied_change"),
        ("no_measurement", "measured event requires measurement"),
        ("closing_no_sentence", "closing event requires"),
        ("closing_blank_sentence", "closing event requires"),
        ("closed_no_sentence", "closed event requires"),
        ("closed_blank_sentence", "closed event requires"),
        ("no_decision", "requires decision"),
        ("wrong_decision", "must match the review decision"),
        ("other_observed_case", "records must name"),
        ("other_judge_case", "records must name"),
        ("other_diagnosis_case", "records must name"),
        ("other_diagnosis_id", "proposal id must match"),
        ("other_proposal_id", "proposal id must match"),
    ),
)
def test_improvement_event_refuses_missing_or_mismatched_evidence(
    condition: str, message: str
) -> None:
    """Each event must carry the saved record or matching decision it claims."""

    data = _diagnosed_event_data()
    if condition.startswith("no_") and condition in {
        "no_observed_case", "no_judge_result", "no_diagnosis"
    }:
        data[condition.removeprefix("no_")] = None
    elif condition in {"no_proposal", "no_applied_change", "no_measurement"}:
        data["event_type"] = {
            "no_proposal": "planned",
            "no_applied_change": "implemented",
            "no_measurement": "measured",
        }[condition]
    elif condition.endswith("sentence"):
        data["event_type"] = condition.split("_", 1)[0]
        if "blank" in condition:
            data["reviewer_answer_requirement"] = "   "
    elif condition in {"no_decision", "wrong_decision"}:
        data["event_type"] = "plan_approved"
        if condition == "wrong_decision":
            data["decision"] = {
                "decision": "rejected",
                "comment": "Do not proceed.",
                "decided_at": datetime(2026, 9, 30, tzinfo=UTC),
            }
    elif condition.startswith("other_") and condition.endswith("_case"):
        field = {
            "other_observed_case": "observed_case",
            "other_judge_case": "judge_result",
            "other_diagnosis_case": "diagnosis",
        }[condition]
        record = data[field]
        assert record is not None
        data[field] = record.model_copy(update={"case_id": "another-case"})
    elif condition == "other_diagnosis_id":
        diagnosis = data["diagnosis"]
        assert diagnosis is not None
        data["diagnosis"] = diagnosis.model_copy(update={"id": uuid4()})
    elif condition == "other_proposal_id":
        diagnosis = data["diagnosis"]
        assert diagnosis is not None
        data["event_type"] = "planned"
        data["proposal"] = {
            "id": uuid4(),
            "diagnosis_class": diagnosis.diagnosis_class,
            "change_kind": diagnosis.recommended_change_kind,
            "evidence_case_ids": [diagnosis.case_id],
            "evidence_fields": diagnosis.evidence_fields,
            "proposed_change": "Update the rule for this diagnosis.",
            "implementer_prompt": "Update the rule and its test.",
            "expected_metric": "passed",
            "expected_effect": "increase",
        }
    else:
        raise AssertionError(f"unhandled test condition: {condition}")

    with pytest.raises(ValueError, match=message):
        ImprovementEvent.model_validate(data)


@pytest.mark.parametrize(
    "condition, message",
    (
        ("missing", "name every frozen-set metric"),
        ("extra", "name every frozen-set metric"),
        ("below_zero", "between 0 and 1"),
        ("above_one", "between 0 and 1"),
    ),
)
def test_improvement_measurement_refuses_incomplete_or_invalid_rates(
    condition: str, message: str
) -> None:
    """Both saved runs must carry exactly the named rates within zero and one."""

    rates = dict.fromkeys(IMPROVEMENT_METRICS, 0.5)
    if condition == "missing":
        rates.pop("passed")
    elif condition == "extra":
        rates["other_rate"] = 0.5
    elif condition == "below_zero":
        rates["passed"] = -0.1
    else:
        rates["passed"] = 1.1
    with pytest.raises(ValueError, match=message):
        ImprovementMeasurement(
            runner="product_live",
            case_count=53,
            expected_metric="passed",
            expected_effect="increase",
            before_rates=rates,
            after_rates=dict.fromkeys(IMPROVEMENT_METRICS, 0.5),
            changed_cases=[],
            regression_run=RegressionRun(case_count=0),
        )


def test_retest_case_change_refuses_an_unchanged_pass_result() -> None:
    """A re-test change row must show a case moving in one direction."""

    with pytest.raises(ValueError, match="different before and after results"):
        RetestCaseChange(case_id="comparison-case", before_passed=False, after_passed=False)
