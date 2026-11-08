"""Check paid-answer commands using stand-in calls and temporary files."""

from __future__ import annotations

import importlib
import json
import os
import subprocess
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import deploydesk.offline.eval as evaluation
from prompt_loop.tests._commands import _make

ROOT = Path(__file__).resolve().parents[2]


def test_unconfirmed_answer_prints_estimate_without_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """Print the answer-model estimate and stop before ingestion or any answer call."""

    answer = importlib.import_module("prompt_loop.answer")
    monkeypatch.setattr(answer, "DEFAULT_RESULTS_DIR", tmp_path / "results")
    monkeypatch.setenv("DEPLOYDESK_LLM_MODEL", "test-answer-model")
    monkeypatch.setenv("LIVE_EVAL_INPUT_USD_PER_MTOK", "3")
    monkeypatch.setenv("LIVE_EVAL_OUTPUT_USD_PER_MTOK", "15")
    run = Mock(side_effect=AssertionError("must not call a model"))
    monkeypatch.setattr(answer, "run_adjudication", run)
    assert answer.main(["--set", "fresh_adjudication", "--repeat", "3"]) == 0
    output = capsys.readouterr().out
    assert "Estimated answer cost: $1.4635" in output
    assert "4669 input and 873 output tokens per answer" in output
    assert "18 questions x 3 repeats" in output
    assert "test-answer-model" in output
    assert "CONFIRM=1" in output
    run.assert_not_called()
    assert not (tmp_path / "results").exists()


