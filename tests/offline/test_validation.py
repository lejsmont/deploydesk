"""Tests for selecting stored eval cases for two independent human labels."""

from __future__ import annotations

import hashlib
import json
import logging
import re
import socket
import subprocess
import sys
from datetime import date
from io import StringIO
from pathlib import Path

import pytest

import deploydesk.offline.judge as judge_module
import deploydesk.offline.validation as validation_module
from deploydesk.llm import AnthropicLLMClient
from deploydesk.offline.validation import write_validation_sample


@pytest.mark.parametrize("mixed", [False, True])
def test_validation_sample_refuses_partial_or_mixed_evidence_labels(tmp_path: Path, mixed: bool) -> None:
    """Keep existing label bytes when their evidence columns disagree."""

    results, _ = _write_result_dump(tmp_path, case_count=25, failure_count=0)
    artifacts = write_validation_sample(results, seed=1, labels_dir=tmp_path / "labels")
    labels = _labels(artifacts)
    if mixed:
        labels[0].pop("retrieved_text_supports_answer")
        labels[0].pop("tool_supports_answer")
    else:
        labels[0].pop("tool_supports_answer")
    artifacts.labels_path.write_text("\n".join(json.dumps(row) for row in labels) + "\n")
    previous = artifacts.labels_path.read_bytes()
    with pytest.raises(ValueError) as raised:
        write_validation_sample(results, seed=1, labels_dir=tmp_path / "labels")
    expected = "mixes older cited-text labels and evidence labels" if mixed else "only one of retrieved_text_supports_answer and tool_supports_answer"
    assert expected in str(raised.value)
    assert artifacts.labels_path.read_bytes() == previous


def test_validation_report_refuses_partial_evidence_columns(tmp_path: Path) -> None:
    """Reject one evidence column before choosing a report calculation."""

    row = _human_label("case", needs_escalation=False)
    row["retrieved_text_supports_answer"] = "supported"
    labels = _write_completed_labels(tmp_path, [row], rate_case_ids=["case"])
    with pytest.raises(ValueError) as raised:
        validation_module.main(["report", "--judge", str(tmp_path / "unused.jsonl"), "--labels", str(labels)])
    assert str(raised.value) == f"human label file has a row with only one of retrieved_text_supports_answer and tool_supports_answer: {labels}"


@pytest.mark.parametrize("evidence,value,field", [
    (False, "yes", "needs_escalation"),
    (True, "yes", "needs_escalation"),
    (True, None, "needs_escalation"),
    (True, "invalid", "tool_supports_answer"),
])
def test_validation_completed_labels_refuse_invalid_values(
    tmp_path: Path, evidence: bool, value: object, field: str,
) -> None:
    """Name the case and invalid human decision instead of comparing it."""

    row = (_t3c_human_label("case", needs_escalation=False, retrieved_text_supports_answer="supported",
                           tool_supports_answer="supported") if evidence else _human_label("case", needs_escalation=False))
    row[field] = value
    labels = _write_completed_labels(tmp_path, [row], rate_case_ids=["case"])
    judge = _write_judge_dump(tmp_path, [_judge_record("case", cited_text_supports="supported")])
    calculate = validation_module.calculate_judge_validation if evidence else validation_module.calculate_escalation_validation
    with pytest.raises(ValueError) as raised:
        calculate(judge, labels_path=labels)
    assert str(raised.value) == f"invalid {field} label for case case: {value!r}"


@pytest.mark.parametrize("content", [None, "not JSON", "[]"])
def test_validation_missing_or_invalid_metadata_refuses(tmp_path: Path, content: str | None) -> None:
    """Require readable sample metadata before comparing a valid label."""

    labels = _write_completed_labels(tmp_path, [_human_label("case", needs_escalation=False)], rate_case_ids=["case"])
    metadata = labels.with_suffix(".meta.json")
    if content is None:
        metadata.unlink()
    else:
        metadata.write_text(content)
    with pytest.raises(ValueError) as raised:
        validation_module.calculate_escalation_validation(tmp_path / "unused.jsonl", labels_path=labels)
    assert str(raised.value) == f"invalid validation metadata: {metadata}"


@pytest.mark.parametrize("selected,expected", [(["case", "missing"], "label file is missing selected case missing"),
                                                  ([], "label file has unselected case case")])
def test_validation_labels_must_match_selected_cases(tmp_path: Path, selected: list[str], expected: str) -> None:
    """Refuse both omitted selected labels and additional unselected labels."""

    labels = _write_completed_labels(tmp_path, [_human_label("case", needs_escalation=False)], rate_case_ids=selected)
    judge = _write_judge_dump(tmp_path, [_judge_record("case", cited_text_supports="supported")])
    with pytest.raises(ValueError) as raised:
        validation_module.calculate_escalation_validation(judge, labels_path=labels)
    assert str(raised.value) == expected


@pytest.mark.parametrize("missing", [False, True])
def test_validation_evidence_counts_missing_and_other_verdicts(tmp_path: Path, missing: bool) -> None:
    """Separate unavailable judge verdicts from disagreements involving no applicable evidence."""

    labels = _write_completed_labels(tmp_path, [_t3c_human_label("case", needs_escalation=False,
        retrieved_text_supports_answer="supported", tool_supports_answer="supported")], rate_case_ids=["case"])
    row = _judge_record("case", cited_text_supports="not_applicable", tool_supports_answer="not_applicable")
    if missing:
        row.update(status="failed", retrieved_text_supports_answer=None, tool_supports_answer=None,
                   judge_needs_escalation=None, failure_reason="usage_unavailable")
    judge = _write_judge_dump(tmp_path, [row])
    summary = validation_module.calculate_judge_validation(judge, labels_path=labels)
    for metric in (summary.retrieved_text, summary.tool):
        assert metric.compared_case_count == (0 if missing else 1)
        assert metric.missing_judge_case_ids == (("case",) if missing else ())
        assert metric.other_disagreement_case_ids == (() if missing else ("case",))
        assert metric.disagreement_case_ids == (() if missing else ("case",))


def test_validation_only_human_finds_unsupported_evidence(tmp_path: Path) -> None:
    """Count the disagreement where the human rejects evidence the judge accepted."""

    labels = _write_completed_labels(tmp_path, [_t3c_human_label("case", needs_escalation=False,
        retrieved_text_supports_answer="unsupported", tool_supports_answer="unsupported")], rate_case_ids=["case"])
    judge = _write_judge_dump(tmp_path, [_judge_record("case", cited_text_supports="supported", tool_supports_answer="supported")])
    summary = validation_module.calculate_judge_validation(judge, labels_path=labels)
    for metric in (summary.retrieved_text, summary.tool):
        assert metric.human_unsupported_case_ids == ("case",)
        assert metric.judge_unsupported_case_ids == metric.other_disagreement_case_ids == ()
        assert metric.disagreement_case_ids == ("case",)


def test_validation_old_cited_text_label_requires_a_decision(tmp_path: Path) -> None:
    """Refuse an unfilled cited-text decision before reading judge records."""

    labels = _write_completed_labels(tmp_path, [_human_label("case", needs_escalation=False, cited_text_supports=None)], rate_case_ids=["case"])
    with pytest.raises(ValueError) as raised:
        validation_module.calculate_escalation_validation(tmp_path / "unused.jsonl", labels_path=labels)
    assert str(raised.value) == "unfilled cited_text_supports label for case case"


