"""Write reviewable repository-improvement proposals from saved diagnoses.

This module stores an intended change before code exists. It never applies a
patch; a later implementer records the returned patch as an ``AppliedChange``.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import TextIO, TypeGuard

from deploydesk.schema import load_case_id_records
from improvement_loop.artifacts import (
    PROPOSALS_DIR,
    changed_patch_paths,
    fenced_markdown_text,
    require_allowed_change_paths,
    select_diagnosis,
)
from improvement_loop.schema import (
    EXPECTED_METRIC_EFFECTS,
    IMPROVEMENT_METRICS,
    PROPOSAL_CHANGE_KINDS,
    DiagnosisRecord,
    ExpectedMetricEffect,
    ImprovementMetric,
    ImprovementProposal,
    ProposalChangeKind,
)

logger = logging.getLogger(__name__)

DEFAULT_PROPOSALS_DIR = PROPOSALS_DIR


def build_proposal(
    diagnosis: DiagnosisRecord,
    *,
    proposed_change: str | None = None,
    implementer_prompt: str | None = None,
    applied_diff: str | None = None,
    expected_metric: str,
    expected_effect: str,
    change_kind: str | None = None,
) -> ImprovementProposal:
    """Build one checked proposal from one saved diagnosis and intended change.

    Args:
        diagnosis: Stored classification that identifies the failure to address.
        proposed_change: Sentence or two describing the change a reviewer will consider.
        implementer_prompt: Complete words-only instruction for the later implementer.
        applied_diff: Optional legacy patch checked for unsafe paths but not stored on the
            proposal. New proposals must not need code before approval.
        expected_metric: Frozen-set rate the planner expects the change to move.
        expected_effect: Planner prediction that the rate will increase or decrease.
        change_kind: Optional reviewed change kind; the diagnosis recommendation is used by default.

    Returns:
        Structured proposal ready for JSON and Markdown rendering.

    Raises:
        ValueError: If the change, prompt, metric, effect, patch path, or requested kind is not
            allowed.
    """

    if proposed_change is None or not proposed_change.strip():
        raise ValueError("a proposed change is required for a proposal")
    if implementer_prompt is None or not implementer_prompt.strip():
        raise ValueError("an implementer prompt is required for a proposal")
    selected_kind = change_kind or diagnosis.recommended_change_kind
    if not _is_proposal_change_kind(selected_kind):
        allowed_kinds = ", ".join(PROPOSAL_CHANGE_KINDS)
        raise ValueError(
            f"proposal change kind must be one of: {allowed_kinds}; got {selected_kind!r}"
        )
    if not _is_improvement_metric(expected_metric):
        allowed_metrics = ", ".join(IMPROVEMENT_METRICS)
        raise ValueError(
            f"proposal expected metric must be one of: {allowed_metrics}; "
            f"got {expected_metric!r}"
        )
    if not _is_expected_metric_effect(expected_effect):
        allowed_effects = ", ".join(EXPECTED_METRIC_EFFECTS)
        raise ValueError(
            f"proposal expected effect must be one of: {allowed_effects}; "
            f"got {expected_effect!r}"
        )
    if applied_diff is not None:
        if not applied_diff.strip():
            raise ValueError("an applied diff cannot be empty")
        require_allowed_change_paths(
            changed_patch_paths(applied_diff),
            change_kind=selected_kind,
            record_name="proposals",
        )
    return ImprovementProposal(
        id=diagnosis.id,
        diagnosis_class=diagnosis.diagnosis_class,
        change_kind=selected_kind,
        evidence_case_ids=[diagnosis.case_id],
        evidence_fields=diagnosis.evidence_fields,
        proposed_change=proposed_change,
        implementer_prompt=implementer_prompt,
        expected_metric=expected_metric,
        expected_effect=expected_effect,
    )


def write_proposal(
    proposal: ImprovementProposal,
    *,
    output_dir: Path = DEFAULT_PROPOSALS_DIR,
    proposals_root: Path = DEFAULT_PROPOSALS_DIR,
    plan_number: int | None = None,
) -> tuple[Path, Path]:
    """Write a new JSON proposal and its Markdown view under the approved directory.

    Args:
        proposal: Structured change request to save.
        output_dir: Requested destination for the two generated files.
        proposals_root: Only directory where this operation is permitted to write.
        plan_number: Optional positive plan number for a replacement plan in one lifecycle.

    Returns:
        JSON and Markdown paths, in that order.

    Raises:
        ValueError: If the output directory is not the approved directory or either file exists.
    """

    _require_proposals_directory(output_dir, proposals_root=proposals_root)
    # why: A replacement plan needs a distinct positive suffix without changing its lifecycle id.
    if plan_number is not None and plan_number < 1:
        raise ValueError("plan number must be positive")
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = str(proposal.id) if plan_number is None else f"{proposal.id}-plan-{plan_number}"
    json_path = output_dir / f"{stem}.json"
    markdown_path = output_dir / f"{stem}.md"
    if json_path.exists() or markdown_path.exists():
        raise ValueError(f"proposal files already exist for {proposal.id}")
    json_path.write_text(
        json.dumps(proposal.model_dump(mode="json"), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    markdown_path.write_text(render_proposal(proposal), encoding="utf-8")
    return json_path, markdown_path


def render_proposal(proposal: ImprovementProposal) -> str:
    """Render the human view from one structured proposal record.

    Args:
        proposal: Structured JSON proposal to display.

    Returns:
        Markdown with the same class, evidence, intended change, implementer prompt, and
        expected metric and effect.
    """

    case_ids = ", ".join(f"`{case_id}`" for case_id in proposal.evidence_case_ids)
    fields = ", ".join(f"`{field}`" for field in proposal.evidence_fields)
    return "\n".join(
        [
            f"# Proposal `{proposal.id}`",
            "",
            f"- Failure class: `{proposal.diagnosis_class}`",
            f"- Change kind: `{proposal.change_kind}`",
            f"- Evidence cases: {case_ids}",
            f"- Evidence fields: {fields}",
            f"- Proposed change: {proposal.proposed_change}",
            "- Implementer prompt:",
            "",
            fenced_markdown_text(proposal.implementer_prompt),
            f"- Expected metric: `{proposal.expected_metric}`",
            f"- Expected effect: {proposal.expected_effect}",
            "",
        ]
    )


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Create one reviewable proposal from a saved diagnosis file.

    Args:
        argv: Command arguments excluding the program name.
        output: Stream used to print the two generated file paths.

    Returns:
        Process-style success code after only proposal files are written.

    Raises:
        ValueError: If selection, change, metric, effect, kind, or output path is unsafe.
    """

    parser = argparse.ArgumentParser(description="Write one DeployDesk improvement proposal.")
    parser.add_argument("--diagnosis", type=Path, required=True)
    parser.add_argument("--case-id")
    parser.add_argument("--proposed-change", required=True)
    parser.add_argument("--implementer-prompt", required=True)
    parser.add_argument("--expected-metric", required=True)
    parser.add_argument("--expected-effect", required=True)
    parser.add_argument("--kind")
    parser.add_argument("--out", type=Path, default=DEFAULT_PROPOSALS_DIR)
    parsed = parser.parse_args(argv)

    diagnosis = select_diagnosis(
        load_case_id_records(parsed.diagnosis, DiagnosisRecord, label="diagnosis"),
        case_id=parsed.case_id,
    )
    proposal = build_proposal(
        diagnosis,
        proposed_change=parsed.proposed_change,
        implementer_prompt=parsed.implementer_prompt,
        expected_metric=parsed.expected_metric,
        expected_effect=parsed.expected_effect,
        change_kind=parsed.kind,
    )
    json_path, markdown_path = write_proposal(proposal, output_dir=parsed.out)
    logger.info(
        "proposal_written",
        extra={"proposal_id": str(proposal.id), "change_kind": proposal.change_kind},
    )
    stream = output or sys.stdout
    print(f"Proposal: {json_path}", file=stream)
    print(f"View: {markdown_path}", file=stream)
    return 0


