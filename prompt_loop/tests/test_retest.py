"""Check retests with saved copies and stand-in model calls."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from deploydesk.schema import escalation_direction
from prompt_loop import history, retest


@pytest.mark.parametrize("decision", ["accepted", "rejected"])
def test_approved_edit_skips_completed_change_despite_later_approval(decision) -> None:
    """A later approval cannot revive a completed prompt edit ahead of another approved change."""
    rows = [
        {"change_id": "change-0001", "kind": "suggested"},
        {"change_id": "change-0001", "kind": decision},
        {"change_id": "change-0001", "kind": "fix_decision", "approved": True},
        {"change_id": "change-0002", "kind": "suggested"},
        {"change_id": "change-0002", "kind": "fix_decision", "approved": True},
    ]
    assert retest.approved_edit(rows) == rows[3]


def test_retest_git_reads_checkout_and_propagates_failure(tmp_path) -> None:
    """The Git helper returns stdout from its selected checkout and preserves a failed command."""
    import subprocess

    subprocess.run(["git", "init", str(tmp_path)], capture_output=True, check=True)
    assert retest.git(tmp_path, "rev-parse", "--show-toplevel") == str(tmp_path.resolve())
    with pytest.raises(subprocess.CalledProcessError) as raised:
        retest.git(tmp_path, "rev-parse", "--verify", "missing-reference")
    assert raised.value.returncode != 0


def _grades(passes: int) -> list[dict[str, object]]:
    return [{"case_id": "example", "source_runner": "product_live", "status": "completed", "checks": {}, "escalation_direction": "none",
             "retrieved_text_supports_answer": "supported" if i < passes else "unsupported",
             "tool_supports_answer": "not_applicable", "reason": "Evidence."}
            for i in range(3)]


def _measure(target_before: int = 0, target_after: int = 3, held_before: int = 3,
             held_after: int = 3, retry: bool = True) -> dict:
    before = {"target": _grades(target_before), "held": _grades(held_before)}
    after = {"target": _grades(target_after), "held": _grades(held_after)}
    return retest.evaluate_rules(["target"], ["held"], before, after,
                                 {"comparison": True}, {"comparison": False}, {"comparison": retry})


def test_rule_results_meeting_all_three_rules_pass() -> None:
    """A repaired target and a successful retry meet all three rules."""
    assert _measure()["verdict"] == "passed"


def test_rule_results_reject_two_comparison_failures() -> None:
    """Two failures of a previously passing comparison question break rule 3."""
    result = _measure(retry=False)
    assert result["verdict"] == "failed"
    assert result["rules"] == {"1": True, "2": True, "3": False}


def test_rule_one_requires_more_than_half_fixed() -> None:
    """An unrepaired target breaks rule 1."""
    assert _measure(target_after=1)["rules"]["1"] is False


def test_rule_two_stops_a_new_held_out_failure() -> None:
    """A held-out question that starts failing breaks rule 2."""
    assert _measure(held_after=1)["rules"]["2"] is False


def test_target_not_reproduced_is_left_out() -> None:
    """Target questions that passed without the prompt edit don't count against rule 1."""
    before = {"target": _grades(0), "already": _grades(3)}
    after = {"target": _grades(3), "already": _grades(0)}
    result = retest.evaluate_rules(["target", "already"], [], before, after, {}, {}, {})
    assert result["verdict"] == "passed"
    assert result["targets"]["already"]["status"] == "not reproduced: it passed without the prompt edit"


def test_no_reproduced_target_gives_no_verdict() -> None:
    """No reproduced target means there is nothing to fix."""
    assert _measure(target_before=2)["verdict"] is None


def test_ungraded_answer_gives_no_verdict() -> None:
    """A failed judge call cannot count as a failing answer."""
    before = {"target": _grades(0)}
    before["target"][0]["status"] = "failed"
    result = retest.evaluate_rules(["target"], [], before, {"target": _grades(3)}, {}, {}, {})
    assert result["verdict"] is None
    assert result["ungraded"]


def test_snapshot_check_reverses_only_the_exact_edit(tmp_path: Path) -> None:
    """Changed rendered prompts must return to their recorded text after undoing the edit."""
    before = (json.dumps({"case": "draft", "prompt": "prefix old suffix"}) + "\n").encode()
    after = (json.dumps({"case": "draft", "prompt": "prefix new suffix"}) + "\n").encode()
    retest.check_snapshots(before, after, "old", "new")
    with pytest.raises(ValueError, match="snapshot"):
        retest.check_snapshots(before, after.replace(b"prefix", b"broken"), "old", "new")


def _record_pass(root, edit, answers, history_path):
    """Save the real links from page 2 back to drawn answers, using copies only."""
    folder = root / "evals/results/loop"
    folder.mkdir(parents=True, exist_ok=True)
    source = folder / "pass-answers.jsonl"
    source.write_text("".join(answer.model_dump_json() + "\n" for answer in answers))
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    groups = folder / "pass-groups.json"
    groups.write_text(json.dumps({"judge_file": "judge.jsonl", "judge_sha256": "sha",
        "answers_file": str(source.relative_to(root)), "answers_sha256": digest, "prompt_version": "v",
        "answer_provider": "anthropic", "answer_model": "a", "judge_provider": "anthropic", "judge_model": "j",
        "judge_prompt_version": "jv", "counts": {}, "groups": [], "flags": [], "failures": [
            {"answer_index": index, "question_id": case_id, "kinds": ["unneeded handoff"],
             "prompt_files": [edit["file"]]} for index, case_id in enumerate(edit["targets"])]}))
    proposals = folder / "pass-proposals.jsonl"
    proposals.write_text(json.dumps({"change_ids": [edit["change_id"]],
        "groups_file": str(groups.relative_to(root)), "groups_sha256": hashlib.sha256(groups.read_bytes()).hexdigest()}) + "\n")
    history.append_row("held_out_drawn", history_path=history_path, answers_file=str(source.relative_to(root)),
        answers_sha256=digest, seed=47, question_ids=[f"held-{index}" for index in range(6)])
    history.append_row("fix_decision", history_path=history_path, change_id=edit["change_id"], approved=True,
        reason="", proposals_file=str(proposals.relative_to(root)), proposals_sha256=hashlib.sha256(proposals.read_bytes()).hexdigest())
    return source, groups, proposals


