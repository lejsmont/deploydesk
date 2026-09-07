"""Tests for the saved repository-improvement lifecycle ledger."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import improvement_loop.diagnose as diagnose_module
import improvement_loop.improve as improve_module
import improvement_loop.ledger as loop_module
import improvement_loop.proposals as proposal_module
from deploydesk.schema import JudgeCaseResult, load_case_id_records, load_case_results
from improvement_loop.schema import ImprovementProposal, LoopLedgerEvent

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "diagnose"


def _proposal() -> ImprovementProposal:
    """Return one proposal for lifecycle tests.

    Returns:
        Proposal built from the first fixture diagnosis.
    """

    diagnosis = diagnose_module.diagnose_cases(
        load_case_results(FIXTURES_DIR / "six-class-results.jsonl"),
        load_case_id_records(
            FIXTURES_DIR / "six-class-judge.jsonl",
            JudgeCaseResult,
            label="judge result",
        ),
        source_results_path=FIXTURES_DIR / "six-class-results.jsonl",
        source_judge_path=FIXTURES_DIR / "six-class-judge.jsonl",
    )[0]
    return proposal_module.build_proposal(
        diagnosis,
        proposed_change="Update the retrieval rule for the saved diagnosis.",
        implementer_prompt="Update the retrieval rule and add focused coverage.",
        applied_diff="diff --git a/docs/example.md b/docs/example.md\n",
        expected_metric="check.retrieval_hit",
        expected_effect="increase",
    )


def _frozen_result_records(*, passed_case_id: str | None = None) -> list[dict[str, object]]:
    """Return one synthetic product-live result for every frozen eval case.

    Args:
        passed_case_id: Optional frozen case whose all checks pass after a change.

    Returns:
        Result-shaped dictionaries with exactly the current frozen case ids.
    """

    template = json.loads((FIXTURES_DIR / "six-class-results.jsonl").read_text().splitlines()[0])
    case_ids = [
        json.loads(line)["id"]
        for line in loop_module.DEFAULT_DATASET_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    records: list[dict[str, object]] = []
    for case_id in case_ids:
        checks = {name: case_id == passed_case_id for name in template["checks"]}
        records.append(
            {
                **template,
                "case_id": case_id,
                "passed": case_id == passed_case_id,
                "checks": checks,
            }
        )
    return records


def _write_jsonl(path: Path, records: list[dict[str, object]]) -> None:
    """Write JSONL test evidence without changing a committed fixture.

    Args:
        path: Pytest-managed JSONL destination.
        records: JSON-serializable records to write in order.
    """

    path.write_text(
        "".join(json.dumps(record) + "\n" for record in records),
        encoding="utf-8",
    )


def test_loop_ledger_accepts_a_complete_lifecycle_with_saved_retest_evidence(
    tmp_path: Path,
) -> None:
    """Assert diagnosis, approval, and re-test data become four ordered ledger rows.

    Args:
        tmp_path: Pytest-managed files standing in for reviewed artifacts.
    """

    proposal = _proposal()
    ledger_path = tmp_path / "improvement_loop" / "data" / "loop" / "ledger.jsonl"
    diagnosis_path = tmp_path / "diagnosis.jsonl"
    proposal_path = tmp_path / "proposal.json"
    before_path = tmp_path / "before.jsonl"
    after_path = tmp_path / "after.jsonl"
    diagnosis_path.write_text("{}\n", encoding="utf-8")
    proposal_path.write_text(proposal.model_dump_json(), encoding="utf-8")
    before_records = _frozen_result_records()
    changed_case_id = before_records[0]["case_id"]
    assert isinstance(changed_case_id, str)
    after_records = _frozen_result_records(passed_case_id=changed_case_id)
    _write_jsonl(before_path, before_records)
    _write_jsonl(after_path, after_records)

    events = [
        LoopLedgerEvent(
            proposal_id=proposal.id,
            event_type="diagnosed",
            diagnosis_path=str(diagnosis_path),
        ),
        LoopLedgerEvent(
            proposal_id=proposal.id,
            event_type="proposed",
            proposal_path=str(proposal_path),
        ),
        LoopLedgerEvent(
            proposal_id=proposal.id,
            event_type="approved",
            proposal_path=str(proposal_path),
            applying_commit_sha="a" * 40,
        ),
        LoopLedgerEvent(
            proposal_id=proposal.id,
            event_type="retested",
            proposal_path=str(proposal_path),
            before_metrics=loop_module.metrics_from_results(before_path),
            after_metrics=loop_module.metrics_from_results(after_path),
            changed_cases=loop_module.changed_case_directions(before_path, after_path),
        ),
    ]
    for event in events:
        loop_module.append_ledger_event(event, path=ledger_path)

    saved_events = loop_module.load_ledger(ledger_path)
    assert [event.event_type for event in saved_events] == [
        "diagnosed",
        "proposed",
        "approved",
        "retested",
    ]
    assert saved_events[-1].changed_cases[0].before_passed is False
    assert saved_events[-1].changed_cases[0].after_passed is True
    assert saved_events[-1].before_metrics is not None
    assert saved_events[-1].after_metrics is not None
    assert saved_events[-1].before_metrics.rates["passed"] == 0.0
    assert saved_events[-1].after_metrics.rates["passed"] == 1 / len(before_records)


def test_loop_ledger_rejects_skipped_transition_without_creating_a_row(tmp_path: Path) -> None:
    """Assert a proposal cannot claim approval before diagnosis and proposal records.

    Args:
        tmp_path: Pytest-managed ledger destination.
    """

    proposal = _proposal()
    ledger_path = tmp_path / "ledger.jsonl"
    event = LoopLedgerEvent(
        proposal_id=proposal.id,
        event_type="approved",
        proposal_path="improvement_loop/data/proposals/example.json",
        applying_commit_sha="a" * 40,
    )

    with pytest.raises(ValueError, match="expected diagnosed"):
        loop_module.append_ledger_event(event, path=ledger_path)

    assert not ledger_path.exists()


def test_loop_command_has_no_custom_ledger_destination() -> None:
    """Assert a command user cannot direct committed history to another file."""

    with pytest.raises(SystemExit):
        loop_module.main(["--ledger", "temporary-ledger.jsonl"])


def test_loop_loads_a_saved_patch_first_proposal_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert old proposal JSON remains usable by the patch-first ledger command."""

    proposal = _proposal()
    proposal_dir = tmp_path / "improvement_loop" / "data" / "proposals"
    proposal_dir.mkdir(parents=True)
    legacy_record = proposal.model_dump(mode="json")
    legacy_record.pop("proposed_change")
    legacy_record["applied_diff"] = "diff --git a/docs/example.md b/docs/example.md\n"
    proposal_path = proposal_dir / f"{proposal.id}.json"
    proposal_path.write_text(json.dumps(legacy_record), encoding="utf-8")
    monkeypatch.setattr(loop_module, "DEFAULT_PROPOSALS_DIR", proposal_dir)

    loaded = loop_module._load_proposal(proposal_path)

    assert loaded.id == proposal.id
    assert loaded.proposed_change == "Review the patch stored with this earlier proposal."


