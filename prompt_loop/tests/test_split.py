"""Check per-pass draws from saved answers, without model calls or changes to recorded history."""

from __future__ import annotations

import hashlib
import random
from pathlib import Path
from types import SimpleNamespace

import pytest

from prompt_loop import group, history, review, split
from prompt_loop.tests._commands import _make
from prompt_loop.tests.test_group import _save
from prompt_loop.tests.test_group import runtime as group_runtime


@pytest.fixture
def draw_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Save nine passed questions, a false alarm with a passed repeat, and an older-prompt repeat."""
    files = group_runtime.__wrapped__(tmp_path, monkeypatch)
    for module in (group, history, review):
        monkeypatch.setattr(module, "ROOT", tmp_path)
    files.history = tmp_path / "history.jsonl"
    history.start_history(files.history)
    base_answer, base_judge = files.answers[0], files.judges[0]
    files.answers, files.judges = [], []
    for question_id in [*(f"q{index}" for index in range(9)), "false-alarm", "false-alarm", "old", "old"]:
        answer = base_answer.model_copy(deep=True)
        answer.case_id, answer.question = question_id, f"Question {question_id}?"
        answer.defect_class = "unlabeled"
        files.answers.append(answer)
        files.judges.append(dict(base_judge, case_id=question_id, escalation_direction="none"))
    files.judges[-4]["escalation_direction"] = "missed"
    files.answers[-1].prompt_version = "old"
    _save(files)
    saved, files.groups, _ = group.saved_groups(files.judge_path)
    files.saved = saved
    for failure in saved.failures:
        history.append_row("problem_decision", history_path=files.history,
            groups_file=history.display_path(files.groups), groups_sha256=hashlib.sha256(files.groups.read_bytes()).hexdigest(),
            question_id=failure.question_id, answer_index=failure.answer_index, real=False,
            judge_provider=saved.judge_provider, judge_model=saved.judge_model,
            judge_prompt_version=saved.judge_prompt_version)
    return files


def _args(files: SimpleNamespace) -> list[str]:
    return ["--results", str(files.directory), "--history", str(files.history), "--seed", "47"]


def test_draw_waits_for_page_1(draw_files, capsys) -> None:
    """A groups file alone is insufficient; every failed answer needs a saved page-1 choice."""
    files = draw_files
    history.start_history(files.directory / "incomplete.jsonl")
    files.history = files.directory / "incomplete.jsonl"
    before = files.history.read_bytes()
    assert split.main(_args(files)) == 1
    assert capsys.readouterr().out == ("Failures still without an answer on page 1: 1. Answer them with "
        "make loop-review, then run make loop-split SEED=<number> again.\n")
    assert files.history.read_bytes() == before


def test_draw_takes_only_questions_the_judge_passed(draw_files) -> None:
    """Neither a false alarm nor any question with an older-prompt repeat enters the seeded pool."""
    files = draw_files
    row, eligible = split.split_questions(files.directory, files.history, seed=47)
    assert eligible == 9, "Only questions whose every answer passed belong in the draw."
    assert row["question_ids"] == random.Random(47).sample(sorted(f"q{i}" for i in range(9)), 6)
    assert not {"false-alarm", "old"}.intersection(row["question_ids"])


def test_draw_refuses_when_fewer_than_six_passed(draw_files, capsys) -> None:
    """Five passed questions cannot supply six distinct held-out questions."""
    files = draw_files
    files.answers, files.judges = files.answers[:5], files.judges[:5]
    _save(files)
    files.groups.unlink()
    group.saved_groups(files.judge_path)
    before = files.history.read_bytes()
    assert split.main(_args(files)) == 1
    assert capsys.readouterr().out == "Questions the judge model passed: 5. The draw needs 6.\n"
    assert files.history.read_bytes() == before


def test_draw_records_history_row_and_refuses_a_second_draw(draw_files, capsys) -> None:
    """Record portable paths, exact bytes and the seed once, leaving prompt replay unchanged."""
    files = draw_files
    replay = history.replay(files.history)
    assert split.main(_args(files)) == 0
    assert capsys.readouterr().out.splitlines() == [
        "Questions the judge model passed: 9. Held-out questions drawn: 6.",
        f"Answers file: {files.answers_path.name}",
        "git add -- history.jsonl", "git commit -m 'Record held-out question draw'",
    ]
    row = history.check_chain(files.history)[-1]
    assert row["kind"] == "held_out_drawn" and "change_id" not in row
    assert row["answers_file"] == files.answers_path.name
    assert row["answers_sha256"] == hashlib.sha256(files.answers_path.read_bytes()).hexdigest()
    assert row["seed"] == 47 and len(set(row["question_ids"])) == 6
    assert history.replay(files.history) == replay
    before = files.history.read_bytes()
    assert split.main(_args(files)) == 1
    assert capsys.readouterr().out == "These saved answers already have a held-out draw; keep that draw and run make loop-next.\n"
    assert files.history.read_bytes() == before


@pytest.mark.parametrize("seed", ["", " ", "bad"])
def test_split_invalid_seed_explains_command(capsys, seed) -> None:
    """A missing or unreadable seed stops before reading any pass."""
    assert split.main(["--seed", seed]) == 1
    prefix = "SEED must be an integer" if seed == "bad" else "SEED is missing"
    assert capsys.readouterr().out == f"{prefix}. Run make loop-split SEED=<number>.\n"


def test_make_split_missing_seed_explains_command() -> None:
    """Make preserves the short missing-seed message."""
    result = _make("loop-split", "SEED=")
    assert result.returncode != 0
    assert result.stdout == "SEED is missing. Run make loop-split SEED=<number>.\n"


def test_draw_uses_newest_answers_not_newest_judge_file(draw_files, capsys) -> None:
    """A newer ungraded pass cannot borrow the earlier pass's verdicts or page-1 decisions."""
    files = draw_files
    (files.directory / "z-answers.jsonl").write_bytes(files.answers_path.read_bytes() + b"\n")
    assert split.main(_args(files)) == 1
    assert capsys.readouterr().out == "The newest saved answers have no verdicts file; run make loop-judge CONFIRM=1.\n"


