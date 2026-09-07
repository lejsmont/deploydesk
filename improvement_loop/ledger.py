"""Record repository-improvement transitions in a JSONL history file.

The command records a diagnosis, proposal, human decision, or re-test. It never
changes repository code, evaluation labels, or an existing history row.
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import subprocess
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import TextIO

from pydantic import ValidationError

from deploydesk.config import PROJECT_ROOT, safe_evidence_path
from deploydesk.schema import (
    CaseResult,
    load_case_id_records,
    load_case_results,
)
from improvement_loop.artifacts import (
    PROPOSALS_DIR,
    SAVED_RESULTS_DIR,
    require_direct_child,
    select_diagnosis,
)
from improvement_loop.schema import (
    LOOP_EVENT_TYPES,
    DiagnosisRecord,
    ImprovementProposal,
    LoopEventType,
    LoopLedgerEvent,
    MetricSnapshot,
    RetestCaseChange,
)

logger = logging.getLogger(__name__)

DEFAULT_DATASET_PATH = PROJECT_ROOT / "evals" / "datasets" / "comparison_53.jsonl"
DEFAULT_LEDGER_PATH = PROJECT_ROOT / "improvement_loop" / "data" / "loop" / "ledger.jsonl"
DEFAULT_PROPOSALS_DIR = PROPOSALS_DIR
DEFAULT_RESULTS_DIR = SAVED_RESULTS_DIR
# why: A full Git object id has forty hexadecimal characters; a short ref can resolve
# to a different commit as repository history grows.
COMMIT_SHA_PATTERN = re.compile(r"^[0-9a-f]{40}$", re.IGNORECASE)


def load_ledger(path: Path) -> list[LoopLedgerEvent]:
    """Read validated lifecycle records from a JSONL ledger file.

    Args:
        path: Ledger file to read. A missing file represents no recorded transitions.

    Returns:
        Events in their file order.

    Raises:
        ValueError: If a nonblank row is invalid JSON or has an invalid event shape.
    """

    if not path.exists():
        return []
    events: list[LoopLedgerEvent] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            events.append(LoopLedgerEvent.model_validate_json(line))
        except ValidationError as exc:
            raise ValueError(f"invalid loop ledger event at {path}:{line_number}") from exc
    return events


def append_ledger_event(event: LoopLedgerEvent, *, path: Path = DEFAULT_LEDGER_PATH) -> Path:
    """Add one valid next transition to a lifecycle ledger.

    Args:
        event: New event to add after its preceding transition.
        path: Ledger JSONL destination.

    Returns:
        The ledger path after its new row is added.

    Raises:
        ValueError: If the event is out of order for its proposal id.
    """

    _require_next_event(load_ledger(path), event)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as ledger_file:
        ledger_file.write(json.dumps(event.model_dump(mode="json"), sort_keys=True) + "\n")
    return path


def metrics_from_results(results_path: Path) -> MetricSnapshot:
    """Calculate saved-run rates for a later before-and-after ledger event.

    Args:
        results_path: Eval JSONL file containing one runner's complete case results.

    Returns:
        Aggregate rates with the path that supplies their per-case evidence.

    Raises:
        ValueError: If the file is empty, contains more than one runner, or does
            not contain every frozen eval case exactly once.
    """

    results = load_case_results(results_path, allow_multiple_runners=True)
    if not results:
        raise ValueError(f"cannot calculate metrics from an empty results file: {results_path}")
    runners = {result.runner for result in results}
    if len(runners) != 1:
        raise ValueError(f"results file names more than one runner: {results_path}")
    _require_frozen_case_set(results, results_path=results_path)
    return MetricSnapshot(
        results_path=safe_evidence_path(results_path, project_root=PROJECT_ROOT),
        runner=next(iter(runners)),
        case_count=len(results),
        rates=_rates_from_results(results),
    )


def changed_case_directions(
    before_results_path: Path,
    after_results_path: Path,
) -> list[RetestCaseChange]:
    """Return saved cases whose whole-case pass value moved after a change.

    Args:
        before_results_path: Eval JSONL file from before approval.
        after_results_path: Eval JSONL file from after the approved change.

    Returns:
        Case ids with their old and new pass values, sorted by case id.

    Raises:
        ValueError: If either file omits a frozen case, or if the two files name
            different case ids or runners.
    """

    before_by_case = _results_by_case(before_results_path)
    after_by_case = _results_by_case(after_results_path)
    if set(before_by_case) != set(after_by_case):
        raise ValueError("before and after results do not contain the same case ids")
    changes: list[RetestCaseChange] = []
    for case_id in sorted(before_by_case):
        before_result = before_by_case[case_id]
        after_result = after_by_case[case_id]
        if before_result.runner != after_result.runner:
            raise ValueError(f"runner changed for case {case_id}")
        if before_result.passed != after_result.passed:
            changes.append(
                RetestCaseChange(
                    case_id=case_id,
                    before_passed=before_result.passed,
                    after_passed=after_result.passed,
                )
            )
    return changes


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Add one lifecycle event to the repository ledger from saved evidence.

    Args:
        argv: Command arguments excluding the program name.
        output: Stream used to print the appended ledger path.

    Returns:
        Process-style success code after a new ledger row is added.

    Raises:
        ValueError: If paths, input records, or lifecycle order are invalid.
    """

    parser = argparse.ArgumentParser(description="Record a DeployDesk improvement lifecycle event.")
    parser.add_argument("--event", choices=LOOP_EVENT_TYPES, required=True)
    parser.add_argument("--diagnosis", type=Path)
    parser.add_argument("--case-id")
    parser.add_argument("--proposal", type=Path)
    parser.add_argument("--commit")
    parser.add_argument("--before-results", type=Path)
    parser.add_argument("--after-results", type=Path)
    parsed = parser.parse_args(argv)
    event = _event_from_args(parsed)
    ledger_path = append_ledger_event(event, path=DEFAULT_LEDGER_PATH)
    logger.info(
        "loop_ledger_event_added",
        extra={"proposal_id": str(event.proposal_id), "event_type": event.event_type},
    )
    print(f"Ledger: {ledger_path}", file=output or sys.stdout)
    return 0