def test_loop_ledger_accepts_a_later_lifecycle_for_the_same_case_and_class(
    tmp_path: Path,
) -> None:
    """Assert a later saved run can start another lifecycle for a failure class.

    Args:
        tmp_path: Pytest-managed ledger location and distinct saved-run paths.
    """

    results = load_case_results(FIXTURES_DIR / "six-class-results.jsonl")
    judges = load_case_id_records(
        FIXTURES_DIR / "six-class-judge.jsonl",
        JudgeCaseResult,
        label="judge result",
    )
    first = diagnose_module.diagnose_cases(
        results,
        judges,
        source_results_path=tmp_path / "first-live.jsonl",
        source_judge_path=tmp_path / "first-judge.jsonl",
    )[0]
    later = diagnose_module.diagnose_cases(
        results,
        judges,
        source_results_path=tmp_path / "later-live.jsonl",
        source_judge_path=tmp_path / "later-judge.jsonl",
    )[0]
    ledger_path = tmp_path / "ledger.jsonl"

    loop_module.append_ledger_event(
        LoopLedgerEvent(
            proposal_id=first.id,
            event_type="diagnosed",
            diagnosis_path="evals/results/first-diagnosis.jsonl",
        ),
        path=ledger_path,
    )
    loop_module.append_ledger_event(
        LoopLedgerEvent(
            proposal_id=later.id,
            event_type="diagnosed",
            diagnosis_path="evals/results/later-diagnosis.jsonl",
        ),
        path=ledger_path,
    )

    assert first.id != later.id
    assert [event.proposal_id for event in loop_module.load_ledger(ledger_path)] == [
        first.id,
        later.id,
    ]