def test_validation_report_command_prints_evidence_rates(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Choose the evidence report and print both comparisons through the command."""

    labels = _write_completed_labels(tmp_path, [_t3c_human_label("case", needs_escalation=False,
        retrieved_text_supports_answer="supported", tool_supports_answer="supported")], rate_case_ids=["case"])
    judge = _write_judge_dump(tmp_path, [_judge_record("case", cited_text_supports="supported", tool_supports_answer="supported")])
    report = _write_judge_report(tmp_path)
    monkeypatch.setattr(judge_module, "DEFAULT_REPORT_DIR", report.parent)
    output = StringIO()
    assert validation_module.main(["report", "--judge", str(judge), "--labels", str(labels)], output=output) == 0
    assert "retrieved-text 1 of 1; tool-result 1 of 1" in output.getvalue()
    assert "Tool-result support disagreement" in report.read_text()


@pytest.mark.parametrize("replacement", [None, "not JSON", "[]"])
def test_validation_refresh_refuses_metadata_changed_during_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, replacement: str | None,
) -> None:
    """Refuse a second metadata read after the file changes during report writing."""

    labels = _write_completed_labels(tmp_path, [_human_label("case", needs_escalation=False)], rate_case_ids=["case"])
    judge = _write_judge_dump(tmp_path, [_judge_record("case", cited_text_supports="supported")])
    report = _write_judge_report(tmp_path)
    monkeypatch.setattr(judge_module, "DEFAULT_REPORT_DIR", report.parent)
    metadata = labels.with_suffix(".meta.json")
    write_report = judge_module.write_judge_validation_status

    def change_metadata(path: Path, **kwargs: object) -> Path:
        """Reproduce a local file change between the command's two reads."""

        result = write_report(path, **kwargs)
        if replacement is None:
            metadata.unlink()
        else:
            metadata.write_text(replacement)
        return result

    monkeypatch.setattr(judge_module, "write_judge_validation_status", change_metadata)
    with pytest.raises(ValueError) as raised:
        validation_module.main(["report", "--judge", str(judge), "--labels", str(labels), "--refresh-judge-hash"])
    assert str(raised.value) == f"invalid validation metadata: {metadata}"
    assert not metadata.exists() if replacement is None else metadata.read_text() == replacement


def test_validation_report_undated_judge_filename_refuses(tmp_path: Path) -> None:
    """Require a date before looking up the report paired with a judge dump."""

    labels = _write_completed_labels(tmp_path, [_human_label("case", needs_escalation=False)], rate_case_ids=["case"])
    original = _write_judge_dump(tmp_path, [_judge_record("case", cited_text_supports="supported")])
    judge = tmp_path / "undated.jsonl"
    original.rename(judge)
    with pytest.raises(ValueError) as raised:
        validation_module.main(["report", "--judge", str(judge), "--labels", str(labels)])
    assert str(raised.value) == f"judge filename must start with YYYY-MM-DD: {judge}"


def test_validation_sample_ignores_judge_case_absent_from_answers(tmp_path: Path) -> None:
    """Exclude an unrelated judge record from the selected audit cases."""

    results, _ = _write_result_dump(tmp_path, case_count=25, failure_count=0)
    judge = _write_judge_dump(tmp_path, [_judge_record("other-case", cited_text_supports="unsupported")])
    artifacts = write_validation_sample(results, seed=1, labels_dir=tmp_path / "labels", judge_path=judge)
    assert _metadata(artifacts)["audit_case_ids"] == []
    assert "other-case" not in _label_case_ids(artifacts)


def test_validation_worksheet_names_unavailable_tool_evidence(tmp_path: Path) -> None:
    """Keep a readable worksheet when saved tool evidence cannot join a fixture."""

    rows = [_result_record(index, passed=True, tool_calls=[_tool_call()] if index == 0 else []) for index in range(25)]
    results = _write_records(tmp_path, rows)
    artifacts = write_validation_sample(results, seed=1, labels_dir=tmp_path / "labels", fixtures_dir=tmp_path / "missing")
    assert "Tool evidence unavailable: cannot read tool fixture:" in artifacts.worksheet_path.read_text()


def _result_record(
    index: int,
    *,
    passed: bool,
    case_id: str | None = None,
    citations: list[dict[str, str]] | None = None,
    citation_support: bool = True,
    tool_calls: list[dict[str, object]] | None = None,
) -> dict[str, object]:
    """Return one schema-valid stored eval record with visible worksheet text."""

    active_case_id = case_id or f"case-{index:02d}"
    active_citations = citations or []
    active_retrieved_chunk_ids = [str(citation["chunk_id"]) for citation in active_citations]
    active_tool_calls = tool_calls or []
    return {
        "case_id": active_case_id,
        "category": "review-needed",
        "question": f"Should a person handle saved case {index:02d}?",
        "answer_text": f"Recorded answer for saved case {index:02d}.",
        "answer_confidence": 0.9,
        "runner": "product_live",
        "checks": {
            "escalation_accuracy": passed,
            "citation_support": citation_support,
        },
        "passed": passed,
        "hallucinated": False,
        "expects_escalation": index % 2 == 0,
        "needs_escalation": index % 2 == 0,
        "escalation_error": "none",
        "retrieved_docs": [],
        "retrieved_chunk_ids": active_retrieved_chunk_ids,
        "cited_docs": [],
        "citations": active_citations,
        "tool_names": [str(tool_call["name"]) for tool_call in active_tool_calls],
        "trace": {
            "act_observe_iterations": 0,
            "deficiency": None,
            "escalation_reason": None,
            "final_decision": "answered",
            "iteration_causes": [],
            "retrieval_steps": [],
            "retrieved_chunk_ids": active_retrieved_chunk_ids,
            "tool_calls": active_tool_calls,
            "validation_verdicts": ["sufficient"],
        },
        "usage": None,
        "latency_ms": 1.0,
    }


def _tool_call() -> dict[str, object]:
    """Return one successful fixture-backed tool call for a synthetic result."""

    return {
        "name": "get_subscription",
        "args": {"customer_id": "cus_acme"},
        "outcome": "ok",
    }


def _write_records(
    tmp_path: Path,
    records: list[dict[str, object]],
    *,
    filename: str = "2026-08-01-live.jsonl",
) -> Path:
    """Write records to one result-dump path and return that path."""

    path = tmp_path / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(json.dumps(record) for record in records) + "\n",
        encoding="utf-8",
    )
    return path


def _write_result_dump(
    tmp_path: Path,
    *,
    case_count: int = 53,
    failure_count: int = 7,
    filename: str = "2026-08-01-live.jsonl",
    reverse_records: bool = False,
) -> tuple[Path, list[dict[str, object]]]:
    """Write a result dump and return its records in their original order."""

    records = [
        _result_record(index, passed=index >= failure_count) for index in range(case_count)
    ]
    written_records = list(reversed(records)) if reverse_records else records
    return _write_records(tmp_path, written_records, filename=filename), records


def _judge_record(
    case_id: str,
    *,
    cited_text_supports: str,
    judge_needs_escalation: bool | None = False,
    tool_supports_answer: str = "not_applicable",
    status: str = "completed",
    reason: str = "A judge-only verdict sentence.",
) -> dict[str, object]:
    """Return one schema-valid stored judge record for a source case id."""

    return {
        "case_id": case_id,
        "source_runner": "product_live",
        "status": status,
        "failure_reason": None,
        "checks": {
            "escalation_direction": True,
            "retrieved_text_supports_answer": True,
            "tool_supports_answer": True,
        },
        "escalation_direction": "none",
        "judge_needs_escalation": judge_needs_escalation,
        "retrieved_text_supports_answer": cited_text_supports,
        "tool_supports_answer": tool_supports_answer,
        "reason": reason,
        "unresolved_citation_count": 0,
        "usage": None,
        "raw_response": "",
    }


def _write_judge_dump(tmp_path: Path, records: list[dict[str, object]]) -> Path:
    """Write a judge JSONL fixture and return its path."""

    path = tmp_path / "2026-08-01-judge.jsonl"
    path.write_text(
        "\n".join(json.dumps(record) for record in records) + "\n",
        encoding="utf-8",
    )
    return path


def _human_label(
    case_id: str,
    *,
    needs_escalation: object,
    cited_text_supports: object = "supported",
) -> dict[str, object]:
    """Return one completed human-label record for a test case."""

    return {
        "case_id": case_id,
        "needs_escalation": needs_escalation,
        "escalation_note": "A human review note.",
        "cited_text_supports": cited_text_supports,
        "cited_text_note": "A human citation note.",
    }


def _t3c_human_label(
    case_id: str,
    *,
    needs_escalation: bool,
    retrieved_text_supports_answer: str,
    tool_supports_answer: str,
) -> dict[str, object]:
    """Return one evidence-label row with escalation, retrieved-text, and tool verdicts."""

    return {
        "case_id": case_id,
        "needs_escalation": needs_escalation,
        "escalation_note": "A human escalation decision.",
        "retrieved_text_supports_answer": retrieved_text_supports_answer,
        "retrieved_text_note": "A human retrieved-text decision.",
        "tool_supports_answer": tool_supports_answer,
        "tool_note": "A human tool decision.",
    }


def _write_completed_labels(
    tmp_path: Path,
    records: list[dict[str, object]],
    *,
    rate_case_ids: list[str],
    audit_case_ids: list[str] | None = None,
    source_judge_sha256: str | None = None,
) -> Path:
    """Write completed labels and their matching metadata for one report test."""

    labels_path = tmp_path / "judge-validation-2026-08-01.jsonl"
    labels_path.write_text(
        "\n".join(json.dumps(record) for record in records) + "\n",
        encoding="utf-8",
    )
    metadata: dict[str, object] = {
        "rate_case_ids": rate_case_ids,
        "audit_case_ids": audit_case_ids or [],
    }
    if source_judge_sha256 is not None:
        metadata["source_judge_sha256"] = source_judge_sha256
    labels_path.with_suffix(".meta.json").write_text(
        json.dumps(metadata) + "\n",
        encoding="utf-8",
    )
    return labels_path


def _write_judge_report(tmp_path: Path) -> Path:
    """Write a dated judge report that a validation command can update."""

    report_path = tmp_path / "reports" / "2026-08-01-judge.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        "# DeployDesk offline judge report\n\n"
        "## Judge-model usage\n"
        "- model `fixture-judge`\n\n"
        "## Validation status\n"
        "- No linked human-label file was supplied, so this report publishes no quality numbers.\n",
        encoding="utf-8",
    )
    return report_path


def _metadata(artifacts: validation_module.ValidationArtifacts) -> dict[str, object]:
    """Read the metadata record written by the sampler."""

    return json.loads(artifacts.metadata_path.read_text(encoding="utf-8"))


def _labels(artifacts: validation_module.ValidationArtifacts) -> list[dict[str, object]]:
    """Read each blank-label row written by the sampler."""

    return [
        json.loads(line)
        for line in artifacts.labels_path.read_text(encoding="utf-8").splitlines()
    ]


