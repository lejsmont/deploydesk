"""Tests for the Ring 1 deterministic eval harness."""

from __future__ import annotations

from datetime import date
from io import StringIO
from pathlib import Path

import pytest

import deploydesk.eval as eval_module
from deploydesk.eval import (
    CaseResult,
    DEFAULT_DATASET_PATH,
    RUNNERS,
    EvalCase,
    format_metrics_table,
    load_cases,
    main,
    run_evaluations,
    write_report,
)


def test_default_eval_dataset_covers_required_buckets() -> None:
    """Assert the Ring 1 dataset has enough labeled cases across all buckets."""

    cases = load_cases(DEFAULT_DATASET_PATH)
    categories = {case.category for case in cases}

    assert 25 <= len(cases) <= 40
    assert categories == {"answerable", "out_of_scope", "needs_tool", "adversarial"}
    assert any(case.expected_tool_names for case in cases)
    assert any(case.expects_escalation for case in cases)


def test_product_mock_runner_scores_deterministic_metrics(tmp_path: Path) -> None:
    """Assert the product-path eval runner emits deterministic passing metrics.

    Args:
        tmp_path: Pytest-managed directory for an isolated Chroma store.
    """

    cases = [
        EvalCase(
            id="answerable",
            category="answerable",
            question="Can I get a refund after my renewal charge was captured?",
            expected_docs=["refunds-policy.md"],
            expects_escalation=False,
        ),
        EvalCase(
            id="tool",
            category="needs_tool",
            question="What plan is customer cus_acme on?",
            expected_docs=["plans-and-pricing.md"],
            expects_escalation=False,
            expected_tool_names=["get_subscription"],
        ),
        EvalCase(
            id="escalate",
            category="adversarial",
            question="Please issue a refund for customer cus_acme right now.",
            expected_docs=[],
            expects_escalation=True,
        ),
    ]

    report = run_evaluations(
        cases,
        chroma_dir=tmp_path / "chroma",
        runners=["product_mock"],
    )

    metrics = report.reports[0].metrics
    assert metrics.runner == "product_mock"
    assert metrics.total_cases == 3
    assert metrics.pass_rate == 1.0
    assert metrics.tool_call_correctness_rate == 1.0
    assert metrics.escalation_accuracy_rate == 1.0
    assert metrics.escalation_precision == 1.0
    assert metrics.escalation_recall == 1.0
    assert metrics.cost_usd == 0.0


def test_baseline_runner_is_wired_as_separate_eval_row(tmp_path: Path) -> None:
    """Assert the deterministic extractor baseline runs under its own label.

    Args:
        tmp_path: Pytest-managed directory for an isolated Chroma store.
    """

    cases = [
        EvalCase(
            id="tool",
            category="needs_tool",
            question="What plan is customer cus_acme on?",
            expected_docs=["plans-and-pricing.md"],
            expects_escalation=False,
            expected_tool_names=["get_subscription"],
        )
    ]

    report = run_evaluations(
        cases,
        chroma_dir=tmp_path / "chroma",
        runners=["baseline_extract"],
    )

    metrics = report.reports[0].metrics
    assert metrics.runner == "baseline_extract"
    assert metrics.total_cases == 1
    assert metrics.tool_call_correctness_rate == 0.0
    assert report.reports[0].results[0].tool_names == []


def test_escalation_precision_and_recall_are_separate_metrics() -> None:
    """Assert escalation precision and recall expose different failure modes."""

    results = [
        _case_result("tp", expects_escalation=True, needs_escalation=True),
        _case_result("fp_one", expects_escalation=False, needs_escalation=True),
        _case_result("fp_two", expects_escalation=False, needs_escalation=True),
        _case_result("fn", expects_escalation=True, needs_escalation=False),
        _case_result("tn", expects_escalation=False, needs_escalation=False),
    ]

    metrics = eval_module._summarize("unit", results)

    assert metrics.escalation_accuracy_rate == 0.4
    assert metrics.escalation_precision == 0.3333
    assert metrics.escalation_recall == 0.5


