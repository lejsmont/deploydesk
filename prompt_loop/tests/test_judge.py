"""Check saved-answer judging with stand-in replies and temporary files."""

from __future__ import annotations

import hashlib
import importlib
import json
import os
import shlex
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from deploydesk.config import LLMSettings
from deploydesk.llm import LLMUsage
from deploydesk.offline.judge import JudgeConfiguration
from deploydesk.offline.review_sheet import load_review_decisions
from deploydesk.offline.review_sheet import main as review_main
from deploydesk.schema import SavedAnswer
from prompt_loop.tests._commands import _make

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = Path(__file__).parent / "fixtures/saved_answer_2026_09_20.jsonl"


class StandInJudge:
    """Return queued JSON replies and retain each rendered prompt for inspection."""

    def __init__(self, decisions: list[bool | Exception]) -> None:
        self.decisions = iter(decisions)
        self.prompts: list[str] = []
        self.usage = LLMUsage()

    def generate(self, prompt: str) -> str:
        """Copy the opaque id from the prompt into one queued verdict."""
        self.prompts.append(prompt)
        opaque_id = prompt.split("\ncase_id: ")[1].split("\n")[0]
        decision = next(self.decisions)
        if isinstance(decision, Exception):
            raise decision
        return json.dumps({"case_id": opaque_id, "needs_escalation": decision,
                           "retrieved_text_supports_answer": "unsupported",
                           "tool_supports_answer": "supported", "reason": "Saved evidence conflicts."})


