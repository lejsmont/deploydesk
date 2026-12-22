"""Check each next-step state and the specified priority without model calls or writes."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from deploydesk.data_version import data_version
from prompt_loop import history, next_step


@pytest.fixture
def next_files(tmp_path: Path, monkeypatch) -> SimpleNamespace:
    """Create a prompt history, saved answers, grouped failure and usable suggestion in copies."""
    monkeypatch.setattr(history, "ROOT", tmp_path)
    prompts = tmp_path / "src/deploydesk/prompts"
    prompts.mkdir(parents=True)
    for name in history.ANSWER_PROMPT_FILES:
        (prompts / name).write_text("old")
    path = tmp_path / "prompt_loop/data/history.jsonl"
    history.start_history(path, prompts)
    directory = tmp_path / "evals/results/loop"
    directory.mkdir(parents=True)
    answers = directory / "a-answers.jsonl"
    answers.write_text('{"case_id":"target"}\n')
    judge = directory / "b-judge.jsonl"
    judge.write_text(json.dumps({"artifact_sha256": hashlib.sha256(answers.read_bytes()).hexdigest()}) + "\n")
    groups = directory / "b-groups.json"
    saved = {"judge_file": str(judge), "judge_sha256": "sha", "answers_file": str(answers),
             "answers_sha256": hashlib.sha256(answers.read_bytes()).hexdigest(), "prompt_version": "v", "data_version": data_version(), "answer_provider": "p", "answer_model": "a",
             "judge_provider": "p", "judge_model": "j", "judge_prompt_version": "v", "counts": {},
             "failures": [{"answer_index": 0, "question_id": "target", "kinds": ["missed handoff"],
                           "prompt_files": ["answer_draft.txt"]}], "flags": [],
             "groups": [{"id": "g1", "kind": "missed handoff", "topic": None, "failures": [0]}]}
    groups.write_text(json.dumps(saved))
    history.append_row("problem_decision", history_path=path, groups_file=history.display_path(groups),
                       groups_sha256=hashlib.sha256(groups.read_bytes()).hexdigest(), answer_index=0,
                       question_id="target", real=True, judge_provider="p", judge_model="j", judge_prompt_version="v")
    history.append_row("held_out_drawn", history_path=path, answers_file=str(answers.relative_to(tmp_path)),
                       answers_sha256=hashlib.sha256(answers.read_bytes()).hexdigest(), seed=47,
                       question_ids=[f"held-{index}" for index in range(6)])
    edit = history.append_row("suggested", history_path=path, file="answer_draft.txt", old_text="old",
                              new_text="new", reason="Fix.", targets=["target"])
    proposals = directory / "b-proposals.jsonl"
    proposals.write_text(json.dumps({"group_id": "g1", "status": "proposed", "change_ids": [edit["change_id"]]}) + "\n")
    monkeypatch.setattr(next_step, "git", lambda *args: "")
    return SimpleNamespace(root=tmp_path, prompts=prompts, history=path, answers=answers, judge=judge,
                           groups=groups, proposals=proposals, edit=edit)


@pytest.mark.parametrize(("state", "command"), [
    (1, "make loop-record-edit"), (2, "git restore -- src/deploydesk/prompts/answer_draft.txt"),
    (3, "make loop-result"), (4, "make loop-retest, to see the cost, then make loop-retest CONFIRM=1."),
    (5, "make loop-judge, to see the cost, then make loop-judge CONFIRM=1."),
    (6, "make loop-review"), (7, "make loop-propose, to see the cost, then make loop-propose CONFIRM=1."),
    (8, "make loop-review"), (9, "make loop-answer, to see the cost, then make loop-answer CONFIRM=1."),
])
def test_next_step_state(next_files, state: int, command: str) -> None:
    """The first matching state supplies the exact next command; reads leave every file unchanged."""
    files = next_files
    if state in (2, 3, 4):
        history.append_row("fix_decision", history_path=files.history, change_id=files.edit["change_id"],
                           approved=True, reason="", proposals_file=str(files.proposals), proposals_sha256="sha")
    if state in (2, 3):
        history.apply_edit("answer_draft.txt", "old", "new", change_id=files.edit["change_id"],
                           history_path=files.history, prompt_dir=files.prompts)
    if state == 1:
        (files.prompts / "answer_draft.txt").write_text("outside edit")
    if state == 3:
        from prompt_loop.tests.retest_helpers import _measure
        summary = _measure()
        summary.update(base_commit="base", folder="folder", files={}, cutoffs={}, comparison={}, cost={},
                       answer_provider="p", answer_model="a", judge_provider="p", judge_model="j",
                       prompt_version_before="v1", prompt_version_after="v2", judge_prompt_version="jv")
        history.append_row("retested", history_path=files.history, change_id=files.edit["change_id"], **summary)
    if state == 5:
        files.judge.unlink()
    if state == 6:
        files.groups.unlink()
    if state == 7:
        files.proposals.unlink()
    if state == 9:
        files.answers.unlink()
    before = {path: path.read_bytes() for path in files.root.rglob("*") if path.is_file()}
    description, actual = next_step.next_step(files.root)
    expected = {1: "differs from the history", 2: "applied with no retest result", 3: "waiting for your decision on page 3",
                4: "approved and waiting for a retest", 5: "have no verdicts file", 6: "need review on page 1",
                7: "has no usable reply", 8: "has no choice on page 2", 9: "No saved answers"}
    assert expected[state] in description
    assert command in actual
    assert {path: path.read_bytes() for path in files.root.rglob("*") if path.is_file()} == before


def test_approved_dirty_tree_names_commit_then_retest(next_files, monkeypatch) -> None:
    """Commit the approved edit before paying to measure a base that does not contain it yet."""
    files = next_files
    history.append_row("fix_decision", history_path=files.history, change_id=files.edit["change_id"], approved=True,
                       reason="", proposals_file=str(files.proposals), proposals_sha256="sha")
    monkeypatch.setattr(next_step, "git", lambda *a: " M prompt_loop/data/history.jsonl")
    state, command = next_step.next_step(files.root)
    assert "approved" in state
    assert "git add -- prompt_loop/data/history.jsonl" in command
    assert "git commit" in command and "make loop-retest, to see the cost" in command


def test_next_main_prints_only_two_lines_and_read_error(next_files, capsys) -> None:
    """The command's ordinary output contains only state and next command; read errors name the file."""
    assert next_step.main(["--root", str(next_files.root)]) == 0
    assert capsys.readouterr().out == ("Where the loop stands: A suggested prompt edit has no choice on page 2.\n"
                                        "Next: make loop-review\n")
    next_files.history.unlink()
    assert next_step.main(["--root", str(next_files.root)]) == 1
    assert "History is missing" in capsys.readouterr().out


