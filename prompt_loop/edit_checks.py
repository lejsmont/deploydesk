"""Check each edit the proposer model suggests, and record it in the history, before anyone sees it.

An edit replaces one exact piece of old text in one of DeployDesk's prompt files. ``check_edit``
runs nine checks in a fixed order and names the first one that fails. ``check_reply`` checks that
one group's reply accounts for every question in the group. ``record_edit`` saves the outcome as a
``suggested`` or ``refused`` row. No function here changes a prompt file.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Protocol

from pydantic import BaseModel, ConfigDict, StringConstraints

from deploydesk import prompting
from prompt_loop import history

# why: The limit agreed at the 2026-10-19 kickoff, recorded in the milestone. A new limit needs a
# new agreement before the next paid retest.
MAX_EDIT_GROWTH = 300
# why: Agreed at the 2026-10-19 kickoff, in place of a percentage that let answer_draft.txt grow by
# only 169 characters. A new limit needs a new agreement before the next paid retest.
MAX_FILE_GROWTH = 600
NonEmptyText = Annotated[str, StringConstraints(min_length=1)]


class SuggestedEdit(BaseModel):
    """One edit as the proposer returns it: replace ``old_text`` with ``new_text`` in ``file``.

    ``targets`` lists the question ids the edit should fix. An empty ``new_text`` deletes the old
    text. A wrong type or an extra field fails, so a model's reply is never quietly converted.
    """

    model_config = ConfigDict(strict=True, extra="forbid")
    file: NonEmptyText
    old_text: NonEmptyText
    new_text: str
    reason: NonEmptyText
    targets: list[NonEmptyText]


class NotAddressed(BaseModel):
    """A question the proposer leaves without an edit, with its reason."""

    model_config = ConfigDict(strict=True, extra="forbid")
    question: NonEmptyText
    reason: NonEmptyText


class ProposerReply(BaseModel):
    """The proposer's whole reply for one group: its edits, and the questions it leaves without one."""

    model_config = ConfigDict(strict=True, extra="forbid")
    edits: list[SuggestedEdit]
    not_addressed: list[NotAddressed]


class Failure(Protocol):
    """What the checks need from a grouped failure: its question id, and the prompt files it used."""

    question_id: str
    prompt_files: list[str]


@dataclass(frozen=True)
class Refusal:
    """The name of the first check that failed, such as ``prompt_marker``, and one line saying why."""

    check: str
    detail: str


def check_edit(
    edit: SuggestedEdit, failures: Sequence[Failure], *,
    history_path: Path = history.DEFAULT_HISTORY_PATH,
    prompt_dir: Path = history.DEFAULT_PROMPT_DIR,
) -> Refusal | None:
    """Run the nine checks on one edit, in order, and return the first refusal.

    Args:
        edit: The edit to check.
        failures: The failures in the group the proposer received.
        history_path: The history file; tests pass a copy.
        prompt_dir: The folder of prompt files; tests pass a copy.

    Returns:
        The first refusal, or ``None`` when every check passes. Nothing is written.

    Raises:
        HistoryError: When the prompt files differ from what the history rebuilds. Nothing is
            checked then, since the edit would be checked against text the history doesn't hold.

    Rebuilding the history reads the four allowed files, and the checks use that text. They never
    open the file the edit names, so a name such as ``../judge.txt`` is never read.
    """
    texts = history.check_replay(history_path, prompt_dir)
    if edit.file not in prompting.ANSWER_PROMPT_FILES:
        return Refusal("file_not_allowed", "Choose one of DeployDesk's prompt files.")
    if not any(f.question_id in edit.targets and edit.file in f.prompt_files for f in failures):
        return Refusal("file_not_used", "No answer to a target question used this prompt file.")
    before = texts[edit.file]
    if before.count(edit.old_text) != 1:
        return Refusal("old_text_not_once", "The old text must occur exactly once in the current file.")
    if edit.new_text == edit.old_text:
        return Refusal("unchanged", "The new text must change the old text.")
    after = before.replace(edit.old_text, edit.new_text, 1)
    if (Counter(prompting.PLACEHOLDER.findall(before)) != Counter(prompting.PLACEHOLDER.findall(after))
            or "@{" in prompting.PLACEHOLDER.sub("", after)):
        return Refusal("placeholders_changed", "Keep each placeholder's count and complete spelling.")
    # why: A replacement can cut through part of a marker without naming the whole marker.
    if (any(before.count(marker) != after.count(marker)
            for markers in prompting.PROMPT_MARKERS.values() for marker in markers)
            or any(marker in text for markers in prompting.PROMPT_MARKERS.values()
                   for marker in markers for text in (edit.old_text, edit.new_text))):
        return Refusal("prompt_marker", "Leave every prompt marker as it is.")
    if len(edit.new_text) - len(edit.old_text) > MAX_EDIT_GROWTH:
        return Refusal("edit_too_long", "One prompt edit may add at most 300 characters.")
    baseline = next(row["text"] for row in history.check_chain(history_path)
                    if row["kind"] == "baseline" and row["file"] == edit.file)
    if len(after) - len(baseline) > MAX_FILE_GROWTH:
        return Refusal("file_too_long", "The file may grow at most 600 characters beyond its starting text.")
    # why: Undo needs one exact match for the new text.
    if after.count(edit.new_text) != 1:
        return Refusal("new_text_not_once", "The new text must occur exactly once in the file after the edit, so the edit can be undone.")
    return None


def check_reply(reply: ProposerReply, failures: Sequence[Failure]) -> Refusal | None:
    """Check that one group's reply accounts for each of its questions exactly once.

    Each question with a failure in the group must appear once: in one edit's targets, or in the
    not-addressed list. A question named twice, a question outside the group, or an edit with no
    target fails the check.

    Returns:
        A ``failures_not_covered`` refusal, or ``None``. The detail names questions counted wrongly
        and says when an edit has no target.
    """
    expected = {failure.question_id for failure in failures}
    counts = Counter(target for edit in reply.edits for target in edit.targets)
    counts.update(item.question for item in reply.not_addressed)
    wrong = sorted(question for question in expected | counts.keys()
                   if question not in expected or counts[question] != 1)
    empty = any(not edit.targets for edit in reply.edits)
    if wrong or empty:
        details = []
        if wrong:
            details.append("Account for each of these questions exactly once: " + ", ".join(wrong) + ".")
        if empty:
            details.append("Every prompt edit needs at least one target question.")
        return Refusal("failures_not_covered", " ".join(details).replace("\n", " ").replace("\r", " "))
    return None


def record_edit(
    edit: SuggestedEdit, failures: Sequence[Failure], *,
    history_path: Path = history.DEFAULT_HISTORY_PATH,
    prompt_dir: Path = history.DEFAULT_PROMPT_DIR,
) -> history.Row:
    """Check one edit, then add its row: ``suggested`` if every check passes, ``refused`` if not.

    A ``refused`` row also holds the check's name and its line of detail. Returns the row. No
    prompt file changes.

    Raises:
        HistoryError: When the prompt files differ from the history, or the row fails the
            history's own checks. The history stays unchanged then.
    """
    refusal = check_edit(edit, failures, history_path=history_path, prompt_dir=prompt_dir)
    fields = edit.model_dump()
    if refusal is not None:
        fields.update(check=refusal.check, detail=refusal.detail)
    return history.append_row("suggested" if refusal is None else "refused",
                              history_path=history_path, **fields)
