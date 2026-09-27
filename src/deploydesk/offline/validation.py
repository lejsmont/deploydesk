"""Create human-label samples from stored eval and optional judge result dumps.

This offline module selects every failed case plus enough passing cases to make
25. It can add evidence-check contradictions from a judge dump without exposing
them to the reviewer. It writes human labels and a worksheet with the case id,
category, question, recorded answer, retrieved policy text, and tool evidence.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import random
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, TextIO, cast

from pydantic import BaseModel, ValidationError

from deploydesk.config import project_root_from
from deploydesk.ingest import DEFAULT_CORPUS_DIR
from deploydesk.offline.cited_chunks import (
    corpus_chunks_by_id,
    evidence_chunks_by_id,
    render_retrieved_chunks,
)
from deploydesk.offline.evidence import resolve_tool_evidence
from deploydesk.schema import (
    AuditValidationRecord,
    CaseResult,
    EscalationValidationSummary,
    EvidenceValidationMetric,
    JudgeCaseResult,
    JudgeValidationSummary,
    load_case_id_records,
    load_case_results,
)
from deploydesk.tools import DEFAULT_FIXTURES_DIR

logger = logging.getLogger(__name__)

PROJECT_ROOT = project_root_from(Path(__file__))
DEFAULT_LABELS_DIR = PROJECT_ROOT / "evals" / "labels"
DEFAULT_RESULTS_DIR = PROJECT_ROOT / "evals" / "results"
# why: Re-measure disagreement-rate changes across repeated draws and the time needed to label
# one worksheet before changing this count.
SAMPLE_SIZE = 25
_RESULTS_DATE_PATTERN = re.compile(r"^(\d{4}-\d{2}-\d{2})")
_SUPPORT_VALUES = frozenset({"supported", "unsupported", "not_applicable"})
# why: Use a set for presence checks and sort it before naming a field in an error; this keeps output stable.
_T3C_FIELD_NAMES = frozenset(
    {"retrieved_text_supports_answer", "tool_supports_answer"}
)


class _HumanLabel(BaseModel):
    """One human decision row read from the committed validation file."""

    case_id: str
    needs_escalation: object
    escalation_note: str = ""
    retrieved_text_supports_answer: object = None
    tool_supports_answer: object = None
    # why: Keep reading older label files from dates outside this repository; committed labels use T3c fields.
    cited_text_supports: object = None


class _ValidationMetadata(BaseModel):
    """The selected case ids stored beside one human-label file."""

    rate_case_ids: list[str]
    audit_case_ids: list[str]
    source_judge_sha256: str | None = None


@dataclass(frozen=True)
class ValidationArtifacts:
    """Paths written for one human-label sample.

    Args:
        metadata_path: JSON record of input hashes, seed, and selected ids.
        labels_path: JSONL file where a reviewer records escalation and two evidence decisions.
        worksheet_path: Markdown file showing the evidence for those decisions.

    Returns:
        A path for each file written by :func:`write_validation_sample`.
    """

    metadata_path: Path
    labels_path: Path
    worksheet_path: Path


@dataclass(frozen=True)
class _ValidationSelection:
    """Case ids chosen for the rate sample and the separate audit list."""

    rate_case_ids: list[str]
    audit_case_ids: list[str]
    selected_case_ids: list[str]


def write_validation_sample(
    results_path: Path,
    *,
    seed: int,
    labels_dir: Path = DEFAULT_LABELS_DIR,
    worksheet_path: Path | None = None,
    judge_path: Path | None = None,
    fixtures_dir: Path = DEFAULT_FIXTURES_DIR,
) -> ValidationArtifacts:
    """Write stored cases for independent escalation and evidence labels.

    Args:
        results_path: JSONL eval dump containing saved case results.
        seed: Integer used to select remaining passing case ids.
        labels_dir: Directory for the committed metadata and human-label files.
        worksheet_path: Optional Markdown destination for the ignored worksheet.
        judge_path: Optional JSONL judge output used only to add contradiction cases.
        fixtures_dir: Directory containing the same fixture snapshots used by the judge.

    Returns:
        Paths for the metadata, human-label, and worksheet files.

    Raises:
        ValueError: If an input JSONL line is invalid or repeats a case id; the
            result filename has no leading date; the result dump cannot make 25
            cases; a selected case lacks its original question; an existing label
            file has mixed schemas or a completed T3c evidence value; or a
            supplied judge dump has no retrieved-text verdicts.
    """

    sample_date = _results_date(results_path)
    source_results = load_case_results(results_path)
    selection = _select_validation_case_ids(
        results_path=results_path,
        source_results=source_results,
        seed=seed,
        judge_path=judge_path,
    )
    artifacts = _write_validation_artifacts(
        results_path=results_path,
        source_results=source_results,
        sample_date=sample_date,
        selection=selection,
        seed=seed,
        labels_dir=labels_dir,
        worksheet_path=worksheet_path,
        judge_path=judge_path,
        fixtures_dir=fixtures_dir,
    )
    logger.info(
        "judge_validation_sample_created",
        extra={
            "case_count": len(selection.selected_case_ids),
            "failure_case_count": sum(not result.passed for result in source_results),
            "audit_case_count": len(selection.audit_case_ids),
            "seed": seed,
            "source_results": str(results_path),
        },
    )
    return artifacts


def _select_validation_case_ids(
    *,
    results_path: Path,
    source_results: Sequence[CaseResult],
    seed: int,
    judge_path: Path | None,
) -> _ValidationSelection:
    """Choose rate and audit case ids from stored results and an optional judge dump."""

    failure_case_ids = sorted(result.case_id for result in source_results if not result.passed)
    tool_case_ids = sorted(
        result.case_id for result in source_results if result.trace.tool_calls
    )
    required_case_ids = sorted(set(failure_case_ids) | set(tool_case_ids))
    _validate_sample_counts(
        results_path=results_path,
        case_count=len(source_results),
        failure_count=len(failure_case_ids),
        required_case_count=len(required_case_ids),
    )
    passing_case_ids = [
        result.case_id
        for result in source_results
        if result.passed and result.case_id not in required_case_ids
    ]
    # why: Sorting keeps a changed JSONL line order from changing this seed's selected ids.
    sampled_case_ids = random.Random(seed).sample(
        sorted(passing_case_ids),
        SAMPLE_SIZE - len(required_case_ids),
    )
    rate_case_ids = sorted(required_case_ids + sampled_case_ids)
    audit_case_ids: list[str] = []
    if judge_path is not None:
        judge_results = _load_judge_results_for_sampling(judge_path)
        audit_case_ids = [
            case_id
            for case_id in _contradiction_case_ids(
                source_results,
                judge_results,
            )
            if case_id not in rate_case_ids
        ]
    selected_case_ids = sorted(rate_case_ids + audit_case_ids)
    return _ValidationSelection(
        rate_case_ids=rate_case_ids,
        audit_case_ids=audit_case_ids,
        selected_case_ids=selected_case_ids,
    )


def _write_validation_artifacts(
    *,
    results_path: Path,
    source_results: Sequence[CaseResult],
    sample_date: str,
    selection: _ValidationSelection,
    seed: int,
    labels_dir: Path,
    worksheet_path: Path | None,
    judge_path: Path | None,
    fixtures_dir: Path,
) -> ValidationArtifacts:
    """Write metadata, human labels, and a worksheet for one selected case list."""

    results_by_case_id = {result.case_id: result for result in source_results}
    selected_results = [
        results_by_case_id[case_id] for case_id in selection.selected_case_ids
    ]
    _validate_worksheet_questions(results_path=results_path, results=selected_results)
    chunks_by_id = corpus_chunks_by_id(DEFAULT_CORPUS_DIR)

    metadata_path = labels_dir / f"judge-validation-{sample_date}.meta.json"
    labels_path = labels_dir / f"judge-validation-{sample_date}.jsonl"
    active_worksheet_path = worksheet_path or _default_worksheet_path(sample_date)

    labels_dir.mkdir(parents=True, exist_ok=True)
    active_worksheet_path.parent.mkdir(parents=True, exist_ok=True)
    label_rows = _label_rows_for_sample(
        labels_path,
        selected_case_ids=selection.selected_case_ids,
    )
    metadata: dict[str, object] = {
        "source_results": str(results_path),
        "source_sha256": _sha256(results_path),
    }
    if judge_path is not None:
        metadata["source_judge"] = str(judge_path)
        metadata["source_judge_sha256"] = _sha256(judge_path)
    metadata.update(
        {
            "seed": seed,
            "rate_case_ids": selection.rate_case_ids,
            "audit_case_ids": selection.audit_case_ids,
        }
    )
    metadata_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    labels_path.write_text(
        "\n".join(json.dumps(row) for row in label_rows) + "\n",
        encoding="utf-8",
    )
    active_worksheet_path.write_text(
        _render_worksheet(
            selected_results,
            sample_date=sample_date,
            chunks_by_id=chunks_by_id,
            fixtures_dir=fixtures_dir,
        ),
        encoding="utf-8",
    )
    return ValidationArtifacts(
        metadata_path=metadata_path,
        labels_path=labels_path,
        worksheet_path=active_worksheet_path,
    )


def _label_rows_for_sample(
    labels_path: Path,
    *,
    selected_case_ids: Sequence[str],
) -> list[dict[str, object]]:
    """Build new T3c rows without discarding existing escalation decisions.

    An old label file may contain completed escalation decisions and the retired
    citation verdict. The migration keeps the escalation decision and note for
    cases that remain selected, adds blank rows for new cases, and drops cases
    that leave the selection. A completed T3c evidence value is never replaced
    or discarded by a fresh sample command.
    """

    if not labels_path.exists():
        logger.info(
            "judge_validation_labels_migrated",
            extra={
                "carried_escalation_label_count": 0,
                "joined_blank_case_count": len(selected_case_ids),
                "dropped_case_ids": [],
            },
        )
        return [_blank_t3c_label(case_id) for case_id in selected_case_ids]

    existing_labels = load_case_id_records(
        labels_path,
        _HumanLabel,
        label="human label",
    )
    selected_ids = set(selected_case_ids)
    existing_by_case_id = {label.case_id: label for label in existing_labels}

    field_presence = [
        _T3C_FIELD_NAMES.intersection(label.model_fields_set)
        for label in existing_labels
    ]
    if any(fields and fields != _T3C_FIELD_NAMES for fields in field_presence):
        raise ValueError(f"existing label file has incomplete T3c fields: {labels_path}")
    if any(field_presence) and not all(field_presence):
        raise ValueError(f"mixed T3b and T3c label file: {labels_path}")

    for label in existing_labels:
        for field_name in sorted(_T3C_FIELD_NAMES):
            if getattr(label, field_name) is not None:
                raise ValueError(
                    f"refusing to overwrite non-null {field_name} label for case {label.case_id}"
                )

    existing_case_ids = set(existing_by_case_id)
    carried_case_ids = sorted(selected_ids & existing_case_ids)
    joined_case_ids = sorted(selected_ids - existing_case_ids)
    dropped_case_ids = sorted(existing_case_ids - selected_ids)
    rows: list[dict[str, object]] = []
    for case_id in selected_case_ids:
        selected_label = existing_by_case_id.get(case_id)
        if selected_label is None:
            rows.append(_blank_t3c_label(case_id))
            continue
        rows.append(
            {
                "case_id": case_id,
                "needs_escalation": selected_label.needs_escalation,
                "escalation_note": selected_label.escalation_note,
                "retrieved_text_supports_answer": None,
                "retrieved_text_note": "",
                "tool_supports_answer": None,
                "tool_note": "",
            }
        )
    logger.info(
        "judge_validation_labels_migrated",
        extra={
            "carried_escalation_label_count": len(carried_case_ids),
            "joined_blank_case_count": len(joined_case_ids),
            "dropped_case_ids": dropped_case_ids,
        },
    )
    return rows


def _blank_t3c_label(case_id: str) -> dict[str, object]:
    """Return one new label row with no human decision guessed."""

    return {
        "case_id": case_id,
        "needs_escalation": None,
        "escalation_note": "",
        "retrieved_text_supports_answer": None,
        "retrieved_text_note": "",
        "tool_supports_answer": None,
        "tool_note": "",
    }


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Run an offline human-label command.

    Args:
        argv: Command-line arguments excluding the executable name.
        output: Stream for written paths or a validation report.

    Returns:
        Process-style exit code, ``0`` after the selected command finishes.

    Raises:
        ValueError: If sample inputs or completed human labels are unusable.
    """

    parser = argparse.ArgumentParser(description="Select stored eval cases for human labels.")
    subcommands = parser.add_subparsers(dest="command", required=True)
    sample_parser = subcommands.add_parser("sample", help="Write blank labels and a worksheet.")
    sample_parser.add_argument("--results", type=Path, required=True)
    sample_parser.add_argument("--seed", type=int, required=True)
    sample_parser.add_argument("--labels", type=Path, default=DEFAULT_LABELS_DIR)
    sample_parser.add_argument("--worksheet", type=Path)
    sample_parser.add_argument("--judge", type=Path)
    sample_parser.add_argument("--fixtures-dir", type=Path, default=DEFAULT_FIXTURES_DIR)
    report_parser = subcommands.add_parser(
        "report",
        help="Compare completed human labels with a saved judge dump.",
    )
    report_parser.add_argument("--judge", type=Path, required=True)
    report_parser.add_argument("--labels", type=Path, required=True)
    report_parser.add_argument(
        "--refresh-judge-hash",
        action="store_true",
        help="Record this judge dump after checking every labelled case id.",
    )
    parsed = parser.parse_args(argv)

    stream = output or sys.stdout
    if parsed.command == "sample":
        artifacts = write_validation_sample(
            parsed.results,
            seed=parsed.seed,
            labels_dir=parsed.labels,
            worksheet_path=parsed.worksheet,
            judge_path=parsed.judge,
            fixtures_dir=parsed.fixtures_dir,
        )
        print(f"Metadata: {artifacts.metadata_path}", file=stream)
        print(f"Labels: {artifacts.labels_path}", file=stream)
        print(f"Worksheet: {artifacts.worksheet_path}", file=stream)
        return 0

    if _labels_have_t3c_fields(parsed.labels):
        summary: JudgeValidationSummary | EscalationValidationSummary = calculate_judge_validation(
            parsed.judge,
            labels_path=parsed.labels,
            allow_judge_hash_refresh=parsed.refresh_judge_hash,
        )
    else:
        summary = calculate_escalation_validation(
            parsed.judge,
            labels_path=parsed.labels,
            allow_judge_hash_refresh=parsed.refresh_judge_hash,
        )
    # why: The sampler stays import-free from the judge module until this report needs its
    # shared Markdown section, so creating a worksheet cannot load judge code.
    from deploydesk.offline.judge import (
        DEFAULT_REPORT_DIR,
        judge_model_from_report_text,
        render_report_validation_summary,
        write_judge_validation_status,
    )

    report_path = write_judge_validation_status(
        _judge_report_path(parsed.judge, report_dir=DEFAULT_REPORT_DIR),
        validation_summary=summary,
    )
    if parsed.refresh_judge_hash:
        # why: Case-id checks finish before a new judge dump replaces its recorded hash.
        _record_judge_hash(parsed.labels, judge_path=parsed.judge)
    print("# DeployDesk human-label validation", file=stream)
    print("", file=stream)
    print("## Validation status", file=stream)
    print(
        render_report_validation_summary(
            summary,
            model=judge_model_from_report_text(report_path.read_text(encoding="utf-8")),
        ),
        file=stream,
    )
    print("", file=stream)
    print(f"Judge report: {report_path}", file=stream)
    return 0