def _label_case_ids(artifacts: validation_module.ValidationArtifacts) -> list[str]:
    """Return the label-file case ids in their written order."""

    return [str(label["case_id"]) for label in _labels(artifacts)]


def _patch_empty_corpus(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep selection tests independent from local policy-file contents."""

    monkeypatch.setattr(validation_module, "corpus_chunks_by_id", lambda _path: {})


def test_validation_sample_same_seed_rewrites_identical_metadata_and_labels(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert the recorded seed recreates byte-identical committed label files.

    Args:
        tmp_path: Pytest-managed directory for the stored dump and output files.
        monkeypatch: Pytest fixture for the local cited-chunk lookup.
    """

    _patch_empty_corpus(monkeypatch)
    results_path, _ = _write_result_dump(tmp_path)
    first = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=tmp_path / "labels",
        worksheet_path=tmp_path / "worksheet.md",
    )
    first_metadata = first.metadata_path.read_bytes()
    first_labels = first.labels_path.read_bytes()

    second = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=tmp_path / "labels",
        worksheet_path=tmp_path / "worksheet.md",
    )

    assert second.metadata_path.read_bytes() == first_metadata
    assert second.labels_path.read_bytes() == first_labels


def test_validation_sample_includes_a_tool_case_outside_the_seed_draw(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert every recorded tool case enters the 25-case rate sample."""

    _patch_empty_corpus(monkeypatch)
    records = [
        _result_record(index, passed=index >= 7)
        for index in range(53)
    ]
    records[7] = _result_record(7, passed=True, tool_calls=[_tool_call()])
    results_path = _write_records(tmp_path, records)

    artifacts = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=tmp_path / "labels",
        worksheet_path=tmp_path / "worksheet.md",
    )

    rate_case_ids = _metadata(artifacts)["rate_case_ids"]
    assert len(rate_case_ids) == 25
    assert "case-07" in rate_case_ids


def test_validation_sample_counts_a_failed_tool_case_once_while_filling_the_sample(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a failed tool case is one required case, not two sample entries."""

    _patch_empty_corpus(monkeypatch)
    records = [
        _result_record(
            index,
            passed=index >= 7,
            tool_calls=[_tool_call()] if index < 25 else None,
        )
        for index in range(53)
    ]
    results_path = _write_records(tmp_path, records)

    artifacts = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=tmp_path / "labels",
        worksheet_path=tmp_path / "worksheet.md",
    )

    rate_case_ids = _metadata(artifacts)["rate_case_ids"]
    assert len(rate_case_ids) == 25
    assert len(set(rate_case_ids)) == 25
    assert {f"case-{index:02d}" for index in range(25)} <= set(rate_case_ids)
    assert rate_case_ids.count("case-00") == 1


def test_validation_sample_keeps_a_tool_contradiction_out_of_the_audit_ids(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a tool contradiction already required by the rate stays out of the audit set."""

    _patch_empty_corpus(monkeypatch)
    records = [
        _result_record(index, passed=index >= 7)
        for index in range(53)
    ]
    records[7] = _result_record(7, passed=True, tool_calls=[_tool_call()])
    results_path = _write_records(tmp_path, records)
    judge_path = _write_judge_dump(
        tmp_path,
        [_judge_record("case-07", cited_text_supports="unsupported")],
    )

    artifacts = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=tmp_path / "labels",
        worksheet_path=tmp_path / "worksheet.md",
        judge_path=judge_path,
    )

    metadata = _metadata(artifacts)
    assert "case-07" in metadata["rate_case_ids"]
    assert "case-07" not in metadata["audit_case_ids"]
    assert set(metadata["rate_case_ids"]).isdisjoint(metadata["audit_case_ids"])


def test_validation_sample_rejects_more_required_cases_than_the_sample_size(
    tmp_path: Path,
) -> None:
    """Assert the sample names both the required-case count and the 25-case limit."""

    records = [
        _result_record(
            index,
            passed=True,
            tool_calls=[_tool_call()] if index < 26 else None,
        )
        for index in range(30)
    ]
    results_path = _write_records(tmp_path, records)

    with pytest.raises(ValueError, match=r"26 required cases.*25 required cases"):
        write_validation_sample(results_path, seed=20260803, labels_dir=tmp_path / "labels")


def test_validation_sample_repeats_tool_case_selection_for_the_same_seed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert the same seed and dump produce the same required cases and draw."""

    _patch_empty_corpus(monkeypatch)
    records = [
        _result_record(index, passed=index >= 7)
        for index in range(53)
    ]
    records[7] = _result_record(7, passed=True, tool_calls=[_tool_call()])
    results_path = _write_records(tmp_path, records)

    first = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=tmp_path / "first-labels",
        worksheet_path=tmp_path / "first-worksheet.md",
    )
    second = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=tmp_path / "second-labels",
        worksheet_path=tmp_path / "second-worksheet.md",
    )

    assert _metadata(first)["rate_case_ids"] == _metadata(second)["rate_case_ids"]


def test_validation_sample_migrates_escalation_labels_without_old_citation_values(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a new worksheet keeps old escalation decisions and clears old evidence labels."""

    _patch_empty_corpus(monkeypatch)
    results_path, _ = _write_result_dump(tmp_path)
    labels_dir = tmp_path / "labels"
    initial = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=labels_dir,
        worksheet_path=tmp_path / "worksheet.md",
    )
    old_rows = _labels(initial)
    for row in old_rows:
        row["needs_escalation"] = row["case_id"] == old_rows[0]["case_id"]
        row["escalation_note"] = "Existing human escalation decision."
        row["cited_text_supports"] = "supported"
    initial.labels_path.write_text(
        "\n".join(json.dumps(row) for row in old_rows) + "\n",
        encoding="utf-8",
    )

    migrated = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=labels_dir,
        worksheet_path=tmp_path / "worksheet.md",
    )

    rows_by_case_id = {str(row["case_id"]): row for row in _labels(migrated)}
    first_case_id = str(old_rows[0]["case_id"])
    assert rows_by_case_id[first_case_id]["needs_escalation"] is True
    assert rows_by_case_id[first_case_id]["escalation_note"] == (
        "Existing human escalation decision."
    )
    assert all(row["retrieved_text_supports_answer"] is None for row in rows_by_case_id.values())
    assert all(row["tool_supports_answer"] is None for row in rows_by_case_id.values())
    assert all("cited_text_supports" not in row for row in rows_by_case_id.values())


def test_validation_sample_migrates_escalation_labels_by_case_when_selection_changes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Assert selection changes carry stayers, blank joiners, and drop leavers."""

    _patch_empty_corpus(monkeypatch)
    records = [
        _result_record(index, passed=index >= 7)
        for index in range(53)
    ]
    results_path = _write_records(tmp_path, records)
    labels_dir = tmp_path / "labels"
    initial = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=labels_dir,
        worksheet_path=tmp_path / "worksheet.md",
    )
    old_rows = _labels(initial)
    for row in old_rows:
        row["needs_escalation"] = row["case_id"] == "case-00"
        row["escalation_note"] = f"Keep {row['case_id']} decision."
    initial.labels_path.write_text(
        "\n".join(json.dumps(row) for row in old_rows) + "\n",
        encoding="utf-8",
    )

    records[7] = _result_record(7, passed=True, tool_calls=[_tool_call()])
    _write_records(tmp_path, records)
    caplog.set_level(logging.INFO, logger=validation_module.logger.name)

    migrated = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=labels_dir,
        worksheet_path=tmp_path / "worksheet.md",
    )

    old_ids = {str(row["case_id"]) for row in old_rows}
    new_rows = _labels(migrated)
    new_by_case_id = {str(row["case_id"]): row for row in new_rows}
    new_ids = set(new_by_case_id)
    carried_ids = old_ids & new_ids
    joined_ids = new_ids - old_ids
    dropped_ids = old_ids - new_ids
    old_by_case_id = {str(row["case_id"]): row for row in old_rows}

    assert carried_ids
    assert joined_ids
    assert dropped_ids
    for case_id in carried_ids:
        assert new_by_case_id[case_id]["needs_escalation"] == old_by_case_id[case_id][
            "needs_escalation"
        ]
        assert new_by_case_id[case_id]["escalation_note"] == old_by_case_id[case_id][
            "escalation_note"
        ]
    for case_id in joined_ids:
        assert new_by_case_id[case_id]["needs_escalation"] is None
        assert new_by_case_id[case_id]["escalation_note"] == ""
    assert not dropped_ids & new_ids

    migration_log = [
        record
        for record in caplog.records
        if record.message == "judge_validation_labels_migrated"
    ][-1]
    assert migration_log.carried_escalation_label_count == len(carried_ids)
    assert migration_log.joined_blank_case_count == len(joined_ids)
    assert migration_log.dropped_case_ids == sorted(dropped_ids)


