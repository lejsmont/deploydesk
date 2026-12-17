"""Check saved prompt edits, refusals, command output, and recovery after failed writes."""

from __future__ import annotations

import hashlib
import json
import select
import shlex
import shutil
import subprocess
import sys
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock

import pytest

from deploydesk.prompting import ANSWER_PROMPT_FILES
from prompt_loop import history
from prompt_loop.tests._commands import _make


@pytest.fixture
def copies(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path, Mock]:
    """Copy the allowed prompts and stub snapshot writes so tests leave real files alone."""
    prompts = tmp_path / "prompts"
    prompts.mkdir()
    for name in ANSWER_PROMPT_FILES:
        shutil.copyfile(history.DEFAULT_PROMPT_DIR / name, prompts / name)
    path = tmp_path / "history.jsonl"
    recorder = Mock()
    monkeypatch.setattr(history, "record_snapshots", recorder)
    history.start_history(path, prompts)
    return path, prompts, recorder


def _command(path: Path, prompts: Path, *args: str) -> int:
    return history.main([*args, "--history", str(path), "--prompts", str(prompts)])


def _apply(path: Path, prompts: Path) -> dict:
    return history.apply_edit("answer_draft.txt", "You are", "You remain",
                              history_path=path, prompt_dir=prompts)


def test_history_lists_deploy_without_prompt_changes(copies, capsys) -> None:
    """A deploy without an accepted prompt edit still appears after the no-changes message."""
    path, prompts, recorder = copies
    row = history.append_row("deployed", history_path=path, commit="abc", revision="test-revision", change_ids=[])
    assert _command(path, prompts, "history") == 0
    assert capsys.readouterr().out.splitlines() == [
        "No changes yet.", f"deployed abc test-revision  {row['recorded_at']}",
    ]
    recorder.assert_not_called()


def test_real_history_chain_and_replay_match_every_allowed_prompt() -> None:
    """Run both checks on the history and prompt bytes used by the normal quality gate."""
    rows = history.check_chain()
    assert rows
    assert history.check_replay() == {
        name: (history.DEFAULT_PROMPT_DIR / name).read_bytes().decode("utf-8")
        for name in ANSWER_PROMPT_FILES
    }


def test_display_path_names_checkout_files_and_keeps_outside_paths(tmp_path: Path) -> None:
    """The public path helper shortens checkout paths and keeps supplied paths for outside copies."""
    assert history.display_path(history.ROOT / "prompt_loop/data/history.jsonl") == "prompt_loop/data/history.jsonl"
    outside = tmp_path / "history.jsonl"
    assert history.display_path(outside) == str(outside)


def test_start_records_order_canonical_bytes_time_and_empty_hash(copies: tuple) -> None:
    """Save each full prompt once, in reviewed order, with UTC timestamps and numbered hashes."""
    path, prompts, _ = copies
    rows = history.check_chain(path)
    assert [row["file"] for row in rows] == list(ANSWER_PROMPT_FILES)
    prefix = b""
    for number, (line, row) in enumerate(zip(path.read_bytes().splitlines(keepends=True), rows, strict=True), 1):
        assert line == (json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode()
        assert row["number"] == number
        assert row["previous_sha256"] == hashlib.sha256(prefix).hexdigest()
        assert datetime.fromisoformat(row["recorded_at"]).utcoffset() == UTC.utcoffset(None)
        assert row["text"] == (prompts / row["file"]).read_bytes().decode()
        prefix += line


def test_unrecorded_character_fails_then_record_edit_restores_replay(copies: tuple) -> None:
    """Name an edited file and its repair command, then save both full texts and the reason."""
    path, prompts, recorder = copies
    file = prompts / "answer_draft.txt"
    old = file.read_bytes()
    file.write_bytes(old.replace(b"You", b"you", 1))
    with pytest.raises(history.HistoryError, match="answer_draft.txt.*make loop-record-edit"):
        history.check_replay(path, prompts)
    assert _command(path, prompts, "record-edit", "--file", file.name, "--reason", "manual correction") == 0
    assert history.check_replay(path, prompts)[file.name].encode() == file.read_bytes()
    row = history.check_chain(path)[-1]
    assert row["old_text"].encode() == old
    assert row["new_text"].encode() == file.read_bytes()
    assert row["reason"] == "manual correction"
    recorder.assert_called_once_with()


def test_earlier_changed_byte_breaks_next_row_and_blocks_append(copies: tuple) -> None:
    """Refuse to extend edited history and name the first row with a wrong earlier-byte hash."""
    path, _, _ = copies
    path.write_bytes(path.read_bytes().replace(b"You", b"you", 1))
    broken = path.read_bytes()
    expected = f"Row 2 doesn't match the rows before it; restore {path} from Git."
    with pytest.raises(history.HistoryError) as failure:
        history.check_chain(path)
    assert str(failure.value) == expected
    with pytest.raises(history.HistoryError) as failure:
        history.append_row("suggested", history_path=path)
    assert str(failure.value) == expected
    assert path.read_bytes() == broken


def test_accepted_edit_reverts_and_records_snapshots(copies: tuple) -> None:
    """Restore an accepted edit and its replay, keeping the reason and calling the recorder."""
    path, prompts, recorder = copies
    before = (prompts / "answer_draft.txt").read_bytes()
    applied = _apply(path, prompts)
    history.append_row("accepted", history_path=path, change_id=applied["change_id"])
    assert _command(path, prompts, "revert", "--change", applied["change_id"], "--reason", "undo test") == 0
    assert (prompts / "answer_draft.txt").read_bytes() == before
    assert history.check_replay(path, prompts)["answer_draft.txt"].encode() == before
    assert history.check_chain(path)[-1]["reason"] == "undo test"
    recorder.assert_called_once_with()


def test_stand_in_applied_edit_passes_until_changed_by_hand(copies: tuple) -> None:
    """An edit under retest replays, while a later unrecorded character fails the same check."""
    path, prompts, _ = copies
    row = _apply(path, prompts)
    assert row["change_id"] == "change-0001"
    assert history.check_replay(path, prompts)[row["file"]].startswith("You remain")
    file = prompts / row["file"]
    file.write_bytes(file.read_bytes().replace(b"You remain", b"you remain", 1))
    with pytest.raises(history.HistoryError, match=row["file"]):
        history.check_replay(path, prompts)


@pytest.mark.parametrize("kind", ["rejected", "deferred"])
def test_undo_edit_restores_rejected_and_deferred_changes(copies: tuple, kind: str) -> None:
    """Both decisions undo the applied edit in the file and during replay."""
    path, prompts, _ = copies
    before = (prompts / "answer_draft.txt").read_bytes()
    applied = _apply(path, prompts)
    row = history.undo_edit(applied["change_id"], kind, history_path=path, prompt_dir=prompts)
    assert row["kind"] == kind
    assert (prompts / "answer_draft.txt").read_bytes() == before
    assert history.check_replay(path, prompts)["answer_draft.txt"].encode() == before


@pytest.mark.parametrize("changed", ["src/deploydesk/prompts/answer_draft.txt", "prompt_loop/data/history.jsonl"])
def test_deployed_refuses_uncommitted_prompt_or_history(copies: tuple, monkeypatch: pytest.MonkeyPatch,
                                                       capsys: pytest.CaptureFixture, changed: str) -> None:
    """Stub Git and refuse each protected dirty file without writing a deployed row."""
    path, prompts, _ = copies
    dirty = path if changed.endswith("history.jsonl") else prompts / "answer_draft.txt"

    def run(args, **kwargs):
        output = "a" * 40 if args[1] == "rev-parse" else f" M {changed}\n" if str(dirty) in args else ""
        return subprocess.CompletedProcess(args, 0, output, "")

    git = Mock(side_effect=run)
    monkeypatch.setattr(history.subprocess, "run", git)
    before = path.read_bytes()
    assert _command(path, prompts, "deployed", "--revision", "revision-test") == 1
    assert "Commit" in capsys.readouterr().out
    assert path.read_bytes() == before
    assert "status" in git.call_args.args[0]
    assert str(dirty) in git.call_args.args[0]
    assert all(str(prompts / name) in git.call_args_list[0].args[0] for name in ANSWER_PROMPT_FILES)


@pytest.fixture
def deployed_checkout(copies: tuple, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path, str, str]:
    """Create a temporary Git repository with one accepted prompt edit and no deployed row."""
    path, prompts, _ = copies
    edit = _apply(path, prompts)
    history.append_row("accepted", history_path=path, change_id=edit["change_id"])
    root = path.parent
    monkeypatch.setattr(history, "ROOT", root)
    history._git("init", "--quiet")
    history._git("add", "--", str(path), str(prompts))
    history._git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "commit", "--no-gpg-sign", "--quiet", "-m", "Test checkout")
    return path, prompts, history._git("rev-parse", "HEAD"), edit["change_id"]


