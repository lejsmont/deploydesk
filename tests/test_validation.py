"""Tests for selecting stored eval cases for two independent human labels."""

from __future__ import annotations

import hashlib
import json
import re
import socket
import subprocess
import sys
from io import StringIO
from pathlib import Path

import pytest

import deploydesk.judge as judge_module
import deploydesk.validation as validation_module
from deploydesk.llm import AnthropicLLMClient
from deploydesk.validation import write_validation_sample


def _result_record(
    index: int,
    *,
    passed: bool,
    case_id: str | None = None,
    citations: list[dict[str, str]] | None = None,
    citation_support: bool = True,
) -> dict[str, object]:
    """Return one schema-valid stored eval record with visible worksheet text."""

    active_case_id = case_id or f"case-{index:02d}"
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
        "retrieved_chunk_ids": [],
        "cited_docs": [],
        "citations": citations or [],
        "tool_names": [],
        "trace": {
            "act_observe_iterations": 0,
            "deficiency": None,
            "escalation_reason": None,
            "final_decision": "answered",
            "iteration_causes": [],
            "retrieval_steps": [],
            "retrieved_chunk_ids": [],
            "tool_calls": [],
            "validation_verdicts": ["sufficient"],
        },
        "usage": None,
        "latency_ms": 1.0,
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
            "cited_text_supports": True,
            "tool_choice": True,
        },
        "escalation_direction": "none",
        "judge_needs_escalation": judge_needs_escalation,
        "cited_text_supports": cited_text_supports,
        "tool_choice": "not_applicable",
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


def test_validation_sample_writes_both_unfilled_label_classes(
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
    assert all(label["cited_text_supports"] is None for label in labels)
    assert all(label["escalation_note"] == "" for label in labels)
    assert all(label["cited_text_note"] == "" for label in labels)
    assert all(
        set(label)
        == {
            "case_id",
            "needs_escalation",
            "escalation_note",
            "cited_text_supports",
            "cited_text_note",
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
            "import sys; import deploydesk.validation; "
            "assert 'deploydesk.answer' not in sys.modules; "
            "assert 'deploydesk.judge' not in sys.modules",
        ],
        check=True,
    )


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