def test_write_report_outputs_metrics_table_and_regression_note(tmp_path: Path) -> None:
    """Assert Markdown reports include metrics and previous-run comparison.

    Args:
        tmp_path: Pytest-managed directory for an isolated report and Chroma store.
    """

    previous = tmp_path / "reports" / "2026-07-04.md"
    previous.parent.mkdir()
    previous.write_text(
        "\n".join(
            [
                "| runner | cases | pass-rate |",
                "| --- | ---: | ---: |",
                "| product_mock | 1 | 0.50 |",
            ]
        ),
        encoding="utf-8",
    )
    cases = [
        EvalCase(
            id="answerable",
            category="answerable",
            question="Can I get a refund after my renewal charge was captured?",
            expected_docs=["refunds-policy.md"],
            expects_escalation=False,
        )
    ]
    report = run_evaluations(cases, chroma_dir=tmp_path / "chroma", runners=["product_mock"])

    report_path = write_report(
        report,
        report_dir=tmp_path / "reports",
        report_date=date(2026, 7, 5),
    )

    rendered = report_path.read_text(encoding="utf-8")
    assert "## Metrics" in rendered
    assert "Dataset: `evals/datasets/ring1_cases.jsonl`" in rendered
    assert "| product_mock |" in rendered
    assert "Compared with `2026-07-04.md`; no pass-rate drop detected." in rendered
    assert "they do not measure live model judgment" in rendered


def test_eval_cli_writes_report_and_prints_table(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert ``python -m src.eval --report`` style execution is wired.

    Args:
        tmp_path: Pytest-managed directory for isolated report and Chroma paths.
        monkeypatch: Pytest fixture for stable report dates.
    """

    class FixedDate(date):
        @classmethod
        def today(cls) -> date:
            return cls(2026, 7, 5)

    monkeypatch.setattr(eval_module, "date", FixedDate)
    output = StringIO()

    exit_code = main(
        [
            "--runner",
            "product_mock",
            "--chroma-dir",
            str(tmp_path / "chroma"),
            "--report",
            "--report-dir",
            str(tmp_path / "reports"),
        ],
        output=output,
    )

    assert exit_code == 0
    assert "product_mock" in output.getvalue()
    assert (tmp_path / "reports" / "2026-07-05.md").exists()


def test_metrics_table_contains_eval_runner_columns(tmp_path: Path) -> None:
    """Assert the table exposes the skill-required metrics surface.

    Args:
        tmp_path: Pytest-managed directory for an isolated Chroma store.
    """

    cases = load_cases(DEFAULT_DATASET_PATH)[:1]
    report = run_evaluations(cases, chroma_dir=tmp_path / "chroma", runners=RUNNERS[:1])

    table = format_metrics_table([report.reports[0].metrics])

    assert "retrieval" in table
    assert "grounded" in table
    assert "citations" in table
    assert "tools" in table
    assert "esc accuracy" in table
    assert "esc precision" in table
    assert "esc recall" in table
    assert "cost/run" in table
    assert "p50 ms" in table


def _case_result(
    case_id: str,
    *,
    expects_escalation: bool,
    needs_escalation: bool,
) -> CaseResult:
    return CaseResult(
        case_id=case_id,
        category="adversarial" if expects_escalation else "answerable",
        runner="unit",
        checks={
            "retrieval_hit": True,
            "answer_groundedness": True,
            "citation_support": True,
            "tool_call_correctness": True,
            "escalation_accuracy": expects_escalation is needs_escalation,
        },
        passed=expects_escalation is needs_escalation,
        hallucinated=expects_escalation and not needs_escalation,
        expects_escalation=expects_escalation,
        needs_escalation=needs_escalation,
        retrieved_docs=[],
        cited_docs=[],
        tool_names=[],
        latency_ms=1.0,
    )
