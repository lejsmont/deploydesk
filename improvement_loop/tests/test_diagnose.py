"""Tests for offline classification of saved eval and judge records."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from io import StringIO
from pathlib import Path
from typing import get_args

import pytest

import improvement_loop.diagnose as diagnose_module
from deploydesk.llm import AnthropicLLMClient
from deploydesk.schema import JudgeCaseResult, load_case_id_records, load_case_results
from improvement_loop.schema import DiagnosisClass, DiagnosisRecord

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "diagnose"
RESULTS_FIXTURE = FIXTURES_DIR / "six-class-results.jsonl"
JUDGE_FIXTURE = FIXTURES_DIR / "six-class-judge.jsonl"
ESCALATION_COLLISION_RESULTS = FIXTURES_DIR / "escalation-over-unsupported-results.jsonl"
ESCALATION_COLLISION_JUDGE = FIXTURES_DIR / "escalation-over-unsupported-judge.jsonl"


def test_diagnose_cases_classifies_one_fixture_case_for_each_failure_class() -> None:
    """Assert saved signals select all six fixed diagnosis classes.

    The fixture has one case for every class so a new priority rule cannot hide
    a class behind the one that happens to be tested first.
    """

    diagnoses = diagnose_module.diagnose_cases(
        load_case_results(RESULTS_FIXTURE),
        load_case_id_records(JUDGE_FIXTURE, JudgeCaseResult, label="judge result"),
        source_results_path=RESULTS_FIXTURE,
        source_judge_path=JUDGE_FIXTURE,
    )

    assert [(diagnosis.case_id, diagnosis.diagnosis_class) for diagnosis in diagnoses] == [
        ("diagnosis-missing-retrieval", "missing_retrieval"),
        ("diagnosis-wrong-tool", "wrong_tool"),
        ("diagnosis-tool-failure", "tool_failure_mishandled"),
        ("diagnosis-weak-prompt", "weak_prompt"),
        ("diagnosis-unsupported-answer", "unsupported_answer"),
        ("diagnosis-escalation-error", "escalation_error"),
    ]
    escalation_diagnosis = diagnoses[-1]
    assert escalation_diagnosis.escalation_direction == "over"
    assert escalation_diagnosis.escalation_reason is None
    assert escalation_diagnosis.evidence_fields == ["judge.escalation_direction"]


def test_recommended_change_kinds_cover_every_diagnosis_class() -> None:
    """Assert a new diagnosis class cannot lack a reviewed proposal direction."""

    assert set(diagnose_module.RECOMMENDED_CHANGE_KINDS) == set(get_args(DiagnosisClass))


def test_diagnose_cases_prioritises_judge_escalation_over_unsupported_answer() -> None:
    """Assert a judge escalation direction survives an answer-quality collision."""

    diagnosis = diagnose_module.diagnose_cases(
        load_case_results(ESCALATION_COLLISION_RESULTS),
        load_case_id_records(
            ESCALATION_COLLISION_JUDGE,
            JudgeCaseResult,
            label="judge result",
        ),
        source_results_path=ESCALATION_COLLISION_RESULTS,
        source_judge_path=ESCALATION_COLLISION_JUDGE,
    )[0]

    assert diagnosis.diagnosis_class == "escalation_error"
    assert diagnosis.escalation_direction == "over"
    assert diagnosis.evidence_fields == ["judge.escalation_direction"]


def test_diagnose_cases_assigns_a_new_lifecycle_id_for_later_saved_runs() -> None:
    """Assert the same case and class can begin another lifecycle on a later run."""

    results = load_case_results(RESULTS_FIXTURE)
    judges = load_case_id_records(JUDGE_FIXTURE, JudgeCaseResult, label="judge result")

    first_run = diagnose_module.diagnose_cases(
        results,
        judges,
        source_results_path=FIXTURES_DIR / "first-live.jsonl",
        source_judge_path=FIXTURES_DIR / "first-judge.jsonl",
    )
    later_run = diagnose_module.diagnose_cases(
        results,
        judges,
        source_results_path=FIXTURES_DIR / "later-live.jsonl",
        source_judge_path=FIXTURES_DIR / "later-judge.jsonl",
    )

    assert first_run[0].id != later_run[0].id
    assert first_run[0].case_id == later_run[0].case_id
    assert first_run[0].diagnosis_class == later_run[0].diagnosis_class


def test_diagnose_imports_no_answer_graph() -> None:
    """Assert offline diagnosis does not load the answer graph."""

    environment = {**os.environ, "PYTHONPATH": str(PROJECT_ROOT / "src")}
    command = "import sys; import improvement_loop.diagnose; assert 'deploydesk.answer' not in sys.modules"

    completed = subprocess.run(
        [sys.executable, "-c", command],
        cwd=PROJECT_ROOT,
        env=environment,
        check=False,
        capture_output=True,
        text=True,
    )

    assert completed.returncode == 0, completed.stderr


def test_diagnose_cases_do_not_call_a_model_spy(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert recorded-signal diagnosis finishes without calling the model client.

    Args:
        monkeypatch: Fixture that makes any model call fail the test.
    """

    def fail_model_call(*_: object, **__: object) -> str:
        """Stop the test if offline diagnosis tries to call a model.

        Args:
            *_: Positional values supplied by a model caller.
            **__: Keyword values supplied by a model caller.

        Raises:
            AssertionError: Always, because diagnosis must not call a model.
        """

        raise AssertionError("Diagnose must not call a model")

    monkeypatch.setattr(AnthropicLLMClient, "generate", fail_model_call)

    assert diagnose_module.diagnose_cases(
        load_case_results(RESULTS_FIXTURE),
        load_case_id_records(JUDGE_FIXTURE, JudgeCaseResult, label="judge result"),
        source_results_path=RESULTS_FIXTURE,
        source_judge_path=JUDGE_FIXTURE,
    )


