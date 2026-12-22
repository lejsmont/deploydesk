"""Check every edit refusal on prompt copies and account for every question in a reply."""

from __future__ import annotations

from pathlib import Path
from shutil import copyfile

import pytest
from pydantic import ValidationError

from deploydesk import prompting
from deploydesk.prompting import ANSWER_PROMPT_FILES
from prompt_loop import edit_checks as checks
from prompt_loop import history
from prompt_loop.group import Failure

TEXT = "Rule.\nQUESTION_START\n@{question}\nQUESTION_END\nTail.\n"


@pytest.fixture
def copies(tmp_path: Path) -> tuple[Path, Path, list[Failure]]:
    """Create short prompt baselines that exercise one rule at a time."""
    prompts = tmp_path / "prompts"
    prompts.mkdir()
    for name in (*ANSWER_PROMPT_FILES, "judge.txt"):
        (prompts / name).write_text(TEXT)
    path = tmp_path / "history.jsonl"
    history.start_history(path, prompts)
    failures = [Failure(answer_index=0, question_id="q1", kinds=["missed handoff"],
                        prompt_files=["answer_draft.txt"])]
    return path, prompts, failures


def _edit(**changes: object) -> checks.SuggestedEdit:
    return checks.SuggestedEdit.model_validate(dict(file="answer_draft.txt", old_text="Rule.",
                                                   new_text="Better rule.", reason="Clarify evidence.",
                                                   targets=["q1"]) | changes)


def _check(copies: tuple, edit: checks.SuggestedEdit) -> checks.Refusal | None:
    path, prompts, failures = copies
    return checks.check_edit(edit, failures, history_path=path, prompt_dir=prompts)