def _labels_have_t3c_fields(labels_path: Path) -> bool:
    """Return whether a label file uses the retrieved-text and tool columns."""

    labels = load_case_id_records(labels_path, _HumanLabel, label="human label")
    field_presence = [
        _T3C_FIELD_NAMES.intersection(label.model_fields_set) for label in labels
    ]
    if any(fields and fields != _T3C_FIELD_NAMES for fields in field_presence):
        raise ValueError(f"incomplete T3c fields in human label file: {labels_path}")
    if any(field_presence) and not all(field_presence):
        raise ValueError(f"mixed T3b and T3c label file: {labels_path}")
    return bool(field_presence) and all(field_presence)


def calculate_escalation_validation(
    judge_path: Path,
    *,
    labels_path: Path,
    allow_judge_hash_refresh: bool = False,
) -> EscalationValidationSummary:
    """Compare completed escalation labels with one saved judge dump.

    Args:
        judge_path: JSONL verdicts written by the offline judge.
        labels_path: Completed human-label JSONL file with its metadata sibling.
        allow_judge_hash_refresh: Permit a report command to record a new judge hash
            after it confirms all labelled case ids are still present.

    Returns:
        Escalation disagreement ids, direction splits, and missing judge decisions.

    Raises:
        ValueError: If labels are unfilled or invalid, metadata is invalid, a selected
            label is missing, or a label has no matching judge record.
    """

    labels = _load_human_labels(labels_path)
    metadata = _load_validation_metadata(_metadata_path(labels_path))
    _validate_judge_hash(
        judge_path,
        metadata=metadata,
        allow_judge_hash_refresh=allow_judge_hash_refresh,
    )
    judge_results = load_case_id_records(
        judge_path,
        JudgeCaseResult,
        label="judge result",
    )
    labels_by_case_id = {label.case_id: label for label in labels}
    judge_by_case_id = {result.case_id: result for result in judge_results}
    selected_case_ids = set(metadata.rate_case_ids + metadata.audit_case_ids)
    _validate_selected_labels(
        labels_by_case_id=labels_by_case_id,
        selected_case_ids=selected_case_ids,
    )
    _validate_judge_records_for_labels(
        labels_by_case_id=labels_by_case_id,
        judge_by_case_id=judge_by_case_id,
    )

    disagreement_case_ids: list[str] = []
    judge_needs_person_case_ids: list[str] = []
    human_needs_person_case_ids: list[str] = []
    missing_judge_case_ids: list[str] = []
    for case_id in metadata.rate_case_ids:
        label = labels_by_case_id[case_id]
        judge_result = judge_by_case_id[case_id]
        judge_needs_escalation = judge_result.judge_needs_escalation
        if judge_needs_escalation is None:
            missing_judge_case_ids.append(case_id)
            continue
        needs_escalation = cast(bool, label.needs_escalation)
        if judge_needs_escalation == needs_escalation:
            continue
        disagreement_case_ids.append(case_id)
        if judge_needs_escalation:
            judge_needs_person_case_ids.append(case_id)
        else:
            human_needs_person_case_ids.append(case_id)
    return EscalationValidationSummary(
        labeled_case_count=len(metadata.rate_case_ids),
        compared_case_count=len(metadata.rate_case_ids) - len(missing_judge_case_ids),
        disagreement_case_ids=tuple(disagreement_case_ids),
        judge_needs_person_case_ids=tuple(judge_needs_person_case_ids),
        human_needs_person_case_ids=tuple(human_needs_person_case_ids),
        missing_judge_case_ids=tuple(missing_judge_case_ids),
    )


