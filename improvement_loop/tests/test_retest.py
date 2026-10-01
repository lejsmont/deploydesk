"""Tests for rates and case movements calculated from saved re-test results."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

import improvement_loop.improve as improve_module
import improvement_loop.retest as retest_module

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "diagnose"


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
        for line in retest_module.DEFAULT_DATASET_PATH.read_text(encoding="utf-8").splitlines()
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


def test_retest_metrics_refuse_a_partial_frozen_case_set(tmp_path: Path) -> None:
    """Assert a successful subset cannot be recorded as a re-test result.

    Args:
        tmp_path: Pytest-managed location for incomplete saved results.
    """

    partial_results_path = tmp_path / "partial.jsonl"
    _write_jsonl(partial_results_path, _frozen_result_records()[:1])

    with pytest.raises(ValueError, match="every frozen eval case"):
        retest_module.metrics_from_results(partial_results_path)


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
        retest_module.metrics_from_results(multi_runner_path)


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
    assert retest_module.DEFAULT_DATASET_PATH == comparison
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
    comparison = dataset_dir / retest_module.DEFAULT_DATASET_PATH.name
    comparison.write_bytes(retest_module.DEFAULT_DATASET_PATH.read_bytes())
    growing = dataset_dir / "ring1_cases.jsonl"
    growing.write_bytes(comparison.read_bytes())
    records = _frozen_result_records()
    monkeypatch.setattr(retest_module, "DEFAULT_DATASET_PATH", comparison)
    monkeypatch.setattr(retest_module, "PROJECT_ROOT", tmp_path)
    results = tmp_path / "saved.jsonl"
    _write_jsonl(results, records)
    before = retest_module.metrics_from_results(results)
    extra = json.loads(growing.read_text().splitlines()[0])
    extra["id"] = "new-agent-case"
    with growing.open("a") as output:
        output.write(json.dumps(extra) + "\n")
    after = retest_module.metrics_from_results(results)
    assert after == before
    assert after.case_count == 53

    with comparison.open("a") as output:
        output.write(json.dumps(extra) + "\n")
    with pytest.raises(ValueError, match="must contain every frozen eval case exactly once"):
        retest_module.metrics_from_results(results)


def test_retest_metrics_refuse_empty_results(tmp_path: Path) -> None:
    """A blank result file cannot supply any frozen-set rate."""

    path = tmp_path / "empty.jsonl"
    path.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="empty results file"):
        retest_module.metrics_from_results(path)


def test_retest_case_directions_refuse_another_runner(tmp_path: Path) -> None:
    """A before-and-after case cannot change runner while retaining its id."""

    before = tmp_path / "before.jsonl"
    after = tmp_path / "after.jsonl"
    rows = _frozen_result_records()
    _write_jsonl(before, rows)
    _write_jsonl(after, [{**row, "runner": "baseline_extract"} for row in rows])
    with pytest.raises(ValueError, match="runner changed for case"):
        retest_module.changed_case_directions(before, after)


def test_retest_case_reader_refuses_multiple_runners(tmp_path: Path) -> None:
    """Case movement needs one runner in each saved result file."""

    path = tmp_path / "mixed.jsonl"
    rows = _frozen_result_records()
    _write_jsonl(path, [*rows, {**rows[0], "runner": "baseline_extract"}])
    with pytest.raises(ValueError, match="names more than one runner"):
        retest_module._results_by_case(path)


def test_retest_loader_refuses_a_repeated_case_before_rate_calculation(tmp_path: Path) -> None:
    """The saved-result loader rejects a duplicate before rates are calculated."""

    path = tmp_path / "repeated.jsonl"
    rows = _frozen_result_records()
    _write_jsonl(path, [*rows, rows[0]])
    with pytest.raises(ValueError, match="duplicate runner and case_id"):
        retest_module.metrics_from_results(path)


@pytest.mark.parametrize(
    "content, message",
    (
        ("{bad json}\n", "invalid frozen eval case"),
        ("{}\n", "has no id"),
        ('{"id": "same"}\n{"id": "same"}\n', "id is repeated"),
        ("\n", "dataset is empty"),
    ),
    ids=("invalid_json", "missing_id", "repeated_id", "empty"),
)
def test_retest_refuses_invalid_frozen_dataset_rows(
    content: str, message: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Frozen comparison ids must be readable, present, and unique."""

    path = tmp_path / "comparison.jsonl"
    path.write_text(content, encoding="utf-8")
    monkeypatch.setattr(retest_module, "DEFAULT_DATASET_PATH", path)
    with pytest.raises(ValueError, match=message):
        retest_module._frozen_case_ids()


def test_retest_skips_blank_lines_in_the_frozen_dataset(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A blank separator does not create another frozen case id."""

    path = tmp_path / "comparison.jsonl"
    path.write_text('\n{"id": "selected-case"}\n', encoding="utf-8")
    monkeypatch.setattr(retest_module, "DEFAULT_DATASET_PATH", path)
    assert retest_module._frozen_case_ids() == {"selected-case"}