def test_validation_sample_refuses_to_replace_a_completed_t3c_label(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert sampling cannot erase an evidence decision a person already entered."""

    _patch_empty_corpus(monkeypatch)
    results_path, _ = _write_result_dump(tmp_path)
    labels_dir = tmp_path / "labels"
    initial = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=labels_dir,
        worksheet_path=tmp_path / "worksheet.md",
    )
    rows = _labels(initial)
    rows[0]["retrieved_text_supports_answer"] = "supported"
    initial.labels_path.write_text(
        "\n".join(json.dumps(row) for row in rows) + "\n",
        encoding="utf-8",
    )
    original_labels = initial.labels_path.read_bytes()

    with pytest.raises(
        ValueError,
        match=rf"refusing to overwrite non-null retrieved_text_supports_answer label for case {rows[0]['case_id']}",
    ):
        write_validation_sample(
            results_path,
            seed=20260803,
            labels_dir=labels_dir,
            worksheet_path=tmp_path / "worksheet.md",
        )

    assert initial.labels_path.read_bytes() == original_labels


def test_validation_sample_refuses_a_completed_evidence_label_on_a_dropped_case(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a completed evidence label cannot disappear when its case leaves the sample."""

    _patch_empty_corpus(monkeypatch)
    records = [
        _result_record(index, passed=index >= 7)
        for index in range(53)
    ]
    results_path = _write_records(tmp_path, records)
    labels_dir = tmp_path / "labels"
    initial = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=labels_dir,
        worksheet_path=tmp_path / "worksheet.md",
    )
    old_rows = _labels(initial)

    records[7] = _result_record(7, passed=True, tool_calls=[_tool_call()])
    _write_records(tmp_path, records)
    new_selection = validation_module._select_validation_case_ids(
        results_path=results_path,
        source_results=validation_module.load_case_results(results_path),
        seed=20260803,
        judge_path=None,
    )
    old_ids = {str(row["case_id"]) for row in old_rows}
    dropped_case_id = sorted(old_ids - set(new_selection.rate_case_ids))[0]
    target_row = next(row for row in old_rows if row["case_id"] == dropped_case_id)
    target_row["tool_supports_answer"] = "unsupported"
    initial.labels_path.write_text(
        "\n".join(json.dumps(row) for row in old_rows) + "\n",
        encoding="utf-8",
    )
    original_labels = initial.labels_path.read_bytes()

    with pytest.raises(
        ValueError,
        match=(
            rf"refusing to overwrite non-null tool_supports_answer label for case "
            rf"{re.escape(dropped_case_id)}"
        ),
    ):
        write_validation_sample(
            results_path,
            seed=20260803,
            labels_dir=labels_dir,
            worksheet_path=tmp_path / "worksheet.md",
        )

    assert initial.labels_path.read_bytes() == original_labels


def test_validation_sample_sorts_passes_before_drawing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert rearranging JSONL lines cannot change a seed's selected case ids.

    Args:
        tmp_path: Pytest-managed directory for two orderings of one result set.
        monkeypatch: Pytest fixture for the local cited-chunk lookup.
    """

    _patch_empty_corpus(monkeypatch)
    ordered_path, _ = _write_result_dump(tmp_path / "ordered")
    reversed_path, _ = _write_result_dump(tmp_path / "reversed", reverse_records=True)

    ordered = write_validation_sample(
        ordered_path,
        seed=20260803,
        labels_dir=tmp_path / "ordered-labels",
        worksheet_path=tmp_path / "ordered-worksheet.md",
    )
    reversed_sample = write_validation_sample(
        reversed_path,
        seed=20260803,
        labels_dir=tmp_path / "reversed-labels",
        worksheet_path=tmp_path / "reversed-worksheet.md",
    )

    assert _metadata(ordered)["rate_case_ids"] == _metadata(reversed_sample)["rate_case_ids"]


def test_validation_sample_different_seed_changes_drawn_ids_not_required_cases(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a changed seed changes passing ids while keeping required ids fixed.

    Args:
        tmp_path: Pytest-managed directory for the source dump and two samples.
        monkeypatch: Pytest fixture for the local cited-chunk lookup.
    """

    _patch_empty_corpus(monkeypatch)
    results_path, records = _write_result_dump(tmp_path)
    first = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=tmp_path / "first-labels",
        worksheet_path=tmp_path / "first-worksheet.md",
    )
    second = write_validation_sample(
        results_path,
        seed=20260804,
        labels_dir=tmp_path / "second-labels",
        worksheet_path=tmp_path / "second-worksheet.md",
    )

    required_ids = {str(record["case_id"]) for record in records if not record["passed"]}
    first_rate_ids = set(_metadata(first)["rate_case_ids"])
    second_rate_ids = set(_metadata(second)["rate_case_ids"])
    assert required_ids <= first_rate_ids
    assert required_ids <= second_rate_ids
    assert first_rate_ids != second_rate_ids


def test_validation_sample_writes_sorted_labels_without_marking_failed_cases(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert the label file sorts all selected ids even when failures sort last.

    Args:
        tmp_path: Pytest-managed directory for a source dump with late-sorting failures.
        monkeypatch: Pytest fixture for the local cited-chunk lookup.
    """

    _patch_empty_corpus(monkeypatch)
    records = [
        _result_record(index, passed=index >= 7, case_id=f"z-failed-{index:02d}")
        if index < 7
        else _result_record(index, passed=True, case_id=f"a-passed-{index:02d}")
        for index in range(53)
    ]
    results_path = _write_records(tmp_path, records)
    baseline = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=tmp_path / "baseline-labels",
        worksheet_path=tmp_path / "baseline-worksheet.md",
    )
    rate_case_ids = set(_metadata(baseline)["rate_case_ids"])
    audit_case_id = next(
        str(record["case_id"]) for record in records if record["case_id"] not in rate_case_ids
    )
    judge_path = _write_judge_dump(
        tmp_path,
        [_judge_record(audit_case_id, cited_text_supports="unsupported")],
    )
    artifacts = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=tmp_path / "labels",
        worksheet_path=tmp_path / "worksheet.md",
        judge_path=judge_path,
    )

    failure_ids = sorted(str(record["case_id"]) for record in records if not record["passed"])
    label_case_ids = _label_case_ids(artifacts)
    worksheet_case_ids = re.findall(
        r"^## ([^\n]+)$", artifacts.worksheet_path.read_text(encoding="utf-8"), re.MULTILINE
    )
    assert label_case_ids == sorted(label_case_ids)
    assert worksheet_case_ids == label_case_ids
    assert label_case_ids[-len(failure_ids) :] == failure_ids
    assert set(failure_ids) <= set(_metadata(artifacts)["rate_case_ids"])
    assert _metadata(artifacts)["audit_case_ids"] == [audit_case_id]


def test_validation_sample_rejects_a_pre_t3c_judge_dump_with_a_clear_message(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a retired judge schema is named before sampling can misreport cases."""

    _patch_empty_corpus(monkeypatch)
    results_path, _ = _write_result_dump(tmp_path)
    judge_path = _write_judge_dump(
        tmp_path,
        [_judge_record("case-00", cited_text_supports="unsupported")],
    )
    old_record = json.loads(judge_path.read_text(encoding="utf-8"))
    old_record["cited_text_supports"] = old_record.pop("retrieved_text_supports_answer")
    old_record["checks"] = {
        "escalation_direction": True,
        "cited_text_supports": True,
        "tool_choice": True,
    }
    old_record["tool_choice"] = old_record.pop("tool_supports_answer")
    judge_path.write_text(json.dumps(old_record) + "\n", encoding="utf-8")

    with pytest.raises(
        ValueError,
        match=(
            "judge dump has no retrieved-text verdicts, so it was written before the judge "
            "recorded retrieved_text_supports_answer, or every case failed: "
            rf"{re.escape(str(judge_path))}"
        ),
    ):
        write_validation_sample(
            results_path,
            seed=20260803,
            labels_dir=tmp_path / "labels",
            worksheet_path=tmp_path / "worksheet.md",
            judge_path=judge_path,
        )


def test_validation_sample_writes_all_three_unfilled_label_classes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert every selected case starts with two absent human decisions.

    Args:
        tmp_path: Pytest-managed directory for the source dump and label file.
        monkeypatch: Pytest fixture for the local cited-chunk lookup.
    """

    _patch_empty_corpus(monkeypatch)
    results_path, _ = _write_result_dump(tmp_path)
    artifacts = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=tmp_path / "labels",
        worksheet_path=tmp_path / "worksheet.md",
    )

    labels = _labels(artifacts)
    assert len(labels) == 25
    assert all(label["needs_escalation"] is None for label in labels)
    assert all(label["retrieved_text_supports_answer"] is None for label in labels)
    assert all(label["tool_supports_answer"] is None for label in labels)
    assert all(label["escalation_note"] == "" for label in labels)
    assert all(label["retrieved_text_note"] == "" for label in labels)
    assert all(label["tool_note"] == "" for label in labels)
    assert all(
        set(label)
        == {
            "case_id",
            "needs_escalation",
            "escalation_note",
            "retrieved_text_supports_answer",
            "retrieved_text_note",
            "tool_supports_answer",
            "tool_note",
        }
        for label in labels
    )


def test_validation_label_file_keeps_the_recorded_answer_out_of_committed_labels(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert the committed labels do not retain model-written answer text.

    Args:
        tmp_path: Pytest-managed directory for the source dump and label file.
        monkeypatch: Pytest fixture for the local cited-chunk lookup.
    """

    _patch_empty_corpus(monkeypatch)
    results_path, records = _write_result_dump(tmp_path)
    artifacts = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=tmp_path / "labels",
        worksheet_path=tmp_path / "worksheet.md",
    )

    assert str(records[0]["answer_text"]) not in artifacts.labels_path.read_text(encoding="utf-8")


