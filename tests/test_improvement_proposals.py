"""Tests for reviewable repository-improvement proposal files."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import deploydesk.diagnose as diagnose_module
import deploydesk.improvement_proposals as proposal_module
from deploydesk.schema import (
    DiagnosisRecord,
    ImprovementProposal,
    JudgeCaseResult,
    load_case_id_records,
    load_case_results,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIXTURES_DIR = PROJECT_ROOT / "tests" / "fixtures" / "diagnose"


def _diagnosis() -> DiagnosisRecord:
    """Return one saved diagnosis for proposal tests.

    Returns:
        The first fixture diagnosis, which has a retrieval recommendation.
    """

    return diagnose_module.diagnose_cases(
        load_case_results(FIXTURES_DIR / "six-class-results.jsonl"),
        load_case_id_records(
            FIXTURES_DIR / "six-class-judge.jsonl",
            JudgeCaseResult,
            label="judge result",
        ),
        source_results_path=FIXTURES_DIR / "six-class-results.jsonl",
        source_judge_path=FIXTURES_DIR / "six-class-judge.jsonl",
    )[0]


def _proposal(*, applied_diff: str = "diff --git a/docs/example.md b/docs/example.md\n") -> ImprovementProposal:
    """Build one valid proposal for file-writing tests.

    Args:
        applied_diff: Patch text stored in the proposal.

    Returns:
        One proposal with a named frozen-set metric.
    """

    return proposal_module.build_proposal(
        _diagnosis(),
        applied_diff=applied_diff,
        expected_metric="check.retrieval_hit",
        expected_effect="Increase check.retrieval_hit on the frozen set.",
    )


def test_write_proposal_regenerates_a_safe_markdown_view_from_saved_json(
    tmp_path: Path,
) -> None:
    """Assert a patch containing a Markdown fence cannot close the outer diff fence.

    Args:
        tmp_path: Pytest-managed proposal directory.
    """

    proposal = _proposal(
        applied_diff=(
            "diff --git a/README.md b/README.md\n"
            "+++ b/README.md\n"
            "+```bash\n"
            "+make check\n"
            "+```\n"
        )
    )
    proposal_dir = tmp_path / "dev" / "proposals"

    json_path, markdown_path = proposal_module.write_proposal(
        proposal,
        output_dir=proposal_dir,
        proposals_root=proposal_dir,
    )

    loaded = ImprovementProposal.model_validate(json.loads(json_path.read_text(encoding="utf-8")))
    rendered = markdown_path.read_text(encoding="utf-8")
    assert rendered == proposal_module.render_proposal(loaded)
    assert "````diff" in rendered
    assert rendered.endswith("````\n")
    with pytest.raises(ValueError, match="already exist"):
        proposal_module.write_proposal(
            proposal,
            output_dir=proposal_dir,
            proposals_root=proposal_dir,
        )


@pytest.mark.parametrize("target", ("src", "evals/datasets"))
def test_write_proposal_refuses_output_outside_proposal_directory(
    tmp_path: Path,
    target: str,
) -> None:
    """Assert source and dataset targets receive no proposal file.

    Args:
        tmp_path: Pytest-managed workspace root.
        target: Unsafe directory supplied as the output target.
    """

    proposal_dir = tmp_path / "dev" / "proposals"
    unsafe_output = tmp_path / target

    with pytest.raises(ValueError, match="only"):
        proposal_module.write_proposal(
            _proposal(),
            output_dir=unsafe_output,
            proposals_root=proposal_dir,
        )

    assert not unsafe_output.exists()
    assert not proposal_dir.exists()


def test_build_proposal_refuses_an_unreviewed_change_kind() -> None:
    """Assert an arbitrary change type cannot become a saved proposal."""

    with pytest.raises(ValueError, match="not allowed"):
        proposal_module.build_proposal(
            _diagnosis(),
            applied_diff="diff --git a/docs/example.md b/docs/example.md\n",
            expected_metric="passed",
            expected_effect="Increase passed on the frozen set.",
            change_kind="database_rewrite",
        )


@pytest.mark.parametrize(
    "applied_diff",
    (
        "diff --git a/evals/datasets/ring1_cases.jsonl b/evals/datasets/ring1_cases.jsonl\n",
        "--- a/evals/datasets/ring1_cases.jsonl\n+++ b/evals/datasets/ring1_cases.jsonl\n",
    ),
)
def test_build_proposal_refuses_a_patch_that_changes_the_frozen_eval_dataset(
    applied_diff: str,
) -> None:
    """Assert proposal creation stops before a reviewer can apply an eval-label diff.

    Args:
        applied_diff: Standard Git header that names the frozen eval dataset.
    """

    with pytest.raises(ValueError, match="frozen eval dataset"):
        proposal_module.build_proposal(
            _diagnosis(),
            applied_diff=applied_diff,
            expected_metric="check.escalation_accuracy",
            expected_effect="Increase check.escalation_accuracy on the frozen set.",
        )


def test_build_proposal_requires_a_code_regression_test_for_new_regression_test() -> None:
    """Assert the renamed change kind cannot mean an eval-label addition."""

    with pytest.raises(ValueError, match="must change a file under tests"):
        proposal_module.build_proposal(
            _diagnosis(),
            applied_diff="diff --git a/docs/example.md b/docs/example.md\n",
            expected_metric="check.escalation_accuracy",
            expected_effect="Increase check.escalation_accuracy on the frozen set.",
            change_kind="new_regression_test",
        )

    proposal = proposal_module.build_proposal(
        _diagnosis(),
        applied_diff="diff --git a/tests/test_diagnose.py b/tests/test_diagnose.py\n",
        expected_metric="check.escalation_accuracy",
        expected_effect="Increase check.escalation_accuracy on the frozen set.",
        change_kind="new_regression_test",
    )

    assert proposal.change_kind == "new_regression_test"