@pytest.fixture
def runtime(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Use copied checkout files and real writers with stand-in answer and judge calls."""
    import shutil
    from types import SimpleNamespace
    from unittest.mock import Mock

    from deploydesk import prompting
    from deploydesk.config import LLMSettings
    from deploydesk.llm import LLMUsage
    from deploydesk.offline import eval as evaluation
    from deploydesk.offline.judge import JudgeConfiguration
    from deploydesk.schema import JudgeCaseResult, SavedAnswer
    from prompt_loop import answer, history, judge

    root = tmp_path
    prompts = root / "src/deploydesk/prompts"
    shutil.copytree(history.DEFAULT_PROMPT_DIR, prompts)
    history_path = root / "prompt_loop/data/history.jsonl"
    rows = history.check_chain(history.DEFAULT_HISTORY_PATH)
    # why: The quality gate also runs with an edit applied; fixture prompts always start from the recorded baseline.
    for row in rows:
        if row["kind"] == "baseline":
            (prompts / row["file"]).write_text(row["text"])
    history.start_history(history_path, prompts)
    original = next(row for row in rows if row["kind"] == "suggested")
    edit = history.append_row("suggested", history_path=history_path,
                              **{key: original[key] for key in ("file", "old_text", "new_text", "reason", "targets")})
    saved = SavedAnswer.model_validate_json((Path(__file__).parent / "fixtures/saved_answer_2026_09_20.jsonl").read_bytes())
    source_answers = [saved.model_copy(update={"case_id": case_id, "question": f"Question {case_id}?",
                                             "defect_class": "unlabeled"})
                      for case_id in edit["targets"] + [f"held-{index}" for index in range(6)]]
    source, groups, proposals = _record_pass(root, edit, source_answers, history_path)
    datasets = root / "evals/datasets"
    datasets.mkdir(parents=True)
    shutil.copy(history.ROOT / "evals/datasets/golden_53.jsonl", datasets / "golden_53.jsonl")
    (root / "data").mkdir()
    (root / "data/chunk-summaries.jsonl").write_text("summary")
    (root / "tests").mkdir()
    snapshots = root / "tests/prompt_snapshots.jsonl"
    snapshots.write_text(json.dumps({"case": "draft", "prompt": (prompts / edit["file"]).read_text()}) + "\n")
    original_bytes = snapshots.read_bytes()
    saved = SavedAnswer.model_validate_json((Path(__file__).parent / "fixtures/saved_answer_2026_09_20.jsonl").read_bytes())
    calls: list[str] = []
    asked: list[list] = []
    mode = {"gate": 0, "stop": False, "twice": False, "one_failure": False, "no_reproduce": False, "ungraded": False}

    def adjudication(cases, **kwargs):
        asked.append(list(cases))
        text = (prompts / edit["file"]).read_text()
        calls.append(text)
        if mode["stop"] and edit["new_text"] in text:
            raise KeyboardInterrupt
        records = [saved.model_copy(update={"case_id": case.id, "question": case.question,
                                            "prompt_version": prompting.prompt_version(prompts),
                                            "usage": LLMUsage(input_tokens=100, output_tokens=20)}) for case in cases]
        return SimpleNamespace(results=records)

    def verdict(saved_answer, *, opaque_id, client):
        applied = edit["new_text"] in (prompts / edit["file"]).read_text()
        passes = applied or saved_answer.case_id not in edit["targets"] or mode["no_reproduce"]
        return JudgeCaseResult(case_id=saved_answer.case_id, source_runner="product_live", status="failed" if mode["ungraded"] else "completed",
                               checks={}, escalation_direction="none", retrieved_text_supports_answer="supported" if passes else "unsupported",
                               tool_supports_answer="not_applicable", reason="Evidence <script>example</script>", usage=LLMUsage(input_tokens=80, output_tokens=10))

    comparison_calls: list[list[str]] = []

    def evaluations(cases, **kwargs):
        from deploydesk.data_version import data_version
        assert kwargs["dataset_path"] == datasets / "golden_53.jsonl"
        comparison_calls.append([case.id for case in cases])
        applied = edit["new_text"] in (prompts / edit["file"]).read_text()
        retry = len(cases) == 1
        records = [{"case_id": case.id, "runner": "product_live", "question": case.question,
                    "answer_text": "Answer <script>example</script>",
                    "needs_escalation": case.expects_escalation, "expects_escalation": case.expects_escalation,
                    "checks": {name: not (name == "tool_call_correctness" and applied and
                               (mode["twice"] or mode["one_failure"]) and case.id == comparison[0].id
                               and (not retry or mode["twice"])) for name in evaluation.CHECK_NAMES},
                    "passed": not (applied and (mode["twice"] or mode["one_failure"]) and
                                   case.id == comparison[0].id and (not retry or mode["twice"])),
                    "worktree_state": "modified" if applied else "clean", "prompt_version": prompting.prompt_version(prompts),
                    "dataset_sha256": hashlib.sha256((datasets / "golden_53.jsonl").read_bytes()).hexdigest(),
                    "data_version": data_version(root / "data"),
                    "answer_provider": "anthropic", "answer_model": "answer", "usage": {"input_tokens": 100, "output_tokens": 20},
                    "trace": {"model_calls": {"draft": {"expanded_reply_calls": 0, "unknown_usage_calls": 0}}}}
                   for case in cases]
        return SimpleNamespace(records=records)

    def write_results(report, *, results_path):
        results_path.write_text("".join(json.dumps(row) + "\n" for row in report.records))

    def record():
        snapshots.write_text(json.dumps({"case": "draft", "prompt": (prompts / edit["file"]).read_text()}) + "\n")

    config = JudgeConfiguration(LLMSettings("anthropic", "judge", "stand-in", None, 1024, {}), 5, 25)
    live = evaluation.LiveEvalConfiguration(LLMSettings("anthropic", "answer", "stand-in", None, 700, {}), 2, 10)
    monkeypatch.setattr(retest, "ROOT", root)
    monkeypatch.setattr(retest, "git", lambda *args: "base-commit" if args[-1] == "HEAD" else "")
    monkeypatch.setattr(retest, "load_local_env", lambda: None)
    monkeypatch.setattr(evaluation, "live_eval_configuration", lambda: live)
    monkeypatch.setattr(retest, "judge_configuration", lambda: config)
    monkeypatch.setattr(answer, "run_adjudication", adjudication)
    monkeypatch.setattr(judge, "build_llm_client", Mock(return_value=object()))
    monkeypatch.setattr(judge, "judge_saved_answer", verdict)
    monkeypatch.setattr(evaluation, "run_evaluations", evaluations)
    monkeypatch.setattr(evaluation, "write_results", write_results)
    monkeypatch.setattr(history, "record_snapshots", record)
    real_run = retest.subprocess.run
    def check(*, root, output_path, env):
        output_path.write_text("Gate output for review.\n")
        return mode["gate"]
    gate = Mock(side_effect=check)
    gate_original = retest.run_check
    monkeypatch.setattr(retest, "run_check", gate)
    monkeypatch.setenv("REVIEWER_MODEL", "")
    comparison = evaluation.load_cases(datasets / "golden_53.jsonl")
    return SimpleNamespace(root=root, prompts=prompts, history=history_path, edit=edit, config=config,
                           calls=calls, asked=asked, source=source, groups=groups, proposals=proposals, source_answers=source_answers, mode=mode, comparison=comparison, comparison_calls=comparison_calls, snapshots=snapshots,
                           original_snapshots=original_bytes, gate=gate, gate_original=gate_original, factory=judge.build_llm_client, real_run=real_run)


def test_runtime_measures_old_text_then_new_and_saves_required_fields(runtime) -> None:
    """The real writers measure both prompt versions and keep all paid files under one retest folder."""
    from prompt_loop import history
    assert retest.main(["--confirm", "1"]) == 0
    row = history.check_chain(runtime.history)[-1]
    assert row["verdict"] == "passed"
    assert all(runtime.edit["old_text"] in text for text in runtime.calls[:3])
    assert all(runtime.edit["new_text"] in text for text in runtime.calls[3:])
    assert len(runtime.calls) == 6
    assert row["base_commit"] == "base-commit" and len(row["files"]) == 9
    assert row["cost"]["total"] > 0
    assert runtime.gate.call_count == 1
    assert runtime.gate.call_args.kwargs["root"] == runtime.root
    assert list((runtime.root / "evals/results/loop").glob("*-answers.jsonl")) == [runtime.source]


def test_failed_gate_records_failed_and_skips_after_models(runtime) -> None:
    """A failed gate saves a failed retest and pays for no after-side answers."""
    from prompt_loop import history
    runtime.mode["gate"] = 1
    assert retest.main(["--confirm", "1"]) == 0
    row = history.check_chain(runtime.history)[-1]
    assert row["kind"] == "retested" and row["verdict"] == "failed" and row["cause"] == "make check"
    assert len(runtime.calls) == 3 and len(runtime.comparison_calls) == 1


def test_ctrl_c_restores_copies_defers_with_reason_and_picks_edit_again(runtime, capsys) -> None:
    """An interrupted after side restores bytes, saves its reason and leaves the edit ready to retry."""
    from prompt_loop import history
    before = (runtime.prompts / runtime.edit["file"]).read_bytes()
    runtime.mode["stop"] = True
    assert retest.main(["--confirm", "1"]) == 1
    rows = history.check_chain(runtime.history)
    assert rows[-1]["kind"] == "deferred" and rows[-1]["reason"] == "Ctrl+C"
    assert (runtime.prompts / runtime.edit["file"]).read_bytes() == before
    assert runtime.snapshots.read_bytes() == runtime.original_snapshots
    assert retest.approved_edit(rows)["change_id"] == runtime.edit["change_id"]
    assert ("The retest stopped: Ctrl+C. The prompt file and the snapshots are back as they were, "
            "and a deferred row records the stop. Commit the history file, then run make loop-retest CONFIRM=1 to try again.") in capsys.readouterr().out.splitlines()


def test_estimate_for_change_0001_is_452_without_building_clients(runtime, capsys) -> None:
    """Use the committed edit's target count, saved held-out questions and reused token estimates."""
    assert retest.main([]) == 0
    output = capsys.readouterr().out
    assert "Estimated cost: about $4.52" in output
    assert "Target questions: 2. Held-out questions: 6. Answers for each, without and with the prompt edit: 3." in output
    runtime.factory.assert_not_called()
    assert not runtime.calls
    with capsys.disabled():
        print(output)


def test_main_reports_no_reuse_for_other_data_version(runtime, capsys) -> None:
    """Changing only the data version makes the estimate include a fresh before-run."""
    from deploydesk.offline import eval as evaluation

    question_set = runtime.root / retest.FROZEN_QUESTIONS_PATH
    saved_run = runtime.root / "evals/results/prior.jsonl"
    report = evaluation.run_evaluations(runtime.comparison, dataset_path=question_set, runners=("product_live",))
    evaluation.write_results(report, results_path=saved_run)
    runtime.comparison_calls.clear()

    assert retest.main([]) == 0
    assert "Estimated cost: about $3.57;" in capsys.readouterr().out

    (runtime.root / "data/chunk-summaries.jsonl").write_text("new summary")
    assert retest.main([]) == 0
    output = capsys.readouterr().out
    assert (
        "Run of the frozen 53 eval questions without the prompt edit: no saved run qualifies, so the retest answers them. "
        "To qualify, a paid run must come from a clean checkout and contain one complete, readable result per question. "
        "Each result must match today's question set file hash, prompt version, answer provider, answer model and nonempty data version."
    ) in output.splitlines()
    assert "none saved for these prompts and this answer model" not in output
    assert "Estimated cost: about $4.52;" in output
    runtime.factory.assert_not_called()
    assert not runtime.calls
    assert not runtime.comparison_calls


@pytest.mark.parametrize("mode", ["twice", "one_failure", "no_reproduce", "ungraded"])
def test_runtime_verdict_paths(runtime, mode) -> None:
    """The complete retest retries new comparison failures and handles no-verdict judge outcomes."""
    from prompt_loop import history
    runtime.mode[mode] = True
    assert retest.main(["--confirm", "1"]) == 0
    row = history.check_chain(runtime.history)[-1]
    assert row["verdict"] == ({"twice": "failed", "one_failure": "passed"}.get(mode))
    if mode in {"twice", "one_failure"}:
        assert len(runtime.comparison_calls) == 3 and len(runtime.comparison_calls[-1]) == 1


@pytest.mark.parametrize("refusal", ["untracked", "history", "review", "check", "setting", "applied", "retested"])
def test_refusal_precedes_estimate_and_client(runtime, refusal, monkeypatch, capsys) -> None:
    """Every start refusal precedes both the estimate and client construction."""
    from prompt_loop import edit_checks, history
    if refusal in {"untracked", "history"}:
        status = "?? loose.txt" if refusal == "untracked" else " M prompt_loop/data/history.jsonl"
        monkeypatch.setattr(retest, "git", lambda *a: status)
    if refusal == "review":
        monkeypatch.setenv("REVIEWER_MODEL", "on")
    if refusal == "setting":
        monkeypatch.setattr(retest, "judge_configuration", Mock(side_effect=ValueError("JUDGE_MODEL is required")))
    if refusal == "check":
        monkeypatch.setattr(edit_checks, "check_edit", lambda *a, **kw: edit_checks.Refusal("old_text_not_once", "Old text moved."))
    if refusal in {"applied", "retested"}:
        history.apply_edit(runtime.edit["file"], runtime.edit["old_text"], runtime.edit["new_text"],
                           change_id=runtime.edit["change_id"], history_path=runtime.history, prompt_dir=runtime.prompts)
    if refusal == "retested":
        # why: Use the ordinary runner to obtain a fully checked retested row, then test its refusal.
        history.undo_edit(runtime.edit["change_id"], "deferred", history_path=runtime.history, prompt_dir=runtime.prompts)
        assert retest.main(["--confirm", "1"]) == 0
        runtime.factory.reset_mock()
        runtime.calls.clear()
        capsys.readouterr()
    assert retest.main([]) == 1
    output = capsys.readouterr().out
    assert "Estimated cost" not in output
    expected = {"untracked": "Commit or remove these first: loose.txt.", "history": "git commit -m 'Record approved prompt edit'",
                "review": "Answer review is on", "setting": "JUDGE_MODEL is required", "check": "fails the old_text_not_once check",
                "applied": "git restore -- src/deploydesk/prompts/answer_draft.txt",
                "retested": "is waiting for your decision on page 3. Run make loop-result."}
    assert expected[refusal] in output
    runtime.factory.assert_not_called()
    assert not runtime.calls


@pytest.mark.parametrize("mismatch", ["data_version", "missing_data_version", "empty_data_version", "dataset_sha256", "missing_dataset_sha256", "worktree_state", "prompt_version", "answer_provider", "answer_model", "runner", "passed", "checks", "needs_escalation", "missing", "duplicate", "invalid", "missing_checks", "missing_handoff", "incomplete_checks", "non_bool_check", "missing_answer_key", "expects_escalation"])
def test_comparison_reuse_requires_complete_clean_matching_run(runtime, mismatch) -> None:
    """Only the newest complete comparison file with matching model and prompt bytes can be reused."""
    from deploydesk.prompting import prompt_version
    from prompt_loop import history
    assert retest.main(["--confirm", "1"]) == 0
    row = history.check_chain(runtime.history)[-1]
    before_path = Path(row["folder"]) / "comparison-before.jsonl"
    records = retest.read_rows(before_path)
    ids = {record["case_id"] for record in records}
    version = records[0]["prompt_version"]
    # why: the retest reuses the qualifying run whose name sorts last, and a retest's folder is
    # named by the time it ran. A date that no retest can reach keeps this planted run last.
    root_result = runtime.root / "evals/results/9999-12-31-live.jsonl"
    assert retest.reusable_comparison(runtime.root, ids, version, "anthropic", "answer") == before_path
    root_result.write_bytes(before_path.read_bytes())
    assert retest.reusable_comparison(runtime.root, ids, version, "anthropic", "answer") == root_result
    if mismatch == "missing":
        records.pop()
    elif mismatch == "duplicate":
        records[0]["case_id"] = records[1]["case_id"]
    elif mismatch in {"missing_checks", "missing_handoff"}:
        records[0].pop("checks" if mismatch == "missing_checks" else "needs_escalation")
    elif mismatch in {"missing_dataset_sha256", "missing_data_version"}:
        records[0].pop(mismatch.removeprefix("missing_"), None)
    elif mismatch == "empty_data_version":
        records[0]["data_version"] = ""
    elif mismatch == "missing_answer_key":
        records[0].pop("expects_escalation")
    elif mismatch == "incomplete_checks":
        records[0]["checks"].pop("escalation_accuracy")
    elif mismatch == "non_bool_check":
        records[0]["checks"]["escalation_accuracy"] = 1
    elif mismatch != "invalid":
        records[0][mismatch] = "wrong"
    root_result.write_text("bad JSON" if mismatch == "invalid" else "".join(json.dumps(record) + "\n" for record in records))
    assert retest.reusable_comparison(runtime.root, ids, version, "anthropic", "answer") == before_path
    assert prompt_version(runtime.prompts) != version


def test_reusable_comparison_without_current_data_version_refuses_empty_version_run(runtime) -> None:
    """An empty data version cannot make an otherwise matching run eligible for reuse."""
    from deploydesk.offline import eval as evaluation
    from deploydesk.prompting import prompt_version

    (runtime.root / "data/chunk-summaries.jsonl").unlink()
    question_set = runtime.root / retest.FROZEN_QUESTIONS_PATH
    saved_run = runtime.root / "evals/results/prior.jsonl"
    report = evaluation.run_evaluations(runtime.comparison, dataset_path=question_set, runners=("product_live",))
    evaluation.write_results(report, results_path=saved_run)
    original = saved_run.read_bytes()
    saved_paths = set(saved_run.parent.rglob("*"))
    assert {row["data_version"] for row in retest.read_rows(saved_run)} == {""}

    assert retest.reusable_comparison(
        runtime.root, {question.id for question in runtime.comparison},
        prompt_version(runtime.prompts), "anthropic", "answer",
    ) is None
    assert saved_run.read_bytes() == original
    assert set(saved_run.parent.rglob("*")) == saved_paths


def test_reused_before_run_skips_paid_before_comparison(runtime) -> None:
    """An earlier retest's clean before-run is reused after a deferred edit, retaining its earlier row."""
    from prompt_loop import history
    assert retest.main(["--confirm", "1"]) == 0
    previous = history.check_chain(runtime.history)[-1]
    history.undo_edit(runtime.edit["change_id"], "deferred", reason="Try later.",
                      history_path=runtime.history, prompt_dir=runtime.prompts)
    runtime.snapshots.write_bytes(runtime.original_snapshots)
    runtime.comparison_calls.clear()
    assert retest.main(["--confirm", "1"]) == 0
    rows = history.check_chain(runtime.history)
    assert previous in rows and rows[-1]["comparison"]["reused"] is True
    assert rows[-1]["cost"]["comparison_before"] == 0
    assert len(runtime.comparison_calls) == 1


def test_stopped_before_apply_keeps_paid_answers_without_changing_prompts(runtime, monkeypatch, capsys) -> None:
    """A before-side failure preserves paid partial records and never applies the edit."""
    from deploydesk.offline import eval as evaluation
    from deploydesk.schema import SavedAnswer
    from prompt_loop import answer, history
    saved = SavedAnswer.model_validate_json((Path(__file__).parent / "fixtures/saved_answer_2026_09_20.jsonl").read_bytes())
    original = runtime.history.read_bytes()
    error = evaluation.IncompleteEvalError([saved], "TimeoutError")
    monkeypatch.setattr(answer, "run_adjudication", Mock(side_effect=error))
    assert retest.main(["--confirm", "1"]) == 1
    assert runtime.history.read_bytes() == original
    path, = (runtime.root / "evals/results/loop/retests").glob("*/before-answers.jsonl")
    assert retest.read_rows(path)[0]["case_id"] == saved.case_id
    assert history.check_replay(runtime.history, runtime.prompts)
    assert (f"The retest stopped: IncompleteEvalError: {error}. No file that Git tracks changed. "
            "Run make loop-retest CONFIRM=1 to try again.") in capsys.readouterr().out.splitlines()


def test_snapshot_recorder_failure_defers_and_restores_bytes(runtime, monkeypatch) -> None:
    """A failed recorder restores the applied prompt and snapshot copies before another retest."""
    from prompt_loop import history
    original = (runtime.prompts / runtime.edit["file"]).read_bytes()
    monkeypatch.setattr(history, "record_snapshots", Mock(side_effect=OSError("Recorder failed")))
    assert retest.main(["--confirm", "1"]) == 1
    assert (runtime.prompts / runtime.edit["file"]).read_bytes() == original
    assert runtime.snapshots.read_bytes() == runtime.original_snapshots
    assert history.check_chain(runtime.history)[-1]["reason"] == "OSError"


def test_snapshot_check_rejects_new_rows_and_allows_unchanged_rows() -> None:
    """A recorder cannot add a row or alter metadata while recording only one prompt edit."""
    old = b'{"case":"ordinary","prompt":"unchanged"}\n'
    retest.check_snapshots(old, old, "old", "new")
    with pytest.raises(ValueError, match="snapshot row count"):
        retest.check_snapshots(old, old + old, "old", "new")


def test_unknown_usage_and_cutoffs_stay_unknown() -> None:
    """Unavailable model counters must not become zero dollars or zero first-reply cut-offs."""
    assert retest._cost([{"usage": None}], 2, 10, answers=True) == "unknown"
    assert retest._cost([], 2, 10, answers=False) == "unknown"
    assert retest._cost([{"usage": {"input_tokens": 1, "output_tokens": 1},
                          "trace": {"model_calls": {"draft": {"unknown_usage_calls": 1}}}}], 2, 10, answers=True) == "unknown"
    assert retest._cutoffs([{"trace": {}}]) == {"first": "unknown", "twice": 0}
    assert retest._cutoffs([{"trace": {"model_calls": {"repair": {"expanded_reply_calls": 1}},
                                      "escalation_reason": "answer_truncated"}}]) == {"first": 1, "twice": 1}


def test_make_retest_estimate_exports_confirmation_and_local_search(runtime, capsys) -> None:
    """The actual Make target supplies local search settings and keeps confirmation blank for an estimate."""
    from prompt_loop.tests._commands import _make
    setup = ("import os\n"
             "from pathlib import Path\n"
             "import prompt_loop.retest as retest\n"
             "from deploydesk.config import LLMSettings\n"
             "from deploydesk.offline import eval as evaluation\n"
             "from deploydesk.offline.judge import JudgeConfiguration\n"
             f"retest.ROOT=Path({str(runtime.root)!r})\n"
             "assert os.environ['EMBEDDINGS']=='local'\n"
             "assert os.environ['VECTOR_STORE']=='chroma'\n"
             "assert os.environ['CONFIRM']==''\n"
             "retest.git=lambda *a: ''\n"
             "evaluation.live_eval_configuration=lambda: evaluation.LiveEvalConfiguration(LLMSettings('anthropic','claude-sonnet-5-5','',None,700,{}),2,10)\n"
             "retest.judge_configuration=lambda: JudgeConfiguration(LLMSettings('anthropic','claude-opus-5-5','',None,1024,{}),5,25)\n"
             "retest.run_retest=lambda *a, **kw: (_ for _ in ()).throw(AssertionError('no paid call'))\n"
             "runpy.run_module=lambda *a, **kw: sys.exit(retest.main(sys.argv[1:]))\n")
    # why: The runtime's gate stub must not intercept this subprocess; the launcher itself refuses paid work.
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(retest.subprocess, "run", runtime.real_run)
        output = _make("loop-retest", setup_code=setup)
    assert output.returncode == 0, output.stdout + output.stderr
    assert "Estimated cost: about $4.52" in output.stdout
    assert "Answer model: anthropic/claude-sonnet-5-5. Judge model: anthropic/claude-opus-5-5." in output.stdout
    with capsys.disabled():
        print("make loop-retest on a copy:\n" + output.stdout)


@pytest.mark.parametrize(("before_prompt", "after_prompt", "old", "new"), [
    ("prefix remove suffix", "prefix  suffix", "remove", ""),
    ("new: instruction old", "new: instruction new", "old", "new"),
    ("question old; instruction old", "question old; instruction new", "old", "new"),
])
def test_snapshot_reversal_allows_deletion_and_unchanged_matching_text(before_prompt, after_prompt, old, new) -> None:
    """Recording an edit may leave matching evidence text alone, and may delete the edited text."""
    before = (json.dumps({"case": "draft", "prompt": before_prompt}) + "\n").encode()
    after = (json.dumps({"case": "draft", "prompt": after_prompt}) + "\n").encode()
    retest.check_snapshots(before, after, old, new)


def test_reject_after_complete_retest_restores_exact_original_bytes(runtime) -> None:
    """Rejecting a measured edit restores the actual before-run prompt and snapshots byte for byte."""
    import hashlib

    from fastapi.testclient import TestClient

    from prompt_loop import history, result
    prompt = runtime.prompts / runtime.edit["file"]
    original = prompt.read_bytes(), runtime.snapshots.read_bytes()
    assert retest.main(["--confirm", "1"]) == 0
    row = history.check_chain(runtime.history)[-1]
    folder = Path(row["folder"])
    client = TestClient(result.create_app(row, history_path=runtime.history, root=runtime.root, token="token"))
    response = client.post("/token/choice", json={"value": "reject", "reason": "Too broad.",
                           "summary_sha256": hashlib.sha256((folder / "summary.json").read_bytes()).hexdigest()})
    assert response.status_code == 200
    assert (prompt.read_bytes(), runtime.snapshots.read_bytes()) == original
    assert history.check_chain(runtime.history)[-1]["reason"] == "Too broad."


def test_partial_comparison_run_keeps_paid_rows_and_restores_applied_edit(runtime, monkeypatch) -> None:
    """An after-side scoring error retains completed paid rows and restores prompt and snapshot bytes."""
    from deploydesk.offline import eval as evaluation
    from deploydesk.schema import SavedAnswer
    from prompt_loop import history
    original = (runtime.prompts / runtime.edit["file"]).read_bytes()
    actual = evaluation.run_evaluations
    saved = SavedAnswer.model_validate_json((Path(__file__).parent / "fixtures/saved_answer_2026_09_20.jsonl").read_bytes())
    def fail_after(cases, **kwargs):
        if runtime.edit["new_text"] in (runtime.prompts / runtime.edit["file"]).read_text():
            raise evaluation.IncompleteEvalError([saved], "TimeoutError")
        return actual(cases, **kwargs)
    monkeypatch.setattr(evaluation, "run_evaluations", fail_after)
    assert retest.main(["--confirm", "1"]) == 1
    path, = (runtime.root / "evals/results/loop/retests").glob("*/comparison-after.jsonl")
    assert len(retest.read_rows(path)) == 1
    assert history.check_chain(runtime.history)[-1]["kind"] == "deferred"
    assert (runtime.prompts / runtime.edit["file"]).read_bytes() == original
    assert runtime.snapshots.read_bytes() == runtime.original_snapshots


def test_no_approved_edit_refuses_without_estimate_or_client(runtime, capsys) -> None:
    """A later page-2 rejection removes an edit from the retest queue."""
    from prompt_loop import history
    history.append_row("fix_decision", history_path=runtime.history, change_id=runtime.edit["change_id"], approved=False,
                       reason="Not useful.", proposals_file="proposals.jsonl", proposals_sha256="sha")
    assert retest.main([]) == 1
    assert capsys.readouterr().out == "No approved prompt edit is waiting. Run make loop-next to see the next step.\n"
    runtime.factory.assert_not_called()


def test_answer_model_receives_rendered_old_then_new_prompt(runtime, monkeypatch) -> None:
    """The product graph sends each side's actual template text to the stand-in answer model."""
    from deploydesk import answer as product_answer
    from deploydesk import prompting
    from deploydesk.llm import LLMUsage
    from deploydesk.offline import eval as evaluation
    from deploydesk.retrieve import Chunk
    from prompt_loop import answer

    prompts: list[str] = []
    class StandInAnswerModel:
        """Record rendered prompts and report token counts without a provider connection."""
        usage = LLMUsage()
        def generate(self, prompt: str, **kwargs) -> str:
            """Return a valid handoff after retaining the exact prompt text."""
            prompts.append(prompt)
            self.usage = LLMUsage(self.usage.input_tokens + 100, self.usage.output_tokens + 20)
            return json.dumps({"text": "A billing specialist must answer.", "needs_escalation": True,
                               "confidence": 0.9, "citations": []})
    chunk = Chunk(doc_id="policy.md", chunk_id="policy.md::chunk-0", text="Billing policy supports this question.", score=1)
    monkeypatch.setattr(prompting, "files", lambda _: runtime.prompts)
    monkeypatch.setattr(answer, "run_adjudication", evaluation.run_adjudication)
    monkeypatch.setattr(evaluation, "build_llm_client", lambda _: StandInAnswerModel())
    monkeypatch.setattr(evaluation, "ingest_corpus", lambda **kw: None)
    monkeypatch.setattr(evaluation, "_validate_loaded_index_configuration", lambda _: None)
    monkeypatch.setattr(evaluation, "_run_details", lambda *a, **kw: evaluation.EvalRunDetails(
        embedding_model="stand-in", embedding_mode="hash", answer_window=8, candidate_fetch_count=32,
        chunk_labeled_case_count=0, wanted_chunk_count=0, vector_store="chroma", chroma_dir=runtime.root / "index",
        prompt_version=prompting.prompt_version(runtime.prompts)))
    monkeypatch.setattr(evaluation, "answer_with_trace", lambda question, **kw: product_answer.answer_with_trace(
        question, **kw, retriever=lambda *a: [chunk]))
    assert retest.main(["--confirm", "1"]) == 0
    first_new = next(index for index, prompt in enumerate(prompts) if runtime.edit["new_text"] in prompt)
    assert first_new > 0
    assert all(runtime.edit["old_text"] in prompt for prompt in prompts[:first_new])
    assert all(runtime.edit["new_text"] in prompt for prompt in prompts[first_new:])


def test_snapshot_change_outside_edit_is_failed_retest(runtime, monkeypatch) -> None:
    """An unrelated snapshot change produces a failed result and leaves the edit for page 3."""
    from fastapi.testclient import TestClient

    from prompt_loop import history, result
    def record():
        runtime.snapshots.write_text(json.dumps({"case": "draft", "prompt": "Unrelated change"}) + "\n")
    monkeypatch.setattr(history, "record_snapshots", record)
    assert retest.main(["--confirm", "1"]) == 0
    row = history.check_chain(runtime.history)[-1]
    assert row["kind"] == "retested" and row["verdict"] == "failed" and row["cause"] == "snapshot check"
    assert len(runtime.calls) == 3 and len(runtime.comparison_calls) == 1
    runtime.gate.assert_not_called()
    client = TestClient(result.create_app(row, history_path=runtime.history, root=runtime.root, token="token"))
    page = client.get("/token/").text
    assert "Verdict: failed. A prompt snapshot changed beyond the prompt edit, so the retest stopped before answering again." in page
    assert 'value="reject"' in page and 'value="accept"' not in page and 'value="keep"' not in page


def test_gate_environment_matches_shell_without_outer_make_settings(runtime, monkeypatch) -> None:
    """The gate keeps shell values and removes loaded dotenv values and the outer Make settings."""
    import os
    monkeypatch.setenv("DOTENV_ONLY", "from local file")
    monkeypatch.setenv("SHELL_ONLY", "keep me")
    removed = {"DOTENV_ONLY", "CONFIRM", "EMBEDDINGS", "VECTOR_STORE", "MAKEFLAGS", "MFLAGS", "MAKELEVEL"}
    for name in removed - {"DOTENV_ONLY"}:
        monkeypatch.setenv(name, "outer retest")
    monkeypatch.setattr(retest, "load_local_env", lambda: {"DOTENV_ONLY"})
    expected = {key: value for key, value in os.environ.items() if key not in removed}
    assert retest.main(["--confirm", "1"]) == 0
    actual = runtime.gate.call_args.kwargs.get("env")
    assert actual is not None
    assert set(actual) == set(expected)
    assert all(actual[key] == value for key, value in expected.items())


def test_deferred_reason_uses_only_error_type(runtime, monkeypatch, capsys) -> None:
    """History keeps the error type, while the terminal can explain its message."""
    from prompt_loop import history
    monkeypatch.setattr(history, "record_snapshots", Mock(side_effect=OSError("message for the terminal")))
    assert retest.main(["--confirm", "1"]) == 1
    assert history.check_chain(runtime.history)[-1]["reason"] == "OSError"
    assert "message for the terminal" in capsys.readouterr().out


def test_retest_refuses_missing_original_groups_file(runtime, capsys) -> None:
    """The original groups file supplies the answers-file link needed to find the draw."""
    runtime.groups.unlink()
    assert retest.main([]) == 1
    assert str(runtime.groups) in capsys.readouterr().out
    runtime.factory.assert_not_called()
    assert not runtime.calls


@pytest.mark.parametrize("ungraded", [False, True])
def test_retest_writers_print_no_standalone_retry_advice(runtime, capsys, ungraded) -> None:
    """A retest must not tell the person to grade a different answer file with loop-judge."""
    runtime.mode["ungraded"] = ungraded
    assert retest.main(["--confirm", "1"]) == 0
    output = capsys.readouterr().out
    assert "run make loop-judge CONFIRM=1 again" not in output
    assert "check the judge model settings with make loop-check" not in output



def test_retest_prints_requested_stage_lines_once(runtime, capsys) -> None:
    """Progress describes the work in the person's terms and retains its order."""
    runtime.mode["twice"] = True
    assert retest.main(["--confirm", "1"]) == 0
    lines = capsys.readouterr().out.splitlines()
    expected = ["Without the prompt edit: answering the target questions and held-out questions.",
                "Without the prompt edit: the judge model grades those answers.", "Without the prompt edit: answering the frozen 53 eval questions.",
                "Applying the prompt edit.", "Recording the prompt snapshots, and checking that only the prompt edit changed them.",
                "Running make check with the prompt edit applied.",
                "With the prompt edit: answering the target questions and held-out questions.", "With the prompt edit: the judge model grades those answers.",
                "With the prompt edit: answering the frozen 53 eval questions.",
                "With the prompt edit: a second answer for each frozen 53 eval question that started failing."]
    assert [line for line in lines if line in expected] == expected


def test_failed_gate_saves_output_and_prints_one_verdict(runtime, capsys) -> None:
    """A failed gate retains its terminal output and prints the failed verdict once."""
    from prompt_loop import history
    runtime.mode["gate"] = 1
    assert retest.main(["--confirm", "1"]) == 0
    row = history.check_chain(runtime.history)[-1]
    assert (Path(row["folder"]) / "make-check.txt").is_file()
    assert capsys.readouterr().out.count("Verdict: failed.") == 1


def test_retest_loads_corpus_only_for_first_answer_run(runtime, monkeypatch) -> None:
    """Repeated answers, the comparison questions and retries all reuse the first corpus load."""
    from deploydesk.offline import eval as evaluation
    from prompt_loop import answer
    flags = []
    original_answers, original_comparison = answer.run_adjudication, evaluation.run_evaluations
    def answers(*args, **kwargs):
        flags.append(kwargs.get("load_corpus_before_run", True))
        return original_answers(*args, **kwargs)
    def comparison(*args, **kwargs):
        flags.append(kwargs.get("load_corpus_before_run", True))
        return original_comparison(*args, **kwargs)
    monkeypatch.setattr(answer, "run_adjudication", answers)
    monkeypatch.setattr(evaluation, "run_evaluations", comparison)
    runtime.mode["twice"] = True
    assert retest.main(["--confirm", "1"]) == 0
    assert flags == [True, False, False, False, False, False, False, False, False]


@pytest.mark.parametrize("cutoff_in_53", [False, True])
def test_comparison_cutoffs_exclude_second_answers(runtime, monkeypatch, cutoff_in_53) -> None:
    """Before and after count the same 53 answers, while retry costs still count separately."""
    from deploydesk.offline import eval as evaluation
    from prompt_loop import history
    original = evaluation.run_evaluations
    def run(cases, **kwargs):
        report = original(cases, **kwargs)
        applied = runtime.edit["new_text"] in (runtime.prompts / runtime.edit["file"]).read_text()
        if len(cases) == 1 or (applied and cutoff_in_53):
            report.records[0]["trace"]["model_calls"]["draft"]["expanded_reply_calls"] = 1
            report.records[0]["trace"]["escalation_reason"] = "answer_truncated"
        return report
    monkeypatch.setattr(evaluation, "run_evaluations", run)
    runtime.mode["twice"] = True
    assert retest.main(["--confirm", "1"]) == 0
    row = history.check_chain(runtime.history)[-1]
    assert row["cutoffs"]["comparison_before"] == {"first": 0, "twice": 0}
    assert row["cutoffs"]["comparison_after"] == {"first": int(cutoff_in_53), "twice": int(cutoff_in_53)}
    assert row["cost"]["comparison_retry"] > 0
    retry = retest.read_rows(Path(row["folder"]) / "comparison-retry.jsonl")
    assert retry[0]["trace"]["model_calls"]["draft"]["expanded_reply_calls"] == 1


def test_shared_loop_names_are_public() -> None:
    """Modules call named public functions and question records, without test-only re-exports."""
    from deploydesk.offline import eval as evaluation
    from prompt_loop import history, judge, review
    assert hasattr(evaluation, "live_eval_configuration")
    assert hasattr(evaluation, "AdjudicationCase")
    assert hasattr(history, "history_lock")
    assert hasattr(review, "proposal_changes")
    assert hasattr(judge, "newest_file")
    assert not any(hasattr(review, name) for name in ("webbrowser", "uvicorn", "secrets"))


def test_edit_meeting_all_three_rules_passes(runtime) -> None:
    """The full retest saves a passed result after measuring both sides with stand-in models."""
    from prompt_loop import history
    assert retest.main(["--confirm", "1"]) == 0
    row = history.check_chain(runtime.history)[-1]
    assert row["kind"] == "retested" and row["verdict"] == "passed"
    assert row["rules"] == {"1": True, "2": True, "3": True}
    assert len(runtime.calls) == 6 and len(runtime.comparison_calls) == 2


def test_edit_failing_a_passing_question_twice_is_rejected(runtime) -> None:
    """Rule 3 rejects an edit on page 3 and restores the before-run prompt and snapshot bytes."""
    import hashlib

    from fastapi.testclient import TestClient

    from prompt_loop import history, result
    prompt = runtime.prompts / runtime.edit["file"]
    original = prompt.read_bytes(), runtime.snapshots.read_bytes()
    runtime.mode["twice"] = True
    assert retest.main(["--confirm", "1"]) == 0
    row = history.check_chain(runtime.history)[-1]
    assert row["verdict"] == "failed" and row["rules"] == {"1": True, "2": True, "3": False}
    folder = Path(row["folder"])
    client = TestClient(result.create_app(row, history_path=runtime.history, root=runtime.root, token="token"))
    response = client.post("/token/choice", json={"value": "reject", "reason": "Rule 3 broke.",
                           "summary_sha256": hashlib.sha256((folder / "summary.json").read_bytes()).hexdigest()})
    assert response.status_code == 200
    assert history.check_chain(runtime.history)[-1]["kind"] == "rejected"
    assert (prompt.read_bytes(), runtime.snapshots.read_bytes()) == original


@pytest.mark.parametrize("exit_code", [0, 1])
def test_gate_saves_output_and_prints_only_status_or_failure_tail(runtime, monkeypatch, capsys, exit_code) -> None:
    """The gate keeps all output in its file and shows only a pass line or the last 20 failure lines."""
    from types import SimpleNamespace
    from unittest.mock import MagicMock
    lines = [f"gate line {index}\n" for index in range(25)]
    lines[-1] = lines[-1].rstrip("\n")
    process = SimpleNamespace(stdout=iter(lines), wait=Mock(return_value=exit_code))
    context = MagicMock()
    context.__enter__.return_value = process
    def popen(*args, **kwargs):
        if kwargs["stdout"] != retest.subprocess.PIPE:
            kwargs["stdout"].write("".join(lines).encode())
        return context
    factory = Mock(side_effect=popen)
    monkeypatch.setattr(retest.subprocess, "Popen", factory)
    path = runtime.root / "make-check.txt"
    assert runtime.gate_original(root=runtime.root, output_path=path, env={"SHELL_ONLY": "keep"}) == exit_code
    assert factory.call_args.kwargs["env"] == {"SHELL_ONLY": "keep"}
    assert path.read_text() == "".join(lines)
    output = capsys.readouterr().out
    if exit_code:
        assert output == ("make check failed with the prompt edit applied, so the retest stopped. The last 20 lines of its output:\n"
                          + "".join(line.rstrip("\n") + "\n" for line in lines[-20:]))
    else:
        assert output == f"make check passed. Its output is in {path}.\n"


def test_edit_kept_for_later_is_picked_again_and_keeps_its_retested_row(runtime, capsys) -> None:
    """Keeping an unreproduced edit restores its files and preserves its result while allowing another retest."""
    import hashlib

    from fastapi.testclient import TestClient

    from prompt_loop import history, result
    prompt = runtime.prompts / runtime.edit["file"]
    original = prompt.read_bytes(), runtime.snapshots.read_bytes()
    runtime.mode["no_reproduce"] = True
    assert retest.main(["--confirm", "1"]) == 0
    rows = history.check_chain(runtime.history)
    retested = rows[-1]
    assert retested["kind"] == "retested" and retested["verdict"] is None
    assert retested["reproduced"] == 0 and not retested["ungraded"]
    history_before_keep = runtime.history.read_bytes()
    folder = Path(retested["folder"])
    client = TestClient(result.create_app(retested, history_path=runtime.history, root=runtime.root, token="token"))
    response = client.post("/token/choice", json={"value": "keep", "reason": "Try this edit later.",
                           "summary_sha256": hashlib.sha256((folder / "summary.json").read_bytes()).hexdigest()})
    assert response.status_code == 200
    rows = history.check_chain(runtime.history)
    assert rows[-1]["kind"] == "deferred" and rows[-1]["change_id"] == runtime.edit["change_id"]
    assert [row for row in rows if row["kind"] == "retested"] == [retested]
    assert runtime.history.read_bytes().startswith(history_before_keep)
    assert (prompt.read_bytes(), runtime.snapshots.read_bytes()) == original
    approved = retest.approved_edit(rows)
    assert approved is not None
    assert approved["change_id"] == runtime.edit["change_id"]
    capsys.readouterr()
    assert retest.main([]) == 0
    assert "Prompt edit to retest: change-0001, answer_draft.txt." in capsys.readouterr().out.splitlines()


def _judgment_file(runtime, folder, name, rows):
    path = runtime.root / "evals" / folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    return path


def _handoff_scenario(runtime, monkeypatch, *, expected, before, after, retry, case_id=None):
    from deploydesk.offline import eval as evaluation
    case = next(case for case in runtime.comparison if case.expects_escalation is expected
                and (case_id is None or case.id == case_id))
    original = evaluation.run_evaluations
    def run(cases, **kwargs):
        report = original(cases, **kwargs)
        applied = runtime.edit["new_text"] in (runtime.prompts / runtime.edit["file"]).read_text()
        for row in report.records:
            if row["case_id"] == case.id:
                row["needs_escalation"] = (retry if len(cases) == 1 else after) if applied else before
                row["checks"]["escalation_accuracy"] = row["needs_escalation"] is expected
                row["escalation_error"] = escalation_direction(expects_escalation=expected, needs_escalation=row["needs_escalation"])
                row["passed"] = all(row["checks"].values())
        return report
    monkeypatch.setattr(evaluation, "run_evaluations", run)
    return case.id


def _saved_result(runtime):
    from fastapi.testclient import TestClient

    from prompt_loop import history, result
    row = history.check_chain(runtime.history)[-1]
    client = TestClient(result.create_app(row, history_path=runtime.history, root=runtime.root, token="token"))
    return row, client.get("/token/").text


def test_handoff_is_scored_against_answer_key(runtime, monkeypatch):
    """An unneeded handoff fails once; a successful second answer preserves rule 3."""
    case_id = _handoff_scenario(runtime, monkeypatch, expected=False, before=False, after=True, retry=False)
    assert retest.main(["--confirm", "1"]) == 0
    row, page = _saved_result(runtime)
    assert row["comparison"]["changed"][case_id] == {"before": True, "after": False, "retry": True}
    assert row["rules"]["3"] is True
    assert "judgment scored this handoff" not in page


def test_invoice_duplicate_handoff_fails_despite_older_label(runtime, monkeypatch):
    """A tool_invoice_duplicate handoff fails against golden_53.jsonl, whatever the 2026-08-01 label says."""
    import shutil

    from prompt_loop import history
    case_id = _handoff_scenario(runtime, monkeypatch, expected=False, before=True, after=False,
                                retry=False, case_id="tool_invoice_duplicate")
    labels = runtime.root / "evals/labels"
    shutil.copytree(history.ROOT / "evals/labels", labels)
    assert any(row.get("case_id") == case_id and row.get("needs_escalation") is True
               for path in labels.glob("*.jsonl") for row in retest.read_rows(path))
    originals = {path: path.read_bytes() for path in labels.glob("*.jsonl")}
    assert retest.main(["--confirm", "1"]) == 0
    row, page = _saved_result(runtime)
    assert row["comparison"]["changed"][case_id] == {"before": False, "after": True, "retry": None}
    assert row["comparison"]["before_passes"] == 52 and row["comparison"]["after_passes"] == 53
    assert len(runtime.comparison_calls) == 2
    assert "judgment scored this handoff" not in page
    assert page.count("Code checks failed: escalation_accuracy.") == 1
    assert page.count("Unneeded handoff: DeployDesk handed off this question, but its answer key expects no handoff.") == page.count("Code checks failed: escalation_accuracy.")
    assert all(path.read_bytes() == data for path, data in originals.items())


def test_new_unneeded_handoff_breaks_rule_three(runtime, monkeypatch):
    """Two unneeded handoffs break rule 3 regardless of an older label asking for one."""
    case_id = _handoff_scenario(runtime, monkeypatch, expected=False, before=False, after=True,
                                retry=True, case_id="tool_invoice_duplicate")
    _judgment_file(runtime, "labels", "label.jsonl", [{"case_id": case_id, "needs_escalation": True}])
    assert retest.main(["--confirm", "1"]) == 0
    row, page = _saved_result(runtime)
    assert row["comparison"]["changed"][case_id] == {"before": True, "after": False, "retry": False}
    assert row["rules"]["3"] is False and row["verdict"] == "failed"
    assert runtime.comparison_calls[-1] == [case_id]
    assert all(f'value="{value}"' in page for value in ("accept", "reject", "keep"))
    assert f"Rule 3: frozen 53 eval questions failed twice: {case_id}." in page
    assert page.count("Code checks failed: escalation_accuracy.") == 2
    assert page.count("Unneeded handoff: DeployDesk handed off this question, but its answer key expects no handoff.") == page.count("Code checks failed: escalation_accuracy.")


def test_disagreeing_judgments_do_not_stop_retest(runtime):
    """Conflicting old judgments neither stop a retest nor enter its saved result."""
    case_id = runtime.comparison[0].id
    paths = [_judgment_file(runtime, "labels", "label.jsonl", [{"case_id": case_id, "needs_escalation": False}]),
             _judgment_file(runtime, "adjudications", "decision.jsonl", [{"case_id": case_id, "escalation_necessary": "necessary"}])]
    originals = {path: path.read_bytes() for path in paths}
    assert retest.main(["--confirm", "1"]) == 0
    row, _ = _saved_result(runtime)
    assert row["verdict"] == "passed"
    assert "judged_handoffs" not in row and "judgment_files" not in row
    assert all(path.read_bytes() == data for path, data in originals.items())


@pytest.mark.parametrize("failure", [None, "gate", "snapshot"])
def test_retested_row_names_question_set_and_hash(runtime, failure, monkeypatch):
    """Both records name the checked question set, including after a failed code or snapshot check."""
    from prompt_loop import history
    if failure == "gate":
        runtime.mode["gate"] = 1
    if failure == "snapshot":
        monkeypatch.setattr(history, "record_snapshots", lambda: runtime.snapshots.write_text("{}\n"))
    assert retest.main(["--confirm", "1"]) == 0
    row = history.check_chain(runtime.history)[-1]
    summary = json.loads((Path(row["folder"]) / "summary.json").read_text())
    for record in (row, summary):
        assert "judged_handoffs" not in record and "judgment_files" not in record
        assert record["dataset_path"] == "evals/datasets/golden_53.jsonl"
        assert record["dataset_sha256"] == hashlib.sha256((runtime.root / record["dataset_path"]).read_bytes()).hexdigest()


@pytest.mark.parametrize("old_keys", [False, True])
def test_before_run_reuse_requires_checked_question_set_hash(runtime, old_keys):
    """A retest reuses a matching run scored against golden_53.jsonl, but not one scored against comparison_53.jsonl."""
    from deploydesk.offline import eval as evaluation
    from prompt_loop import history
    path = runtime.root / "evals/results/prior.jsonl"
    evaluation.write_results(evaluation.run_evaluations(runtime.comparison,
                             dataset_path=runtime.root / "evals/datasets/golden_53.jsonl"), results_path=path)
    if old_keys:
        old_hash = hashlib.sha256((history.ROOT / "evals/datasets/comparison_53.jsonl").read_bytes()).hexdigest()
        records = retest.read_rows(path)
        for record in records:
            record["dataset_sha256"] = old_hash
        path.write_text("".join(json.dumps(record) + "\n" for record in records))
    original = path.read_bytes()
    runtime.comparison_calls.clear()
    assert retest.main(["--confirm", "1"]) == 0
    row, _ = _saved_result(runtime)
    assert row["comparison"]["reused"] is (not old_keys)
    assert len(runtime.comparison_calls) == (2 if old_keys else 1)
    if not old_keys:
        assert (Path(row["folder"]) / "comparison-before.jsonl").read_bytes() == original
    assert path.read_bytes() == original


@pytest.mark.parametrize("key, value", [
    ("judged_handoffs", []), ("judged_handoffs", {"question": 1}), ("judged_handoffs", {"question": None}),
    ("judgment_files", []), ("judgment_files", {"file": False}), ("judgment_files", {"file": "A" * 64}),
    ("judgment_files", {"file": "g" * 64}), ("judgment_files", {"file": "a" * 63}),
])
def test_history_rejects_invalid_judgment_fields(runtime, key, value):
    """History rejects non-boolean judgments and malformed file hashes before writing a row."""
    from prompt_loop import history
    assert retest.main(["--confirm", "1"]) == 0
    fields = {name: item for name, item in history.check_chain(runtime.history)[-1].items()
              if name not in {"kind", "number", "previous_sha256", "recorded_at"}}
    fields[key] = value
    original = runtime.history.read_bytes()
    with pytest.raises(history.HistoryError, match=key):
        history.append_row("retested", history_path=runtime.history, **fields)
    assert runtime.history.read_bytes() == original


def test_history_accepts_old_retested_row_without_judgment_fields(runtime):
    """Earlier retest rows remain readable without either new field, including the real saved row."""
    from prompt_loop import history
    assert retest.main(["--confirm", "1"]) == 0
    fields = {name: item for name, item in history.check_chain(runtime.history)[-1].items()
              if name not in {"kind", "number", "previous_sha256", "recorded_at", "judged_handoffs", "judgment_files", "dataset_path", "dataset_sha256"}}
    history.append_row("retested", history_path=runtime.history, **fields)
    assert "judged_handoffs" not in history.check_chain(runtime.history)[-1]
    assert any(row["kind"] == "retested" and "judged_handoffs" not in row
               for row in history.check_chain(history.DEFAULT_HISTORY_PATH))


def test_history_accepts_old_retested_row_with_judgments(runtime):
    """A retested row in the ADR-0048 format, with judgments and no question set fields, still passes the history check."""
    from prompt_loop import history
    assert retest.main(["--confirm", "1"]) == 0
    fields = {name: item for name, item in history.check_chain(runtime.history)[-1].items()
              if name not in {"kind", "number", "previous_sha256", "recorded_at", "dataset_path", "dataset_sha256"}}
    fields.update(judged_handoffs={"question": True}, judgment_files={"labels.jsonl": "a" * 64})
    saved = history.append_row("retested", history_path=runtime.history, **fields)
    assert history.check_chain(runtime.history)[-1] == saved


@pytest.mark.parametrize("source", ["labels", "adjudications"])
def test_invalid_judgment_file_is_not_read(runtime, monkeypatch, source):
    """Retests never open old judgments, including files that cannot be parsed or read."""
    path = _judgment_file(runtime, source, "bad.jsonl", [])
    path.write_text("not JSON")
    read = Path.read_bytes
    def read_bytes(self):
        assert self != path, "Retests must not read old judgments."
        return read(self)
    monkeypatch.setattr(Path, "read_bytes", read_bytes)
    assert retest.main(["--confirm", "1"]) == 0


@pytest.mark.parametrize("key, value", [
    ("dataset_path", ""), ("dataset_path", False), ("dataset_sha256", None),
    ("dataset_sha256", "A" * 64), ("dataset_sha256", "g" * 64), ("dataset_sha256", "a" * 63),
])
def test_history_rejects_invalid_question_set_fields(runtime, key, value):
    """New retest fields must name a file and a valid SHA-256; earlier rows need neither."""
    from prompt_loop import history
    assert retest.main(["--confirm", "1"]) == 0
    fields = {name: item for name, item in history.check_chain(runtime.history)[-1].items()
              if name not in {"kind", "number", "previous_sha256", "recorded_at"}}
    fields[key] = value
    original = runtime.history.read_bytes()
    with pytest.raises(history.HistoryError, match=key):
        history.append_row("retested", history_path=runtime.history, **fields)
    assert runtime.history.read_bytes() == original


def test_retest_asks_typed_question_from_drawn_answers_file(runtime) -> None:
    """A typed question needs no prewritten question-set entry to be asked on both retest sides."""
    files = runtime
    history.append_row("fix_decision", history_path=files.history, change_id=files.edit["change_id"], approved=False,
        reason="Use the typed question.", proposals_file=str(files.proposals), proposals_sha256="sha")
    fields = {key: files.edit[key] for key in ("file", "old_text", "new_text", "reason")}
    files.edit = history.append_row("suggested", history_path=files.history, targets=["log-request-123"], **fields)
    typed = files.source_answers[0].model_copy(update={"case_id": "log-request-123", "defect_class": "unlabeled",
                                                       "question": "Can my typed request be retested?"})
    _record_pass(files.root, files.edit, [typed] + files.source_answers[-6:], files.history)
    assert retest.main(["--confirm", "1"]) == 0
    asked = [case for cases in files.asked for case in cases if case.id == "log-request-123"]
    assert len(asked) == 6
    assert all(case.question == typed.question and case.defect_class == "unlabeled" for case in asked)


def test_retest_refuses_changed_answers_file(runtime, capsys) -> None:
    """One extra byte after the draw stops the retest before an estimate or paid calls."""
    runtime.source.write_bytes(runtime.source.read_bytes() + b" ")
    assert retest.main(["--confirm", "1"]) == 1, "Changed saved-answer bytes must stop the retest."
    assert capsys.readouterr().out == ("The draw's answers file has changed since the draw; restore its exact bytes before make loop-retest.\n")
    runtime.factory.assert_not_called()
    assert not runtime.calls


@pytest.mark.parametrize("problem", ["missing_draw", "missing_answers", "missing_target", "missing_held", "conflict", "overlap", "no_proposal", "changed_groups"])
def test_retest_refuses_broken_draw_links(runtime, problem, capsys) -> None:
    """All questions must come from the approved suggestion's unchanged saved evidence."""
    files = runtime
    if problem == "missing_draw":
        # why: A different groups hash names a pass whose history has no draw.
        data = json.loads(files.groups.read_bytes())
        data["answers_sha256"] = "f" * 64
        files.groups.write_text(json.dumps(data))
    elif problem == "missing_answers":
        files.source.unlink()
    elif problem in {"missing_target", "missing_held", "conflict", "overlap"}:
        answers = list(files.source_answers)
        if problem == "missing_target":
            answers.pop(0)
        elif problem == "missing_held":
            answers.pop()
        elif problem == "conflict":
            answers.append(answers[0].model_copy(update={"question": "Different question?"}))
        else:
            files.edit["targets"] = ["held-0"]
        _record_pass(files.root, files.edit, answers, files.history)
    elif problem == "no_proposal":
        files.proposals.write_text('{"change_ids": []}\n')
    else:
        files.groups.write_bytes(files.groups.read_bytes() + b" ")
    if problem == "missing_draw":
        proposal = json.loads(files.proposals.read_bytes())
        proposal["groups_sha256"] = hashlib.sha256(files.groups.read_bytes()).hexdigest()
        files.proposals.write_text(json.dumps(proposal) + "\n")
    if problem in {"missing_draw", "no_proposal"}:
        history.append_row("fix_decision", history_path=files.history, change_id=files.edit["change_id"], approved=True,
            reason="", proposals_file=str(files.proposals.relative_to(files.root)),
            proposals_sha256=hashlib.sha256(files.proposals.read_bytes()).hexdigest())
    # why: The overlap test changes the selected suggestion in memory; all other cases use history's suggestion.
    if problem == "overlap":
        with pytest.raises(ValueError, match="also held out"):
            retest.drawn_questions(files.edit, history.check_chain(files.history), root=files.root)
        return
    assert retest.main(["--confirm", "1"]) == 1
    output = capsys.readouterr().out
    assert {"missing_draw": "no held-out draw", "missing_answers": "missing or unreadable",
            "missing_target": "is missing from the draw", "missing_held": "is missing from the draw",
            "conflict": "conflicting saved text", "no_proposal": "no saved proposal", "changed_groups": "groups file has changed"}[problem] in output
    assert "Estimated cost" not in output
    files.factory.assert_not_called()
    assert not files.calls


def test_retest_refuses_proposals_redirected_to_a_different_draw(runtime, capsys) -> None:
    """Approval fixes the pass used to retest; valid hashes of another pass cannot change that choice."""
    files = runtime
    original_proposals = files.proposals.read_bytes()
    original = json.loads(files.groups.read_bytes())
    changed_answers = [answer.model_copy(update={"question": answer.question + " Different pass."}) for answer in files.source_answers]
    source = files.source.with_name("other-answers.jsonl")
    source.write_text("".join(answer.model_dump_json() + "\n" for answer in changed_answers))
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    history.append_row("held_out_drawn", history_path=files.history,
        answers_file=str(source.relative_to(files.root)), answers_sha256=digest, seed=48,
        question_ids=[f"held-{index}" for index in range(6)])
    other = files.groups.with_name("other-groups.json")
    original.update(answers_file=str(source.relative_to(files.root)), answers_sha256=digest)
    other.write_text(json.dumps(original))
    proposal = json.loads(original_proposals)
    proposal.update(groups_file=str(other.relative_to(files.root)), groups_sha256=hashlib.sha256(other.read_bytes()).hexdigest())
    files.proposals.write_text(json.dumps(proposal) + "\n")
    assert retest.main(["--confirm", "1"]) == 1
    assert capsys.readouterr().out == ("The approved prompt edit's proposals file has changed since approval; restore its recorded bytes before make loop-retest.\n")
    assert not files.calls
    files.factory.assert_not_called()


def test_retest_uses_approved_proposals_prefix_after_later_appends(runtime) -> None:
    """Later proposals cannot redirect an already approved suggestion to another pass."""
    with runtime.proposals.open("ab") as stream:
        stream.write((json.dumps({"change_ids": [runtime.edit["change_id"]], "groups_file": "not-the-approved-pass.json"}) + "\n").encode())
    assert retest.main([]) == 0
    runtime.factory.assert_not_called()
    assert not runtime.calls


def test_retest_refuses_target_text_matching_held_out_under_another_id(runtime, capsys) -> None:
    """A target and a held-out question cannot share text through different ids or spacing."""
    files = runtime
    answers = list(files.source_answers)
    target = answers[0]
    answers[-1] = answers[-1].model_copy(update={"question": "  " + "\n\t ".join(target.question.upper().split()) + "  "})
    _record_pass(files.root, files.edit, answers, files.history)
    assert retest.main([]) == 1, "Matching target and held-out text must stop the retest before its estimate."
    assert capsys.readouterr().out == "A target question is also held out; check the original pass before make loop-retest.\n"
    files.factory.assert_not_called()
    assert not files.calls


def test_run_check_keeps_saved_results_unchanged_until_gate_exits(tmp_path, monkeypatch) -> None:
    """The gate must finish before its output appears beside the retest's saved answers."""
    from contextlib import contextmanager
    from types import SimpleNamespace

    from conftest import _saved_results_snapshot

    root = tmp_path / "checkout"
    results = root / "evals/results"
    output = results / "loop/retests/example-change/make-check.txt"
    output.parent.mkdir(parents=True)
    (results / "saved-answer.jsonl").write_text("Keep these saved bytes.\n")
    before = _saved_results_snapshot(results)
    temporary_paths = []

    @contextmanager
    def gate(arguments, **options):
        """Write stand-in gate output while checking the saved-results guard would still pass."""
        assert not output.exists(), "The final gate log must not exist while make check is running."
        assert _saved_results_snapshot(results) == before
        stream = options["stdout"]
        temporary_paths.append(Path(stream.name))
        assert not temporary_paths[-1].resolve().is_relative_to(root)
        stream.write(b"Gate output.\n")
        stream.flush()
        assert _saved_results_snapshot(results) == before
        yield SimpleNamespace(wait=lambda: 0)
        assert _saved_results_snapshot(results) == before

    monkeypatch.setattr(retest.subprocess, "Popen", gate)
    assert retest.run_check(root=root, output_path=output, env={}) == 0
    assert output.read_bytes() == b"Gate output.\n"
    assert not temporary_paths[0].exists()


def test_run_check_refuses_existing_output_before_starting_gate(tmp_path, monkeypatch) -> None:
    """A previous gate log must keep its bytes, without starting another gate."""
    output = tmp_path / "make-check.txt"
    output.write_bytes(b"Earlier gate output.\n")
    process = Mock(side_effect=AssertionError("The gate must not start."))
    monkeypatch.setattr(retest.subprocess, "Popen", process)
    with pytest.raises(FileExistsError):
        retest.run_check(root=tmp_path, output_path=output, env={})
    process.assert_not_called()
    assert output.read_bytes() == b"Earlier gate output.\n"


def test_run_check_preserves_output_created_while_gate_runs(tmp_path, monkeypatch) -> None:
    """A log created by another caller during the gate must not be replaced at the final transfer."""
    from contextlib import contextmanager
    from types import SimpleNamespace

    output = tmp_path / "make-check.txt"

    @contextmanager
    def gate(*arguments, **options):
        """Create another caller's log after the initial check, then finish the stand-in gate."""
        options["stdout"].write(b"This gate's output.\n")
        output.write_bytes(b"Another caller's output.\n")
        yield SimpleNamespace(wait=lambda: 0)

    monkeypatch.setattr(retest.subprocess, "Popen", gate)
    with pytest.raises(FileExistsError):
        retest.run_check(root=tmp_path, output_path=output, env={})
    assert output.read_bytes() == b"Another caller's output.\n"