def test_unanswered_failure_returns_to_page_one(next_files) -> None:
    """An existing groups file still needs page 1 when a listed failure has no decision."""
    files = next_files
    saved = json.loads(files.groups.read_bytes())
    saved["failures"].append(dict(saved["failures"][0], answer_index=1))
    files.groups.write_text(json.dumps(saved))
    assert next_step.next_step(files.root) == ("A failure has no answer on page 1", "make loop-review")


def test_completed_saved_answers_suggest_new_answers(next_files) -> None:
    """Once every suggestion has a choice and none is approved, the next step collects new answers."""
    files = next_files
    history.append_row("fix_decision", history_path=files.history, change_id=files.edit["change_id"], approved=False,
                       reason="Not useful.", proposals_file=str(files.proposals), proposals_sha256="sha")
    assert next_step.next_step(files.root) == ("The saved answers have no further step waiting",
                                               "make loop-answer, to see the cost, then make loop-answer CONFIRM=1.")


def test_first_differing_file_gets_record_command(next_files) -> None:
    """State 1 gives a runnable command for the first prompt that differs from history."""
    files = next_files
    (files.prompts / "answer_repair.txt").write_text("outside edit")
    (files.prompts / "reviewer.txt").write_text("another outside edit")
    _, command = next_step.next_step(files.root)
    assert command == 'make loop-record-edit FILE=answer_repair.txt REASON="explain the hand edit"'


def test_applied_restore_command_is_conditional(next_files) -> None:
    """The recovery command reminds the person to check whether a retest is still running."""
    files = next_files
    history.apply_edit("answer_draft.txt", "old", "new", change_id=files.edit["change_id"],
                       history_path=files.history, prompt_dir=files.prompts)
    _, command = next_step.next_step(files.root)
    assert command.startswith("if no retest is running, git restore --")