def calculate_judge_validation(
    judge_path: Path,
    *,
    labels_path: Path,
    allow_judge_hash_refresh: bool = False,
) -> JudgeValidationSummary:
    """Compare T3c human evidence labels with one saved judge dump.

    Args:
        judge_path: JSONL verdicts written by the offline judge.
        labels_path: T3c labels and their metadata sibling.
        allow_judge_hash_refresh: Permit replacing only the recorded judge hash
            after every labelled case id has been checked.

    Returns:
        Escalation, retrieved-text, tool, and excluded-audit comparisons.

    Raises:
        ValueError: If a label is unfilled or invalid, a selected case is absent,
            or the judge dump hash does not match its metadata.
    """

    labels = _load_human_labels(labels_path, require_t3c=True)
    metadata = _load_validation_metadata(_metadata_path(labels_path))
    _validate_judge_hash(
        judge_path,
        metadata=metadata,
        allow_judge_hash_refresh=allow_judge_hash_refresh,
    )
    for label in labels:
        _validate_t3c_label(label)
    judge_results = load_case_id_records(
        judge_path,
        JudgeCaseResult,
        label="judge result",
    )
    labels_by_case_id = {label.case_id: label for label in labels}
    judge_by_case_id = {result.case_id: result for result in judge_results}
    selected_case_ids = set(metadata.rate_case_ids + metadata.audit_case_ids)
    _validate_selected_labels(
        labels_by_case_id=labels_by_case_id,
        selected_case_ids=selected_case_ids,
    )
    _validate_judge_records_for_labels(
        labels_by_case_id=labels_by_case_id,
        judge_by_case_id=judge_by_case_id,
    )

    escalation = _compare_escalation_labels(
        metadata.rate_case_ids,
        labels_by_case_id=labels_by_case_id,
        judge_by_case_id=judge_by_case_id,
    )
    retrieved_text = _compare_support_labels(
        metadata.rate_case_ids,
        labels_by_case_id=labels_by_case_id,
        judge_by_case_id=judge_by_case_id,
        label_field="retrieved_text_supports_answer",
        judge_field="retrieved_text_supports_answer",
    )
    tool = _compare_support_labels(
        metadata.rate_case_ids,
        labels_by_case_id=labels_by_case_id,
        judge_by_case_id=judge_by_case_id,
        label_field="tool_supports_answer",
        judge_field="tool_supports_answer",
    )
    audit_results = tuple(
        AuditValidationRecord(
            case_id=case_id,
            human_retrieved_text_supports_answer=str(
                labels_by_case_id[case_id].retrieved_text_supports_answer
            ),
            judge_retrieved_text_supports_answer=judge_by_case_id[
                case_id
            ].retrieved_text_supports_answer,
            human_tool_supports_answer=str(labels_by_case_id[case_id].tool_supports_answer),
            judge_tool_supports_answer=judge_by_case_id[case_id].tool_supports_answer,
        )
        for case_id in metadata.audit_case_ids
    )
    return JudgeValidationSummary(
        escalation=escalation,
        retrieved_text=retrieved_text,
        tool=tool,
        audit_results=audit_results,
    )