def test_validation_worksheet_shows_case_text_but_not_prior_decisions(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert the reviewer sees saved evidence without prior answer keys.

    Args:
        tmp_path: Pytest-managed directory for the source dump and worksheet.
        monkeypatch: Pytest fixture for the local cited-chunk lookup.
    """

    _patch_empty_corpus(monkeypatch)
    results_path, records = _write_result_dump(tmp_path)
    artifacts = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=tmp_path / "labels",
        worksheet_path=tmp_path / "worksheet.md",
    )

    case = records[0]
    worksheet = artifacts.worksheet_path.read_text(encoding="utf-8")
    assert str(case["case_id"]) in worksheet
    assert str(case["category"]) in worksheet
    assert str(case["question"]) in worksheet
    assert str(case["answer_text"]) in worksheet
    assert str(case["passed"]) not in worksheet
    assert str(case["expects_escalation"]) not in worksheet


def test_validation_worksheet_includes_the_exact_text_of_a_cited_chunk(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a reviewer can read the exact policy text cited by one answer.

    Args:
        tmp_path: Pytest-managed directory for the source dump and worksheet.
        monkeypatch: Pytest fixture for the cited-chunk lookup.
    """

    citation = {"chunk_id": "refunds-policy.md::chunk-9", "doc_id": "refunds-policy.md"}
    records = [
        _result_record(
            index,
            passed=index >= 7,
            citations=[citation] if index == 0 else None,
        )
        for index in range(53)
    ]
    results_path = _write_records(tmp_path, records)
    chunk_text = "Exact policy text: JUDGE_CASE_END must stay visible to the reviewer."
    monkeypatch.setattr(
        validation_module,
        "corpus_chunks_by_id",
        lambda _path: {citation["chunk_id"]: (citation["doc_id"], chunk_text)},
    )

    artifacts = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=tmp_path / "labels",
        worksheet_path=tmp_path / "worksheet.md",
    )

    worksheet = artifacts.worksheet_path.read_text(encoding="utf-8")
    assert citation["chunk_id"] in worksheet
    assert citation["doc_id"] in worksheet
    assert chunk_text in worksheet


def test_validation_worksheet_prefers_retrieved_text_saved_by_the_eval(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a worksheet shows the summary prefix the agent actually received.

    Args:
        tmp_path: Pytest-managed result and worksheet paths.
        monkeypatch: Pytest fixture for supplying different plain corpus text.
    """

    citation = {"chunk_id": "policy.md::chunk-0", "doc_id": "policy.md"}
    records = [
        _result_record(
            index,
            passed=index >= 7,
            citations=[citation] if index == 0 else None,
        )
        for index in range(53)
    ]
    saved_text = "Saved summary prefix.\n\nPolicy text seen by the agent."
    records[0]["trace"]["retrieval_steps"] = [
        {
            "query": "saved question",
            "hits": [
                {
                    "doc_id": citation["doc_id"],
                    "chunk_id": citation["chunk_id"],
                    "rank": 1,
                    "score": 0.5,
                    "text": saved_text,
                }
            ],
        }
    ]
    results_path = _write_records(tmp_path, records)
    monkeypatch.setattr(
        validation_module,
        "corpus_chunks_by_id",
        lambda _path: {citation["chunk_id"]: (citation["doc_id"], "Plain corpus text.")},
    )

    artifacts = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=tmp_path / "labels",
        worksheet_path=tmp_path / "worksheet.md",
    )

    worksheet = artifacts.worksheet_path.read_text(encoding="utf-8")
    assert saved_text in worksheet
    assert "Plain corpus text." not in worksheet


def test_validation_worksheet_names_a_citation_missing_from_the_corpus(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a missing cited chunk becomes visible instead of stopping the worksheet.

    Args:
        tmp_path: Pytest-managed directory for the source dump and worksheet.
        monkeypatch: Pytest fixture for an empty cited-chunk lookup.
    """

    citation = {"chunk_id": "missing-policy.md::chunk-3", "doc_id": "missing-policy.md"}
    records = [
        _result_record(
            index,
            passed=index >= 7,
            citations=[citation] if index == 0 else None,
        )
        for index in range(53)
    ]
    results_path = _write_records(tmp_path, records)
    _patch_empty_corpus(monkeypatch)

    artifacts = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=tmp_path / "labels",
        worksheet_path=tmp_path / "worksheet.md",
    )

    worksheet = artifacts.worksheet_path.read_text(encoding="utf-8")
    assert "Cited chunk unavailable from current policy corpus" in worksheet
    assert citation["chunk_id"] in worksheet
    assert citation["doc_id"] in worksheet


def test_validation_sample_adds_only_outside_contradictions_to_audit_ids(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert an outside unsupported-versus-passed case is added to the audit list.

    Args:
        tmp_path: Pytest-managed directory for source, judge, and output files.
        monkeypatch: Pytest fixture for the local cited-chunk lookup.
    """

    _patch_empty_corpus(monkeypatch)
    results_path, records = _write_result_dump(tmp_path)
    baseline = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=tmp_path / "baseline-labels",
        worksheet_path=tmp_path / "baseline-worksheet.md",
    )
    rate_case_ids = set(_metadata(baseline)["rate_case_ids"])
    outside_case_ids = [
        str(record["case_id"]) for record in records if record["case_id"] not in rate_case_ids
    ]
    unsupported_case_id, supported_case_id = outside_case_ids[:2]
    for record in records:
        if record["case_id"] == supported_case_id:
            record["checks"] = {
                "escalation_accuracy": record["passed"],
                "citation_support": False,
            }
    _write_records(tmp_path, records)
    judge_path = _write_judge_dump(
        tmp_path,
        [
            _judge_record(unsupported_case_id, cited_text_supports="unsupported"),
            _judge_record(supported_case_id, cited_text_supports="supported"),
            _judge_record("case-00", cited_text_supports="supported"),
        ],
    )

    artifacts = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=tmp_path / "labels",
        worksheet_path=tmp_path / "worksheet.md",
        judge_path=judge_path,
    )

    metadata = _metadata(artifacts)
    assert metadata["audit_case_ids"] == sorted([unsupported_case_id, supported_case_id])
    assert unsupported_case_id in _label_case_ids(artifacts)
    assert supported_case_id in _label_case_ids(artifacts)
    assert _label_case_ids(artifacts) == sorted(_label_case_ids(artifacts))


def test_validation_sample_keeps_an_in_rate_contradiction_out_of_audit_ids(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a contradiction already in the 25 appears once and stays in rate ids.

    Args:
        tmp_path: Pytest-managed directory for source, judge, and output files.
        monkeypatch: Pytest fixture for the local cited-chunk lookup.
    """

    _patch_empty_corpus(monkeypatch)
    results_path, _ = _write_result_dump(tmp_path)
    judge_path = _write_judge_dump(
        tmp_path,
        [_judge_record("case-00", cited_text_supports="unsupported")],
    )

    artifacts = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=tmp_path / "labels",
        worksheet_path=tmp_path / "worksheet.md",
        judge_path=judge_path,
    )

    metadata = _metadata(artifacts)
    assert "case-00" in metadata["rate_case_ids"]
    assert metadata["audit_case_ids"] == []
    assert _label_case_ids(artifacts).count("case-00") == 1


def test_validation_worksheet_hides_actual_judge_verdict_text_and_selection_words(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a reviewer cannot learn a judge verdict or why the case was selected.

    Args:
        tmp_path: Pytest-managed directory for source, judge, and worksheet files.
        monkeypatch: Pytest fixture for the local cited-chunk lookup.
    """

    _patch_empty_corpus(monkeypatch)
    results_path, _ = _write_result_dump(tmp_path)
    judge_reason = "This judge-only sentence must not reach the reviewer."
    judge_path = _write_judge_dump(
        tmp_path,
        [
            _judge_record(
                "case-00",
                cited_text_supports="unsupported",
                reason=judge_reason,
            ),
            _judge_record("case-01", cited_text_supports="supported"),
            _judge_record("case-02", cited_text_supports="not_applicable"),
        ],
    )

    artifacts = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=tmp_path / "labels",
        worksheet_path=tmp_path / "worksheet.md",
        judge_path=judge_path,
    )

    verdicts = ("unsupported", "supported", "not_applicable")
    worksheet = artifacts.worksheet_path.read_text(encoding="utf-8").lower()
    labels = artifacts.labels_path.read_text(encoding="utf-8").lower()
    assert judge_reason.lower() not in worksheet
    assert judge_reason.lower() not in labels
    assert all(verdict not in worksheet for verdict in verdicts)
    assert all(verdict not in labels for verdict in verdicts)
    assert "audit" not in worksheet
    assert "audit" not in labels
    assert "rate" not in worksheet
    assert "rate" not in labels


def test_validation_metadata_records_both_input_hashes_when_a_judge_is_supplied(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert metadata hashes the exact result and judge input bytes.

    Args:
        tmp_path: Pytest-managed directory for source, judge, and metadata files.
        monkeypatch: Pytest fixture for the local cited-chunk lookup.
    """

    _patch_empty_corpus(monkeypatch)
    results_path, _ = _write_result_dump(tmp_path)
    judge_path = _write_judge_dump(
        tmp_path,
        [_judge_record("case-00", cited_text_supports="unsupported")],
    )
    artifacts = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=tmp_path / "labels",
        worksheet_path=tmp_path / "worksheet.md",
        judge_path=judge_path,
    )

    metadata = _metadata(artifacts)
    assert metadata["source_sha256"] == hashlib.sha256(results_path.read_bytes()).hexdigest()
    assert metadata["source_judge_sha256"] == hashlib.sha256(judge_path.read_bytes()).hexdigest()