@pytest.fixture
def runtime(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Prepare two saved answers and a judge client that cannot reach a provider."""
    module = importlib.import_module("prompt_loop.judge")
    monkeypatch.setattr(module, "DEFAULT_RESULTS_DIR", tmp_path)
    saved = SavedAnswer.model_validate_json(FIXTURE.read_text())
    first = saved.model_copy(deep=True)
    first.answer.needs_escalation = False
    second = saved.model_copy(deep=True)
    second.case_id = "another_saved_question"
    second.answer.needs_escalation = True
    path = tmp_path / "2026-10-20T010000.000000Z-working-answers.jsonl"
    path.write_text(first.model_dump_json() + "\n" + second.model_dump_json() + "\n")
    configuration = JudgeConfiguration(
        settings=LLMSettings(provider="anthropic", model="test-judge", api_key="stand-in",
                             base_url=None, max_output_tokens=1024, extra_params={}),
        input_usd_per_mtok=5, output_usd_per_mtok=25,
    )
    monkeypatch.setattr(module, "judge_configuration", lambda: configuration)
    client = StandInJudge([True, False])
    factory = Mock(return_value=client)
    monkeypatch.setattr(module, "build_llm_client", factory)
    return SimpleNamespace(module=module, path=path, client=client, factory=factory, saved=first)


def _judge_rows(runtime: SimpleNamespace) -> list[dict]:
    """Read the newest judge file through the helper used by later loop steps."""
    return [json.loads(line) for line in runtime.module.newest_judge_file(runtime.path.parent).read_text().splitlines()]


def test_saved_handoffs_keep_real_ids_and_support_verdicts(runtime: SimpleNamespace) -> None:
    """Compare the judge with DeployDesk, preserving ids only in saved verdicts."""
    assert runtime.module.main(["--confirm", "1"]) == 0
    rows = _judge_rows(runtime)
    assert [row["case_id"] for row in rows] == [runtime.saved.case_id, "another_saved_question"]
    assert [row["escalation_direction"] for row in rows] == ["missed", "over"]
    assert all(row["checks"]["escalation_direction"] is False for row in rows)
    assert all(row["retrieved_text_supports_answer"] == "unsupported" for row in rows)
    assert all(row["tool_supports_answer"] == "supported" for row in rows)
    assert all(row["artifact_sha256"] == hashlib.sha256(runtime.path.read_bytes()).hexdigest() for row in rows)


def test_saved_prompt_contains_no_question_set_id(runtime: SimpleNamespace) -> None:
    """Read every question-set id by the literal-id check's rule and inspect both prompts."""
    ids = {row["id"] for path in (ROOT / "evals/datasets").glob("*.jsonl")
           for line in path.read_text().splitlines() if line.strip()
           for row in [json.loads(line)] if isinstance(row.get("id"), str) and len(row["id"]) >= 4}
    assert runtime.saved.case_id in ids
    assert runtime.module.main(["--confirm", "1"]) == 0
    assert len(runtime.client.prompts) == 2
    assert not any(case_id in prompt for case_id in ids for prompt in runtime.client.prompts)


def test_saved_evidence_survives_changed_fixtures(
    runtime: SimpleNamespace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Change a fixture after saving; the judge still sees saved look-ups and passages."""
    import deploydesk.offline.judge as shared

    call = runtime.saved.trace.tool_calls[0]
    fixtures = tmp_path / "fixtures"
    fixtures.mkdir()
    (fixtures / "subscriptions.json").write_text(json.dumps([call.args | {"account_note": "CHANGED_TODAY"}]))
    monkeypatch.setattr(shared, "DEFAULT_FIXTURES_DIR", fixtures)
    original = shared.resolve_tool_evidence
    monkeypatch.setattr(shared, "resolve_tool_evidence",
                        lambda calls, **kwargs: original(calls, fixtures_dir=fixtures))
    assert runtime.module.main(["--confirm", "1"]) == 0
    prompt = runtime.client.prompts[0]
    assert "CHANGED_TODAY" not in prompt
    assert runtime.saved.tool_evidence[0]["data"]["account_note"] in prompt
    for step in runtime.saved.trace.retrieval_steps:
        for hit in step.hits:
            if hit.chunk_id in runtime.saved.trace.retrieved_chunk_ids:
                assert hit.text in prompt


def test_two_runs_keep_both_files_and_select_newer_name(
    runtime: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Select by timestamp name even when an older answer has a newer filesystem time."""
    older = runtime.path.with_name("2026-10-19T010000.000000Z-working-answers.jsonl")
    older.write_text("not JSON")
    clock = Mock()
    clock.now.side_effect = [datetime(2026, 10, 20, 10, tzinfo=UTC), datetime(2026, 10, 20, 11, tzinfo=UTC)]
    monkeypatch.setattr(runtime.module, "datetime", clock)
    assert runtime.module.main(["--confirm", "1"]) == 0
    first = runtime.module.newest_judge_file(runtime.path.parent)
    before = first.read_bytes()
    runtime.factory.return_value = StandInJudge([True, False])
    assert runtime.module.main(["--confirm", "1"]) == 0
    second = runtime.module.newest_judge_file(runtime.path.parent)
    assert first != second and second.name > first.name
    assert first.read_bytes() == before
    assert len(list(runtime.path.parent.glob("*-judge.jsonl"))) == 2


def test_review_cli_displays_each_verdict_and_refuses_wrong_hash(runtime: SimpleNamespace, tmp_path: Path) -> None:
    """Join the new judge rows on the review page, and reject another source file's hash."""
    assert runtime.module.main(["--confirm", "1"]) == 0
    judge_path = runtime.module.newest_judge_file(tmp_path)
    output = tmp_path / "review.html"
    assert review_main(["--results", str(runtime.path), "--judge", str(judge_path), "--output", str(output)]) == 0
    html = output.read_text()
    payload = json.loads(html.split('id="review-data" type="application/json">')[1].split("</script>")[0])
    assert [case["judge"]["escalation_direction"] for case in payload["cases"]] == ["missed", "over"]
    runtime.path.write_bytes(runtime.path.read_bytes() + b"\n")
    with pytest.raises(SystemExit):
        review_main(["--results", str(runtime.path), "--judge", str(judge_path),
                     "--output", str(tmp_path / "refused.html")])
    assert not (tmp_path / "refused.html").exists()


def test_unconfirmed_estimate_never_builds_client(runtime: SimpleNamespace, capsys: pytest.CaptureFixture[str]) -> None:
    """Print judge prices and stop before any provider client exists."""
    assert runtime.module.main([]) == 0
    output = capsys.readouterr().out
    assert "Estimated judge model cost:" in output and "Answers to grade: 2" in output
    assert "$5 input and $25 output" in output and "CONFIRM=1" in output
    runtime.factory.assert_not_called()
    assert not list(runtime.path.parent.glob("*-judge.jsonl"))


def test_no_answers_refuses_in_one_line(
    runtime: SimpleNamespace, capsys: pytest.CaptureFixture[str],
) -> None:
    """Name the command that creates answers before constructing a client."""
    runtime.path.unlink()
    assert runtime.module.main([]) == 1
    output = capsys.readouterr().out
    assert output == "No saved answers in evals/results/loop/. Run make loop-answer first.\n"
    runtime.factory.assert_not_called()


def test_make_judge_missing_settings_refuses_without_traceback() -> None:
    """Make refuses missing settings or answers without creating a paid client."""
    result = _make("loop-judge", "JUDGE_MODEL=", "JUDGE_API_KEY=")
    assert result.returncode != 0
    assert len(result.stdout.splitlines()) == 1
    assert "Traceback" not in result.stderr


@pytest.mark.parametrize("content", [b"", b"not JSON", b"[]\n", b"\xff", b'{}\n'])
def test_bad_answer_file_refuses_before_client(
    runtime: SimpleNamespace, capsys: pytest.CaptureFixture[str], content: bytes,
) -> None:
    """Reject empty, malformed, or wrongly shaped saved answers in one useful line."""
    runtime.path.write_bytes(content)
    assert runtime.module.main(["--confirm", "1"]) == 1
    output = capsys.readouterr().out
    assert len(output.splitlines()) == 1 and "make loop-answer" in output
    runtime.factory.assert_not_called()
    assert not list(runtime.path.parent.glob("*-judge.jsonl"))


def test_missing_judge_setting_refuses_in_one_line(
    runtime: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """A missing judge price names the setting and loop-check, without a traceback."""
    monkeypatch.setattr(runtime.module, "judge_configuration", Mock(side_effect=ValueError("JUDGE_INPUT_USD_PER_MTOK is required")))
    assert runtime.module.main(["--confirm", "1"]) == 1
    output = capsys.readouterr().out
    assert len(output.splitlines()) == 1 and "JUDGE_INPUT_USD_PER_MTOK" in output and "make loop-check" in output
    runtime.factory.assert_not_called()


def test_judge_collision_preserves_file_before_client(
    runtime: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Exclusive creation prevents overwriting even when the clock repeats exactly."""
    clock = Mock()
    clock.now.return_value = datetime(2026, 10, 20, tzinfo=UTC)
    monkeypatch.setattr(runtime.module, "datetime", clock)
    assert runtime.module.main(["--confirm", "1"]) == 0
    path = runtime.module.newest_judge_file(runtime.path.parent)
    before = path.read_bytes()
    runtime.factory.reset_mock()
    with pytest.raises(FileExistsError):
        runtime.module.main(["--confirm", "1"])
    assert path.read_bytes() == before
    runtime.factory.assert_not_called()


@pytest.mark.parametrize("after_first", [False, True])
def test_unexpected_error_keeps_traceback_and_completed_verdicts(
    runtime: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, after_first: bool,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Keep a paid verdict after interruption, and delete the file if none completed."""
    original = runtime.module.judge_saved_answer
    failure = RuntimeError("unexpected failure")
    call = Mock(side_effect=[original(runtime.saved, opaque_id="0", client=runtime.client), failure]
                if after_first else failure)
    monkeypatch.setattr(runtime.module, "judge_saved_answer", call)
    with pytest.raises(RuntimeError) as raised:
        runtime.module.main(["--confirm", "1"])
    assert raised.value is failure
    paths = list(runtime.path.parent.glob("*-judge.jsonl"))
    assert len(paths) == int(after_first)
    if after_first:
        assert len(paths[0].read_text().splitlines()) == 1
        assert capsys.readouterr().out.splitlines()[-1] == f"Partial judge model results: {paths[0]}. Answers graded: 1 of 2."
    else:
        assert "Partial judge model results:" not in capsys.readouterr().out


def test_failed_replies_leave_no_verdict_file(runtime: SimpleNamespace) -> None:
    """A run with only failed provider calls returns failure and leaves no file."""
    runtime.client.generate = Mock(side_effect=TimeoutError("unavailable"))
    assert runtime.module.main(["--confirm", "1"]) == 1
    assert not list(runtime.path.parent.glob("*-judge.jsonl"))


def test_empty_saved_tools_never_fall_back_to_fixtures(
    runtime: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An empty saved list stays empty; no current fixture supplies missing evidence."""
    import deploydesk.offline.judge as shared

    runtime.saved.tool_evidence = []
    runtime.path.write_text(runtime.saved.model_dump_json() + "\n")
    resolve = Mock(side_effect=AssertionError("must not read fixtures"))
    monkeypatch.setattr(shared, "resolve_tool_evidence", resolve)
    assert runtime.module.main(["--confirm", "1"]) == 0
    assert "TOOL_EVIDENCE_START\n[]\nTOOL_EVIDENCE_END" in runtime.client.prompts[0]
    resolve.assert_not_called()


def test_repeated_questions_each_keep_a_verdict(runtime: SimpleNamespace) -> None:
    """Repeated question ids retain distinct file positions, without losing real ids."""
    runtime.path.write_text((runtime.saved.model_dump_json() + "\n") * 2)
    assert runtime.module.main(["--confirm", "1"]) == 0
    rows = _judge_rows(runtime)
    assert [row["case_id"] for row in rows] == [runtime.saved.case_id] * 2
    assert [row["answer_index"] for row in rows] == [0, 1]


def test_review_repeated_answers_joins_by_position(runtime: SimpleNamespace, tmp_path: Path) -> None:
    """Show distinct verdicts for two answers with the same real question id."""
    runtime.path.write_text((runtime.saved.model_dump_json() + "\n") * 2)
    assert runtime.module.main(["--confirm", "1"]) == 0
    judge_path = runtime.module.newest_judge_file(tmp_path)
    output = tmp_path / "review.html"
    assert review_main(["--results", str(runtime.path), "--judge", str(judge_path), "--output", str(output)]) == 0
    payload = json.loads(output.read_text().split('id="review-data" type="application/json">')[1].split("</script>")[0])
    assert [case["case_id"] for case in payload["cases"]] == [runtime.saved.case_id] * 2
    assert [case["answer_index"] for case in payload["cases"]] == [0, 1]
    assert [case["judge"]["escalation_direction"] for case in payload["cases"]] == ["missed", "none"]


def test_newest_judge_missing_names_the_command(runtime: SimpleNamespace) -> None:
    """The next step gets a useful refusal until a judge file exists."""
    with pytest.raises(ValueError, match="make loop-judge"):
        runtime.module.newest_judge_file(runtime.path.parent)


def test_make_judge_unconfirmed_estimate_uses_no_model(runtime: SimpleNamespace, tmp_path: Path) -> None:
    """Run the Make target with stand-in settings and a client factory that raises."""
    launcher = tmp_path / "estimate-python"
    # why: A separate process checks Make's confirmation argument without touching real answers.
    script = (
        "import sys; from pathlib import Path; import prompt_loop.judge as j; "
        "from deploydesk.config import LLMSettings; from deploydesk.offline.judge import JudgeConfiguration; "
        f"j.DEFAULT_RESULTS_DIR=Path({str(tmp_path)!r}); "
        "j.judge_configuration=lambda: JudgeConfiguration(LLMSettings('anthropic','test-judge','stand-in',None,1024,{}),5,25); "
        "j.build_llm_client=lambda _: (_ for _ in ()).throw(AssertionError('must not call a model')); "
        "raise SystemExit(j.main(sys.argv[3:]))"
    )
    launcher.write_text(f"#!/bin/sh\nexec {shlex.quote(sys.executable)} -c {shlex.quote(script)} \"$@\"\n")
    launcher.chmod(0o700)
    result = subprocess.run(
        ["make", "--no-print-directory", "loop-judge", f"PYTHON={launcher}", "CONFIRM="],
        cwd=ROOT, env=dict(os.environ, PYTHONPATH=f"{ROOT / 'src'}{os.pathsep}{ROOT}"),
        capture_output=True, text=True, check=False, timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert "Estimated judge model cost: $0.0726. Answers to grade: 2. Judge model: anthropic/test-judge." in result.stdout
    assert "3906 input and 670 output tokens per answer" in result.stdout
    assert not list(tmp_path.glob("*-judge.jsonl"))


def test_repeated_answer_review_choices_round_trip_in_browser(runtime: SimpleNamespace, tmp_path: Path) -> None:
    """Keep each repeat's judgments separate through browser export and Python import."""
    runtime.path.write_text((runtime.saved.model_dump_json() + "\n") * 2)
    assert runtime.module.main(["--confirm", "1"]) == 0
    judge_path = runtime.module.newest_judge_file(tmp_path)
    sheet = tmp_path / "repeated.html"
    assert review_main(["--results", str(runtime.path), "--judge", str(judge_path), "--output", str(sheet)]) == 0
    answers = [runtime.saved.model_copy(update={"case_id": f"fresh_{index + 1:02}"}) for index in range(18)]
    source = tmp_path / "navigation-answers.jsonl"
    source.write_text("".join(answer.model_dump_json() + "\n" for answer in answers))
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    rows = [{"case_id": answer.case_id, "source_runner": answer.runner, "status": "completed",
             "checks": {}, "reason": "Saved verdict", "escalation_direction": "over" if index in (0, 13) else "none",
             "retrieved_text_supports_answer": "unsupported" if index == 13 else "supported",
             "tool_supports_answer": "unsupported" if index == 13 else "not_applicable",
             "artifact_sha256": digest, "answer_index": index}
            for index, answer in enumerate(answers)]
    navigation_judge = tmp_path / "navigation-judge.jsonl"
    rows[1]["status"] = "failed"
    navigation_judge.write_text("".join(json.dumps(row) + "\n" for row in rows))
    navigation_sheet = tmp_path / "navigation.html"
    assert review_main(["--results", str(source), "--judge", str(navigation_judge),
                        "--output", str(navigation_sheet)]) == 0
    exported = tmp_path / "choices.jsonl"
    result = subprocess.run(
        ["node", str(Path(__file__).with_name("review_browser.mjs")), str(sheet), str(exported), str(navigation_sheet)],
        cwd=ROOT, capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    decisions = load_review_decisions(
        exported, artifact_sha256=hashlib.sha256(runtime.path.read_bytes()).hexdigest(),
        case_ids={runtime.saved.case_id}, answer_ids={(runtime.saved.case_id, 0), (runtime.saved.case_id, 1)},
    )
    assert [row.answer_index for row in decisions] == [0, 1]
    assert [row.claims_supported for row in decisions] == ["unsupported", "supported"]
    assert review_main(["--results", str(runtime.path), "--judge", str(judge_path), "--decisions", str(exported),
                        "--output", str(tmp_path / "prefilled.html")]) == 0


@pytest.mark.parametrize("index", [-1, True, "1", 2])
def test_review_refuses_invalid_answer_index(runtime: SimpleNamespace, tmp_path: Path, index: object) -> None:
    """Judge rows cannot select a different answer using an invalid file position."""
    assert runtime.module.main(["--confirm", "1"]) == 0
    judge_path = runtime.module.newest_judge_file(tmp_path)
    rows = _judge_rows(runtime)
    rows[0]["answer_index"] = index
    judge_path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    with pytest.raises(SystemExit):
        review_main(["--results", str(runtime.path), "--judge", str(judge_path),
                     "--output", str(tmp_path / "refused.html")])


def test_failed_verdicts_explain_retry_and_count(
    runtime: SimpleNamespace, capsys: pytest.CaptureFixture[str],
) -> None:
    """A saved failed record requires a retry, even when another answer has a usable verdict."""
    runtime.factory.return_value = StandInJudge([TimeoutError("unavailable"), True])
    assert runtime.module.main(["--confirm", "1"]) == 1
    path = runtime.module.newest_judge_file(runtime.path.parent)
    assert [row["status"] for row in _judge_rows(runtime)] == ["failed", "completed"]
    assert capsys.readouterr().out.splitlines()[-2:] == [
        "Answers failed by the judge model: 1 of 2. Failures: another_saved_question at position 2 "
        "(passages don't support it).",
        f"Judge model results: {path}. Answers with no verdict: 1 of 2; run make loop-judge CONFIRM=1 again.",
    ]


def test_all_verdicts_saved_prints_success_path(
    runtime: SimpleNamespace, capsys: pytest.CaptureFixture[str],
) -> None:
    """A complete run retains the short success line and zero exit status."""
    assert runtime.module.main(["--confirm", "1"]) == 0
    path = runtime.module.newest_judge_file(runtime.path.parent)
    assert capsys.readouterr().out.splitlines()[-1] == f"Judge model results: {path}"


def test_no_failure_summary_precedes_success_path(
    runtime: SimpleNamespace, capsys: pytest.CaptureFixture[str],
) -> None:
    """Keep the last success line while reporting that both answers passed."""
    runtime.factory.return_value = Mock(generate=Mock(side_effect=[
        json.dumps({"case_id": str(index), "needs_escalation": handoff,
                    "retrieved_text_supports_answer": "supported", "tool_supports_answer": "not_applicable",
                    "reason": "Saved evidence supports the answer."})
        for index, handoff in enumerate([False, True])
    ]), usage=LLMUsage())
    assert runtime.module.main(["--confirm", "1"]) == 0
    path = runtime.module.newest_judge_file(runtime.path.parent)
    assert capsys.readouterr().out.splitlines()[-2:] == [
        "Answers failed by the judge model: 0 of 2.", f"Judge model results: {path}"]


def test_make_stand_in_failure_summary_precedes_results(
    runtime: SimpleNamespace, tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    """Exercise Make with a stand-in client and temporary answers, with CONFIRM empty."""
    launcher = tmp_path / "stand-in-python"
    # why: Only this test launcher requests stand-in verdicts; Make never receives CONFIRM=1.
    script = (
        "from pathlib import Path; import prompt_loop.judge as j; "
        "from prompt_loop.tests.test_judge import StandInJudge; "
        "from deploydesk.config import LLMSettings; from deploydesk.offline.judge import JudgeConfiguration; "
        f"j.DEFAULT_RESULTS_DIR=Path({str(tmp_path)!r}); "
        "j.judge_configuration=lambda: JudgeConfiguration(LLMSettings('anthropic','test-judge','stand-in',None,1024,{}),5,25); "
        "j.build_llm_client=lambda _: StandInJudge([True,False]); "
        "raise SystemExit(j.main(['--confirm','1']))"
    )
    launcher.write_text(f"#!/bin/sh\nexec {shlex.quote(sys.executable)} -c {shlex.quote(script)} \"$@\"\n")
    launcher.chmod(0o700)
    result = _make("loop-judge", f"PYTHON={launcher}")
    assert result.returncode == 0, result.stderr
    lines = result.stdout.splitlines()
    assert lines[-2] == (
        f"Answers failed by the judge model: 2 of 2. Failures: {runtime.saved.case_id} at position 1 "
        "(missed handoff; passages don't support it), another_saved_question at position 2 "
        "(unneeded handoff; passages don't support it)."
    )
    assert lines[-1] == f"Judge model results: {runtime.module.newest_judge_file(tmp_path)}"
    with capsys.disabled():
        print("Stand-in Make run:\n" + "\n".join(lines[-2:]))


def test_rows_record_judge_prompt_hash(runtime: SimpleNamespace) -> None:
    """Hash both judge files, with their names and byte lengths, in the required order."""
    digest = hashlib.sha256()
    for name in ("judge.txt", "judge_repair.txt"):
        content = (ROOT / "src/deploydesk/prompts" / name).read_bytes()
        digest.update(f"{name}\n{len(content)}\n".encode() + content)
    assert runtime.module.main(["--confirm", "1"]) == 0
    assert all(row["judge_prompt_version"] == digest.hexdigest()[:12] for row in _judge_rows(runtime))


@pytest.mark.parametrize("changed_name", ["judge.txt", "judge_repair.txt"])
def test_judge_hash_tracks_each_file_without_changing_answer_hash(
    tmp_path: Path, changed_name: str,
) -> None:
    """A byte changed in either judge file changes only the judge's prompt version."""
    from deploydesk.prompting import ANSWER_PROMPT_FILES, prompt_version

    judge_names = ("judge.txt", "judge_repair.txt")
    for name in (*ANSWER_PROMPT_FILES, *judge_names):
        (tmp_path / name).write_bytes((ROOT / "src/deploydesk/prompts" / name).read_bytes())
    answer_before = prompt_version(tmp_path)
    judge_before = prompt_version(tmp_path, file_names=judge_names)
    path = tmp_path / changed_name
    content = path.read_bytes()
    path.write_bytes(bytes([content[0] ^ 1]) + content[1:])
    assert prompt_version(tmp_path, file_names=judge_names) != judge_before
    assert prompt_version(tmp_path) == answer_before == prompt_version()


def test_make_judge_no_answers_prints_exact_refusal(
    runtime: SimpleNamespace, tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    """Run Make against an empty temporary folder and print its one-line refusal."""
    runtime.path.unlink()
    launcher = tmp_path / "no-answers-python"
    script = (
        "import sys; from pathlib import Path; import prompt_loop.judge as j; "
        f"j.DEFAULT_RESULTS_DIR=Path({str(tmp_path)!r}); "
        "j.build_llm_client=lambda _: (_ for _ in ()).throw(AssertionError('must not call a model')); "
        "raise SystemExit(j.main(sys.argv[3:]))"
    )
    launcher.write_text(f"#!/bin/sh\nexec {shlex.quote(sys.executable)} -c {shlex.quote(script)} \"$@\"\n")
    launcher.chmod(0o700)
    result = subprocess.run(
        ["make", "--no-print-directory", "loop-judge", f"PYTHON={launcher}", "CONFIRM="],
        cwd=ROOT, env=dict(os.environ, PYTHONPATH=f"{ROOT / 'src'}{os.pathsep}{ROOT}"),
        capture_output=True, text=True, check=False, timeout=30,
    )
    assert result.returncode != 0
    assert result.stdout == "No saved answers in evals/results/loop/. Run make loop-answer first.\n"
    assert "Traceback" not in result.stderr
    with capsys.disabled():
        print("make loop-judge, empty answers folder:\n" + result.stdout, end="")


def test_judge_writer_leaves_retry_advice_to_main(runtime, capsys) -> None:
    """The reusable writer does not direct a retest to the standalone judge command."""
    runtime.factory.return_value = StandInJudge([TimeoutError("unavailable"), True])
    runtime.module.write_judgments(runtime.path, path=runtime.path.parent / "retest-judge.jsonl", configuration=runtime.module.judge_configuration())
    output = capsys.readouterr().out
    assert "run make loop-judge CONFIRM=1 again" not in output
    assert "check the judge model settings with make loop-check" not in output