def test_deployed_records_two_services_from_one_commit(deployed_checkout):
    """Both rows name the deployed commit, and only the first lists the accepted prompt edit."""
    path, prompts, commit, change = deployed_checkout
    assert _command(path, prompts, "deployed", "--revision", "deploydesk-live-first") == 0
    assert _command(path, prompts, "deployed", "--revision", "deploydesk-second") == 0
    first, second = history.check_chain(path)[-2:]
    assert first["commit"] == second["commit"] == commit
    assert first["revision"] == "deploydesk-live-first" and second["revision"] == "deploydesk-second"
    assert first["change_ids"] == [change] and second["change_ids"] == []
    assert history._git("rev-parse", "HEAD") == commit
    history.check_replay(path, prompts)


@pytest.mark.parametrize("dirty", ["other_commit", "other_kind", "wrong_changes", "blank_revision", "changed_prefix", "prompt", "untracked"])
def test_deployed_refuses_other_uncommitted_changes(deployed_checkout, dirty, capsys):
    """Only checked deploy rows of HEAD can be added before committing the history file."""
    path, prompts, commit, change = deployed_checkout
    if dirty == "other_commit":
        history.append_row("deployed", history_path=path, commit="old", revision="first", change_ids=[change])
    elif dirty == "other_kind":
        history.append_row("accepted", history_path=path, change_id=change)
    elif dirty == "wrong_changes":
        history.append_row("deployed", history_path=path, commit=commit, revision="first", change_ids=[])
    elif dirty == "blank_revision":
        history.append_row("deployed", history_path=path, commit=commit, revision=" ", change_ids=[change])
    else:
        assert _command(path, prompts, "deployed", "--revision", "first") == 0
        if dirty == "changed_prefix":
            rows = history.check_chain(path)
            rows[-2]["reason"] = "Changed after the commit."
            _rewrite_rows(path, rows)
        elif dirty == "prompt":
            file = prompts / "answer_draft.txt"
            file.write_bytes(file.read_bytes() + b"\nExtra instruction.\n")
        elif dirty == "untracked":
            other = path.with_name("other.jsonl")
            shutil.copyfile(path, other)
            path = other
    before = path.read_bytes()
    assert _command(path, prompts, "deployed", "--revision", "second") == 1
    assert "Commit prompt files and the history file" in capsys.readouterr().out
    assert path.read_bytes() == before


@pytest.mark.parametrize("args, message", [
    (("record-edit", "--file", "judge.txt", "--reason", "test"), "FILE"),
    (("record-edit", "--file", "answer_draft.txt", "--reason", "  "), "REASON"),
    (("revert", "--change", "change-0001", "--reason", ""), "REASON"),
    (("revert", "--change", "change-0001", "--reason", "test"), "accepted"),
    (("record-edit", "--file", "answer_repair.txt", "--reason", "test"), "unchanged"),
    (("start",), "exists"),
])
def test_command_refusals_name_fix_and_preserve_files(copies: tuple, capsys: pytest.CaptureFixture,
                                                     args: tuple, message: str) -> None:
    """Each known refusal returns one, prints one line, and leaves the prompts and history alone."""
    path, prompts, recorder = copies
    _apply(path, prompts)
    before = path.read_bytes()
    assert _command(path, prompts, *args) == 1
    output = capsys.readouterr().out
    assert len(output.splitlines()) == 1
    assert message in output
    assert path.read_bytes() == before
    recorder.assert_not_called()


