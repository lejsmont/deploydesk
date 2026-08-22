"""Write reviewable repository-improvement proposals from saved diagnoses.

This module never applies a patch. A reviewer supplies the exact patch for review,
and this command stores that patch with the fields that justified the proposal.
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import TextIO, TypeGuard

from deploydesk.improvement_artifacts import PROPOSALS_DIR, select_diagnosis
from deploydesk.schema import (
    PROPOSAL_CHANGE_KINDS,
    DiagnosisRecord,
    ImprovementProposal,
    ProposalChangeKind,
    load_case_id_records,
)

logger = logging.getLogger(__name__)

DEFAULT_PROPOSALS_DIR = PROPOSALS_DIR
# why: CommonMark fenced code blocks need at least three backticks.
MINIMUM_CODE_FENCE_LENGTH = 3


def build_proposal(
    diagnosis: DiagnosisRecord,
    *,
    applied_diff: str,
    expected_metric: str,
    expected_effect: str,
    change_kind: str | None = None,
) -> ImprovementProposal:
    """Build one checked proposal from one saved diagnosis and reviewer patch.

    Args:
        diagnosis: Stored classification that identifies the failure to address.
        applied_diff: Nonempty patch a reviewer will apply after approving the proposal.
        expected_metric: Frozen-set rate the reviewer expects the patch to move.
        expected_effect: Reviewer explanation of the expected movement.
        change_kind: Optional reviewed change kind; the diagnosis recommendation is used by default.

    Returns:
        Structured proposal ready for JSON and Markdown rendering.

    Raises:
        ValueError: If the patch, metric, effect, or requested kind is not allowed.
    """

    if not applied_diff.strip():
        raise ValueError("an applied diff is required for a proposal")
    if not expected_metric.strip():
        raise ValueError("an expected metric is required for a proposal")
    if not expected_effect.strip():
        raise ValueError("an expected effect is required for a proposal")
    selected_kind = change_kind or diagnosis.recommended_change_kind
    if not _is_proposal_change_kind(selected_kind):
        raise ValueError(f"proposal change kind is not allowed: {selected_kind}")
    changed_paths = _changed_file_paths(applied_diff)
    if any(path.startswith("evals/datasets/") for path in changed_paths):
        raise ValueError("proposals must not change the frozen eval dataset")
    if selected_kind == "new_regression_test" and not any(
        path.startswith("tests/") for path in changed_paths
    ):
        raise ValueError("a new_regression_test proposal must change a file under tests/")
    return ImprovementProposal(
        id=diagnosis.id,
        diagnosis_class=diagnosis.diagnosis_class,
        change_kind=selected_kind,
        evidence_case_ids=[diagnosis.case_id],
        evidence_fields=diagnosis.evidence_fields,
        applied_diff=applied_diff,
        expected_metric=expected_metric,
        expected_effect=expected_effect,
    )


def write_proposal(
    proposal: ImprovementProposal,
    *,
    output_dir: Path = DEFAULT_PROPOSALS_DIR,
    proposals_root: Path = DEFAULT_PROPOSALS_DIR,
) -> tuple[Path, Path]:
    """Write a new JSON proposal and its Markdown view under the approved directory.

    Args:
        proposal: Structured change request to save.
        output_dir: Requested destination for the two generated files.
        proposals_root: Only directory where this operation is permitted to write.

    Returns:
        JSON and Markdown paths, in that order.

    Raises:
        ValueError: If the output directory is not the approved directory or either file exists.
    """

    _require_proposals_directory(output_dir, proposals_root=proposals_root)
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / f"{proposal.id}.json"
    markdown_path = output_dir / f"{proposal.id}.md"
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
        Markdown with the same class, evidence, patch, and expected effect.
    """

    case_ids = ", ".join(f"`{case_id}`" for case_id in proposal.evidence_case_ids)
    fields = ", ".join(f"`{field}`" for field in proposal.evidence_fields)
    fence = _code_fence(proposal.applied_diff)
    return "\n".join(
        [
            f"# Proposal `{proposal.id}`",
            "",
            f"- Failure class: `{proposal.diagnosis_class}`",
            f"- Change kind: `{proposal.change_kind}`",
            f"- Evidence cases: {case_ids}",
            f"- Evidence fields: {fields}",
            f"- Expected metric: `{proposal.expected_metric}`",
            f"- Expected effect: {proposal.expected_effect}",
            "",
            "## Applied diff",
            f"{fence}diff",
            proposal.applied_diff.rstrip(),
            fence,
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
        ValueError: If selection, patch, metric, effect, kind, or output path is unsafe.
    """

    parser = argparse.ArgumentParser(description="Write one DeployDesk improvement proposal.")
    parser.add_argument("--diagnosis", type=Path, required=True)
    parser.add_argument("--case-id")
    parser.add_argument("--applied-diff", type=Path, required=True)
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
        applied_diff=parsed.applied_diff.read_text(encoding="utf-8"),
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


def _changed_file_paths(applied_diff: str) -> set[str]:
    """Return repository paths named by standard Git diff headers.

    Args:
        applied_diff: Patch text stored with the proposal.

    Returns:
        Changed repository paths, without Git's ``a/`` and ``b/`` prefixes.
    """

    paths: set[str] = set()
    for line in applied_diff.splitlines():
        parts = line.split()
        if len(parts) == 4 and parts[:2] == ["diff", "--git"]:
            paths.update(_normalised_diff_paths(parts[2:]))
        if line.startswith(("--- ", "+++ ")):
            paths.update(_normalised_diff_paths((line[4:].split("\t", 1)[0],)))
    return paths


def _normalised_diff_paths(paths: Sequence[str]) -> set[str]:
    """Remove Git path prefixes from the changed paths in one diff header.

    Args:
        paths: Paths read from one Git diff or file-content header.

    Returns:
        Repository-relative paths, excluding the missing-file marker.
    """

    return {
        path[2:] if path.startswith(("a/", "b/")) else path
        for path in paths
        if path != "/dev/null"
    }


def _code_fence(contents: str) -> str:
    """Return a Markdown fence longer than any backtick run in code contents.

    Args:
        contents: Patch text that may itself contain Markdown fences.

    Returns:
        A safe backtick fence for surrounding the contents.
    """

    longest_run = max((len(run) for run in re.findall(r"`+", contents)), default=0)
    return "`" * max(MINIMUM_CODE_FENCE_LENGTH, longest_run + 1)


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