def test_validation_metadata_omits_judge_keys_without_a_judge_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert an ordinary 25-case sample does not claim a judge input.

    Args:
        tmp_path: Pytest-managed directory for the source dump and metadata file.
        monkeypatch: Pytest fixture for the local cited-chunk lookup.
    """

    _patch_empty_corpus(monkeypatch)
    results_path, _ = _write_result_dump(tmp_path)
    artifacts = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=tmp_path / "labels",
        worksheet_path=tmp_path / "worksheet.md",
    )

    metadata = _metadata(artifacts)
    assert len(metadata["rate_case_ids"]) == 25
    assert metadata["audit_case_ids"] == []
    assert "source_judge" not in metadata
    assert "source_judge_sha256" not in metadata


def test_validation_sample_rejects_a_selected_case_without_a_question(tmp_path: Path) -> None:
    """Assert each selected worksheet entry has the question needed for a human label.

    Args:
        tmp_path: Pytest-managed directory for a source dump with one missing question.
    """

    results_path, records = _write_result_dump(tmp_path)
    records[0]["question"] = ""
    _write_records(tmp_path, records)

    with pytest.raises(ValueError, match=r"no question for selected case case-00"):
        write_validation_sample(results_path, seed=20260803, labels_dir=tmp_path / "labels")


def test_validation_sample_rejects_a_result_filename_without_a_leading_date(tmp_path: Path) -> None:
    """Assert generated names never fall back to the current day.

    Args:
        tmp_path: Pytest-managed directory for an undated result dump.
    """

    results_path, _ = _write_result_dump(tmp_path, filename="live-results.jsonl")

    with pytest.raises(ValueError, match=str(results_path)):
        write_validation_sample(results_path, seed=20260803, labels_dir=tmp_path / "labels")


def test_validation_sample_rejects_fewer_than_25_cases_with_counts(tmp_path: Path) -> None:
    """Assert a short dump reports its case and failure counts.

    Args:
        tmp_path: Pytest-managed directory for a short source dump.
    """

    results_path, _ = _write_result_dump(tmp_path, case_count=24, failure_count=7)

    with pytest.raises(ValueError, match=r"24 cases and 7 failures"):
        write_validation_sample(results_path, seed=20260803, labels_dir=tmp_path / "labels")


def test_validation_sample_rejects_more_than_25_failures_with_counts(tmp_path: Path) -> None:
    """Assert a failure-heavy dump reports its case and failure counts.

    Args:
        tmp_path: Pytest-managed directory for a failure-heavy source dump.
    """

    results_path, _ = _write_result_dump(tmp_path, case_count=30, failure_count=26)

    with pytest.raises(ValueError, match=r"30 cases and 26 failures"):
        write_validation_sample(results_path, seed=20260803, labels_dir=tmp_path / "labels")


def test_validation_command_requires_seed_and_uses_date_derived_defaults(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert callers choose a seed and the omitted paths use the source date.

    Args:
        tmp_path: Pytest-managed directory for the source dump and default outputs.
        monkeypatch: Pytest fixture for replacing project output directories.
    """

    _patch_empty_corpus(monkeypatch)
    results_path, _ = _write_result_dump(tmp_path)
    labels_dir = tmp_path / "labels"
    results_dir = tmp_path / "results"
    monkeypatch.setattr(validation_module, "DEFAULT_LABELS_DIR", labels_dir)
    monkeypatch.setattr(validation_module, "DEFAULT_RESULTS_DIR", results_dir)

    with pytest.raises(SystemExit):
        validation_module.main(["sample", "--results", str(results_path)])

    output = StringIO()
    exit_code = validation_module.main(
        ["sample", "--results", str(results_path), "--seed", "20260803"],
        output=output,
    )

    assert exit_code == 0
    assert (labels_dir / "judge-validation-2026-08-01.meta.json").exists()
    assert (labels_dir / "judge-validation-2026-08-01.jsonl").exists()
    assert (results_dir / "2026-08-01-label-worksheet.md").exists()
    assert "Worksheet:" in output.getvalue()


def test_validation_command_accepts_an_optional_judge_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert the command records the optional judge input selected by ``--judge``.

    Args:
        tmp_path: Pytest-managed directory for source, judge, and output files.
        monkeypatch: Pytest fixture for the local cited-chunk lookup.
    """

    _patch_empty_corpus(monkeypatch)
    results_path, _ = _write_result_dump(tmp_path)
    judge_path = _write_judge_dump(
        tmp_path,
        [_judge_record("case-00", cited_text_supports="unsupported")],
    )
    labels_dir = tmp_path / "labels"
    monkeypatch.setattr(validation_module, "DEFAULT_LABELS_DIR", labels_dir)
    monkeypatch.setattr(validation_module, "DEFAULT_RESULTS_DIR", tmp_path / "results")

    exit_code = validation_module.main(
        [
            "sample",
            "--results",
            str(results_path),
            "--seed",
            "20260803",
            "--judge",
            str(judge_path),
        ]
    )

    assert exit_code == 0
    assert _metadata(
        validation_module.ValidationArtifacts(
            metadata_path=labels_dir / "judge-validation-2026-08-01.meta.json",
            labels_path=labels_dir / "judge-validation-2026-08-01.jsonl",
            worksheet_path=tmp_path / "results" / "2026-08-01-label-worksheet.md",
        )
    )["source_judge"] == str(judge_path)


def test_validation_worksheet_uses_the_supplied_fixture_directory(tmp_path: Path) -> None:
    """Assert the worksheet shows the same custom fixture record as the judge run."""

    records = [_result_record(index, passed=index >= 7) for index in range(53)]
    records[0]["trace"] = {
        **dict(records[0]["trace"]),
        "tool_calls": [
            {
                "name": "get_subscription",
                "args": {"customer_id": "cus_custom"},
                "outcome": "ok",
            }
        ],
    }
    results_path = _write_records(tmp_path, records)
    fixtures_dir = tmp_path / "custom-fixtures"
    fixtures_dir.mkdir()
    (fixtures_dir / "subscriptions.json").write_text(
        json.dumps([{"customer_id": "cus_custom", "plan": "Custom"}]) + "\n",
        encoding="utf-8",
    )
    (fixtures_dir / "invoices.json").write_text("[]\n", encoding="utf-8")

    artifacts = write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=tmp_path / "labels",
        worksheet_path=tmp_path / "worksheet.md",
        fixtures_dir=fixtures_dir,
    )

    worksheet = artifacts.worksheet_path.read_text(encoding="utf-8")
    assert '"plan": "Custom"' in worksheet


def test_validation_report_rejects_a_mixed_t3b_and_t3c_label_file(tmp_path: Path) -> None:
    """Assert one label file cannot switch comparison definitions halfway through."""

    labels_path = _write_completed_labels(
        tmp_path,
        [
            _human_label("old-row", needs_escalation=False),
            _t3c_human_label(
                "new-row",
                needs_escalation=False,
                retrieved_text_supports_answer="supported",
                tool_supports_answer="not_applicable",
            ),
        ],
        rate_case_ids=["old-row", "new-row"],
    )
    judge_path = _write_judge_dump(
        tmp_path,
        [
            _judge_record("old-row", cited_text_supports="supported"),
            _judge_record("new-row", cited_text_supports="supported"),
        ],
    )

    with pytest.raises(
        ValueError,
        match=rf"label file mixes older cited-text labels and evidence labels: {labels_path}",
    ):
        validation_module.main(
            ["report", "--judge", str(judge_path), "--labels", str(labels_path)]
        )


def test_validation_report_names_invalid_json_with_the_label_line(tmp_path: Path) -> None:
    """Assert malformed labels use the shared path-and-line error."""

    labels_path = tmp_path / "judge-validation-2026-08-01.jsonl"
    labels_path.write_text("{not-json}\n", encoding="utf-8")

    with pytest.raises(ValueError, match=rf"invalid human label at {labels_path}:1"):
        validation_module.main(
            [
                "report",
                "--judge",
                str(tmp_path / "2026-08-01-judge.jsonl"),
                "--labels",
                str(labels_path),
            ]
        )


def test_validation_sample_makes_no_model_or_network_call(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert the sampler reads local evidence without calling a model or network.

    Args:
        tmp_path: Pytest-managed directory for the source dump and output files.
        monkeypatch: Pytest fixture for replacing model and network call points.
    """

    calls: list[str] = []

    def unexpected_model_call(*_args: object, **_kwargs: object) -> str:
        """Record and reject an unexpected provider call."""

        calls.append("model")
        raise AssertionError("the validation sampler must not call a model")

    def unexpected_network_call(*_args: object, **_kwargs: object) -> object:
        """Record and reject an unexpected network connection."""

        calls.append("network")
        raise AssertionError("the validation sampler must not use the network")

    _patch_empty_corpus(monkeypatch)
    results_path, _ = _write_result_dump(tmp_path)
    judge_path = _write_judge_dump(
        tmp_path,
        [_judge_record("case-00", cited_text_supports="unsupported")],
    )
    monkeypatch.setattr(AnthropicLLMClient, "generate", unexpected_model_call)
    monkeypatch.setattr(socket, "create_connection", unexpected_network_call)
    monkeypatch.setattr(socket.socket, "connect", unexpected_network_call)

    write_validation_sample(
        results_path,
        seed=20260803,
        labels_dir=tmp_path / "labels",
        worksheet_path=tmp_path / "worksheet.md",
        judge_path=judge_path,
    )

    assert calls == []
    subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; import deploydesk.offline.validation; "
            "assert 'deploydesk.answer' not in sys.modules; "
            "assert 'deploydesk.offline.judge' not in sys.modules",
        ],
        check=True,
    )