def test_retest_metrics_refuse_a_partial_frozen_case_set(tmp_path: Path) -> None:
    """Assert a successful subset cannot be recorded as a re-test result.

    Args:
        tmp_path: Pytest-managed location for incomplete saved results.
    """

    partial_results_path = tmp_path / "partial.jsonl"
    _write_jsonl(partial_results_path, _frozen_result_records()[:1])

    with pytest.raises(ValueError, match="every frozen eval case"):
        loop_module.metrics_from_results(partial_results_path)


def test_retest_metrics_name_the_multi_runner_problem_before_case_validation(
    tmp_path: Path,
) -> None:
    """Assert a combined eval dump asks for one runner before checking case ids.

    Args:
        tmp_path: Pytest-managed location for a multi-runner saved result file.
    """

    multi_runner_path = tmp_path / "multi-runner.jsonl"
    records = _frozen_result_records()
    records.append({**records[0], "runner": "baseline_extract"})
    _write_jsonl(multi_runner_path, records)

    with pytest.raises(ValueError, match="names more than one runner"):
        loop_module.metrics_from_results(multi_runner_path)


def test_loop_reads_only_id_named_proposals_from_the_proposal_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert ledger events cannot cite proposal JSON from another directory or name.

    Args:
        tmp_path: Pytest-managed proposal directory.
        monkeypatch: Fixture that redirects the approved proposal directory.
    """

    proposal = _proposal()
    proposal_dir = tmp_path / "improvement_loop" / "data" / "proposals"
    proposal_dir.mkdir(parents=True)
    monkeypatch.setattr(loop_module, "DEFAULT_PROPOSALS_DIR", proposal_dir)
    wrong_path = proposal_dir / "other.json"
    wrong_path.write_text(proposal.model_dump_json(), encoding="utf-8")

    with pytest.raises(ValueError, match="file name must match"):
        loop_module._load_proposal(wrong_path)

    correct_path = proposal_dir / f"{proposal.id}.json"
    correct_path.write_text(proposal.model_dump_json(), encoding="utf-8")
    assert loop_module._load_proposal(correct_path) == proposal

    foreign_path = tmp_path / "proposal.json"
    foreign_path.write_text(proposal.model_dump_json(), encoding="utf-8")
    with pytest.raises(ValueError, match="must be read"):
        loop_module._load_proposal(foreign_path)


@pytest.mark.parametrize("external_option", ("before-results", "after-results"))
def test_loop_refuses_ledger_evidence_outside_saved_results(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    external_option: str,
) -> None:
    """Assert a committed ledger cannot point at temporary diagnosis or re-test files.

    Args:
        tmp_path: Pytest-managed workspace containing the rejected file paths.
        monkeypatch: Fixture that redirects the approved evidence and proposal paths.
        external_option: Re-test option that points outside saved results.
    """

    results_dir = tmp_path / "evals" / "results"
    results_dir.mkdir(parents=True)
    proposal_dir = tmp_path / "improvement_loop" / "data" / "proposals"
    proposal_dir.mkdir(parents=True)
    proposal = _proposal()
    proposal_path = proposal_dir / f"{proposal.id}.json"
    proposal_path.write_text(proposal.model_dump_json(), encoding="utf-8")
    monkeypatch.setattr(loop_module, "DEFAULT_RESULTS_DIR", results_dir)
    monkeypatch.setattr(loop_module, "DEFAULT_PROPOSALS_DIR", proposal_dir)

    with pytest.raises(ValueError, match="--diagnosis must be read from"):
        loop_module._event_from_args(
            argparse.Namespace(
                event="diagnosed",
                diagnosis=tmp_path / "temporary-diagnosis.jsonl",
                case_id=None,
            )
        )

    before_path = (
        tmp_path / "temporary-before.jsonl"
        if external_option == "before-results"
        else results_dir / "before.jsonl"
    )
    after_path = (
        tmp_path / "temporary-after.jsonl"
        if external_option == "after-results"
        else results_dir / "after.jsonl"
    )
    with pytest.raises(ValueError, match=f"--{external_option} must be read from"):
        loop_module._event_from_args(
            argparse.Namespace(
                event="retested",
                proposal=proposal_path,
                before_results=before_path,
                after_results=after_path,
            )
        )


def test_loop_ledger_uses_repository_relative_evidence_paths(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a complete ledger never records a user's absolute artifact directory.

    Args:
        tmp_path: Pytest-managed directory standing in for the repository root.
        monkeypatch: Fixture that points each approved artifact directory at the test root.
    """

    results_dir = tmp_path / "evals" / "results"
    proposal_dir = tmp_path / "improvement_loop" / "data" / "proposals"
    results_dir.mkdir(parents=True)
    proposal_dir.mkdir(parents=True)
    diagnosis = diagnose_module.diagnose_cases(
        load_case_results(FIXTURES_DIR / "six-class-results.jsonl"),
        load_case_id_records(
            FIXTURES_DIR / "six-class-judge.jsonl",
            JudgeCaseResult,
            label="judge result",
        ),
        source_results_path=FIXTURES_DIR / "six-class-results.jsonl",
        source_judge_path=FIXTURES_DIR / "six-class-judge.jsonl",
    )[0]
    proposal = proposal_module.build_proposal(
        diagnosis,
        proposed_change="Update the retrieval rule for the saved diagnosis.",
        implementer_prompt="Update the retrieval rule and add focused coverage.",
        applied_diff="diff --git a/docs/example.md b/docs/example.md\n",
        expected_metric="check.retrieval_hit",
        expected_effect="increase",
    )
    diagnosis_path = results_dir / "diagnosis.jsonl"
    proposal_path = proposal_dir / f"{proposal.id}.json"
    before_path = results_dir / "before.jsonl"
    after_path = results_dir / "after.jsonl"
    diagnosis_path.write_text(diagnosis.model_dump_json() + "\n", encoding="utf-8")
    proposal_path.write_text(proposal.model_dump_json(), encoding="utf-8")
    before_records = _frozen_result_records()
    changed_case_id = before_records[0]["case_id"]
    assert isinstance(changed_case_id, str)
    _write_jsonl(before_path, before_records)
    _write_jsonl(after_path, _frozen_result_records(passed_case_id=changed_case_id))
    monkeypatch.setattr(loop_module, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(loop_module, "DEFAULT_RESULTS_DIR", results_dir)
    monkeypatch.setattr(loop_module, "DEFAULT_PROPOSALS_DIR", proposal_dir)
    monkeypatch.setattr(loop_module, "_require_local_commit_sha", lambda commit: commit)

    events = [
        loop_module._event_from_args(
            argparse.Namespace(event="diagnosed", diagnosis=diagnosis_path.resolve(), case_id=None)
        ),
        loop_module._event_from_args(
            argparse.Namespace(event="proposed", proposal=proposal_path.resolve())
        ),
        loop_module._event_from_args(
            argparse.Namespace(
                event="approved",
                proposal=proposal_path.resolve(),
                commit="a" * 40,
            )
        ),
        loop_module._event_from_args(
            argparse.Namespace(
                event="retested",
                proposal=proposal_path.resolve(),
                before_results=before_path.resolve(),
                after_results=after_path.resolve(),
            )
        ),
    ]
    ledger_path = tmp_path / "improvement_loop" / "data" / "loop" / "ledger.jsonl"
    for event in events:
        loop_module.append_ledger_event(event, path=ledger_path)

    saved_events = loop_module.load_ledger(ledger_path)
    assert saved_events[0].diagnosis_path == "evals/results/diagnosis.jsonl"
    assert saved_events[1].proposal_path == f"improvement_loop/data/proposals/{proposal.id}.json"
    assert saved_events[-1].before_metrics is not None
    assert saved_events[-1].after_metrics is not None
    assert saved_events[-1].before_metrics.results_path == "evals/results/before.jsonl"
    assert saved_events[-1].after_metrics.results_path == "evals/results/after.jsonl"
    assert str(tmp_path) not in ledger_path.read_text(encoding="utf-8")


def test_loop_refuses_approval_when_commit_does_not_resolve_locally(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert an approval event is not built for a commit Git cannot resolve.

    Args:
        tmp_path: Pytest-managed approved proposal directory.
        monkeypatch: Fixture that makes the local Git lookup fail.
    """

    proposal = _proposal()
    proposal_dir = tmp_path / "improvement_loop" / "data" / "proposals"
    proposal_dir.mkdir(parents=True)
    proposal_path = proposal_dir / f"{proposal.id}.json"
    proposal_path.write_text(proposal.model_dump_json(), encoding="utf-8")
    monkeypatch.setattr(loop_module, "DEFAULT_PROPOSALS_DIR", proposal_dir)
    monkeypatch.setattr(
        loop_module.subprocess,
        "run",
        lambda *_args, **_kwargs: SimpleNamespace(returncode=1),
    )

    with pytest.raises(ValueError, match="does not name a local commit"):
        loop_module._event_from_args(
            argparse.Namespace(
                event="approved",
                proposal=proposal_path,
                commit="a" * 40,
            )
        )


def test_loop_requires_a_full_local_commit_id(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert an approval row requires a full commit id that Git can resolve.

    Args:
        monkeypatch: Fixture that supplies a successful local Git lookup.
    """

    commands: list[list[str]] = []

    def resolved_commit(command: list[str], **_: object) -> SimpleNamespace:
        """Record the local Git lookup and report a resolved commit.

        Args:
            command: Git command submitted by the approval check.
            **_: Other subprocess options outside this test's concern.

        Returns:
            Result with a successful exit status.
        """

        commands.append(command)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(loop_module.subprocess, "run", resolved_commit)
    commit_sha = "A" * 40

    assert loop_module._require_local_commit_sha(commit_sha) == commit_sha.lower()
    assert commands == [["git", "rev-parse", "--verify", f"{commit_sha}^{{commit}}"]]
    with pytest.raises(ValueError, match="40-character"):
        loop_module._require_local_commit_sha("abc123")


def test_loop_module_has_no_update_or_delete_file_call() -> None:
    """Assert the ledger writer can add rows but has no file-replacement or deletion call."""

    source = (PROJECT_ROOT / "improvement_loop" / "ledger.py").read_text(encoding="utf-8")
    calls = [
        node.func.attr
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
    ]

    assert "write_text" not in calls
    assert "unlink" not in calls
    assert "replace" not in calls


def test_comparison_copy_preserves_original_53_cases() -> None:
    """Verify the copy-day case count, file contents, and both loop defaults.

    The saved hash checks the original copy without coupling it to later agent edits.
    """
    comparison = PROJECT_ROOT / "evals/datasets/comparison_53.jsonl"
    copied = comparison.read_bytes()
    ids = [json.loads(line)["id"] for line in copied.splitlines() if line.strip()]
    assert len(ids) == len(set(ids)) == 53
    # why: Pin the copy-day bytes so later agent cases need no update to this test.
    assert hashlib.sha256(copied).hexdigest() == (
        "75693a6800db8e5b3f3576a0c88cba6f205e73b1b5ec2d0cde9a48712e8836ae"
    )
    assert loop_module.DEFAULT_DATASET_PATH == comparison
    assert improve_module.DEFAULT_COMPARISON_DATASET_PATH == comparison


def test_measurement_ignores_growth_of_agent_dataset(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Adding an agent case must leave the saved comparison rates usable.

    Args:
        tmp_path: Temporary repository containing both datasets and saved results.
        monkeypatch: Redirect the measurement reader to the temporary repository.
    """
    dataset_dir = tmp_path / "evals/datasets"
    dataset_dir.mkdir(parents=True)
    comparison = dataset_dir / loop_module.DEFAULT_DATASET_PATH.name
    comparison.write_bytes(loop_module.DEFAULT_DATASET_PATH.read_bytes())
    growing = dataset_dir / "ring1_cases.jsonl"
    growing.write_bytes(comparison.read_bytes())
    records = _frozen_result_records()
    monkeypatch.setattr(loop_module, "DEFAULT_DATASET_PATH", comparison)
    monkeypatch.setattr(loop_module, "PROJECT_ROOT", tmp_path)
    results = tmp_path / "saved.jsonl"
    _write_jsonl(results, records)
    before = loop_module.metrics_from_results(results)
    extra = json.loads(growing.read_text().splitlines()[0])
    extra["id"] = "new-agent-case"
    with growing.open("a") as output:
        output.write(json.dumps(extra) + "\n")
    after = loop_module.metrics_from_results(results)
    assert after == before
    assert after.case_count == 53

    with comparison.open("a") as output:
        output.write(json.dumps(extra) + "\n")
    with pytest.raises(ValueError, match="must contain every frozen eval case exactly once"):
        loop_module.metrics_from_results(results)