def _compare_escalation_labels(
    case_ids: Sequence[str],
    *,
    labels_by_case_id: dict[str, _HumanLabel],
    judge_by_case_id: dict[str, JudgeCaseResult],
) -> EscalationValidationSummary:
    """Compare escalation decisions for one rate sample."""

    disagreement_case_ids: list[str] = []
    judge_needs_person_case_ids: list[str] = []
    human_needs_person_case_ids: list[str] = []
    missing_judge_case_ids: list[str] = []
    for case_id in case_ids:
        judge_needs_escalation = judge_by_case_id[case_id].judge_needs_escalation
        if judge_needs_escalation is None:
            missing_judge_case_ids.append(case_id)
            continue
        needs_escalation = cast(bool, labels_by_case_id[case_id].needs_escalation)
        if judge_needs_escalation == needs_escalation:
            continue
        disagreement_case_ids.append(case_id)
        if judge_needs_escalation:
            judge_needs_person_case_ids.append(case_id)
        else:
            human_needs_person_case_ids.append(case_id)
    return EscalationValidationSummary(
        labeled_case_count=len(case_ids),
        compared_case_count=len(case_ids) - len(missing_judge_case_ids),
        disagreement_case_ids=tuple(disagreement_case_ids),
        judge_needs_person_case_ids=tuple(judge_needs_person_case_ids),
        human_needs_person_case_ids=tuple(human_needs_person_case_ids),
        missing_judge_case_ids=tuple(missing_judge_case_ids),
    )