def _event_from_args(parsed: argparse.Namespace) -> LoopLedgerEvent:
    """Build one validated ledger event from command arguments.

    Args:
        parsed: Arguments parsed by :func:`main`.

    Returns:
        The next candidate event, before history-order validation.

    Raises:
        ValueError: If required saved evidence is absent for the selected event type.
    """

    event_type = parsed.event
    if event_type == "diagnosed":
        if parsed.diagnosis is None:
            raise ValueError("--diagnosis is required for a diagnosed event")
        _require_saved_results_file(parsed.diagnosis, label="diagnosis")
        diagnosis = select_diagnosis(
            load_case_id_records(parsed.diagnosis, DiagnosisRecord, label="diagnosis"),
            case_id=parsed.case_id,
        )
        return LoopLedgerEvent(
            proposal_id=diagnosis.id,
            event_type="diagnosed",
            diagnosis_path=safe_evidence_path(parsed.diagnosis, project_root=PROJECT_ROOT),
        )

    proposal = _load_proposal(parsed.proposal)
    if event_type == "proposed":
        return LoopLedgerEvent(
            proposal_id=proposal.id,
            event_type="proposed",
            proposal_path=safe_evidence_path(parsed.proposal, project_root=PROJECT_ROOT),
        )
    if event_type == "approved":
        if not parsed.commit:
            raise ValueError("--commit is required for an approved event")
        return LoopLedgerEvent(
            proposal_id=proposal.id,
            event_type="approved",
            proposal_path=safe_evidence_path(parsed.proposal, project_root=PROJECT_ROOT),
            applying_commit_sha=_require_local_commit_sha(parsed.commit),
        )
    if event_type == "rejected":
        return LoopLedgerEvent(
            proposal_id=proposal.id,
            event_type="rejected",
            proposal_path=safe_evidence_path(parsed.proposal, project_root=PROJECT_ROOT),
        )
    if parsed.before_results is None or parsed.after_results is None:
        raise ValueError("--before-results and --after-results are required for a retested event")
    _require_saved_results_file(parsed.before_results, label="before-results")
    _require_saved_results_file(parsed.after_results, label="after-results")
    return LoopLedgerEvent(
        proposal_id=proposal.id,
        event_type="retested",
        proposal_path=safe_evidence_path(parsed.proposal, project_root=PROJECT_ROOT),
        before_metrics=metrics_from_results(parsed.before_results),
        after_metrics=metrics_from_results(parsed.after_results),
        changed_cases=changed_case_directions(parsed.before_results, parsed.after_results),
    )


def _require_next_event(events: Iterable[LoopLedgerEvent], new_event: LoopLedgerEvent) -> None:
    """Reject a lifecycle row that skips, repeats, or follows a final transition.

    Args:
        events: Existing ledger rows from every proposal.
        new_event: Candidate row to add for one proposal.

    Raises:
        ValueError: If the candidate event is not the next valid transition.
    """

    existing_types = [
        event.event_type for event in events if event.proposal_id == new_event.proposal_id
    ]
    expected = _expected_next_event(existing_types)
    if new_event.event_type not in expected:
        expected_names = ", ".join(expected) if expected else "no further event"
        raise ValueError(
            f"cannot add {new_event.event_type} after {existing_types}; expected {expected_names}"
        )


def _expected_next_event(existing_types: Sequence[LoopEventType]) -> tuple[LoopEventType, ...]:
    """Return valid next transition names for one proposal's saved history.

    Args:
        existing_types: Prior event names in their recorded order.

    Returns:
        Allowed event names for the next row, or an empty tuple after a final row.
    """

    if not existing_types:
        return ("diagnosed",)
    if tuple(existing_types) == ("diagnosed",):
        return ("proposed",)
    if tuple(existing_types) == ("diagnosed", "proposed"):
        return ("approved", "rejected")
    if tuple(existing_types) == ("diagnosed", "proposed", "approved"):
        return ("retested",)
    return ()