@pytest.mark.parametrize("problem", ["answers", "groups", "changed", "wrong_paths"])
def test_draw_missing_or_changed_sources_refuse(draw_files, problem, capsys) -> None:
    """No draw can use absent groups, different linked paths, or changed saved evidence."""
    files = draw_files
    if problem == "answers":
        files.answers_path.unlink()
    elif problem == "groups":
        files.groups.unlink()
    elif problem == "changed":
        files.saved.answers_sha256 = "0" * 64
        files.groups.write_text(files.saved.model_dump_json())
    else:
        files.saved.judge_file = "other-judge.jsonl"
        files.groups.write_text(files.saved.model_dump_json())
    assert split.main(_args(files)) == 1
    output = capsys.readouterr().out
    assert {"answers": "No answers file", "groups": "No groups for", "changed": review.SOURCE_CHANGED,
            "wrong_paths": "The groups file names different input files"}[problem] in output
    assert all(row["kind"] != "held_out_drawn" for row in history.check_chain(files.history))


def test_draw_count_is_unique_questions_not_repeated_answers(draw_files, capsys) -> None:
    """Many passed repeats of one question still supply only one eligible question."""
    files = draw_files
    files.answers = [files.answers[0].model_copy(deep=True) for _ in range(8)]
    files.judges = [dict(files.judges[0]) for _ in range(8)]
    _save(files)
    files.groups.unlink()
    group.saved_groups(files.judge_path)
    assert split.main(_args(files)) == 1
    assert capsys.readouterr().out == "Questions the judge model passed: 1. The draw needs 6.\n"


def test_no_module_names_removed_question_files() -> None:
    """Every executable module uses saved answers instead of the removed static draws."""
    root = Path(__file__).resolve().parents[2]
    names = ("loop_" + "working", "loop_" + "held_out", "held_out_" + "exclusions")
    offenders = [str(path.relative_to(root)) for directory in ("src", "prompt_loop")
                 for path in (root / directory).rglob("*.py")
                 if any(name in path.read_text() for name in names)]
    assert not offenders, offenders