def _is_proposal_change_kind(value: str) -> TypeGuard[ProposalChangeKind]:
    """Return whether a command value is one of the reviewed proposal kinds.

    Args:
        value: Change kind supplied by a diagnosis or command user.

    Returns:
        ``True`` when the value is in the schema-owned kind list.
    """

    return value in PROPOSAL_CHANGE_KINDS


def _is_improvement_metric(value: str) -> TypeGuard[ImprovementMetric]:
    """Return whether a command value names one frozen-set rate.

    Args:
        value: Metric name supplied with a proposed change.

    Returns:
        ``True`` when the name matches one of the six rates saved for every frozen-set run.
    """

    return value in IMPROVEMENT_METRICS


def _is_expected_metric_effect(value: str) -> TypeGuard[ExpectedMetricEffect]:
    """Return whether a planner named a measurable direction.

    Args:
        value: Expected movement supplied with a proposed change.

    Returns:
        ``True`` for a rate expected to increase or decrease.
    """

    return value in EXPECTED_METRIC_EFFECTS


def _require_proposals_directory(output_dir: Path, *, proposals_root: Path) -> None:
    """Reject any output directory other than the repository proposal directory.

    Args:
        output_dir: Directory requested by a caller.
        proposals_root: Directory this operation is allowed to create files in.

    Raises:
        ValueError: If a caller targets source code, eval labels, or any other directory.
    """

    if output_dir.resolve() != proposals_root.resolve():
        raise ValueError(
            "proposals may be written only to "
            f"{proposals_root}; refusing output target {output_dir}"
        )


if __name__ == "__main__":
    raise SystemExit(main())
