"""Check the reference run's "What a human checked" section against the decisions file it links."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "evals/reports/2026-11-05-reference-run.md"


def _section(text: str, heading: str) -> str:
    match = re.search(rf"(?ms)^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", text)
    assert match is not None, f"Missing report section: {heading}"
    return match[1]


def _table_rows(text: str) -> list[list[str]]:
    lines = [line for line in text.splitlines() if line.startswith("|")]
    return [[cell.strip() for cell in line.strip("|").split("|")] for line in lines[2:]]


@pytest.fixture
def report_text() -> str:
    """Read the committed report without needing any ignored saved-answer file."""
    return REPORT.read_text(encoding="utf-8")


@pytest.fixture
def reading_section(report_text: str) -> str:
    """Limit checks to the report's "What a human checked" section."""
    return _section(report_text, "What a human checked")


@pytest.fixture
def decisions(reading_section: str) -> list[dict[str, Any]]:
    """Follow the section's link to the decisions file, instead of typing its name into the test."""
    links = re.findall(r"\[[^\]]+\]\((\.\./adjudications/[^)\s]+\.jsonl)\)", reading_section)
    assert len(links) == 1, "What a human checked must link to one decisions file under ../adjudications/"
    path = REPORT.parent / links[0]
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


@pytest.fixture
def question_ids() -> set[str]:
    """Read the required question ids from the frozen 53 eval questions."""
    path = ROOT / "evals/datasets/golden_53.jsonl"
    return {json.loads(line)["id"] for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()}


def test_reference_unsupported_count_matches_decisions(
    reading_section: str, decisions: list[dict[str, Any]],
) -> None:
    """The unsupported answer count must come from the linked decisions."""
    found = re.search(r"\bfound (\d+) answers?\b", reading_section)
    assert found is not None, "The section must state how many unsupported answers the human found"
    unsupported = sum(row["claims_supported"] == "unsupported" for row in decisions)
    assert int(found[1]) == unsupported, (
        f"Unsupported answers: report says {found[1]}; decisions file has {unsupported}"
    )


def test_reference_checked_total_matches_decision_rows(
    reading_section: str, decisions: list[dict[str, Any]],
) -> None:
    """The checked answer count must match the number of decisions."""
    total = re.search(r"\bchecked all (\d+) answers\b", reading_section)
    assert total is not None, "The section must state how many answers the human checked"
    assert int(total[1]) == len(decisions), (
        f"Answers checked: report says {total[1]}; decisions file has {len(decisions)}"
    )


def test_reference_decisions_have_no_uncertain_or_unknown_choices(
    decisions: list[dict[str, Any]],
) -> None:
    """The section treats every answer outside the unsupported count as supported."""
    choices = {row["claims_supported"] for row in decisions}
    assert choices <= {"supported", "unsupported"}, (
        "The section implies every other answer is supported; decisions contain an uncertain or unknown choice"
    )


def test_reference_decisions_cover_each_frozen_question_once(
    decisions: list[dict[str, Any]], question_ids: set[str],
) -> None:
    """A repeated decision cannot stand in for a missing question."""
    assert Counter(row["case_id"] for row in decisions) == Counter({qid: 1 for qid in question_ids}), (
        "Decisions must cover every frozen 53 eval question exactly once"
    )


def test_reference_decisions_name_run_one_results_hash(
    report_text: str, decisions: list[dict[str, Any]],
) -> None:
    """Match every decision to run 1 using the results link and the report's Inputs table."""
    run_one = next(row for row in _table_rows(_section(report_text, "The results")) if row[0] == "1")
    link = re.search(r"\[[^\]]+\]\(([^)]+)\)", run_one[-1])
    assert link is not None, "Run 1 must link to its report"
    results_path = Path("evals/results") / Path(link[1]).with_suffix(".jsonl").name
    hashes = {row[0].strip("`"): row[1].strip("`")
              for row in _table_rows(_section(report_text, "Inputs"))}
    prefix = hashes[results_path.as_posix()]
    assert re.fullmatch(r"[a-f0-9]{12}", prefix), "Run 1's Inputs hash must have 12 hex characters"
    for row in decisions:
        assert row["artifact_sha256"].startswith(prefix), (
            f"{row['case_id']}: decision hash does not start with run 1's Inputs hash {prefix}"
        )


def test_reference_named_questions_are_exactly_the_unsupported_decisions(
    reading_section: str, decisions: list[dict[str, Any]], question_ids: set[str],
) -> None:
    """The "What a human checked" section must name exactly the unsupported questions."""
    named = set(re.findall(r"`([^`]+)`", reading_section)) & question_ids
    unsupported = {row["case_id"] for row in decisions if row["claims_supported"] == "unsupported"}
    assert named == unsupported, "Named question ids differ from the unsupported decisions"