def test_make_split_records_draw_and_refuses_another_seed(draw_files) -> None:
    """The real Make recipe draws from copied saved files, then refuses to reroll their same bytes."""
    files = draw_files
    setup = ("from prompt_loop import group, history, review\n"
             f"for module in (group, history, review): module.ROOT=Path({str(files.directory)!r})\n")
    arguments = ("--results", str(files.directory), "--history", str(files.history))
    first = _make("loop-split", "SEED=47", "DEPLOYDESK_LLM_MODEL=test-answer", module_args=arguments, setup_code=setup)
    assert first.returncode == 0, first.stdout + first.stderr
    assert first.stdout.splitlines() == [
        "Questions the judge model passed: 9. Held-out questions drawn: 6.",
        f"Answers file: {files.answers_path.name}", "git add -- history.jsonl",
        "git commit -m 'Record held-out question draw'",
    ]
    before = files.history.read_bytes()
    second = _make("loop-split", "SEED=48", "DEPLOYDESK_LLM_MODEL=test-answer", module_args=arguments, setup_code=setup)
    assert second.returncode != 0
    assert second.stdout == "These saved answers already have a held-out draw; keep that draw and run make loop-next.\n"
    assert files.history.read_bytes() == before


def _regroup_draw(files: SimpleNamespace) -> None:
    """Refresh copied evidence and page-1 choices after a test changes its saved answers."""
    _save(files)
    files.groups.unlink()
    saved, files.groups, _ = group.saved_groups(files.judge_path)
    for failure in saved.failures:
        history.append_row("problem_decision", history_path=files.history,
            groups_file=history.display_path(files.groups), groups_sha256=hashlib.sha256(files.groups.read_bytes()).hexdigest(),
            question_id=failure.question_id, answer_index=failure.answer_index, real=False,
            judge_provider=saved.judge_provider, judge_model=saved.judge_model,
            judge_prompt_version=saved.judge_prompt_version)


def test_draw_excludes_passed_question_with_failed_typed_copy(draw_files) -> None:
    """A typed false alarm excludes the passed copy too, despite a different id, case and spacing."""
    files = draw_files
    passed = files.answers[0].model_copy(update={"case_id": "fresh_07", "question": "Can I pause my plan?"})
    typed = passed.model_copy(update={"case_id": "log-request-123", "question": "  CAN\n I\t PAUSE   my PLAN?  "})
    files.answers = files.answers[:6] + [passed, typed]
    base = files.judges[0]
    files.judges = files.judges[:6] + [dict(base, case_id="fresh_07"),
        dict(base, case_id="log-request-123", escalation_direction="missed")]
    _regroup_draw(files)
    row, eligible = split.split_questions(files.directory, files.history, seed=47)
    assert eligible == 6, "A failed typed copy must exclude every id with the same question text."
    assert not {"fresh_07", "log-request-123"}.intersection(row["question_ids"])
    assert set(row["question_ids"]) == {f"q{index}" for index in range(6)}


def test_draw_takes_at_most_one_id_for_passed_text_copies(draw_files) -> None:
    """Two passed copies count once and cannot take two places in the held-out draw."""
    files = draw_files
    passed = files.answers[0].model_copy(update={"case_id": "fresh_07", "question": "Can I pause my plan?"})
    typed = passed.model_copy(update={"case_id": "log-request-123", "question": "  CAN\n I\t PAUSE   my PLAN?  "})
    files.answers = files.answers[:5] + [passed, typed]
    base = files.judges[0]
    files.judges = files.judges[:5] + [dict(base, case_id=answer.case_id) for answer in (passed, typed)]
    _regroup_draw(files)
    row, eligible = split.split_questions(files.directory, files.history, seed=47)
    assert eligible == 6, "Passed copies of one question text must count as one eligible question."
    assert len({"fresh_07", "log-request-123"}.intersection(row["question_ids"])) == 1
    texts = {answer.case_id: " ".join(answer.question.split()).casefold() for answer in files.answers}
    assert len({texts[question_id] for question_id in row["question_ids"]}) == 6
