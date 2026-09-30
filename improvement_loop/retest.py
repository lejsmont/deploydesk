"""Calculate frozen-case rates and case movements from saved re-test results."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

from deploydesk.config import PROJECT_ROOT, safe_evidence_path
from deploydesk.schema import CaseResult, load_case_results
from improvement_loop.schema import MetricSnapshot, RetestCaseChange

DEFAULT_DATASET_PATH = PROJECT_ROOT / "evals" / "datasets" / "comparison_53.jsonl"


def metrics_from_results(results_path: Path) -> MetricSnapshot:
    """Calculate saved-run rates for a before-and-after comparison.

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