def test_diagnose_command_writes_json_and_derived_markdown(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert the command saves only its classification records and derived view.

    Args:
        tmp_path: Pytest-managed directory holding copied source evidence.
        monkeypatch: Fixture that redirects the approved saved-results directory.
    """

    results_dir = tmp_path / "evals" / "results"
    results_dir.mkdir(parents=True)
    results_path = results_dir / "live.jsonl"
    judge_path = results_dir / "judge.jsonl"
    results_path.write_text(RESULTS_FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    judge_path.write_text(JUDGE_FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    output = StringIO()

    monkeypatch.setattr(diagnose_module, "DEFAULT_RESULTS_DIR", results_dir)
    exit_code = diagnose_module.main(
        ["--results", str(results_path), "--judge", str(judge_path), "--report"],
        output=output,
    )

    diagnosis_path = results_dir / "live-diagnosis.jsonl"
    report_path = results_dir / "live-diagnosis.md"
    assert exit_code == 0
    assert diagnosis_path.exists()
    assert report_path.read_text(encoding="utf-8") == diagnose_module.render_diagnosis_report(
        load_case_id_records(diagnosis_path, DiagnosisRecord, label="diagnosis")
    )
    assert f"Diagnosis: {diagnosis_path}" in output.getvalue()


def _saved_diagnose_inputs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path, Path]:
    """Copy saved evidence into the results directory used by command tests."""

    results_dir = tmp_path / "evals" / "results"
    results_dir.mkdir(parents=True)
    results_path = results_dir / "live.jsonl"
    judge_path = results_dir / "judge.jsonl"
    results_path.write_bytes(RESULTS_FIXTURE.read_bytes())
    judge_path.write_bytes(JUDGE_FIXTURE.read_bytes())
    monkeypatch.setattr(diagnose_module, "DEFAULT_RESULTS_DIR", results_dir)
    return results_dir, results_path, judge_path


def test_diagnose_report_collision_leaves_no_diagnosis_and_retry_writes_both(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An existing report leaves the diagnosis path free for a retry."""

    results_dir, results_path, judge_path = _saved_diagnose_inputs(tmp_path, monkeypatch)
    diagnosis_path = results_dir / "live-diagnosis.jsonl"
    report_path = results_dir / "live-diagnosis.md"
    report_path.write_text("Earlier report\n", encoding="utf-8")
    command = ["--results", str(results_path), "--judge", str(judge_path), "--report"]

    with pytest.raises(ValueError, match="diagnosis report already exists"):
        diagnose_module.main(command, output=StringIO())

    assert not diagnosis_path.exists()
    assert report_path.read_text(encoding="utf-8") == "Earlier report\n"

    report_path.rename(results_dir / "moved-report.md")
    assert diagnose_module.main(command, output=StringIO()) == 0
    assert diagnosis_path.exists()
    assert report_path.read_text(encoding="utf-8") == diagnose_module.render_diagnosis_report(
        load_case_id_records(diagnosis_path, DiagnosisRecord, label="diagnosis")
    )


def test_diagnose_existing_diagnosis_is_refused_without_writing_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An existing diagnosis remains untouched and no report is written."""

    results_dir, results_path, judge_path = _saved_diagnose_inputs(tmp_path, monkeypatch)
    diagnosis_path = results_dir / "live-diagnosis.jsonl"
    report_path = results_dir / "live-diagnosis.md"
    diagnosis_path.write_text("Earlier diagnosis\n", encoding="utf-8")

    with pytest.raises(ValueError, match="diagnosis file already exists"):
        diagnose_module.main(
            ["--results", str(results_path), "--judge", str(judge_path), "--report"],
            output=StringIO(),
        )

    assert diagnosis_path.read_text(encoding="utf-8") == "Earlier diagnosis\n"
    assert not report_path.exists()


def test_diagnose_command_requires_a_runner_for_multi_runner_results(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert an ordinary multi-runner eval dump asks for an explicit runner.

    Args:
        tmp_path: Pytest-managed saved-results directory.
        monkeypatch: Fixture that redirects the approved saved-results directory.
    """

    results_dir = tmp_path / "evals" / "results"
    results_dir.mkdir(parents=True)
    results_path = results_dir / "multi-runner.jsonl"
    judge_path = results_dir / "judge.jsonl"
    first_result = json.loads(RESULTS_FIXTURE.read_text(encoding="utf-8").splitlines()[0])
    second_result = {**first_result, "runner": "baseline_extract"}
    results_path.write_text(
        "\n".join((json.dumps(first_result), json.dumps(second_result))) + "\n",
        encoding="utf-8",
    )
    judge_path.write_text(JUDGE_FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(diagnose_module, "DEFAULT_RESULTS_DIR", results_dir)

    with pytest.raises(ValueError, match="multiple runners.*--runner"):
        diagnose_module.main(["--results", str(results_path), "--judge", str(judge_path)])


@pytest.mark.parametrize("unsafe_directory", ("src", "evals/datasets"))
def test_diagnose_command_refuses_output_outside_saved_results(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    unsafe_directory: str,
) -> None:
    """Assert diagnosis output cannot alter code or frozen labels.

    Args:
        tmp_path: Pytest-managed workspace holding saved source evidence.
        monkeypatch: Fixture that redirects the approved saved-results directory.
        unsafe_directory: Repository-like directory that must remain unwritten.
    """

    results_dir = tmp_path / "evals" / "results"
    results_dir.mkdir(parents=True)
    results_path = results_dir / "live.jsonl"
    judge_path = results_dir / "judge.jsonl"
    results_path.write_text(RESULTS_FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    judge_path.write_text(JUDGE_FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    unsafe_path = tmp_path / unsafe_directory / "diagnosis.jsonl"
    monkeypatch.setattr(diagnose_module, "DEFAULT_RESULTS_DIR", results_dir)

    with pytest.raises(ValueError, match="written only"):
        diagnose_module.main(
            [
                "--results",
                str(results_path),
                "--judge",
                str(judge_path),
                "--diagnosis-json",
                str(unsafe_path),
            ]
        )

    assert not unsafe_path.exists()


def test_diagnose_rejects_mismatched_judge_case_ids() -> None:
    """Assert a missing judge record stops classification instead of guessing.

    Args:
        None.
    """

    results = load_case_results(RESULTS_FIXTURE)
    judge_results = load_case_id_records(JUDGE_FIXTURE, JudgeCaseResult, label="judge result")[:-1]

    with pytest.raises(ValueError, match="missing judge cases"):
        diagnose_module.diagnose_cases(
            results,
            judge_results,
            source_results_path=RESULTS_FIXTURE,
            source_judge_path=JUDGE_FIXTURE,
        )


def test_diagnose_skips_a_case_whose_checks_and_judge_verdicts_pass() -> None:
    """A passing saved case produces no diagnosis row."""

    result = load_case_results(RESULTS_FIXTURE)[0]
    result = result.model_copy(
        update={"checks": dict.fromkeys(result.checks, True), "passed": True}
    )
    judge = load_case_id_records(JUDGE_FIXTURE, JudgeCaseResult, label="judge result")[0]

    assert diagnose_module._diagnose_case(
        result,
        judge,
        source_results_path=RESULTS_FIXTURE,
        source_judge_path=JUDGE_FIXTURE,
    ) is None
    assert diagnose_module.diagnose_cases(
        [result],
        [judge],
        source_results_path=RESULTS_FIXTURE,
        source_judge_path=JUDGE_FIXTURE,
    ) == []


def test_diagnose_code_graded_escalation_error_keeps_its_trace_reason() -> None:
    """A code-graded escalation failure names its two saved evidence fields."""

    result = load_case_results(RESULTS_FIXTURE)[-1]
    result = result.model_copy(
        update={
            "escalation_error": "missed",
            "trace": result.trace.model_copy(update={"escalation_reason": "model_chosen"}),
        }
    )
    judge = load_case_id_records(JUDGE_FIXTURE, JudgeCaseResult, label="judge result")[-1]

    diagnosis = diagnose_module._diagnose_case(
        result,
        judge,
        source_results_path=RESULTS_FIXTURE,
        source_judge_path=JUDGE_FIXTURE,
    )

    assert diagnosis is not None
    assert diagnosis.diagnosis_class == "escalation_error"
    assert diagnosis.escalation_direction == "missed"
    assert diagnosis.evidence_fields == ["escalation_error", "trace.escalation_reason"]
    assert diagnosis.escalation_reason == "model_chosen"


def test_diagnose_tool_unsupported_verdict_names_tool_evidence() -> None:
    """An unsupported tool verdict names the tool field in the diagnosis."""

    result = load_case_results(RESULTS_FIXTURE)[3]
    judge = load_case_id_records(JUDGE_FIXTURE, JudgeCaseResult, label="judge result")[3]
    judge = judge.model_copy(update={"tool_supports_answer": "unsupported"})

    diagnosis = diagnose_module._diagnose_case(
        result,
        judge,
        source_results_path=RESULTS_FIXTURE,
        source_judge_path=JUDGE_FIXTURE,
    )

    assert diagnosis is not None
    assert diagnosis.diagnosis_class == "unsupported_answer"
    assert diagnosis.evidence_fields == ["tool_supports_answer"]


def test_diagnose_refuses_an_extra_judge_case() -> None:
    """The judge file cannot add a case absent from the eval result file."""

    result = load_case_results(RESULTS_FIXTURE)[0]
    judge = load_case_id_records(JUDGE_FIXTURE, JudgeCaseResult, label="judge result")[0]
    with pytest.raises(ValueError, match="extra judge cases: another-case"):
        diagnose_module.diagnose_cases(
            [result],
            [judge, judge.model_copy(update={"case_id": "another-case"})],
            source_results_path=RESULTS_FIXTURE,
            source_judge_path=JUDGE_FIXTURE,
        )


def test_diagnose_refuses_a_judge_runner_that_differs_from_the_result() -> None:
    """A matching case id from another runner is not evidence for this run."""

    result = load_case_results(RESULTS_FIXTURE)[0]
    judge = load_case_id_records(JUDGE_FIXTURE, JudgeCaseResult, label="judge result")[0]
    with pytest.raises(ValueError, match="runner does not match"):
        diagnose_module.diagnose_cases(
            [result],
            [judge.model_copy(update={"source_runner": "baseline_extract"})],
            source_results_path=RESULTS_FIXTURE,
            source_judge_path=JUDGE_FIXTURE,
        )


def test_diagnose_refuses_an_empty_result_file() -> None:
    """No runner can be selected from an empty saved result file."""

    with pytest.raises(ValueError, match="results file is empty"):
        diagnose_module._select_results_runner([], runner=None, results_path=RESULTS_FIXTURE)


def test_diagnose_refuses_a_runner_absent_from_the_result_file() -> None:
    """An explicit runner must appear in the selected eval file."""

    with pytest.raises(ValueError, match="no runner named baseline_extract"):
        diagnose_module._select_results_runner(
            load_case_results(RESULTS_FIXTURE),
            runner="baseline_extract",
            results_path=RESULTS_FIXTURE,
        )