def _rates_from_results(results: Sequence[CaseResult]) -> dict[str, float]:
    """Calculate all-case and per-check rates from saved result rows.

    Args:
        results: Nonempty case results from one eval runner.

    Returns:
        Named rates calculated from saved booleans.
    """

    rates = {"passed": sum(result.passed for result in results) / len(results)}
    check_names = sorted({name for result in results for name in result.checks})
    for check_name in check_names:
        rates[f"check.{check_name}"] = (
            sum(result.checks.get(check_name, False) for result in results) / len(results)
        )
    return rates


def _results_by_case(results_path: Path) -> dict[str, CaseResult]:
    """Load one runner's results indexed by case id.

    Args:
        results_path: JSONL file to read.

    Returns:
        Saved result records indexed by case id.

    Raises:
        ValueError: If the file names more than one runner or does not contain
            every frozen eval case exactly once.
    """

    results = load_case_results(results_path, allow_multiple_runners=True)
    runners = {result.runner for result in results}
    if len(runners) > 1:
        raise ValueError(f"results file names more than one runner: {results_path}")
    _require_frozen_case_set(results, results_path=results_path)
    return {result.case_id: result for result in results}


def _require_frozen_case_set(results: Sequence[CaseResult], *, results_path: Path) -> None:
    """Reject result files that are not one complete run of the frozen case set.

    Args:
        results: Parsed records to check before reporting a metric.
        results_path: File name used in the error message.

    Raises:
        ValueError: If a case is duplicated, missing, or not in the frozen set.
    """

    case_ids = [result.case_id for result in results]
    if len(case_ids) != len(set(case_ids)):
        raise ValueError(f"results file repeats an eval case: {results_path}")
    frozen_case_ids = _frozen_case_ids()
    if set(case_ids) != frozen_case_ids:
        raise ValueError(
            "results file must contain every frozen eval case exactly once: "
            f"{results_path} has {len(case_ids)} cases; the frozen set has "
            f"{len(frozen_case_ids)}"
        )


def _frozen_case_ids() -> set[str]:
    """Return the case ids from the committed frozen eval dataset.

    Returns:
        Each nonempty case id from ``evals/datasets/comparison_53.jsonl``.

    Raises:
        ValueError: If the committed data cannot supply one unique id per row.
    """

    case_ids: set[str] = set()
    for line_number, line in enumerate(DEFAULT_DATASET_PATH.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"invalid frozen eval case at {DEFAULT_DATASET_PATH}:{line_number}"
            ) from exc
        case_id = record.get("id") if isinstance(record, dict) else None
        if not isinstance(case_id, str) or not case_id:
            raise ValueError(f"frozen eval case has no id at {DEFAULT_DATASET_PATH}:{line_number}")
        if case_id in case_ids:
            raise ValueError(f"frozen eval case id is repeated: {case_id}")
        case_ids.add(case_id)
    if not case_ids:
        raise ValueError(f"frozen eval dataset is empty: {DEFAULT_DATASET_PATH}")
    return case_ids


def _require_saved_results_file(path: Path, *, label: str) -> None:
    """Reject ledger evidence outside the repository saved-results directory.

    Args:
        path: Diagnosis or re-test JSONL file selected for a ledger row.
        label: Command option named in the error message.

    Raises:
        ValueError: If the file is not a direct child of ``evals/results``.
    """

    require_direct_child(
        path,
        directory=DEFAULT_RESULTS_DIR,
        message=f"--{label} must be read from {DEFAULT_RESULTS_DIR}",
    )


def _load_proposal(path: Path | None) -> ImprovementProposal:
    """Load one structured proposal from its JSON file.

    Args:
        path: Proposal JSON path supplied on the command line.

    Returns:
        Validated proposal record.

    Raises:
        ValueError: If no path was supplied, the file is outside the loop's
            ``proposals`` directory, or its name does not match its proposal id.
    """

    if path is None:
        raise ValueError("--proposal is required for this event")
    require_direct_child(
        path,
        directory=DEFAULT_PROPOSALS_DIR,
        message=f"proposal must be read from {DEFAULT_PROPOSALS_DIR}",
    )
    try:
        proposal = ImprovementProposal.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, ValidationError) as exc:
        raise ValueError(f"cannot read proposal: {path}") from exc
    expected_path = DEFAULT_PROPOSALS_DIR / f"{proposal.id}.json"
    if path.resolve() != expected_path.resolve():
        raise ValueError(f"proposal file name must match its id: {expected_path}")
    return proposal


def _require_local_commit_sha(commit_sha: str) -> str:
    """Return a full commit id after checking it resolves in this repository.

    Args:
        commit_sha: Full commit id supplied by the human who approved the patch.

    Returns:
        Lowercase commit id that names a local commit.

    Raises:
        ValueError: If the id is short, malformed, or does not name a local commit.
    """

    if COMMIT_SHA_PATTERN.fullmatch(commit_sha) is None:
        raise ValueError("--commit must be a full 40-character hexadecimal commit id")
    completed = subprocess.run(
        ["git", "rev-parse", "--verify", f"{commit_sha}^{{commit}}"],
        cwd=PROJECT_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        raise ValueError(f"--commit does not name a local commit: {commit_sha}")
    return commit_sha.lower()


if __name__ == "__main__":
    raise SystemExit(main())