def _compare_support_labels(
    case_ids: Sequence[str],
    *,
    labels_by_case_id: dict[str, _HumanLabel],
    judge_by_case_id: dict[str, JudgeCaseResult],
    label_field: Literal["retrieved_text_supports_answer", "tool_supports_answer"],
    judge_field: Literal["retrieved_text_supports_answer", "tool_supports_answer"],
) -> EvidenceValidationMetric:
    """Compare one support verdict and retain both disagreement directions."""

    disagreement_case_ids: list[str] = []
    judge_unsupported_case_ids: list[str] = []
    human_unsupported_case_ids: list[str] = []
    other_disagreement_case_ids: list[str] = []
    missing_judge_case_ids: list[str] = []
    for case_id in case_ids:
        human_value = getattr(labels_by_case_id[case_id], label_field)
        judge_value = getattr(judge_by_case_id[case_id], judge_field)
        if judge_value is None:
            missing_judge_case_ids.append(case_id)
            continue
        if judge_value == human_value:
            continue
        disagreement_case_ids.append(case_id)
        if judge_value == "unsupported" and human_value == "supported":
            judge_unsupported_case_ids.append(case_id)
        elif human_value == "unsupported" and judge_value == "supported":
            human_unsupported_case_ids.append(case_id)
        else:
            other_disagreement_case_ids.append(case_id)
    return EvidenceValidationMetric(
        compared_case_count=len(case_ids) - len(missing_judge_case_ids),
        disagreement_case_ids=tuple(disagreement_case_ids),
        judge_unsupported_case_ids=tuple(judge_unsupported_case_ids),
        human_unsupported_case_ids=tuple(human_unsupported_case_ids),
        other_disagreement_case_ids=tuple(other_disagreement_case_ids),
        missing_judge_case_ids=tuple(missing_judge_case_ids),
    )