def test_make_history_prints_newest_changes_first(copies: tuple) -> None:
    """Run the Make target on a copy and show one summary per change in reverse order."""
    path, prompts, _ = copies
    result = _make("loop-history", module_args=("--history", str(path)))
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "No changes yet."
    first = _apply(path, prompts)
    history.append_row("accepted", history_path=path, change_id=first["change_id"])
    second = history.apply_edit("answer_draft.txt", "You remain", "You stay",
                                history_path=path, prompt_dir=prompts)
    history.append_row("deployed", history_path=path, commit="a" * 40, revision="revision-test",
                       change_ids=[first["change_id"]])
    result = _make("loop-history", module_args=("--history", str(path)))
    assert result.returncode == 0, result.stderr
    lines = result.stdout.splitlines()
    assert lines[0].startswith(second["change_id"] + " answer_draft.txt applied ")
    assert lines[1].startswith(first["change_id"] + " answer_draft.txt applied,accepted ")
    assert first["recorded_at"] in lines[1]
    assert lines[2].startswith("deployed ") and "revision-test" in lines[2]


def _rewrite_rows(path: Path, rows: list[dict]) -> None:
    """Rebuild hashes after deliberate row edits so replay tests reach the intended failure."""
    content = b""
    for number, row in enumerate(rows, 1):
        row = dict(row, number=number, previous_sha256=hashlib.sha256(content).hexdigest())
        content += (json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode()
    path.write_bytes(content)


@pytest.mark.parametrize("fields, message", [
    ({"against_verdict": True, "reason": " \n "}, "a non-blank reason is required when against_verdict is true"),
    ({"against_verdict": True}, "a non-blank reason is required when against_verdict is true"),
    ({"against_verdict": "true", "reason": "We accept."}, "against_verdict must be true or false"),
    ({"against_verdict": 1, "reason": "We accept."}, "against_verdict must be true or false"),
])
def test_accepted_against_verdict_checks_field_and_reason(copies, fields, message) -> None:
    """Checking saved history refuses an invalid accept against the verdict, even with correct hashes."""
    path, prompts, _ = copies
    applied = _apply(path, prompts)
    history.append_row("accepted", history_path=path, change_id=applied["change_id"])
    rows = history.check_chain(path)
    rows[-1].update(fields)
    _rewrite_rows(path, rows)
    with pytest.raises(history.HistoryError, match=message):
        history.check_chain(path)


@pytest.mark.parametrize("fields", [{}, {"against_verdict": False},
                                    {"against_verdict": True, "reason": "The fixes outweigh the failure."}])
def test_accepted_old_and_new_rows_replay(copies, fields) -> None:
    """Older accepted rows and valid new accepted rows preserve the applied prompt edit."""
    path, prompts, _ = copies
    applied = _apply(path, prompts)
    history.append_row("accepted", history_path=path, change_id=applied["change_id"], **fields)
    assert history.check_chain(path)[-1]["kind"] == "accepted"
    assert history.check_replay(path, prompts)


@pytest.mark.parametrize("fields, message", [
    ({"kind": "unknown"}, "kind"),
    ({"text": None}, "text"),
    ({"file": "../judge.txt"}, "FILE"),
    ({"recorded_at": "yesterday"}, "recorded_at"),
    ({"recorded_at": "2026-10-22T12:00:00"}, "recorded_at"),
    ({"recorded_at": "2026-10-22T12:00:00+01:00"}, "recorded_at"),
    ({"change_id": "wrong"}, "change_id"),
    ({"kind": "deployed", "commit": "a", "revision": "r", "change_ids": [3]}, "change_ids"),
])
def test_invalid_row_fields_name_row(copies: tuple, fields: dict, message: str) -> None:
    """Refuse malformed fields even when their earlier-byte hashes remain correct."""
    path, _, _ = copies
    rows = history.check_chain(path)
    rows[0].update(fields)
    _rewrite_rows(path, rows)
    with pytest.raises(history.HistoryError, match=f"row 1.*{message}"):
        history.check_chain(path)


@pytest.mark.parametrize("content", [b"not json\n", b"[]\n", b"\xff\n", b'{"number":true}\n'])
def test_chain_rejects_malformed_or_unnumbered_rows(copies: tuple, content: bytes) -> None:
    """Identify the wrong row for invalid JSON, invalid UTF-8, arrays, and boolean row numbers."""
    path, _, _ = copies
    path.write_bytes(content)
    with pytest.raises(history.HistoryError, match="(?i)row 1"):
        history.check_chain(path)


def test_missing_history_and_missing_final_newline_name_fix(copies: tuple) -> None:
    """Refuse a missing history or final newline before any append can join two JSON objects."""
    path, _, _ = copies
    with pytest.raises(history.HistoryError, match="start"):
        history.check_chain(path.with_name("missing.jsonl"))
    path.write_bytes(path.read_bytes()[:-1])
    with pytest.raises(history.HistoryError, match="row 4.*newline"):
        history.check_chain(path)


def _suggestion_fields() -> dict:
    return dict(file="answer_draft.txt", old_text="You are", new_text="You remain",
                reason="Clearer instruction.", targets=["q1"])


def test_append_assigns_ids_and_reuses_fix_decision_change(copies: tuple) -> None:
    """Use the largest prior id, reuse a change's id, and check problem decisions without change ids."""
    path, _, _ = copies
    kinds = ("suggested", "refused", "problem_decision", "fix_decision", "retested")
    rows = [history.append_row(kind, history_path=path, **(
        _suggestion_fields() if kind == "suggested" else
        dict(_suggestion_fields(), check="unchanged", detail="Change the text.") if kind == "refused" else
        dict(groups_file="groups.json", groups_sha256="hash", answer_index=0, question_id="q1",
             real=True, judge_provider="anthropic", judge_model="judge", judge_prompt_version="v1")
        if kind == "problem_decision" else
        dict(change_id="change-0001", approved=False, reason="", proposals_file="proposals.jsonl",
             proposals_sha256="hash") if kind == "fix_decision" else dict(
            verdict=None, rules={}, targets={}, held_out={}, comparison={}, cutoffs={}, files={}, cost={},
            base_commit="base", folder="folder", answer_provider="anthropic", answer_model="answer",
            judge_provider="anthropic", judge_model="judge", prompt_version_before="before",
            prompt_version_after="after", judge_prompt_version="judge-v")
    )) for kind in kinds]
    assert [row.get("change_id") for row in rows] == [
        "change-0001", "change-0002", None, "change-0001", "change-0003",
    ]
    row = history.append_row("accepted", history_path=path, change_id="change-0001")
    assert row["change_id"] == "change-0001"
    assert history.append_row("suggested", history_path=path, **_suggestion_fields())["change_id"] == "change-0004"
    before = path.read_bytes()
    with pytest.raises(history.HistoryError, match="override"):
        history.append_row("suggested", history_path=path, number=30)
    assert path.read_bytes() == before


def test_apply_refuses_an_id_with_an_edit_still_applied(copies: tuple) -> None:
    """Refuse to reuse an active change id before writing either file."""
    path, prompts, _ = copies
    edit = _apply(path, prompts)
    before_history = path.read_bytes()
    before_prompt = (prompts / edit["file"]).read_bytes()
    with pytest.raises(history.HistoryError, match="already.*applied"):
        history.apply_edit(edit["file"], "You remain", "You stay", change_id=edit["change_id"],
                           history_path=path, prompt_dir=prompts)
    assert path.read_bytes() == before_history
    assert (prompts / edit["file"]).read_bytes() == before_prompt
    history.check_replay(path, prompts)


def test_apply_reuses_suggested_id_and_reapplies_deferred_edit(copies: tuple) -> None:
    """Keep one change id from suggestion through a later retest after deferral."""
    path, prompts, _ = copies
    suggested = history.append_row("suggested", history_path=path, **_suggestion_fields())
    for _ in range(2):
        applied = history.apply_edit("answer_draft.txt", "You are", "You remain",
                                     change_id=suggested["change_id"], history_path=path, prompt_dir=prompts)
        assert applied["change_id"] == suggested["change_id"]
        history.check_replay(path, prompts)
        history.undo_edit(applied["change_id"], "deferred", history_path=path, prompt_dir=prompts)
        history.check_replay(path, prompts)


def test_new_explicit_id_must_be_the_next_number(copies: tuple) -> None:
    """Refuse a supplied first id that skips the next unused change number."""
    path, _, _ = copies
    before = path.read_bytes()
    with pytest.raises(history.HistoryError, match="change-0001"):
        history.append_row("suggested", history_path=path, change_id="change-0009", **_suggestion_fields())
    assert path.read_bytes() == before


def test_refused_file_keeps_unknown_name_but_applied_still_refuses_it(copies: tuple) -> None:
    """Keep an unsafe suggestion's file name as evidence while refusing it for a real edit."""
    path, _, _ = copies
    fields = dict(_suggestion_fields(), file="../judge.txt")
    row = history.append_row("refused", history_path=path, **fields,
                             check="file_not_allowed", detail="Choose one of DeployDesk's prompt files.")
    assert history.check_chain(path)[-1] == row
    before = path.read_bytes()
    with pytest.raises(history.HistoryError, match="Set FILE"):
        history.append_row("applied", history_path=path, **fields)
    assert path.read_bytes() == before


@pytest.mark.parametrize("kind", ["suggested", "refused"])
@pytest.mark.parametrize("missing", ["file", "old_text", "new_text", "reason", "targets", "check", "detail"])
def test_suggestion_rows_require_all_fields(copies: tuple, kind: str, missing: str) -> None:
    """Refuse incomplete suggested and refused rows before writing any bytes."""
    if kind == "suggested" and missing in {"check", "detail"}:
        return
    path, _, _ = copies
    fields = _suggestion_fields()
    if kind == "refused":
        fields.update(check="unchanged", detail="Change the text.")
    del fields[missing]
    before = path.read_bytes()
    with pytest.raises(history.HistoryError, match="target questions" if missing == "targets" else missing):
        history.append_row(kind, history_path=path, **fields)
    assert path.read_bytes() == before


@pytest.mark.parametrize("targets", [None, "q1", [""], ["  "], [1]])
def test_suggestion_targets_require_nonempty_text(copies: tuple, targets: object) -> None:
    """Each target must be non-empty text inside a list."""
    path, _, _ = copies
    before = path.read_bytes()
    with pytest.raises(history.HistoryError, match="target questions"):
        history.append_row("suggested", history_path=path, **dict(_suggestion_fields(), targets=targets))
    assert path.read_bytes() == before


@pytest.mark.parametrize("kind", ["rejected", "deferred", "reverted", "duplicate", "before_baseline", "outside_old", "revert_text", "duplicate_applied", "missing_baseline"])
def test_replay_refuses_impossible_edits_with_row_or_file(copies: tuple, kind: str) -> None:
    """Reject missing edits, repeated baselines, wrong full text, and wrong revert text."""
    path, prompts, _ = copies
    if kind in {"rejected", "deferred", "reverted"}:
        fields = {"change_id": "change-0001"}
        if kind == "reverted":
            fields.update(file="answer_draft.txt", old_text="old", new_text="new", reason="test")
        history.append_row(kind, history_path=path, **fields)
    elif kind == "duplicate":
        history.append_row("baseline", history_path=path, file="answer_draft.txt", text="duplicate")
    elif kind == "outside_old":
        history.append_row("outside_edit", history_path=path, file="answer_draft.txt",
                           old_text="wrong full text", new_text="next", reason="test")
    elif kind == "missing_baseline":
        _rewrite_rows(path, history.check_chain(path)[:-1])
    else:
        edit = _apply(path, prompts)
        rows = history.check_chain(path)
        if kind == "before_baseline":
            _rewrite_rows(path, [rows[-1], *rows[:-1]])
        elif kind == "revert_text":
            history.append_row("reverted", history_path=path, change_id=edit["change_id"],
                               file=edit["file"], old_text="wrong", new_text=edit["new_text"], reason="test")
        else:
            # why: Keep the second replacement possible so duplicate-id validation must catch it.
            history.append_row("applied", history_path=path, change_id=edit["change_id"],
                               file=edit["file"], old_text="You remain", new_text="You stay")
    with pytest.raises(history.HistoryError, match="baseline.*reviewer.txt" if kind == "missing_baseline" else "row"):
        history.replay(path)


@pytest.mark.parametrize("old", ["", "missing text", "a"])
def test_apply_requires_old_text_exactly_once_without_writing(copies: tuple, old: str) -> None:
    """Refuse an empty, missing, or repeated old text before changing the file or history."""
    path, prompts, _ = copies
    before = path.read_bytes()
    prompt = (prompts / "answer_draft.txt").read_bytes()
    with pytest.raises(history.HistoryError, match="row 5.*exactly once"):
        history.apply_edit("answer_draft.txt", old, "replacement", history_path=path, prompt_dir=prompts)
    assert path.read_bytes() == before
    assert (prompts / "answer_draft.txt").read_bytes() == prompt


def test_apply_unknown_file_refuses_before_writing(copies: tuple) -> None:
    """Keep the judge's prompts outside the reviewed list of editable files."""
    path, prompts, _ = copies
    with pytest.raises(history.HistoryError, match="FILE"):
        history.apply_edit("judge.txt", "old", "new", history_path=path, prompt_dir=prompts)


@pytest.mark.parametrize("failure", ["append", "prompt", "snapshots"])
def test_edit_write_failures_restore_prompt_and_history(copies: tuple, monkeypatch: pytest.MonkeyPatch,
                                                      failure: str) -> None:
    """Restore both files after partial prompt writes, failed row flushes, or recorder errors."""
    path, prompts, recorder = copies
    file = prompts / "answer_draft.txt"
    if failure == "snapshots":
        edit = _apply(path, prompts)
        history.append_row("accepted", history_path=path, change_id=edit["change_id"])
        recorder.side_effect = OSError("snapshot write failed")
    before_history, before_prompt = path.read_bytes(), file.read_bytes()
    if failure == "append":
        monkeypatch.setattr(history.os, "fsync", Mock(side_effect=OSError("flush failed")))
    elif failure == "prompt":
        original = Path.write_bytes

        def partial_write(target: Path, content: bytes) -> int:
            """Write a partial prompt once, then permit the recovery write."""
            monkeypatch.setattr(Path, "write_bytes", original)
            original(target, content[:10])
            raise OSError("prompt write failed")

        monkeypatch.setattr(Path, "write_bytes", partial_write)
    with pytest.raises(OSError):
        if failure == "snapshots":
            _command(path, prompts, "revert", "--change", edit["change_id"], "--reason", "test")
        else:
            _apply(path, prompts)
    assert path.read_bytes() == before_history
    assert file.read_bytes() == before_prompt
    history.check_replay(path, prompts)


def test_record_edit_recorder_failure_keeps_outside_edit_unrecorded(copies: tuple) -> None:
    """If snapshot recording fails, keep the person's outside bytes and remove the failed row."""
    path, prompts, recorder = copies
    file = prompts / "answer_draft.txt"
    file.write_bytes(file.read_bytes() + b"\nExtra instruction.\n")
    before = path.read_bytes()
    recorder.side_effect = RuntimeError("unexpected recorder failure")
    with pytest.raises(RuntimeError, match="unexpected recorder failure"):
        _command(path, prompts, "record-edit", "--file", file.name, "--reason", "test")
    assert path.read_bytes() == before
    assert file.read_bytes().endswith(b"Extra instruction.\n")


def test_outside_edit_can_be_reverted_and_prints_reason(copies: tuple, capsys: pytest.CaptureFixture) -> None:
    """Restore a whole-file outside edit, show both reasons, and refuse a second revert."""
    path, prompts, recorder = copies
    file = prompts / "answer_draft.txt"
    before = file.read_bytes()
    file.write_bytes(before + b"\nExtra instruction.\r\n")
    assert _command(path, prompts, "record-edit", "--file", file.name, "--reason", "outside reason") == 0
    change = history.check_chain(path)[-1]["change_id"]
    assert _command(path, prompts, "revert", "--change", change, "--reason", "revert reason") == 0
    assert file.read_bytes() == before
    history.check_replay(path, prompts)
    assert recorder.call_count == 2
    assert _command(path, prompts, "history") == 0
    output = capsys.readouterr().out
    assert "outside reason; revert reason" in output
    assert "git add --" in output and "git commit" in output
    assert _command(path, prompts, "revert", "--change", change, "--reason", "again") == 1
    assert _command(path, prompts, "revert", "--change", "change-9999", "--reason", "test") == 1


def test_empty_outside_edit_can_be_reverted(copies: tuple) -> None:
    """Restore full prompt bytes after recording an outside edit that emptied its file."""
    path, prompts, _ = copies
    file = prompts / "answer_draft.txt"
    before = file.read_bytes()
    file.write_bytes(b"")
    assert _command(path, prompts, "record-edit", "--file", file.name, "--reason", "test empty") == 0
    change = history.check_chain(path)[-1]["change_id"]
    assert _command(path, prompts, "revert", "--change", change, "--reason", "restore empty") == 0
    assert file.read_bytes() == before
    history.check_replay(path, prompts)


def test_history_keeps_multiline_reason_on_one_output_line(copies: tuple, capsys: pytest.CaptureFixture) -> None:
    """Keep the full reason in the row while printing one summary line per change."""
    path, prompts, _ = copies
    file = prompts / "answer_draft.txt"
    file.write_bytes(file.read_bytes() + b"\nExtra instruction.\n")
    reason = "first reason line\nsecond reason line"
    assert _command(path, prompts, "record-edit", "--file", file.name, "--reason", reason) == 0
    capsys.readouterr()
    assert _command(path, prompts, "history") == 0
    output = capsys.readouterr().out
    assert len(output.splitlines()) == 1
    assert "first reason line second reason line" in output
    assert history.check_chain(path)[-1]["reason"] == reason


def test_undo_refuses_wrong_kind_and_finished_change(copies: tuple) -> None:
    """Only undo an edit while its retest remains undecided."""
    path, prompts, _ = copies
    edit = _apply(path, prompts)
    with pytest.raises(history.HistoryError, match="rejected or deferred"):
        history.undo_edit(edit["change_id"], "accepted", history_path=path, prompt_dir=prompts)
    history.append_row("accepted", history_path=path, change_id=edit["change_id"])
    with pytest.raises(history.HistoryError, match="still under retest"):
        history.undo_edit(edit["change_id"], "rejected", history_path=path, prompt_dir=prompts)


def test_deployed_records_head_revision_and_only_new_acceptances(copies: tuple, monkeypatch: pytest.MonkeyPatch) -> None:
    """Record HEAD and the revision, then omit earlier acceptances after a deployed row."""
    path, prompts, _ = copies
    first = _apply(path, prompts)
    history.append_row("accepted", history_path=path, change_id=first["change_id"])
    git = Mock(side_effect=lambda args, **kwargs: subprocess.CompletedProcess(
        args, 0, "" if args[1] == "status" else "a" * 40 + "\n", ""))
    monkeypatch.setattr(history.subprocess, "run", git)
    assert _command(path, prompts, "deployed", "--revision", "revision-one") == 0
    deployed = history.check_chain(path)[-1]
    assert deployed["commit"] == "a" * 40 and deployed["revision"] == "revision-one"
    assert deployed["change_ids"] == [first["change_id"]]
    second = history.apply_edit("answer_draft.txt", "You remain", "You stay",
                                history_path=path, prompt_dir=prompts)
    history.append_row("accepted", history_path=path, change_id=second["change_id"])
    assert _command(path, prompts, "deployed", "--revision", "revision-two") == 0
    assert history.check_chain(path)[-1]["change_ids"] == [second["change_id"]]
    assert all(call.args[0][1] in {"status", "rev-parse"} for call in git.call_args_list)
    assert _command(path, prompts, "deployed", "--revision", " ") == 1


def test_snapshot_wrapper_runs_existing_recorder(monkeypatch: pytest.MonkeyPatch) -> None:
    """Call the command behind make record-prompts without duplicating its rendering code."""
    run = Mock()
    monkeypatch.setattr(history.subprocess, "run", run)
    history.record_snapshots()
    run.assert_called_once_with([sys.executable, "-m", "tests.record_prompt_snapshots"],
                                cwd=history.ROOT, check=True)


@pytest.mark.parametrize("args", [[], ["history", "--surprise"], ["unknown"], ["history", "--file"]])
def test_bad_arguments_print_one_refusal(args: list[str], capsys: pytest.CaptureFixture) -> None:
    """Known argument errors return one and print a single repair line."""
    assert history.main(args) == 1
    assert len(capsys.readouterr().out.splitlines()) == 1


@pytest.mark.parametrize("target, setting", [("loop-record-edit", "FILE"), ("loop-revert", "REASON"), ("loop-deployed", "REVISION")])
def test_make_writes_refuse_missing_settings(copies: tuple, target: str, setting: str) -> None:
    """Reach each new Make recipe on copies without running a real Git or snapshot command."""
    path, prompts, _ = copies
    result = _make(target, module_args=("--history", str(path), "--prompts", str(prompts)))
    assert result.returncode != 0
    assert len(result.stdout.splitlines()) == 1
    assert setting in result.stdout


def test_start_command_prints_commit_commands_for_new_history(copies: tuple, capsys: pytest.CaptureFixture) -> None:
    """Start on copies through the command and print Git commands without running Git."""
    path, prompts, _ = copies
    new = path.with_name("new.jsonl")
    assert _command(new, prompts, "start") == 0
    assert len(history.check_chain(new)) == len(ANSWER_PROMPT_FILES)
    assert "git commit" in capsys.readouterr().out


@pytest.mark.parametrize("command", ["start", "record-edit", "revert", "deployed"])
@pytest.mark.parametrize("location", ["inside", "outside", "relative_outside"])
def test_write_commands_print_exact_paths_and_safe_messages(
    copies: tuple, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture,
    command: str, location: str,
) -> None:
    """Print only the command's files, using repository paths or absolute paths for outside copies."""
    path, prompts, _ = copies
    root = path.parent if location == "inside" else path.parent / "repository"
    root.mkdir(exist_ok=True)
    monkeypatch.setattr(history, "ROOT", root)
    monkeypatch.chdir(root)
    if location == "relative_outside":
        path, prompts = Path("../history.jsonl"), Path("../prompts")
    prompt = prompts / "answer_draft.txt"
    if command == "start":
        path = path.with_name("new history.jsonl")
        args, message = ("start",), "Start prompt history"
        files = [path]
    elif command == "record-edit":
        prompt.write_bytes(prompt.read_bytes() + b"\nExtra instruction.\n")
        args = ("record-edit", "--file", prompt.name, "--reason", "test")
        message = "Record a hand edit to answer_draft.txt"
        files = [prompt, path, root / "tests/prompt_snapshots.jsonl"]
    elif command == "revert":
        edit = _apply(path, prompts)
        history.append_row("accepted", history_path=path, change_id=edit["change_id"])
        args = ("revert", "--change", edit["change_id"], "--reason", "test")
        message = f"Revert {edit['change_id']}"
        files = [prompt, path, root / "tests/prompt_snapshots.jsonl"]
    else:
        revision = "revision-'quoted'; $(touch should-never-run)"
        args, message = ("deployed", "--revision", revision), f"Record deploy of {revision}"
        files = [path]
    git = Mock(side_effect=lambda args, **kwargs: subprocess.CompletedProcess(
        args, 0, "" if args[1] == "status" else "a" * 40 + "\n", ""))
    monkeypatch.setattr(history.subprocess, "run", git)
    assert _command(path, prompts, *args) == 0
    lines = capsys.readouterr().out.splitlines()
    expected_paths = [
        str(file.resolve().relative_to(root)) if file.resolve().is_relative_to(root) else str(file.resolve())
        for file in files
    ]
    assert len(lines) == 2
    assert shlex.split(lines[0]) == ["git", "add", "--", *expected_paths]
    assert shlex.split(lines[1]) == ["git", "commit", "-m", message]
    assert not Path("should-never-run").exists()
    assert all(call.args[0][1] in {"status", "rev-parse"} for call in git.call_args_list)


def test_chain_mismatch_names_repository_relative_history(
    copies: tuple, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Name an in-repository history file without an absolute checkout path."""
    path, _, _ = copies
    monkeypatch.setattr(history, "ROOT", path.parent)
    path.write_bytes(path.read_bytes().replace(b"You", b"you", 1))
    with pytest.raises(history.HistoryError) as failure:
        history.check_chain(path)
    assert str(failure.value) == "Row 2 doesn't match the rows before it; restore history.jsonl from Git."


@pytest.mark.parametrize("failure", ["race", "write"])
def test_start_refuses_raced_file_and_removes_partial_write(copies: tuple, monkeypatch: pytest.MonkeyPatch,
                                                         failure: str) -> None:
    """Never replace a raced history file; remove partial output after a failed baseline write."""
    path, prompts, _ = copies
    new = path.with_name("new.jsonl")
    original_open = Path.open

    def open_history(target: Path, *args: object, **kwargs: object) -> object:
        """Inject another writer just before the exclusive creation attempt."""
        if target == new and args == ("xb",):
            new.write_bytes(b"another writer")
            raise FileExistsError("race")
        return original_open(target, *args, **kwargs)

    if failure == "race":
        monkeypatch.setattr(Path, "open", open_history)
        with pytest.raises(history.HistoryError, match="exists"):
            history.start_history(new, prompts)
        assert new.read_bytes() == b"another writer"
    else:
        class BrokenStream:
            """Fail a baseline write after creating a partial file."""

            def __enter__(self) -> BrokenStream:
                return self

            def __exit__(self, *args: object) -> None:
                return None

            def write(self, content: bytes) -> None:
                """Leave partial bytes for the history cleanup to remove."""
                new.write_bytes(content[:10])
                raise OSError("baseline write failed")

        monkeypatch.setattr(Path, "open", lambda target, *args, **kwargs:
                            BrokenStream() if target == new and args == ("xb",)
                            else original_open(target, *args, **kwargs))
        with pytest.raises(OSError, match="baseline write failed"):
            history.start_history(new, prompts)
        assert not new.exists()


@contextmanager
def _history_process(source: str, *args: object):
    """Run a history writer on copies and kill it on any failed check, including a lock that never releases."""
    with subprocess.Popen([sys.executable, "-c", source, *(str(arg) for arg in args)], cwd=history.ROOT,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as child:
        try:
            yield child
        finally:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=10)


def _child_line(child) -> str:
    """Wait for one child message, with a timeout so a broken nested lock cannot hang pytest."""
    assert select.select([child.stdout], [], [], 10)[0], "History child did not reach its next step."
    return child.stdout.readline()


def _waiting_writer_source() -> str:
    """Observe a real refused lock attempt; report a row built without waiting immediately instead of sleeping."""
    return '''import fcntl
import sys
from pathlib import Path
from prompt_loop import history
original_flock, original_new_row = history.fcntl.flock, history._new_row
def observed_flock(fd, operation):
    if operation == fcntl.LOCK_EX:
        try:
            original_flock(fd, operation | fcntl.LOCK_NB)
        except BlockingIOError:
            print('waiting', flush=True)
            original_flock(fd, operation)
    else:
        original_flock(fd, operation)
def observed_row(*args, **kwargs):
    print('building a row', flush=True)
    return original_new_row(*args, **kwargs)
history.fcntl.flock, history._new_row = observed_flock, observed_row
path, prompts, writer = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
if writer == 'append':
    history.append_row('deployed', history_path=path, commit='parent', revision='parent', change_ids=[])
else:
    history._write_edit('applied', dict(file='answer_draft.txt', old_text='You are', new_text='You remain'), path, prompts)
print('completed', flush=True)
'''


@pytest.mark.parametrize("writer", ["append", "edit"])
def test_child_lock_blocks_writer_until_release_and_preserves_chain(copies, writer) -> None:
    """An append or prompt edit waits for a child's lock, then extends the child's row without breaking history."""
    path, prompts, _ = copies
    before_prompt = (prompts / "answer_draft.txt").read_bytes()
    source = (
        "import sys\nfrom pathlib import Path\nfrom prompt_loop import history\n"
        "path = Path(sys.argv[1])\n"
        "with history.history_lock(path):\n"
        "    print('holding lock', flush=True)\n"
        "    sys.stdin.readline()\n"
        "    history.append_row('deployed', history_path=path, commit='child', revision='child', change_ids=[])\n"
    )
    with _history_process(source, path) as holder:
        assert _child_line(holder) == "holding lock\n"
        with _history_process(_waiting_writer_source(), path, prompts, writer) as pending:
            assert _child_line(pending) == "waiting\n"
            assert pending.poll() is None
            assert (prompts / "answer_draft.txt").read_bytes() == before_prompt
            stdout, stderr = holder.communicate("release\n", timeout=10)
            assert holder.returncode == 0, stdout + stderr
            stdout, stderr = pending.communicate(timeout=10)
            assert pending.returncode == 0, stdout + stderr
            assert "completed\n" in stdout
    rows = history.check_chain(path)
    assert rows[-2]["commit"] == "child"
    assert rows[-1]["kind"] == ("deployed" if writer == "append" else "applied")
    if writer == "append":
        assert rows[-1]["commit"] == "parent"
    history.check_replay(path, prompts)


@pytest.mark.parametrize("outside", [False, True])
@pytest.mark.parametrize("rollback", [False, True])
def test_snapshot_span_keeps_other_writer_out_through_rollback(copies, outside, rollback) -> None:
    """Snapshot recording holds the lock; a failed edit removes its own row before another writer can append."""
    path, prompts, _ = copies
    before_history = path.read_bytes()
    before_prompt = (prompts / "answer_draft.txt").read_bytes()
    source = '''import argparse
import sys
from pathlib import Path
from prompt_loop import history
path, prompts = Path(sys.argv[1]), Path(sys.argv[2])
outside, rollback = sys.argv[3] == 'True', sys.argv[4] == 'True'
def snapshots():
    print('recording snapshots', flush=True)
    sys.stdin.readline()
    if rollback:
        raise OSError('snapshot failure')
history.record_snapshots = snapshots
try:
    if outside:
        file = prompts / 'answer_draft.txt'
        file.write_bytes(file.read_bytes() + b'Extra instruction.\\n')
        history._record_edit(argparse.Namespace(history=path, prompts=prompts, file=file.name, reason='test'))
    else:
        history._write_edit('applied', dict(file='answer_draft.txt', old_text='You are', new_text='You remain'),
                            path, prompts, snapshots=True)
except OSError as exc:
    assert rollback and str(exc) == 'snapshot failure'
'''
    with _history_process(source, path, prompts, outside, rollback) as holder:
        assert _child_line(holder) == "recording snapshots\n"
        with _history_process(_waiting_writer_source(), path, prompts, "append") as pending:
            assert _child_line(pending) == "waiting\n"
            assert pending.poll() is None
            stdout, stderr = holder.communicate("finish snapshots\n", timeout=10)
            assert holder.returncode == 0, stdout + stderr
            stdout, stderr = pending.communicate(timeout=10)
            assert pending.returncode == 0, stdout + stderr
            assert "completed\n" in stdout
    rows = history.check_chain(path)
    assert rows[-1]["commit"] == "parent"
    if rollback:
        assert path.read_bytes().startswith(before_history)
        assert len(rows) == len(ANSWER_PROMPT_FILES) + 1
        if outside:
            assert (prompts / "answer_draft.txt").read_bytes() == before_prompt + b"Extra instruction.\n"
        else:
            assert (prompts / "answer_draft.txt").read_bytes() == before_prompt
    else:
        assert rows[-2]["kind"] == ("outside_edit" if outside else "applied")
    if not (outside and rollback):
        history.check_replay(path, prompts)


def test_display_path_normalizes_relative_spellings_for_saved_file_comparisons(tmp_path, monkeypatch) -> None:
    """Absolute and relative names compare equally for both checkout files and outside test copies."""
    inside = history.ROOT / "prompt_loop/data/history.jsonl"
    monkeypatch.chdir(history.ROOT / "prompt_loop")
    assert history.display_path(Path("data/../data/history.jsonl")) == history.display_path(inside)
    outside = tmp_path / "groups.json"
    monkeypatch.chdir(tmp_path)
    assert history.display_path(Path("./groups.json")) == history.display_path(outside) == str(outside)


@pytest.mark.parametrize("kind", ["accepted", "rejected", "deferred"])
def test_final_decision_reason_must_be_text(copies: tuple, kind: str) -> None:
    """Final choices may omit a reason, but a supplied reason must contain text."""
    path, _, _ = copies
    before = path.read_bytes()
    with pytest.raises(history.HistoryError, match="reason must be text"):
        history.append_row(kind, history_path=path, reason=False)
    assert path.read_bytes() == before


@pytest.mark.parametrize("key", ["base_commit", "folder", "answer_provider", "answer_model", "judge_provider",
                                  "judge_model", "prompt_version_before", "prompt_version_after", "judge_prompt_version",
                                  "verdict", "rules", "targets", "held_out", "comparison", "cutoffs", "files", "cost"])
def test_retested_row_requires_each_evidence_field(copies: tuple, key: str) -> None:
    """A retest row cannot silently omit its models, counts, rule results, run identity or cost."""
    path, _, _ = copies
    fields = dict(verdict=None, rules={}, targets={}, held_out={}, comparison={}, cutoffs={}, files={}, cost={},
                  base_commit="base", folder="folder", answer_provider="anthropic", answer_model="answer",
                  judge_provider="anthropic", judge_model="judge", prompt_version_before="before",
                  prompt_version_after="after", judge_prompt_version="judge-v")
    del fields[key]
    before = path.read_bytes()
    with pytest.raises(history.HistoryError, match=key):
        history.append_row("retested", history_path=path, **fields)
    assert path.read_bytes() == before


def test_held_out_draw_has_no_change_id_and_replay_ignores_it(tmp_path: Path) -> None:
    """Draws preserve prompt replay and do not consume a prompt edit's next change id."""
    path = tmp_path / "history.jsonl"
    history.start_history(path)
    before = history.replay(path)
    row = history.append_row("held_out_drawn", history_path=path, answers_file="evals/results/loop/pass-answers.jsonl",
        answers_sha256="a" * 64, seed=-47, question_ids=[f"q{index}" for index in range(6)])
    assert "change_id" not in row
    assert history.replay(path) == before
    suggested = history.append_row("suggested", history_path=path, file="answer_draft.txt", old_text="old",
        new_text="new", reason="Check numbering.", targets=["target"])
    assert suggested["change_id"] == "change-0001"


@pytest.mark.parametrize(("field", "value", "message"), [
    ("answers_file", None, "answers_file must be a repository path"),
    ("answers_file", "", "answers_file must be a repository path"),
    ("answers_file", ".", "answers_file must be a repository path"),
    ("answers_file", "/tmp/answers.jsonl", "answers_file must be a repository path"),
    ("answers_file", "../answers.jsonl", "answers_file must be a repository path"),
    ("answers_file", "evals/../answers.jsonl", "answers_file must be a repository path"),
    ("answers_file", "evals//answers.jsonl", "answers_file must be a repository path"),
    ("answers_sha256", None, "answers_sha256 must be a 64-character"),
    ("answers_sha256", "A" * 64, "answers_sha256 must be a 64-character"),
    ("answers_sha256", "a" * 63, "answers_sha256 must be a 64-character"),
    ("seed", True, "seed must be an integer"),
    ("seed", "47", "seed must be an integer"),
    ("seed", None, "seed must be an integer"),
    ("question_ids", None, "question_ids must be a non-empty list of different"),
    ("question_ids", ["q"] * 6, "question_ids must be a non-empty list of different"),
    ("question_ids", [], "question_ids must be a non-empty list of different"),
    ("question_ids", ["", "q1", "q2", "q3", "q4", "q5"], "question_ids must be a non-empty list of different"),
    ("question_ids", [None, "q1", "q2", "q3", "q4", "q5"], "question_ids must be a non-empty list of different"),
    ("change_id", "change-0001", "held_out_drawn carries no change_id"),
])
def test_invalid_held_out_draw_fields_refuse_before_writing(tmp_path, field, value, message) -> None:
    """A draw must name repository bytes, an integer seed and distinct non-empty question ids."""
    path = tmp_path / "history.jsonl"
    history.start_history(path)
    before = path.read_bytes()
    fields = dict(answers_file="evals/results/loop/pass-answers.jsonl", answers_sha256="a" * 64,
                  seed=47, question_ids=[f"q{index}" for index in range(6)])
    fields[field] = value
    with pytest.raises(history.HistoryError, match=message):
        history.append_row("held_out_drawn", history_path=path, **fields)
    assert path.read_bytes() == before


def test_held_out_draw_with_five_ids_survives_count_change(tmp_path, monkeypatch) -> None:
    """Recorded draws keep their original count when later commands change the size of new draws."""
    path = tmp_path / "history.jsonl"
    history.start_history(path)
    before = history.replay(path)
    row = history.append_row("held_out_drawn", history_path=path,
        answers_file="evals/results/loop/pass-answers.jsonl", answers_sha256="a" * 64,
        seed=47, question_ids=[f"q{index}" for index in range(5)])
    monkeypatch.setattr(history, "HELD_OUT_COUNT", 7)
    assert history.check_chain(path)[-1] == row
    assert history.replay(path) == before