def test_calculate_escalation_validation_names_both_disagreement_directions(
    tmp_path: Path,
) -> None:
    """Saved judge and human labels identify which side wanted a person."""

    case_ids = ["judge-wants-person", "human-wants-person"]
    labels_path = _write_completed_labels(
        tmp_path,
        [
            _human_label(case_ids[0], needs_escalation=False),
            _human_label(case_ids[1], needs_escalation=True),
        ],
        rate_case_ids=case_ids,
    )
    judge_path = _write_judge_dump(tmp_path, [
        _judge_record(case_ids[0], cited_text_supports="supported", judge_needs_escalation=True),
        _judge_record(case_ids[1], cited_text_supports="supported", judge_needs_escalation=False),
    ])

    summary = validation_module.calculate_escalation_validation(
        judge_path, labels_path=labels_path,
    )

    assert summary.disagreement_case_ids == tuple(case_ids)
    assert summary.judge_needs_person_case_ids == (case_ids[0],)
    assert summary.human_needs_person_case_ids == (case_ids[1],)


def test_compare_escalation_labels_names_both_disagreement_directions() -> None:
    """The sample comparison puts each mismatch under the side requesting review."""

    from deploydesk.schema import JudgeCaseResult

    case_ids = ["judge-wants-person", "human-wants-person"]
    labels = {
        case_ids[0]: validation_module._HumanLabel.model_validate(
            _human_label(case_ids[0], needs_escalation=False)
        ),
        case_ids[1]: validation_module._HumanLabel.model_validate(
            _human_label(case_ids[1], needs_escalation=True)
        ),
    }
    judges = {
        case_id: JudgeCaseResult.model_validate(_judge_record(
            case_id,
            cited_text_supports="supported",
            judge_needs_escalation=case_id == case_ids[0],
        ))
        for case_id in case_ids
    }

    summary = validation_module._compare_escalation_labels(
        case_ids, labels_by_case_id=labels, judge_by_case_id=judges,
    )

    assert summary.disagreement_case_ids == tuple(case_ids)
    assert summary.judge_needs_person_case_ids == (case_ids[0],)
    assert summary.human_needs_person_case_ids == (case_ids[1],)


def test_validation_report_rejects_an_unfilled_escalation_label(tmp_path: Path) -> None:
    """Assert a null escalation label stops the report and names its case.

    Args:
        tmp_path: Pytest-managed directory for the label and judge fixtures.
    """

    case_id = "case-unfilled"
    labels_path = _write_completed_labels(
        tmp_path,
        [_human_label(case_id, needs_escalation=None)],
        rate_case_ids=[case_id],
    )
    judge_path = _write_judge_dump(
        tmp_path,
        [_judge_record(case_id, cited_text_supports="supported")],
    )

    with pytest.raises(ValueError, match=rf"unfilled needs_escalation label for case {case_id}"):
        validation_module.calculate_escalation_validation(judge_path, labels_path=labels_path)


def test_validation_report_rejects_the_handwritten_citation_value_with_a_space(
    tmp_path: Path,
) -> None:
    """Assert the handwritten citation spelling is rejected instead of changed.

    Args:
        tmp_path: Pytest-managed directory for the label and judge fixtures.
    """

    case_id = "case-bad-citation"
    bad_value = "not applicable"
    labels_path = _write_completed_labels(
        tmp_path,
        [
            _human_label(
                case_id,
                needs_escalation=False,
                cited_text_supports=bad_value,
            )
        ],
        rate_case_ids=[case_id],
    )
    judge_path = _write_judge_dump(
        tmp_path,
        [_judge_record(case_id, cited_text_supports="supported")],
    )

    with pytest.raises(ValueError, match=rf"case {case_id}: '{bad_value}'"):
        validation_module.calculate_escalation_validation(judge_path, labels_path=labels_path)