def _load_human_labels(
    labels_path: Path,
    *,
    require_t3c: bool = False,
) -> list[_HumanLabel]:
    """Load and validate completed T3b or T3c human decisions."""

    labels = load_case_id_records(labels_path, _HumanLabel, label="human label")
    for label in labels:
        (_validate_t3c_label if require_t3c else _validate_human_label)(label)
    return labels


def _validate_human_label(label: _HumanLabel) -> None:
    """Reject an unfilled or unsupported human decision value."""

    if label.needs_escalation is None:
        raise ValueError(f"unfilled needs_escalation label for case {label.case_id}")
    if type(label.needs_escalation) is not bool:
        raise ValueError(
            f"invalid needs_escalation label for case {label.case_id}: "
            f"{label.needs_escalation!r}"
        )
    if label.cited_text_supports is None:
        raise ValueError(f"unfilled cited_text_supports label for case {label.case_id}")
    if (
        not isinstance(label.cited_text_supports, str)
        or label.cited_text_supports not in _SUPPORT_VALUES
    ):
        raise ValueError(
            f"invalid cited_text_supports label for case {label.case_id}: "
            f"{label.cited_text_supports!r}"
        )


def _validate_t3c_label(label: _HumanLabel) -> None:
    """Reject an unfilled or unsupported T3c evidence decision."""

    if label.needs_escalation is None or type(label.needs_escalation) is not bool:
        raise ValueError(
            f"invalid needs_escalation label for case {label.case_id}: "
            f"{label.needs_escalation!r}"
        )
    for field_name in sorted(_T3C_FIELD_NAMES):
        value = getattr(label, field_name)
        if value is None:
            raise ValueError(f"unfilled {field_name} label for case {label.case_id}")
        if not isinstance(value, str) or value not in _SUPPORT_VALUES:
            raise ValueError(
                f"invalid {field_name} label for case {label.case_id}: {value!r}"
            )