def test_approved_unrelated_changes_are_named(next_files, monkeypatch) -> None:
    """History-only commit advice does not hide unrelated changes that would still block the retest."""
    files = next_files
    history.append_row("fix_decision", history_path=files.history, change_id=files.edit["change_id"], approved=True,
                       reason="", proposals_file=str(files.proposals), proposals_sha256="sha")
    monkeypatch.setattr(next_step, "git", lambda *a: " M unrelated.py\n?? loose.txt")
    _, command = next_step.next_step(files.root)
    assert command == ("commit or remove these first: unrelated.py, loose.txt, then make loop-retest, to see the cost, "
                       "then make loop-retest CONFIRM=1.")


def test_next_step_names_draw_after_page_1(next_files, capsys) -> None:
    """A fresh pass with real failures and no proposer outcome needs its draw before proposing."""
    files = next_files
    files.proposals.unlink()
    # why: A new answer byte gives this pass a new SHA-256 while keeping its page-1 decision valid.
    files.answers.write_text(files.answers.read_text() + "\n")
    digest = hashlib.sha256(files.answers.read_bytes()).hexdigest()
    files.judge.write_text(json.dumps({"artifact_sha256": digest}) + "\n")
    saved = json.loads(files.groups.read_bytes())
    saved["answers_sha256"] = digest
    files.groups.write_text(json.dumps(saved))
    history.append_row("problem_decision", history_path=files.history, groups_file=history.display_path(files.groups),
                       groups_sha256=hashlib.sha256(files.groups.read_bytes()).hexdigest(), answer_index=0,
                       question_id="target", real=True, judge_provider="p", judge_model="j", judge_prompt_version="v")
    assert next_step.main(["--root", str(files.root)]) == 0
    assert capsys.readouterr().out == ("Where the loop stands: The newest saved answers need a held-out draw.\n"
                                        "Next: make loop-split SEED=<number>\n")


@pytest.mark.parametrize("has_failures", [True, False], ids=["all_not_real", "no_failures"])
def test_next_step_collects_new_answers_without_real_failures_or_draw(next_files, has_failures) -> None:
    """A completed page 1 with no real failures needs new answers, even without a held-out draw."""
    files = next_files
    # why: Start a fresh copied history so neither a draw nor an earlier suggestion can finish the pass.
    files.history.unlink()
    history.start_history(files.history, files.prompts)
    files.proposals.unlink()
    if has_failures:
        history.append_row("problem_decision", history_path=files.history,
            groups_file=history.display_path(files.groups), groups_sha256=hashlib.sha256(files.groups.read_bytes()).hexdigest(),
            answer_index=0, question_id="target", real=False, judge_provider="p", judge_model="j", judge_prompt_version="v")
    else:
        saved = json.loads(files.groups.read_bytes())
        saved.update(failures=[], groups=[])
        files.groups.write_text(json.dumps(saved))
    assert next_step.next_step(files.root) == (
        "The saved answers have no further step waiting",
        "make loop-answer, to see the cost, then make loop-answer CONFIRM=1.",
    ), "A pass with no real failures must collect new answers without a draw."


def test_next_step_skips_draw_for_finished_pass_with_proposer_outcome(next_files) -> None:
    """A completed pass from before held-out draws existed should collect new answers."""
    files = next_files
    files.history.unlink()
    history.start_history(files.history, files.prompts)
    history.append_row("problem_decision", history_path=files.history,
        groups_file=history.display_path(files.groups), groups_sha256=hashlib.sha256(files.groups.read_bytes()).hexdigest(),
        answer_index=0, question_id="target", real=True, judge_provider="p", judge_model="j", judge_prompt_version="v")
    edit = history.append_row("suggested", history_path=files.history, file="answer_draft.txt", old_text="old",
        new_text="new", reason="Fix.", targets=["target"])
    history.append_row("fix_decision", history_path=files.history, change_id=edit["change_id"], approved=False,
        reason="Not useful.", proposals_file=str(files.proposals),
        proposals_sha256=hashlib.sha256(files.proposals.read_bytes()).hexdigest())
    assert next_step.next_step(files.root) == (
        "The saved answers have no further step waiting",
        "make loop-answer, to see the cost, then make loop-answer CONFIRM=1.",
    ), "A finished pass with a proposer outcome must not require a new held-out draw."