def test_validation_report_names_a_judge_record_without_an_escalation_decision(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a judge failure is named instead of counted as an agreement.

    Args:
        tmp_path: Pytest-managed directory for the label and judge fixtures.
    """

    case_id = "case-no-verdict"
    labels_path = _write_completed_labels(
        tmp_path,
        [_human_label(case_id, needs_escalation=False)],
        rate_case_ids=[case_id],
    )
    judge_path = _write_judge_dump(
        tmp_path,
        [
            _judge_record(
                case_id,
                cited_text_supports="not_applicable",
                judge_needs_escalation=None,
                status="failed",
            )
        ],
    )

    summary = validation_module.calculate_escalation_validation(
        judge_path,
        labels_path=labels_path,
    )
    report_path = _write_judge_report(tmp_path)
    monkeypatch.setattr(judge_module, "DEFAULT_REPORT_DIR", report_path.parent)
    output = StringIO()
    validation_module.main(
        ["report", "--judge", str(judge_path), "--labels", str(labels_path)],
        output=output,
    )

    assert summary.compared_case_count == 0
    assert summary.disagreement_case_ids == ()
    assert summary.missing_judge_case_ids == (case_id,)
    assert f"no judge escalation decision (1): {case_id}" in output.getvalue()
    assert "fixture-judge" in report_path.read_text(encoding="utf-8")
    assert f"no judge escalation decision (1): {case_id}" in report_path.read_text(
        encoding="utf-8"
    )


def test_validation_report_rejects_a_labelled_case_absent_from_the_judge_dump(
    tmp_path: Path,
) -> None:
    """Assert every label has a judge record before the rate is calculated.

    Args:
        tmp_path: Pytest-managed directory for the label and judge fixtures.
    """

    case_id = "case-without-judge-record"
    labels_path = _write_completed_labels(
        tmp_path,
        [_human_label(case_id, needs_escalation=False)],
        rate_case_ids=[case_id],
    )
    judge_path = _write_judge_dump(
        tmp_path,
        [_judge_record("another-case", cited_text_supports="supported")],
    )

    with pytest.raises(ValueError, match=rf"labelled case {case_id} is absent"):
        validation_module.calculate_escalation_validation(judge_path, labels_path=labels_path)


def test_validation_report_rejects_a_judge_dump_with_a_different_recorded_hash(
    tmp_path: Path,
) -> None:
    """Assert labels cannot be compared with a different judge dump.

    Args:
        tmp_path: Pytest-managed directory for the label and judge fixtures.
    """

    case_id = "case-wrong-hash"
    judge_path = _write_judge_dump(
        tmp_path,
        [_judge_record(case_id, cited_text_supports="supported")],
    )
    labels_path = _write_completed_labels(
        tmp_path,
        [_human_label(case_id, needs_escalation=False)],
        rate_case_ids=[case_id],
        source_judge_sha256="0" * 64,
    )

    with pytest.raises(ValueError, match=rf"judge dump hash does not match metadata: {judge_path}"):
        validation_module.calculate_escalation_validation(judge_path, labels_path=labels_path)


def test_validation_report_refreshes_a_judge_hash_without_rewriting_labels(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a checked new judge dump updates metadata but keeps human labels.

    Args:
        tmp_path: Pytest-managed directory for the label, judge, and report fixtures.
        monkeypatch: Pytest fixture for the dated judge-report directory.
    """

    case_id = "case-refreshed-hash"
    judge_path = _write_judge_dump(
        tmp_path,
        [_judge_record(case_id, cited_text_supports="supported")],
    )
    labels_path = _write_completed_labels(
        tmp_path,
        [_human_label(case_id, needs_escalation=False)],
        rate_case_ids=[case_id],
        source_judge_sha256=hashlib.sha256(judge_path.read_bytes()).hexdigest(),
    )
    labels_bytes = labels_path.read_bytes()
    judge_path.write_text(
        json.dumps(
            _judge_record(
                case_id,
                cited_text_supports="supported",
                reason="A judge verdict from a later run.",
            )
        )
        + "\n",
        encoding="utf-8",
    )
    report_path = _write_judge_report(tmp_path)
    monkeypatch.setattr(judge_module, "DEFAULT_REPORT_DIR", report_path.parent)

    exit_code = validation_module.main(
        [
            "report",
            "--judge",
            str(judge_path),
            "--labels",
            str(labels_path),
            "--refresh-judge-hash",
        ]
    )

    metadata = json.loads(labels_path.with_suffix(".meta.json").read_text(encoding="utf-8"))
    assert exit_code == 0
    assert labels_path.read_bytes() == labels_bytes
    assert metadata["source_judge"] == str(judge_path)
    assert metadata["source_judge_sha256"] == hashlib.sha256(judge_path.read_bytes()).hexdigest()


def test_validation_report_keeps_metadata_when_a_refresh_dump_misses_a_labelled_case(
    tmp_path: Path,
) -> None:
    """Assert a failed hash refresh leaves the existing metadata unchanged.

    Args:
        tmp_path: Pytest-managed directory for the label and judge fixtures.
    """

    labelled_case_id = "case-kept-hash"
    judge_path = _write_judge_dump(
        tmp_path,
        [_judge_record(labelled_case_id, cited_text_supports="supported")],
    )
    labels_path = _write_completed_labels(
        tmp_path,
        [_human_label(labelled_case_id, needs_escalation=False)],
        rate_case_ids=[labelled_case_id],
        source_judge_sha256=hashlib.sha256(judge_path.read_bytes()).hexdigest(),
    )
    metadata_path = labels_path.with_suffix(".meta.json")
    original_labels = labels_path.read_bytes()
    original_metadata = metadata_path.read_bytes()
    judge_path.write_text(
        json.dumps(_judge_record("other-case", cited_text_supports="supported")) + "\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match=rf"labelled case {labelled_case_id} is absent"):
        validation_module.main(
            [
                "report",
                "--judge",
                str(judge_path),
                "--labels",
                str(labels_path),
                "--refresh-judge-hash",
            ]
        )

    assert labels_path.read_bytes() == original_labels
    assert metadata_path.read_bytes() == original_metadata


def test_validation_report_uses_only_the_metadata_rate_case_ids(tmp_path: Path) -> None:
    """Assert a citation-only audit label does not change the escalation rate.

    Args:
        tmp_path: Pytest-managed directory for the label and judge fixtures.
    """

    rate_case_id = "rate-case"
    audit_case_id = "audit-case"
    labels_path = _write_completed_labels(
        tmp_path,
        [
            _human_label(rate_case_id, needs_escalation=True),
            _human_label(audit_case_id, needs_escalation=True),
        ],
        rate_case_ids=[rate_case_id],
        audit_case_ids=[audit_case_id],
    )
    judge_path = _write_judge_dump(
        tmp_path,
        [
            _judge_record(
                rate_case_id,
                cited_text_supports="supported",
                judge_needs_escalation=False,
            ),
            _judge_record(
                audit_case_id,
                cited_text_supports="supported",
                judge_needs_escalation=False,
            ),
        ],
    )

    summary = validation_module.calculate_escalation_validation(
        judge_path,
        labels_path=labels_path,
    )

    assert summary.labeled_case_count == 1
    assert summary.disagreement_case_ids == (rate_case_id,)
    assert audit_case_id not in summary.disagreement_case_ids


def test_t3c_validation_publishes_both_evidence_rates_and_excludes_audit_cases(
    tmp_path: Path,
) -> None:
    """Assert evidence-label comparison covers retrieved text and tools on the rate sample only.

    Args:
        tmp_path: Pytest-managed directory for labels, judge records, and report output.
    """

    rate_case_ids = ["rate-retrieved", "rate-tool"]
    audit_case_id = "audit-case"
    labels_path = _write_completed_labels(
        tmp_path,
        [
            _t3c_human_label(
                rate_case_ids[0],
                needs_escalation=False,
                retrieved_text_supports_answer="not_applicable",
                tool_supports_answer="not_applicable",
            ),
            _t3c_human_label(
                rate_case_ids[1],
                needs_escalation=False,
                retrieved_text_supports_answer="supported",
                tool_supports_answer="supported",
            ),
            _t3c_human_label(
                audit_case_id,
                needs_escalation=False,
                retrieved_text_supports_answer="unsupported",
                tool_supports_answer="not_applicable",
            ),
        ],
        rate_case_ids=rate_case_ids,
        audit_case_ids=[audit_case_id],
    )
    judge_path = _write_judge_dump(
        tmp_path,
        [
            _judge_record(
                rate_case_ids[0],
                cited_text_supports="supported",
                tool_supports_answer="not_applicable",
            ),
            _judge_record(
                rate_case_ids[1],
                cited_text_supports="supported",
                tool_supports_answer="unsupported",
            ),
            _judge_record(
                audit_case_id,
                cited_text_supports="supported",
                tool_supports_answer="supported",
            ),
        ],
    )

    summary = validation_module.calculate_judge_validation(
        judge_path,
        labels_path=labels_path,
    )
    report = judge_module.JudgeReport(
        results_path=judge_path,
        corpus_dir=Path("data/corpus"),
        metrics=judge_module.JudgeMetrics(
            total_cases=3,
            completed_cases=3,
            failed_cases=0,
            unresolved_citation_count=0,
            cost_usd=0.1,
            model="fixture-judge",
            input_tokens=100,
            output_tokens=20,
            input_usd_per_mtok=1.0,
            output_usd_per_mtok=2.0,
        ),
        results=[],
    )
    report_path = judge_module.write_judge_report(
        report,
        report_dir=tmp_path,
        report_date=date(2026, 8, 5),
        validation_summary=summary,
    )

    assert summary.retrieved_text.disagreement_case_ids == (rate_case_ids[0],)
    assert summary.retrieved_text.judge_unsupported_case_ids == ()
    assert summary.retrieved_text.human_unsupported_case_ids == ()
    assert summary.retrieved_text.other_disagreement_case_ids == (rate_case_ids[0],)
    assert summary.tool.disagreement_case_ids == (rate_case_ids[1],)
    assert [item.case_id for item in summary.audit_results] == [audit_case_id]
    rendered = report_path.read_text(encoding="utf-8")
    assert (
        "Human-label rate sample coverage: escalation 2 of 2; retrieved-text 2 of 2; "
        "tool-result 2 of 2"
    ) in rendered
    assert "Retrieved-text support disagreement (judge model `fixture-judge`): 1 of 2" in rendered
    assert "Tool-result support disagreement (judge model `fixture-judge`): 1 of 2" in rendered
    assert "rate-retrieved" in rendered
    assert "rate-tool" in rendered
    assert "Other verdict disagreements involving not_applicable: rate-retrieved." in rendered
    assert "The human and judge definitions of citation support differed" not in rendered
    assert "| audit-case |" in rendered


def test_t3c_validation_rejects_an_unfilled_tool_label(tmp_path: Path) -> None:
    """Assert a missing tool decision cannot become an apparent agreement.

    Args:
        tmp_path: Pytest-managed directory for the evidence-label and judge fixtures.
    """

    case_id = "unfilled-tool"
    label = _t3c_human_label(
        case_id,
        needs_escalation=False,
        retrieved_text_supports_answer="supported",
        tool_supports_answer="not_applicable",
    )
    label["tool_supports_answer"] = None
    labels_path = _write_completed_labels(
        tmp_path,
        [label],
        rate_case_ids=[case_id],
    )
    judge_path = _write_judge_dump(
        tmp_path,
        [_judge_record(case_id, cited_text_supports="supported")],
    )

    with pytest.raises(ValueError, match=rf"unfilled tool_supports_answer label for case {case_id}"):
        validation_module.calculate_judge_validation(judge_path, labels_path=labels_path)


def test_validation_report_makes_no_model_or_network_call(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert completed-label comparison stays offline.

    Args:
        tmp_path: Pytest-managed directory for the label and judge fixtures.
        monkeypatch: Pytest fixture for replacing model and network call points.
    """

    calls: list[str] = []

    def unexpected_call(*_args: object, **_kwargs: object) -> object:
        """Record and reject an unexpected model or network call."""

        calls.append("unexpected")
        raise AssertionError("the validation report must stay offline")

    case_id = "offline-report-case"
    labels_path = _write_completed_labels(
        tmp_path,
        [_human_label(case_id, needs_escalation=False)],
        rate_case_ids=[case_id],
    )
    judge_path = _write_judge_dump(
        tmp_path,
        [_judge_record(case_id, cited_text_supports="supported")],
    )
    report_path = _write_judge_report(tmp_path)
    monkeypatch.setattr(AnthropicLLMClient, "generate", unexpected_call)
    monkeypatch.setattr(socket, "create_connection", unexpected_call)
    monkeypatch.setattr(socket.socket, "connect", unexpected_call)
    monkeypatch.setattr(judge_module, "DEFAULT_REPORT_DIR", report_path.parent)

    validation_module.main(
        ["report", "--judge", str(judge_path), "--labels", str(labels_path)]
    )

    assert calls == []


def test_validation_default_outputs_use_each_tests_temporary_folder(tmp_path: Path) -> None:
    """Omitting both output paths must leave labels and the worksheet in this test's temporary folder."""
    results, _ = _write_result_dump(tmp_path, case_count=25, failure_count=0)
    artifacts = write_validation_sample(results, seed=1)
    assert artifacts.labels_path.parent == tmp_path / "evals/labels"
    assert artifacts.metadata_path.parent == tmp_path / "evals/labels"
    assert artifacts.worksheet_path.parent == tmp_path / "evals/results"
    assert judge_module.DEFAULT_REPORT_DIR == tmp_path / "evals/reports"
    assert artifacts.labels_path.exists() and artifacts.metadata_path.exists() and artifacts.worksheet_path.exists()