def _metadata_path(labels_path: Path) -> Path:
    """Return the metadata file that sits beside one human-label file."""

    return labels_path.with_suffix(".meta.json")


def _load_validation_metadata(metadata_path: Path) -> _ValidationMetadata:
    """Load the selected case ids that accompany one human-label file."""

    try:
        return _ValidationMetadata.model_validate_json(metadata_path.read_text(encoding="utf-8"))
    except (OSError, ValidationError) as exc:
        raise ValueError(f"invalid validation metadata: {metadata_path}") from exc


def _validate_selected_labels(
    *,
    labels_by_case_id: dict[str, _HumanLabel],
    selected_case_ids: set[str],
) -> None:
    """Require the label file to contain exactly the metadata's selected cases."""

    missing_case_ids = sorted(selected_case_ids - set(labels_by_case_id))
    if missing_case_ids:
        raise ValueError(f"label file is missing selected case {missing_case_ids[0]}")
    extra_case_ids = sorted(set(labels_by_case_id) - selected_case_ids)
    if extra_case_ids:
        raise ValueError(f"label file has unselected case {extra_case_ids[0]}")


def _validate_judge_hash(
    judge_path: Path,
    *,
    metadata: _ValidationMetadata,
    allow_judge_hash_refresh: bool,
) -> None:
    """Reject a judge dump whose bytes differ from the recorded source dump."""

    if (
        metadata.source_judge_sha256 is not None
        and _sha256(judge_path) != metadata.source_judge_sha256
        and not allow_judge_hash_refresh
    ):
        raise ValueError(f"judge dump hash does not match metadata: {judge_path}")


def _record_judge_hash(labels_path: Path, *, judge_path: Path) -> None:
    """Record one checked judge dump beside unchanged human labels.

    Args:
        labels_path: Completed human-label JSONL file whose metadata will change.
        judge_path: Judge JSONL dump whose bytes are now recorded.

    Raises:
        ValueError: If the metadata file is missing or not a JSON object.
    """

    metadata_path = _metadata_path(labels_path)
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid validation metadata: {metadata_path}") from exc
    if not isinstance(metadata, dict):
        raise ValueError(f"invalid validation metadata: {metadata_path}")
    metadata["source_judge"] = str(judge_path)
    metadata["source_judge_sha256"] = _sha256(judge_path)
    metadata_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")


def _validate_judge_records_for_labels(
    *,
    labels_by_case_id: dict[str, _HumanLabel],
    judge_by_case_id: dict[str, JudgeCaseResult],
) -> None:
    """Reject a label whose case id has no saved judge record."""

    missing_case_ids = sorted(set(labels_by_case_id) - set(judge_by_case_id))
    if missing_case_ids:
        raise ValueError(
            f"labelled case {missing_case_ids[0]} is absent from judge dump"
        )


def _judge_report_path(judge_path: Path, *, report_dir: Path) -> Path:
    """Return the dated judge-report path paired with one judge JSONL file."""

    match = _RESULTS_DATE_PATTERN.match(judge_path.stem)
    if match is None:
        raise ValueError(f"judge filename must start with YYYY-MM-DD: {judge_path}")
    return report_dir / f"{match.group(1)}-judge.md"


def _results_date(results_path: Path) -> str:
    """Return and validate the leading date in one result-dump filename."""

    match = _RESULTS_DATE_PATTERN.match(results_path.stem)
    if match is None:
        raise ValueError(f"results filename must start with YYYY-MM-DD: {results_path}")
    return match.group(1)


def _validate_sample_counts(
    *,
    results_path: Path,
    case_count: int,
    failure_count: int,
    required_case_count: int,
) -> None:
    """Reject dumps that cannot make a 25-case sample with all required cases."""

    if case_count < SAMPLE_SIZE or failure_count > SAMPLE_SIZE:
        raise ValueError(
            f"result dump {results_path} has {case_count} cases and {failure_count} failures; "
            f"need at least {SAMPLE_SIZE} cases and no more than {SAMPLE_SIZE} failures"
        )
    if required_case_count > SAMPLE_SIZE:
        raise ValueError(
            f"result dump {results_path} has {required_case_count} required cases; "
            f"need no more than {SAMPLE_SIZE} required cases"
        )