@pytest.mark.parametrize(("name", "changes"), [
    ("file_not_allowed", {}),
    ("file_not_used", {"file": "answer_repair.txt"}),
    ("old_text_not_once", {"old_text": "missing text"}),
    ("old_text_not_once", {"old_text": "\n"}),
    ("unchanged", {"new_text": "Rule."}),
    ("edit_too_long", {"new_text": "x" * 306}),
])
def test_each_edit_check_refuses_only_its_rule(
    copies: tuple, name: str, changes: dict, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Name the failed rule when a replacement breaks only that rule."""
    if name == "file_not_allowed":
        # why: Removing draft from a stand-in allowed list isolates this check from file_not_used.
        monkeypatch.setattr(prompting, "ANSWER_PROMPT_FILES", ANSWER_PROMPT_FILES[1:])
    refusal = _check(copies, _edit(**changes))
    assert refusal is not None and refusal.check == name
    assert refusal.detail and "\n" not in refusal.detail


@pytest.mark.parametrize(("old", "new"), [
    ("@{question}", "question"),
    ("@{question}", "@{question} @{question}"),
    ("Rule.", "Rule. @{broken"),
])
def test_placeholders_changed_drop_copy_and_broken(copies: tuple, old: str, new: str) -> None:
    """Preserve the number of each placeholder and reject incomplete placeholder spelling."""
    refusal = _check(copies, _edit(old_text=old, new_text=new))
    assert refusal is not None and refusal.check == "placeholders_changed"


def test_placeholder_move_and_text_deletion_pass(copies: tuple) -> None:
    """Moving a placeholder passes, but a bare deletion cannot be undone."""
    assert _check(copies, _edit(old_text="@{question}\n", new_text="\n@{question}")) is None
    assert _check(copies, _edit(new_text="")) == checks.Refusal(
        "new_text_not_once", "The new text must occur exactly once in the file after the edit, so the edit can be undone.",
    )


def test_new_text_already_in_file_refuses(copies):
    """Refuse a replacement that would leave two matches for undo."""
    assert _check(copies, _edit(new_text="Tail.")) == checks.Refusal(
        "new_text_not_once", "The new text must occur exactly once in the file after the edit, so the edit can be undone.",
    )


def test_checked_edit_can_be_applied_and_undone(copies):
    """Restore the original prompt bytes after applying a prompt edit that passes all checks."""
    path, prompts, failures = copies
    edit = _edit()
    row = checks.record_edit(edit, failures, history_path=path, prompt_dir=prompts)
    assert row["kind"] == "suggested"
    original = (prompts / edit.file).read_bytes()
    history.apply_edit(edit.file, edit.old_text, edit.new_text, change_id=row["change_id"], history_path=path, prompt_dir=prompts)
    history.undo_edit(row["change_id"], "rejected", history_path=path, prompt_dir=prompts)
    assert (prompts / edit.file).read_bytes() == original



@pytest.mark.parametrize(("old", "new"), [
    ("Rule.", "Rule. JUDGE_CASE_START"),
    ("QUESTION_START\n", ""),
])
def test_prompt_marker_addition_and_deletion_are_refused(copies: tuple, old: str, new: str) -> None:
    """Stop markers from any prompt being added or removed, including the question's opening line."""
    refusal = _check(copies, _edit(old_text=old, new_text=new))
    assert refusal is not None and refusal.check == "prompt_marker"
    assert refusal.detail == "Leave every prompt marker as it is."


def test_partial_marker_edit_to_reviewer_is_refused(tmp_path: Path) -> None:
    """Refuse a replacement that breaks a marker without containing the whole marker."""
    for name in ANSWER_PROMPT_FILES:
        copyfile(history.DEFAULT_PROMPT_DIR / name, tmp_path / name)
    path = tmp_path / "history.jsonl"
    history.start_history(path, tmp_path)
    failures = [Failure(answer_index=0, question_id="q1", kinds=[], prompt_files=["reviewer.txt"])]
    edit = _edit(file="reviewer.txt", old_text="QUESTION_S", new_text="QUESTION_X")
    refusal = checks.check_edit(edit, failures, history_path=path, prompt_dir=tmp_path)
    assert refusal == checks.Refusal("prompt_marker", "Leave every prompt marker as it is.")


def test_moved_marker_is_refused_even_when_its_count_stays_the_same(copies: tuple) -> None:
    """Keep the replacement-text check because moving a whole marker leaves its count unchanged."""
    refusal = _check(copies, _edit(old_text="Rule.\nQUESTION_START\n", new_text="QUESTION_START\nRule.\n"))
    assert refusal == checks.Refusal("prompt_marker", "Leave every prompt marker as it is.")


@pytest.mark.parametrize("growth", [600, 602])
def test_file_too_long_uses_baseline_even_after_outside_edit(copies: tuple, growth: int) -> None:
    """Count earlier growth too, and refuse a shortening edit that still leaves a file too long."""
    path, prompts, _ = copies
    current = TEXT + "x" * growth
    (prompts / "answer_draft.txt").write_text(current)
    history.append_row("outside_edit", history_path=path, file="answer_draft.txt",
                       old_text=TEXT, new_text=current, reason="Earlier growth.")
    edit = _edit(new_text="Rule.." if growth == 600 else "Rule")
    refusal = _check(copies, edit)
    assert refusal is not None and refusal.check == "file_too_long"


def test_growth_limits_allow_exact_limits(copies: tuple) -> None:
    """Accept exactly 300 new characters and exactly 600 beyond baseline."""
    path, prompts, _ = copies
    current = TEXT + "x" * 300
    (prompts / "answer_draft.txt").write_text(current)
    history.append_row("outside_edit", history_path=path, file="answer_draft.txt", old_text=TEXT,
                       new_text=current, reason="Earlier edit.")
    assert _check(copies, _edit(new_text="Rule." + "y" * 300)) is None


def _assert_disallowed_record(copies: tuple, name: str) -> None:
    path, prompts, failures = copies
    before = {p.name: p.read_bytes() for p in prompts.iterdir()}
    row = checks.record_edit(_edit(file=name), failures, history_path=path, prompt_dir=prompts)
    assert row["kind"] == "refused" and row["check"] == "file_not_allowed"
    assert row["detail"] == "Choose one of DeployDesk's prompt files."
    assert row["file"] == name
    assert {p.name: p.read_bytes() for p in prompts.iterdir()} == before
    assert history.check_chain(path)[-1] == row


def test_edit_to_judge_prompt_is_refused(copies: tuple) -> None:
    """Save the refusal while leaving judge.txt and every copy of DeployDesk's prompt files unchanged."""
    _assert_disallowed_record(copies, "judge.txt")


@pytest.mark.parametrize("name", ["evals/datasets/fresh_adjudication.jsonl", "src/deploydesk/answer.py", "../judge.txt"])
def test_other_disallowed_paths_are_recorded_without_reading_them(
    copies: tuple, name: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Keep the supplied name in history without reading a question set, source file, or parent file."""
    original = Path.read_bytes
    allowed = {copies[0], *(copies[1] / file for file in ANSWER_PROMPT_FILES)}

    def read(path: Path) -> bytes:
        assert path in allowed, f"Read an unapproved path: {path}"
        return original(path)

    monkeypatch.setattr(Path, "read_bytes", read)
    row = checks.record_edit(_edit(file=name), copies[2], history_path=copies[0], prompt_dir=copies[1])
    assert row["kind"] == "refused" and row["check"] == "file_not_allowed" and row["file"] == name


def test_passing_edit_records_suggestion_and_preserves_replay(copies: tuple) -> None:
    """A suggestion saves all five fields while changing neither prompt bytes nor replayed texts."""
    path, prompts, failures = copies
    before = {p.name: p.read_bytes() for p in prompts.iterdir()}
    replayed = history.check_replay(path, prompts)
    edit = _edit()
    row = checks.record_edit(edit, failures, history_path=path, prompt_dir=prompts)
    assert row["kind"] == "suggested"
    assert {key: row[key] for key in edit.model_dump()} == edit.model_dump()
    assert {p.name: p.read_bytes() for p in prompts.iterdir()} == before
    assert history.check_replay(path, prompts) == replayed


def test_unrecorded_prompt_change_raises_without_recording(copies: tuple) -> None:
    """Replay failure stops even a disallowed edit before it can add a history row."""
    path, prompts, failures = copies
    before = path.read_bytes()
    (prompts / "answer_draft.txt").write_text(TEXT + "changed")
    with pytest.raises(history.HistoryError, match="make loop-record-edit"):
        checks.record_edit(_edit(file="judge.txt"), failures, history_path=path, prompt_dir=prompts)
    assert path.read_bytes() == before


@pytest.mark.parametrize(("edits", "not_addressed", "question"), [
    ([], [], "q1"),
    ([_edit(), _edit()], [], "q1"),
    ([_edit()], [{"question": "q1", "reason": "No fix."}], "q1"),
    ([_edit(targets=[])], [], "q1"),
    ([_edit(targets=["q1", "outside"])], [], "outside"),
    ([_edit()], [{"question": "outside", "reason": "No fix."}], "outside"),
])
def test_reply_refuses_missing_repeated_empty_and_unknown_targets(
    copies: tuple, edits: list, not_addressed: list, question: str,
) -> None:
    """Name questions left out, repeated, or supplied outside the group, and require an edit target."""
    reply = checks.ProposerReply(edits=edits, not_addressed=not_addressed)
    refusal = checks.check_reply(reply, copies[2])
    assert refusal is not None and refusal.check == "failures_not_covered"
    assert question in refusal.detail


def test_empty_edit_refused_even_when_questions_otherwise_covered(copies: tuple) -> None:
    """An extra targetless edit cannot hide behind a complete not-addressed list."""
    reply = checks.ProposerReply(edits=[_edit(targets=[])], not_addressed=[
        checks.NotAddressed(question="q1", reason="Needs other evidence.")])
    assert checks.check_reply(reply, copies[2]) == checks.Refusal(
        "failures_not_covered", "Every prompt edit needs at least one target question.")


@pytest.mark.parametrize("empty", [False, True])
def test_reply_detail_names_only_wrong_questions(copies: tuple, empty: bool) -> None:
    """List missing questions without repeating a question that the reply already accounts for."""
    failures = copies[2] + [Failure(answer_index=1, question_id="q2", kinds=[], prompt_files=[])]
    edits = [_edit()] + ([_edit(targets=[])] if empty else [])
    reply = checks.ProposerReply(edits=edits, not_addressed=[])
    detail = "Account for each of these questions exactly once: q2."
    if empty:
        detail += " Every prompt edit needs at least one target question."
    assert checks.check_reply(reply, failures) == checks.Refusal("failures_not_covered", detail)


def test_complete_reply_counts_repeated_answers_once_per_question(copies: tuple) -> None:
    """Repeated answers share one question entry; another question can carry a not-addressed reason."""
    failures = copies[2] * 2 + [Failure(answer_index=2, question_id="q2", kinds=[], prompt_files=[])]
    reply = checks.ProposerReply(edits=[_edit()], not_addressed=[
        checks.NotAddressed(question="q2", reason="Needs a policy change.")])
    assert checks.check_reply(reply, failures) is None


@pytest.mark.parametrize("field", ["file", "old_text", "reason"])
def test_edit_requires_nonempty_text(field: str) -> None:
    """Empty required text cannot become a parsed suggestion."""
    with pytest.raises(ValidationError):
        _edit(**{field: ""})


@pytest.mark.parametrize(("model", "fields"), [
    (checks.SuggestedEdit, _edit().model_dump() | {"extra": True}),
    (checks.SuggestedEdit, _edit().model_dump() | {"new_text": 1}),
    (checks.SuggestedEdit, _edit().model_dump() | {"targets": ("q1",)}),
    (checks.NotAddressed, {"question": "q1", "reason": "", "extra": True}),
    (checks.NotAddressed, {"question": 1, "reason": "Reason."}),
    (checks.ProposerReply, {"edits": [], "not_addressed": [], "extra": True}),
    (checks.ProposerReply, {"edits": (), "not_addressed": []}),
])
def test_reply_models_reject_extra_fields_and_converted_types(model: type, fields: dict) -> None:
    """Each reply model requires its stated field types and rejects unknown fields."""
    with pytest.raises(ValidationError):
        model.model_validate(fields)


@pytest.mark.parametrize("field", ["question", "reason"])
def test_not_addressed_requires_nonempty_text(field: str) -> None:
    """A question without an edit still needs a question id and an explanation."""
    fields = {"question": "q1", "reason": "Needs policy evidence."}
    fields[field] = ""
    with pytest.raises(ValidationError):
        checks.NotAddressed.model_validate(fields)
