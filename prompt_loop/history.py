"""Keep the history of DeployDesk's prompt files, and rebuild them from it.

Each row of ``prompt_loop/data/history.jsonl`` holds the SHA-256 of the file's bytes before it, so
a changed row fails the check at the next row. The last row has no next row to check it. Replaying the rows must give back each prompt file
byte for byte. Commands run from a source checkout, and print the git commands for a person to
run. Library calls take paths to copies, and raise HistoryError for a refused operation.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import logging
import os
import re
import shlex
import subprocess
import sys
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from deploydesk.prompting import ANSWER_PROMPT_FILES

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_HISTORY_PATH = ROOT / "prompt_loop/data/history.jsonl"
DEFAULT_PROMPT_DIR = ROOT / "src/deploydesk/prompts"
logger = logging.getLogger(__name__)
_WRITE_LOCK = threading.RLock()
_LOCKED_HISTORIES: set[Path] = set()


@contextmanager
def history_lock(history_path: Path) -> Iterator[None]:
    """Hold one history file's process lock, reusing it when the current thread calls again.

    The sibling lock file stays in place so waiting writers always lock the same file.
    A thread lock prevents two threads from sharing a process lock at the same time.
    """
    path = history_path.resolve()
    with _WRITE_LOCK:
        if path in _LOCKED_HISTORIES:
            yield
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.with_name(path.name + ".lock").open("a+b") as stream:
            # why: The review server and make loop-propose both write history; hold this through rollback too.
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
            _LOCKED_HISTORIES.add(path)
            try:
                yield
            finally:
                _LOCKED_HISTORIES.remove(path)
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)

# why: Adding a kind changes what later commands can save and needs a reviewed edit.
KINDS = frozenset({
    "baseline", "suggested", "refused", "problem_decision", "fix_decision", "applied",
    "retested", "accepted", "rejected", "deferred", "reverted", "outside_edit", "deployed", "held_out_drawn",
})
CHANGE_KINDS = KINDS - {"baseline", "problem_decision", "fix_decision", "deployed", "held_out_drawn"}
# why: The person agreed on six held-out questions. Another count changes the retest's cost and what
# it can catch, so re-measure both and agree the count again first.
HELD_OUT_COUNT = 6
REQUIRED_TEXT = {
    "baseline": ("file", "text"),
    "fix_decision": ("reason", "proposals_file", "proposals_sha256"),
    "suggested": ("file", "old_text", "new_text", "reason"),
    "refused": ("file", "old_text", "new_text", "reason", "check", "detail"),
    "applied": ("file", "old_text", "new_text"),
    "reverted": ("file", "old_text", "new_text", "reason"),
    "outside_edit": ("file", "old_text", "new_text", "reason"),
    "deployed": ("commit", "revision"),
    "problem_decision": ("groups_file", "groups_sha256", "question_id", "judge_provider",
                         "judge_model", "judge_prompt_version"),
}
Row = dict[str, Any]


class HistoryError(ValueError):
    """An expected refusal with a message naming the file, row, or setting to fix."""


def display_path(path: Path) -> str:
    """Return a checkout-relative path, or an absolute path for a copy outside the checkout."""
    absolute = Path(os.path.abspath(path))
    try:
        return str(absolute.relative_to(ROOT))
    except ValueError:
        return str(absolute)


def _allowed_file(name: str) -> None:
    if name not in ANSWER_PROMPT_FILES:
        raise HistoryError(f"Set FILE to one of: {', '.join(ANSWER_PROMPT_FILES)}.")


def _validate_row(row: Row, number: int) -> None:
    """Check one row's kind, required fields, targets, file name and time; name the row if wrong."""
    kind = row.get("kind")
    if not isinstance(kind, str) or kind not in KINDS:
        raise HistoryError(f"Fix row {number}: use a supported kind.")
    for key in REQUIRED_TEXT.get(kind, ()):
        if not isinstance(row.get(key), str):
            raise HistoryError(f"Fix row {number}: {key} must be text.")
    if kind in {"accepted", "rejected", "deferred"} and "reason" in row and not isinstance(row["reason"], str):
        raise HistoryError(f"Fix row {number}: reason must be text.")
    if kind == "accepted" and "against_verdict" in row:
        # why: Older accepted rows lack this field and must still pass the check and replay.
        if type(row["against_verdict"]) is not bool:
            raise HistoryError(f"Fix row {number}: against_verdict must be true or false.")
        if row["against_verdict"] and not row.get("reason", "").strip():
            raise HistoryError(f"Fix row {number}: a non-blank reason is required when against_verdict is true.")
    if kind == "retested":
        for key in ("base_commit", "folder", "answer_provider", "answer_model", "judge_provider",
                    "judge_model", "prompt_version_before", "prompt_version_after", "judge_prompt_version"):
            if not isinstance(row.get(key), str):
                raise HistoryError(f"Fix row {number}: {key} must be text.")
        if "verdict" not in row or row["verdict"] not in (None, "passed", "failed"):
            raise HistoryError(f"Fix row {number}: verdict must be passed, failed or null.")
        for key in ("rules", "targets", "held_out", "comparison", "cutoffs", "files", "cost"):
            if not isinstance(row.get(key), dict):
                raise HistoryError(f"Fix row {number}: {key} must be an object.")
        # why: Earlier retests predate the checked answer keys and have neither question set field.
        if "dataset_path" in row or "dataset_sha256" in row:
            if not isinstance(row.get("dataset_path"), str) or not row["dataset_path"].strip():
                raise HistoryError(f"Fix row {number}: dataset_path must name the question set file.")
            if not isinstance(row.get("dataset_sha256"), str) or re.fullmatch(r"[0-9a-f]{64}", row["dataset_sha256"]) is None:
                raise HistoryError(f"Fix row {number}: dataset_sha256 must be a 64-character lowercase SHA-256 string.")
        for key in ("judged_handoffs", "judgment_files"):
            if key not in row:
                continue
            values = row[key]
            if not isinstance(values, dict) or any(not isinstance(name, str) or (
                type(value) is not bool if key == "judged_handoffs" else
                not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None
            ) for name, value in values.items()):
                raise HistoryError(f"Fix row {number}: {key} must be an object of " +
                                   ("bools." if key == "judged_handoffs" else "64-character lowercase SHA-256 strings."))
    if kind == "fix_decision" and type(row.get("approved")) is not bool:
        raise HistoryError(f"Fix row {number}: approved must be true or false.")
    if kind == "fix_decision" and "change_id" not in row:
        raise HistoryError(f"Fix row {number}: change_id is required.")
    if kind == "held_out_drawn":
        path = row.get("answers_file")
        if (not isinstance(path, str) or not path.strip() or not Path(path).parts or Path(path).is_absolute()
                or ".." in Path(path).parts or str(Path(path)) != path):
            raise HistoryError(f"Fix row {number}: answers_file must be a repository path.")
        digest = row.get("answers_sha256")
        if not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
            raise HistoryError(f"Fix row {number}: answers_sha256 must be a 64-character lowercase SHA-256 string.")
        if type(row.get("seed")) is not int:
            raise HistoryError(f"Fix row {number}: seed must be an integer.")
        ids = row.get("question_ids")
        # why: Nobody can edit a recorded row, so a draw made under an older count must still read.
        if (not isinstance(ids, list) or not ids or any(not isinstance(value, str) or not value.strip() for value in ids)
                or len(set(ids)) != len(ids)):
            raise HistoryError(f"Fix row {number}: question_ids must be a non-empty list of different non-empty question ids.")
        if "change_id" in row:
            raise HistoryError(f"Fix row {number}: held_out_drawn carries no change_id.")
    if kind == "problem_decision":
        if type(row.get("answer_index")) is not int or row["answer_index"] < 0:
            raise HistoryError(f"Fix row {number}: answer_index must be a non-negative integer.")
        if type(row.get("real")) is not bool:
            raise HistoryError(f"Fix row {number}: real must be true or false.")
        if "change_id" in row:
            raise HistoryError(f"Fix row {number}: problem_decision carries no change_id.")
    if kind in {"suggested", "refused"} and (not isinstance(row.get("targets"), list) or any(
        not isinstance(value, str) or not value.strip() for value in row["targets"]
    )):
        raise HistoryError(f"Fix row {number}: list target questions as non-empty question ids.")
    # why: A refused row keeps the file name the edit gave, even outside the list, so the person
    # sees what was blocked. Replay checks a refused row but never applies its edit.
    if "file" in row and kind != "refused":
        try:
            _allowed_file(row["file"])
        except HistoryError as exc:
            raise HistoryError(f"Fix row {number}: {exc}") from exc
    if kind in CHANGE_KINDS or "change_id" in row:
        if not isinstance(row.get("change_id"), str) or not re.fullmatch(r"change-[0-9]{4,}", row["change_id"]):
            raise HistoryError(f"Fix row {number}: change_id must be change-0001 or a later number.")
    if kind == "deployed" and (not isinstance(row.get("change_ids"), list) or any(
        not isinstance(value, str) or not re.fullmatch(r"change-[0-9]{4,}", value)
        for value in row["change_ids"]
    )):
        raise HistoryError(f"Fix row {number}: change_ids must list change ids.")
    try:
        stamp = datetime.fromisoformat(row["recorded_at"])
        if stamp.utcoffset() != UTC.utcoffset(None):
            raise ValueError
    except (KeyError, TypeError, ValueError) as exc:
        raise HistoryError(f"Fix row {number}: recorded_at must be a UTC ISO 8601 time.") from exc