@pytest.fixture
def answer_runtime(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Use real saved-answer records and stand-in eval calls with no index or client."""

    from deploydesk.prompting import prompt_version
    from deploydesk.schema import SavedAnswer

    answer = importlib.import_module("prompt_loop.answer")
    for name, value in {"DEPLOYDESK_LLM_MODEL": "test-answer-model",
                        "LIVE_EVAL_INPUT_USD_PER_MTOK": "3",
                        "LIVE_EVAL_OUTPUT_USD_PER_MTOK": "15"}.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(answer, "DEFAULT_RESULTS_DIR", tmp_path / "results")
    monkeypatch.setattr(answer, "PROJECT_ROOT", tmp_path)
    source = tmp_path / "evals/datasets/questions.jsonl"
    source.parent.mkdir(parents=True)
    rows = [{"id": f"fresh_{i}", "defect_class": "policy", "question": f"Question {i}?"}
            for i in range(2)]
    source.write_text("".join(json.dumps(row) + "\n" for row in rows))
    fixture = Path(__file__).parent / "fixtures/saved_answer_2026_09_20.jsonl"
    saved = SavedAnswer.model_validate_json(fixture.read_text())
    results = [saved.model_copy(update={"case_id": row["id"], "question": row["question"],
                                       "prompt_version": prompt_version()}) for row in rows]
    run = Mock(return_value=SimpleNamespace(results=results))
    monkeypatch.setattr(answer, "run_adjudication", run)
    return SimpleNamespace(module=answer, source=source, run=run, results=results,
                           argv=["--set", source.stem, "--repeat", "3", "--confirm", "1"])


def test_confirmed_repeats_save_every_answer_without_replacing_files(answer_runtime: SimpleNamespace) -> None:
    """Keep all three answers per question in one run file, preserving earlier runs."""

    runtime = answer_runtime
    assert runtime.module.main(runtime.argv) == 0
    assert runtime.run.call_count == 3
    paths = list(runtime.module.DEFAULT_RESULTS_DIR.glob("*.jsonl"))
    assert len(paths) == 1
    for path in paths:
        assert path.name.endswith("-questions-answers.jsonl")
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        assert len(rows) == 6
        assert Counter(row["case_id"] for row in rows) == {"fresh_0": 3, "fresh_1": 3}
        assert all(len(row["prompt_version"]) == 12 and row["source"] == "eval" for row in rows)
    assert [call.kwargs["load_corpus_before_run"] for call in runtime.run.call_args_list] == [True, False, False]
    before = {path: path.read_bytes() for path in paths}
    assert runtime.module.main(runtime.argv) == 0
    assert len(list(runtime.module.DEFAULT_RESULTS_DIR.glob("*.jsonl"))) == 2
    assert all(path.read_bytes() == content for path, content in before.items())


def test_answer_collision_refuses_before_model(
    answer_runtime: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An identical timestamp refuses replacement before any second answer call."""

    runtime = answer_runtime
    clock = Mock()
    clock.now.return_value = datetime(2026, 10, 20, tzinfo=UTC)
    monkeypatch.setattr(runtime.module, "datetime", clock)
    assert runtime.module.main(runtime.argv) == 0
    runtime.run.reset_mock()
    before = {path: path.read_bytes() for path in runtime.module.DEFAULT_RESULTS_DIR.iterdir()}
    with pytest.raises(FileExistsError):
        runtime.module.main(runtime.argv)
    runtime.run.assert_not_called()
    assert all(path.read_bytes() == content for path, content in before.items())


def test_answer_interruption_keeps_completed_records(
    answer_runtime: SimpleNamespace, capsys: pytest.CaptureFixture[str],
) -> None:
    """Save answers already paid for and stop remaining repeats after a failure."""

    from deploydesk.offline.eval import IncompleteEvalError

    runtime = answer_runtime
    runtime.run.side_effect = IncompleteEvalError(runtime.results[:1], "TimeoutError")
    assert runtime.module.main(runtime.argv) == 1
    path, = runtime.module.DEFAULT_RESULTS_DIR.glob("*.jsonl")
    assert json.loads(path.read_text())["case_id"] == "fresh_0"
    assert "Incomplete results:" in capsys.readouterr().out
    assert runtime.run.call_count == 1


@pytest.mark.parametrize("repeat", ["0", "-1", "bad"])
def test_answer_invalid_repeat_refuses_before_model(answer_runtime: SimpleNamespace, repeat: str) -> None:
    """Stop invalid repeat counts before any question receives an answer."""

    runtime = answer_runtime
    with pytest.raises(SystemExit) as exc:
        runtime.module.main(["--set", runtime.source.stem, "--repeat", repeat, "--confirm", "1"])
    assert exc.value.code == 2
    runtime.run.assert_not_called()


def test_make_unconfirmed_answer_prints_estimate_with_no_client(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    """Exercise the real Make target without confirmation, keys, or a model call."""

    root = Path(__file__).resolve().parents[2]
    # why: Empty key values override any local .env; accidental client construction must fail this test.
    environment = dict(os.environ, PYTHONPATH=f"{root / 'src'}{os.pathsep}{root}",
                       DEPLOYDESK_LLM_MODEL="test-answer-model", LIVE_EVAL_INPUT_USD_PER_MTOK="3",
                       LIVE_EVAL_OUTPUT_USD_PER_MTOK="15", LLM_API_KEY="", ANTHROPIC_API_KEY="",
                       REVIEWER_MODEL="", CONFIRM="1")
    result = subprocess.run(
        ["make", "--no-print-directory", "-f", str(root / "Makefile"), "loop-answer",
         f"PYTHON={sys.executable}", "SET=fresh_adjudication",
         "REPEAT=3", "CONFIRM="], cwd=root, env=environment, capture_output=True, text=True,
        check=False, timeout=30,
    )
    assert result.returncode == 0
    assert "Estimated answer cost: $1.4635 for 18 questions x 3 repeats" in result.stdout
    assert "No answers requested." in result.stdout
    assert "Traceback" not in result.stderr
    assert "Error" not in result.stderr
    assert not list(tmp_path.rglob("*.jsonl"))
    # why: Keep the exact command output available for the human's requested handoff.
    with capsys.disabled():
        print(result.stdout, end="")
        print(f"Exit code: {result.returncode}")


def test_answer_review_refuses_even_with_confirmation(
    answer_runtime: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """A configured answer-review model stops confirmed work before any estimate or answer call."""

    monkeypatch.setenv("REVIEWER_MODEL", "test-review-model")
    assert answer_runtime.module.main(answer_runtime.argv) == 1
    assert "Answer review is on" in capsys.readouterr().out
    answer_runtime.run.assert_not_called()
    assert not answer_runtime.module.DEFAULT_RESULTS_DIR.exists()


@pytest.mark.parametrize("failure", [ValueError("LLM_API_KEY is required"), RuntimeError("private details")])
def test_answer_preparation_error_removes_empty_file(
    answer_runtime: SimpleNamespace, capsys: pytest.CaptureFixture[str], failure: Exception,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Remove an empty failed run; preserve setup exceptions and explain missing settings."""

    answer_runtime.run.side_effect = failure
    if isinstance(failure, RuntimeError):
        with pytest.raises(RuntimeError, match="private details") as raised:
            answer_runtime.module.main(answer_runtime.argv)
        assert raised.value is failure
        record = next(record for record in caplog.records if record.message == "loop_answer_failed")
        assert record.error_type == "RuntimeError"
    else:
        assert answer_runtime.module.main(answer_runtime.argv) == 1
    assert not list(answer_runtime.module.DEFAULT_RESULTS_DIR.glob("*.jsonl"))
    output = capsys.readouterr().out
    assert "private details" not in output
    if isinstance(failure, ValueError):
        assert "LLM_API_KEY" in output
        assert "Run make loop-check to see every missing setting." in output


def test_answer_first_question_failure_removes_empty_file(answer_runtime: SimpleNamespace) -> None:
    """An interruption without completed answers leaves no newest result file."""

    from deploydesk.offline.eval import IncompleteEvalError

    answer_runtime.run.side_effect = IncompleteEvalError([], "TimeoutError")
    assert answer_runtime.module.main(answer_runtime.argv) == 1
    assert not list(answer_runtime.module.DEFAULT_RESULTS_DIR.glob("*.jsonl"))


def test_answer_later_repeat_failure_keeps_all_completed_answers(answer_runtime: SimpleNamespace) -> None:
    """Keep the first repeat and the completed part of the second repeat together."""

    from deploydesk.offline.eval import IncompleteEvalError

    runtime = answer_runtime
    runtime.run.side_effect = [SimpleNamespace(results=runtime.results),
                               IncompleteEvalError(runtime.results[:1], "TimeoutError")]
    assert runtime.module.main(runtime.argv) == 1
    path, = runtime.module.DEFAULT_RESULTS_DIR.glob("*.jsonl")
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    assert Counter(row["case_id"] for row in rows) == {"fresh_0": 2, "fresh_1": 1}
    assert runtime.run.call_count == 2


@pytest.mark.parametrize("name", ["../fresh_adjudication", "fresh_adjudication.jsonl", "/tmp/questions", ""])
def test_answer_refuses_paths_and_extensions(
    answer_runtime: SimpleNamespace, capsys: pytest.CaptureFixture[str], name: str,
) -> None:
    """Only a set name can select a question set under the repository's data folder."""

    runtime = answer_runtime
    assert runtime.module.main(["--set", name, "--repeat", "3", "--confirm", "1"]) == 1
    assert "without a folder or extension" in capsys.readouterr().out
    runtime.run.assert_not_called()


def test_answer_invalid_question_set_refuses_without_calling_model(
    answer_runtime: SimpleNamespace, capsys: pytest.CaptureFixture[str],
) -> None:
    """A malformed question set explains its failure before any answer call."""

    answer_runtime.source.write_text("not JSON")
    assert answer_runtime.module.main(answer_runtime.argv) == 1
    assert "Cannot read question set:" in capsys.readouterr().out
    answer_runtime.run.assert_not_called()


@pytest.mark.parametrize("setting", ["LIVE_EVAL_INPUT_USD_PER_MTOK", "LIVE_EVAL_OUTPUT_USD_PER_MTOK"])
def test_make_answer_blank_prices_explains_loop_check(
    capsys: pytest.CaptureFixture[str], setting: str,
) -> None:
    """A blank answer price prints one useful line rather than a traceback."""

    result = _make("loop-answer", "SET=fresh_adjudication", f"{setting}=")
    assert result.returncode != 0
    assert len(result.stdout.splitlines()) == 1
    assert setting in result.stdout
    assert "Run make loop-check to see every missing setting." in result.stdout
    assert "Traceback" not in result.stderr
    with capsys.disabled():
        print(f"{setting} blank:\n{result.stdout}", end="")


def test_make_answer_unknown_set_names_file_and_fix(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """An unknown set points to the missing file and how to restore its file."""

    result = _make("loop-answer", "SET=no_such_set")
    assert result.returncode != 0
    assert len(result.stdout.splitlines()) == 1
    assert "evals/datasets/no_such_set.jsonl" in result.stdout
    assert "check SET and restore the question file from Git." in result.stdout
    assert "Traceback" not in result.stderr
    with capsys.disabled():
        print(f"Unknown set:\n{result.stdout}", end="")


def test_make_answer_reviewer_setting_refuses_before_estimate(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Answer review must be off before the loop estimates or requests any answers."""

    result = _make("loop-answer", "SET=fresh_adjudication", "REVIEWER_MODEL=test-review-model")
    assert result.returncode != 0
    assert len(result.stdout.splitlines()) == 1
    assert "Answer review is on" in result.stdout
    assert "prompt loop measures answers with it off" in result.stdout
    assert "blank REVIEWER_MODEL in .env" in result.stdout
    assert "Estimated" not in result.stdout
    assert "Traceback" not in result.stderr
    with capsys.disabled():
        print(f"Answer review on:\n{result.stdout}", end="")


@pytest.mark.parametrize("selection", [[], ["--set", "fresh_adjudication"]])
def test_answer_named_set_resolves_under_datasets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    selection: list[str],
) -> None:
    """A question-set name resolves to its JSONL file without copying a path."""

    answer = importlib.import_module("prompt_loop.answer")
    monkeypatch.setattr(answer, "PROJECT_ROOT", tmp_path)
    directory = tmp_path / "evals/datasets"
    directory.mkdir(parents=True)
    (directory / "fresh_adjudication.jsonl").write_text('{"id":"set_1","question":"Why?","defect_class":"policy"}\n')
    monkeypatch.setenv("DEPLOYDESK_LLM_MODEL", "test-answer-model")
    monkeypatch.setenv("LIVE_EVAL_INPUT_USD_PER_MTOK", "3")
    monkeypatch.setenv("LIVE_EVAL_OUTPUT_USD_PER_MTOK", "15")
    assert answer.main([*selection, "--repeat", "3"]) == 0
    assert "1 questions x 3 repeats" in capsys.readouterr().out


def test_answer_missing_key_leaves_no_empty_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """A missing answer key setting stops before index work and leaves no result file."""

    answer = importlib.import_module("prompt_loop.answer")
    monkeypatch.setattr(answer, "DEFAULT_RESULTS_DIR", tmp_path / "results")
    question_set = "fresh_adjudication"
    monkeypatch.setenv("EMBEDDINGS", "local")
    monkeypatch.setenv("DEPLOYDESK_LLM_MODEL", "test-answer-model")
    monkeypatch.setenv("LIVE_EVAL_INPUT_USD_PER_MTOK", "3")
    monkeypatch.setenv("LIVE_EVAL_OUTPUT_USD_PER_MTOK", "15")
    ingest = Mock(side_effect=AssertionError("must not ingest"))
    client = Mock(side_effect=AssertionError("must not build a client"))
    monkeypatch.setattr(evaluation, "ingest_corpus", ingest)
    monkeypatch.setattr(evaluation, "build_llm_client", client)
    try:
        status = answer.main(["--set", question_set, "--repeat", "3", "--confirm", "1"])
    finally:
        assert not list((tmp_path / "results").glob("*.jsonl"))
    assert status == 1
    assert "LLM_API_KEY" in capsys.readouterr().out
    ingest.assert_not_called()
    client.assert_not_called()


def test_answer_writer_leaves_advice_to_main(answer_runtime, capsys) -> None:
    """The reusable writer returns a configuration error without standalone command advice."""
    runtime = answer_runtime
    runtime.run.side_effect = ValueError("A required setting is missing")
    path = runtime.module.DEFAULT_RESULTS_DIR / "retest-answers.jsonl"
    path.parent.mkdir()
    runtime.module.write_answers([], dataset_path=runtime.source, repeats=3, path=path)
    assert capsys.readouterr().out == ""


def test_answer_missing_question_set_refuses_before_estimate(answer_runtime, capsys) -> None:
    """Name a missing question set and stop before requesting answers or creating a result file."""
    runtime = answer_runtime
    runtime.source.unlink()
    assert runtime.module.main(runtime.argv) == 1
    assert capsys.readouterr().out == (
        "Question set not found: evals/datasets/questions.jsonl; "
        "check SET and restore the question file from Git.\n"
    )
    runtime.run.assert_not_called()
    assert not runtime.module.DEFAULT_RESULTS_DIR.exists()


def test_answer_invalid_estimate_setting_refuses_before_work(answer_runtime, monkeypatch, capsys) -> None:
    """A price error names the missing setting before an estimate, model call or result write."""
    runtime = answer_runtime
    monkeypatch.setattr(runtime.module, "configured_live_eval_input_cost_per_mtok",
                        Mock(side_effect=ValueError("Input price is missing")))
    assert runtime.module.main(runtime.argv) == 1
    assert capsys.readouterr().out == "Input price is missing. Run make loop-check to see every missing setting.\n"
    runtime.run.assert_not_called()
    assert not runtime.module.DEFAULT_RESULTS_DIR.exists()