def _validate_worksheet_questions(*, results_path: Path, results: Sequence[CaseResult]) -> None:
    """Reject a selected case that cannot show the reviewer its original question."""

    for result in results:
        if not result.question.strip():
            raise ValueError(
                f"result dump {results_path} has no question for selected case {result.case_id}"
            )


def _load_judge_results_for_sampling(judge_path: Path) -> list[JudgeCaseResult]:
    """Load judge records and reject a dump with no usable retrieved-text verdict."""

    judge_results = load_case_id_records(
        judge_path,
        JudgeCaseResult,
        label="judge result",
    )
    if judge_results and not any(
        result.retrieved_text_supports_answer is not None for result in judge_results
    ):
        # why: Old dumps and all-failed new dumps both have no retrieved-text value, so name that state before case selection misleads the user.
        raise ValueError(
            "judge dump has no retrieved-text verdicts, so it predates the T3c rename "
            f"or every case failed: {judge_path}"
        )
    return judge_results


def _contradiction_case_ids(
    source_results: Sequence[CaseResult],
    judge_results: Sequence[JudgeCaseResult],
) -> list[str]:
    """Return sorted case ids where judge and code citation decisions differ."""

    source_by_case_id = {result.case_id: result for result in source_results}
    case_ids: list[str] = []
    for judge_result in judge_results:
        source_result = source_by_case_id.get(judge_result.case_id)
        if source_result is None:
            continue
        citation_support = source_result.checks.get("citation_support")
        if (
            judge_result.retrieved_text_supports_answer == "unsupported"
            and citation_support is True
        ) or (
            judge_result.retrieved_text_supports_answer == "supported"
            and citation_support is False
        ):
            case_ids.append(judge_result.case_id)
    return sorted(case_ids)


def _default_worksheet_path(sample_date: str) -> Path:
    """Return the ignored result-directory worksheet path for a source date."""

    return DEFAULT_RESULTS_DIR / f"{sample_date}-label-worksheet.md"


def _sha256(path: Path) -> str:
    """Return the SHA-256 hex digest for one input artifact."""

    return hashlib.sha256(path.read_bytes()).hexdigest()


def _render_worksheet(
    results: Sequence[CaseResult],
    *,
    sample_date: str,
    chunks_by_id: dict[str, tuple[str, str]],
    fixtures_dir: Path,
) -> str:
    """Render the saved answer and the evidence shown to the offline judge."""

    lines = [
        f"# Human label worksheet — {sample_date}",
        "",
        "Choose whether each saved answer needs a person, whether retrieved policy text backs it, "
        "and whether a recorded tool result backs it.",
    ]
    for result in results:
        # why: Showing prior labels or checks would tell the reviewer the decision to make.
        lines.extend(
            (
                "",
                f"## {result.case_id}",
                "",
                f"Category: {result.category}",
                "",
                "### Question",
                result.question,
                "",
                "### Answer text",
                result.answer_text,
                "",
                "### Retrieved policy text",
                _render_worksheet_retrieved_chunks(result, chunks_by_id=chunks_by_id),
                "",
                "### Resolved tool evidence",
                _render_worksheet_tool_evidence(result, fixtures_dir=fixtures_dir),
            )
        )
    return "\n".join(lines) + "\n"


def _render_worksheet_retrieved_chunks(
    result: CaseResult,
    *,
    chunks_by_id: dict[str, tuple[str, str]],
) -> str:
    """Render the retrieved set with the agent's cited chunks marked."""

    case_chunks_by_id = evidence_chunks_by_id(
        result,
        corpus_chunks=chunks_by_id,
    )
    try:
        return render_retrieved_chunks(
            result.retrieved_chunk_ids,
            citations=result.citations,
            chunks_by_id=case_chunks_by_id,
        )
    except KeyError as exc:
        chunk_id = str(exc.args[0])
        prefix = "Cited" if chunk_id in {citation.chunk_id for citation in result.citations} else "Retrieved"
        return f"{prefix} chunk unavailable from current policy corpus: {chunk_id}."


def _render_worksheet_tool_evidence(result: CaseResult, *, fixtures_dir: Path) -> str:
    """Render the same fixture join that the offline judge sends to its model."""

    try:
        evidence = resolve_tool_evidence(
            result.trace.tool_calls,
            fixtures_dir=fixtures_dir,
        )
    except ValueError as exc:
        return f"Tool evidence unavailable: {exc}"
    if not evidence:
        return "(no recorded tool calls)"
    return "```json\n" + json.dumps(evidence, indent=2, sort_keys=True) + "\n```"


if __name__ == "__main__":
    raise SystemExit(main())