def check_chain(history_path: Path = DEFAULT_HISTORY_PATH) -> list[Row]:
    """Return rows after checking each number, earlier-byte hash, and required field.

    Raise HistoryError naming the first wrong row, or the command to create a missing file.
    Other storage errors keep their traceback.
    """
    try:
        content = history_path.read_bytes()
    except FileNotFoundError as exc:
        raise HistoryError("History is missing; run python -m prompt_loop.history start.") from exc
    digest = hashlib.sha256()
    rows: list[Row] = []
    for number, line in enumerate(content.splitlines(keepends=True), 1):
        try:
            row = json.loads(line)
        except (ValueError, UnicodeDecodeError) as exc:
            raise HistoryError(f"Fix row {number}: restore its JSON text from Git.") from exc
        if (not isinstance(row, dict) or type(row.get("number")) is not int
                or row["number"] != number or row.get("previous_sha256") != digest.hexdigest()):
            raise HistoryError(
                f"Row {number} doesn't match the rows before it; restore {display_path(history_path)} from Git."
            )
        if not line.endswith(b"\n"):
            raise HistoryError(f"Fix row {number}: restore its final newline from Git.")
        _validate_row(row, number)
        rows.append(row)
        digest.update(line)
    return rows


def _row_bytes(row: Row) -> bytes:
    return (json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def held_out_draw(rows: list[Row], answers_sha256: str) -> Row | None:
    """Return the draw for these exact saved-answer bytes, or None when none was recorded."""
    return next((row for row in rows if row["kind"] == "held_out_drawn"
                 and row["answers_sha256"] == answers_sha256), None)


def _new_row(kind: str, fields: Row, rows: list[Row], previous: bytes) -> Row:
    """Return the next row, with its number, time, fingerprint and, for a new change, the next id."""
    if {"number", "recorded_at", "previous_sha256", "kind"} & fields.keys():
        raise HistoryError("Pass row fields without a number, time, hash, or kind override.")
    ids = {row["change_id"] for row in rows if "change_id" in row}
    largest = max((int(value.split("-")[1]) for value in ids), default=0)
    next_id = f"change-{largest + 1:04d}"
    if kind in CHANGE_KINDS and "change_id" not in fields:
        fields = dict(fields, change_id=next_id)
    row = dict(fields, kind=kind, number=len(rows) + 1,
               recorded_at=datetime.now(UTC).isoformat(), previous_sha256=hashlib.sha256(previous).hexdigest())
    _validate_row(row, len(rows) + 1)
    if "change_id" in fields and fields["change_id"] not in ids and fields["change_id"] != next_id:
        raise HistoryError(f"Use {next_id} for a new change, or an existing change id.")
    return row


def _truncate(path: Path, size: int) -> None:
    with path.open("r+b") as stream:
        stream.truncate(size)


def append_row(kind: str, *, history_path: Path = DEFAULT_HISTORY_PATH, **fields: Any) -> Row:
    """Append one checked row and return it; give the next change id to a change's row that has none.

    Raise HistoryError for invalid fields or broken history. A failed append removes partial bytes.
    Callers may supply an existing change_id for later rows of that change.
    """
    with history_lock(history_path):
        rows = check_chain(history_path)
        previous = history_path.read_bytes()
        row = _new_row(kind, fields, rows, previous)
        try:
            with history_path.open("ab") as stream:
                stream.write(_row_bytes(row))
                stream.flush()
                os.fsync(stream.fileno())
        except Exception:
            # why: A full disk can leave part of a JSON row behind even when write raises.
            _truncate(history_path, len(previous))
            raise
        logger.info("prompt_history_written", extra={"history_path": str(history_path),
                                                    "row_number": row["number"], "kind": kind})
        return row


def start_history(history_path: Path = DEFAULT_HISTORY_PATH, prompt_dir: Path = DEFAULT_PROMPT_DIR) -> list[Row]:
    """Create baseline rows from full UTF-8 prompt bytes; refuse an existing history file.

    Return the rows in ANSWER_PROMPT_FILES order. Remove an incomplete file after a failed write.
    """
    with history_lock(history_path):
        if history_path.exists():
            raise HistoryError("History already exists; keep it and use make loop-record-edit for hand edits.")
        rows: list[Row] = []
        content = b""
        for name in ANSWER_PROMPT_FILES:
            row = _new_row("baseline", {"file": name, "text": (prompt_dir / name).read_bytes().decode("utf-8")}, rows, content)
            content += _row_bytes(row)
            rows.append(row)
        history_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            stream = history_path.open("xb")
        except FileExistsError as exc:
            raise HistoryError("History already exists; keep it and use make loop-record-edit for hand edits.") from exc
        try:
            with stream:
                stream.write(content)
        except Exception:
            history_path.unlink()
            raise
        logger.info("prompt_history_started", extra={"history_path": str(history_path), "row_count": len(rows)})
        return rows


def _replace(text: str, old: str, new: str, number: int) -> str:
    """Replace ``old`` with ``new``, refusing unless ``old`` occurs exactly once; name the row if not."""
    if text.count(old) != 1:
        raise HistoryError(f"Fix row {number}: its replacement text must occur exactly once.")
    return text.replace(old, new, 1)


def replay(history_path: Path = DEFAULT_HISTORY_PATH) -> dict[str, str]:
    """Rebuild all allowed prompts from checked rows, without reading today's prompt files.

    Raise HistoryError naming a row whose edit cannot run exactly once, or a missing baseline.
    """
    texts: dict[str, str] = {}
    applied: dict[str, Row] = {}
    for row in check_chain(history_path):
        kind, number = row["kind"], row["number"]
        if kind == "baseline":
            if row["file"] in texts:
                raise HistoryError(f"Fix row {number}: a file may have only one baseline.")
            texts[row["file"]] = row["text"]
        elif kind in {"applied", "outside_edit", "reverted", "rejected", "deferred"}:
            edit = row
            if kind in {"rejected", "deferred", "reverted"}:
                if row["change_id"] not in applied:
                    raise HistoryError(f"Fix row {number}: no applied prompt edit or hand edit remains for this change.")
                edit = applied.pop(row["change_id"])
                if kind == "reverted" and any(row[key] != edit[key] for key in ("file", "old_text", "new_text")):
                    raise HistoryError(f"Fix row {number}: revert text must match its change.")
            name = edit["file"]
            if name not in texts:
                raise HistoryError(f"Fix row {number}: {name} needs a baseline first.")
            if kind == "outside_edit":
                if texts[name] != row["old_text"]:
                    raise HistoryError(f"Fix row {number}: old_text must match the full earlier file.")
                texts[name] = row["new_text"]
            elif kind in {"rejected", "deferred", "reverted"}:
                texts[name] = _replace(texts[name], edit["new_text"], edit["old_text"], number)
            else:
                texts[name] = _replace(texts[name], edit["old_text"], edit["new_text"], number)
            if kind in {"applied", "outside_edit"}:
                if row["change_id"] in applied:
                    raise HistoryError(f"Fix row {number}: this change already has an applied prompt edit or hand edit.")
                applied[row["change_id"]] = row
    missing = set(ANSWER_PROMPT_FILES) - texts.keys()
    if missing:
        raise HistoryError(f"Restore baseline rows for: {', '.join(sorted(missing))}.")
    return texts


def check_replay(history_path: Path = DEFAULT_HISTORY_PATH, prompt_dir: Path = DEFAULT_PROMPT_DIR) -> dict[str, str]:
    """Return rebuilt texts if each equals today's UTF-8 bytes; otherwise name the file and fix."""
    texts = replay(history_path)
    for name, text in texts.items():
        if (prompt_dir / name).read_bytes() != text.encode("utf-8"):
            raise HistoryError(f"{name} differs; run make loop-record-edit FILE={name} REASON=\"explain the hand edit\".")
    return texts


def _write_edit(kind: str, fields: Row, history_path: Path, prompt_dir: Path, *, snapshots: bool = False) -> Row:
    """Change the prompt file and add its row together; if either write or the recorder fails, undo both.

    ``applied`` replaces the old text with the new; ``rejected``, ``deferred`` and ``reverted``
    replace the new text with the old.
    """
    with history_lock(history_path):
        check_chain(history_path)
        file = prompt_dir / fields["file"]
        original = file.read_bytes()
        replacement = _replace(original.decode("utf-8"), fields["new_text"] if kind != "applied" else fields["old_text"],
                               fields["old_text"] if kind != "applied" else fields["new_text"],
                               len(check_chain(history_path)) + 1).encode("utf-8")
        size = history_path.stat().st_size
        try:
            file.write_bytes(replacement)
            row_fields = {key: fields[key] for key in ("change_id", "reason")} if kind in {"rejected", "deferred"} else fields
            row = append_row(kind, history_path=history_path, **row_fields)
            if snapshots:
                record_snapshots()
        except Exception:
            # why: Prompt bytes and their row must both return to the earlier state after a failed write.
            file.write_bytes(original)
            _truncate(history_path, size)
            raise
        return row


def apply_edit(file: str, old_text: str, new_text: str, *, change_id: str | None = None,
               history_path: Path = DEFAULT_HISTORY_PATH, prompt_dir: Path = DEFAULT_PROMPT_DIR) -> Row:
    """Replace old_text exactly once and save an applied row; restore the file on write failure.

    Return the row, including its change_id. Raise HistoryError before editing an unknown file.
    """
    with history_lock(history_path):
        _allowed_file(file)
        check_replay(history_path, prompt_dir)
        fields = dict(file=file, old_text=old_text, new_text=new_text)
        if change_id is not None:
            edits = [row for row in check_chain(history_path) if row.get("change_id") == change_id
                     and row["kind"] in {"applied", "outside_edit", "rejected", "deferred", "reverted"}]
            if edits and edits[-1]["kind"] in {"applied", "outside_edit"}:
                raise HistoryError("This change already has an applied prompt edit or hand edit; use a new change id.")
            fields["change_id"] = change_id
        return _write_edit("applied", fields, history_path, prompt_dir)


def _change(rows: list[Row], change_id: str) -> tuple[Row, list[str]]:
    matching = [row for row in rows if row.get("change_id") == change_id]
    edits = [row for row in matching if row["kind"] in {"applied", "outside_edit"}]
    if not edits:
        raise HistoryError("Set CHANGE to an accepted change or a hand edit from make loop-history.")
    edit = edits[-1]
    # why: A deferred edit may be retested later; only decisions after its latest application decide its current state.
    return edit, [row["kind"] for row in matching if row["number"] >= edit["number"]]


def undo_edit(change_id: str, kind: str, *, reason: str = "", history_path: Path = DEFAULT_HISTORY_PATH,
              prompt_dir: Path = DEFAULT_PROMPT_DIR) -> Row:
    """Put the old text back for an edit under retest, and add a ``rejected`` or ``deferred`` row.

    ``reason`` goes in the row. Returns the row. Raises HistoryError for any other kind, or for an
    edit that isn't applied. If writing the row fails, the prompt file gets its earlier bytes back.
    """
    with history_lock(history_path):
        if kind not in {"rejected", "deferred"}:
            raise HistoryError("Use rejected or deferred with undo_edit.")
        rows = check_chain(history_path)
        edit, kinds = _change(rows, change_id)
        if edit["kind"] != "applied" or set(kinds) & {"accepted", "rejected", "deferred", "reverted"}:
            raise HistoryError("Undo only an applied change still under retest; use make loop-revert for an accepted change.")
        check_replay(history_path, prompt_dir)
        return _write_edit(kind, dict(change_id=change_id, file=edit["file"], old_text=edit["old_text"],
                                      new_text=edit["new_text"], reason=reason), history_path, prompt_dir)


def record_snapshots() -> None:
    """Run the checkout's existing snapshot command; a failed recorder keeps its traceback."""
    # why: The recorder owns test fixtures, so call its command instead of importing tests into this library.
    subprocess.run([sys.executable, "-m", "tests.record_prompt_snapshots"], cwd=ROOT, check=True)


def _reason(reason: str) -> None:
    if not reason.strip():
        raise HistoryError('Set REASON="explain the change" and run the command again.')


def _record_edit(args: argparse.Namespace) -> None:
    """Add an outside_edit row from the replayed text to today's file, then rewrite the snapshots."""
    with history_lock(args.history):
        _allowed_file(args.file)
        _reason(args.reason)
        texts = replay(args.history)
        old = texts[args.file]
        new = (args.prompts / args.file).read_bytes().decode("utf-8")
        if old == new:
            raise HistoryError("FILE is unchanged; edit the prompt before running make loop-record-edit.")
        size = args.history.stat().st_size
        try:
            append_row("outside_edit", history_path=args.history, file=args.file, old_text=old, new_text=new, reason=args.reason)
            record_snapshots()
        except Exception:
            _truncate(args.history, size)
            raise


def _revert(args: argparse.Namespace) -> Row:
    """Write back an accepted change's or an outside edit's old text, with a reverted row.

    Return the row so the command can name the prompt file in its printed commit commands.
    """
    with history_lock(args.history):
        _reason(args.reason)
        edit, kinds = _change(check_chain(args.history), args.change)
        if (not ("accepted" in kinds or "outside_edit" in kinds)
                or set(kinds) & {"rejected", "deferred", "reverted"}):
            raise HistoryError("Revert only an accepted change or a hand edit; finish its retest first.")
        check_replay(args.history, args.prompts)
        return _write_edit("reverted", dict(change_id=args.change, file=edit["file"], old_text=edit["old_text"],
                                            new_text=edit["new_text"], reason=args.reason),
                           args.history, args.prompts, snapshots=True)


def _git(*arguments: str) -> str:
    return subprocess.run(["git", *arguments], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def _changes_since_deploy(rows: list[Row]) -> list[str]:
    last = max((index for index, row in enumerate(rows) if row["kind"] == "deployed"), default=-1)
    return list(dict.fromkeys(row["change_id"] for row in rows[last + 1:] if row["kind"] == "accepted"))


def _only_deploys_of_head(path: Path, rows: list[Row], commit: str) -> bool:
    # why: Two services can be deployed from one commit, so its second deploy row comes before the
    # first is committed. The committed rows must be unchanged, and every row after them must be a
    # deploy row for HEAD. Only the first of those lists the prompt edits accepted since the last deploy.
    try:
        relative = path.resolve().relative_to(ROOT)
        committed = subprocess.run(["git", "show", f"{commit}:{relative.as_posix()}"], cwd=ROOT,
                                   capture_output=True, check=True).stdout
    except (ValueError, subprocess.CalledProcessError):
        return False
    if not committed.endswith(b"\n") or not path.read_bytes().startswith(committed):
        return False
    count = committed.count(b"\n")
    added = rows[count:]
    changes = _changes_since_deploy(rows[:count])
    return bool(added) and all(
        row["kind"] == "deployed" and row["commit"] == commit and row["revision"].strip()
        and row["change_ids"] == (changes if index == 0 else [])
        for index, row in enumerate(added)
    )


def _deployed(args: argparse.Namespace) -> None:
    """Add a deployed row for HEAD.

    Raise HistoryError while a prompt file has uncommitted changes. Raise it too while the history
    file has uncommitted changes, unless they are only deploy rows for HEAD after the committed rows.
    """
    with history_lock(args.history):
        if not args.revision.strip():
            raise HistoryError("Set REVISION to the deployed Cloud Run revision name.")
        rows = check_chain(args.history)
        status = ("status", "--porcelain", "--untracked-files=all", "--")
        refusal = "Commit prompt files and the history file, then run make loop-deployed again."
        if _git(*status, *(str(args.prompts / name) for name in ANSWER_PROMPT_FILES)):
            raise HistoryError(refusal)
        commit = _git("rev-parse", "HEAD")
        if _git(*status, str(args.history)) and not _only_deploys_of_head(args.history, rows, commit):
            raise HistoryError(refusal)
        check_replay(args.history, args.prompts)
        append_row("deployed", history_path=args.history, commit=commit,
                   revision=args.revision, change_ids=_changes_since_deploy(rows))


def _print_history(path: Path) -> None:
    """Print one line per change, newest first, then one line per deployed row."""
    changes: dict[str, list[Row]] = {}
    deployed = []
    for row in check_chain(path):
        if "change_id" in row:
            changes.setdefault(row["change_id"], []).append(row)
        if row["kind"] == "deployed":
            deployed.append(row)
    if not changes:
        print("No changes yet.")
    for change_id, rows in reversed(changes.items()):
        file = next((row["file"] for row in rows if "file" in row), "-")
        reasons = "; ".join(" ".join(row["reason"].split()) for row in rows if row.get("reason"))
        print(f"{change_id} {file} {','.join(row['kind'] for row in rows)} {rows[0]['recorded_at']}" +
              (f" {reasons}" if reasons else ""))
    for row in deployed:
        print(f"deployed {row['commit']} {row['revision']} {','.join(row['change_ids'])} {row['recorded_at']}")


def main(argv: list[str] | None = None) -> int:
    """Run a local history command; return one with one repair line for a known refusal.

    Paths default to the checkout. Make exports settings; optional flags let tests use copies.
    Unexpected exceptions keep their traceback. Successful writes print Git commands without running them.
    Printed paths use repository-relative names; outside copies use absolute paths.
    """
    parser = argparse.ArgumentParser(description=__doc__, exit_on_error=False)
    parser.add_argument("command", choices=("start", "history", "record-edit", "revert", "deployed"))
    parser.add_argument("--history", type=Path, default=DEFAULT_HISTORY_PATH)
    parser.add_argument("--prompts", type=Path, default=DEFAULT_PROMPT_DIR)
    for name in ("file", "reason", "change", "revision"):
        parser.add_argument(f"--{name}", default=os.environ.get(name.upper(), ""))
    try:
        args, unknown = parser.parse_known_args(argv)
        if unknown:
            raise HistoryError("Use start, history, record-edit, revert or deployed with the documented settings.")
        if args.command == "history":
            _print_history(args.history)
            return 0
        commit_paths = [args.history]
        if args.command == "start":
            start_history(args.history, args.prompts)
            message = "Start prompt history"
        elif args.command == "record-edit":
            _record_edit(args)
            commit_paths = [args.prompts / args.file, args.history, ROOT / "tests/prompt_snapshots.jsonl"]
            message = f"Record a hand edit to {args.file}"
        elif args.command == "revert":
            row = _revert(args)
            commit_paths = [args.prompts / row["file"], args.history, ROOT / "tests/prompt_snapshots.jsonl"]
            message = f"Revert {args.change}"
        else:
            _deployed(args)
            message = f"Record deploy of {args.revision}"
    except (HistoryError, argparse.ArgumentError) as exc:
        print(str(exc))
        return 1
    print(shlex.join(["git", "add", "--", *(display_path(path) for path in commit_paths)]))
    print(shlex.join(["git", "commit", "-m", message]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
