"""Group the judge's failures by kind and topic, for a person to review. Calls no model.

``make loop-group`` reads the newest judge file and the answers file it graded. Each answer counts
once, under the first rule that applies: older prompt, other answer model, other data, not judged,
no verdict, passed, or flag. Every other answer is a failure, listed in one group for each of its
kinds of failure. The command saves the result as ``<time>-groups.json`` beside the judge file.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
from pathlib import Path

from pydantic import BaseModel, Field, StrictInt

from deploydesk.config import configured_answerer_llm_provider, configured_llm_model, load_local_env
from deploydesk.data_version import data_version
from deploydesk.offline.categories import question_tags
from deploydesk.offline.judge import FAILURE_KINDS, judge_failure_kinds
from deploydesk.prompting import prompt_version
from deploydesk.schema import JudgeCaseResult, SavedAnswer
from prompt_loop.judge import DEFAULT_RESULTS_DIR, load_answers, newest_file, newest_judge_file

ROOT = Path(__file__).resolve().parents[1]
logger = logging.getLogger(__name__)


class GroupingError(ValueError):
    """An expected refusal whose one-line message names the fix."""


class Failure(BaseModel):
    """One answer the judge model failed, with the prompt files it used.

    ``answer_index`` is the answer's position in the answers file, and serves as its id.
    """

    answer_index: int
    question_id: str
    kinds: list[str]
    prompt_files: list[str]


class Flag(BaseModel):
    """A failed answer whose handoff code made, not the answer model.

    It goes to a person, never to a prompt edit. ``reason`` is the trace's ``escalation_reason``, or ``decline`` when it has none.
    """

    answer_index: int
    question_id: str
    kinds: list[str]
    reason: str


class Group(BaseModel):
    """One kind of failure, with one topic or none. ``failures`` lists answer positions."""

    id: str
    kind: str
    topic: str | None
    failures: list[int]


class GroupsFile(BaseModel):
    """Everything ``make loop-group`` saves.

    That is the paths of both input files with their SHA-256 values, and the prompt and data versions. Then
    the answer and judge models with their providers, each count, the failures, the flags and the
    groups.
    """

    judge_file: str
    judge_sha256: str
    answers_file: str
    answers_sha256: str
    prompt_version: str
    data_version: str = ""
    answer_provider: str
    answer_model: str
    judge_provider: str
    judge_model: str
    judge_prompt_version: str
    counts: dict[str, int]
    failures: list[Failure]
    flags: list[Flag]
    groups: list[Group]


class _JudgeRow(JudgeCaseResult):
    """One judge file row: the verdict, plus the fields ``make loop-judge`` adds to it."""

    artifact_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    answer_index: StrictInt = Field(ge=0)
    judge_provider: str
    judge_model: str
    judge_prompt_version: str


def question_hash(question: str) -> str:
    """Return a question's SHA-256, ignoring case and runs of spaces and line breaks."""
    return hashlib.sha256(" ".join(question.split()).casefold().encode("utf-8")).hexdigest()


def answer_bucket(answer: SavedAnswer, row: JudgeCaseResult | None, *,
                  version: str, provider: str, model: str, current_data_version: str) -> str:
    """Return the first matching bucket for an answer and its optional judge-model verdict.

    Only today's prompt files, answer model and data can pass. A missing or failed verdict never passes.
    """
    if answer.prompt_version != version:
        return "older_prompt"
    if (answer.answer_provider, answer.answer_model) != (provider, model):
        return "other_answer_model"
    if not answer.data_version or answer.data_version != current_data_version:
        return "other_data"
    if row is None:
        return "not_judged"
    if row.status == "failed":
        return "no_verdict"
    if not judge_failure_kinds(row):
        return "passed"
    if answer.answer.needs_escalation and answer.trace.escalation_reason != "model_chosen":
        return "flag"
    return "grouped"


def newest_pass(results: Path) -> tuple[Path, Path | None]:
    """Return the newest answers file and its newest matching judge file, or None for no verdicts.

    Raise ValueError when no answers exist or a judge file can't be parsed. Read errors pass through.
    """
    answers = newest_file(results, "answers")
    digest = hashlib.sha256(answers.read_bytes()).hexdigest()
    matching = [path for path in sorted(results.glob("*-judge.jsonl"))
                if any(json.loads(line).get("artifact_sha256") == digest
                       for line in path.read_bytes().splitlines() if line.strip())]
    return answers, matching[-1] if matching else None


def newest_groups(results: Path) -> tuple[GroupsFile, Path]:
    """Return the groups for the newest answers file, and the groups file's path.

    Refuses until the judge model has graded that file and grouping has run. Raises ValueError or
    OSError for a missing or invalid file.
    """
    answers, judge_path = newest_pass(results)
    if judge_path is None:
        raise GroupingError("The newest saved answers have no verdicts file; run make loop-judge CONFIRM=1.")
    path = judge_path.with_name(judge_path.name.removesuffix("-judge.jsonl") + "-groups.json")
    if not path.exists():
        raise GroupingError("No groups for the newest verdicts file; run make loop-review first.")
    saved = GroupsFile.model_validate_json(path.read_bytes())
    _require_current_data(saved, path)
    if ((ROOT / saved.answers_file).resolve() != answers.resolve()
            or (ROOT / saved.judge_file).resolve() != judge_path.resolve()):
        raise GroupingError("The groups file names different input files; run make loop-review again.")
    return saved, path


def _require_current_data(saved: GroupsFile, path: Path) -> None:
    """Refuse old groups without rewriting them or the decisions that name their bytes."""
    if not saved.data_version or saved.data_version != data_version():
        raise GroupingError(f"These groups use other data; move {os.path.relpath(path, ROOT)} "
                            "out of evals/results/loop/, then run make loop-group again.")


def _prompt_files(answer: SavedAnswer) -> list[str]:
    """Return which of DeployDesk's prompt files an answer used, read from its trace's call counts.

    A cut-off retry counts as a repair call but resends the earlier prompt. So only repair calls
    beyond those retries mean ``answer_repair.txt`` ran. A revision call counts as a draft call,
    so ``answer_revision.txt`` is read from a ``revise`` review verdict instead.
    """
    calls = answer.trace.model_calls
    if calls is None:
        return []
    used = []
    draft, repair, review = calls.get("draft"), calls.get("repair"), calls.get("review")
    if draft and draft.application_calls > 0:
        used.append("answer_draft.txt")
    if repair and repair.application_calls > (repair.expanded_reply_calls or 0):
        used.append("answer_repair.txt")
    if any(item.verdict == "revise" for item in answer.trace.reviews):
        used.append("answer_revision.txt")
    if review and review.application_calls > 0:
        used.append("reviewer.txt")
    return used


def _read_sources(judge_path: Path) -> tuple[bytes, list[_JudgeRow], Path, bytes, list[SavedAnswer]]:
    """Read the judge file and the answers file it graded, and check that they match.

    Returns the judge file's bytes and rows, then the answers file's path, bytes and answers.
    Raises ValueError with the fix when a file can't be read or the two don't match.
    """
    try:
        data = judge_path.read_bytes()
        rows = [_JudgeRow.model_validate_json(line) for line in data.splitlines() if line.strip()]
        if not rows or len({row.artifact_sha256 for row in rows}) != 1:
            raise ValueError("Verdict rows need one answers-file SHA-256")
        metadata = {(r.judge_provider, r.judge_model, r.judge_prompt_version) for r in rows}
        if len(metadata) != 1:
            raise ValueError("Verdict rows disagree on the judge model settings")
    except (OSError, ValueError) as exc:
        raise GroupingError("The newest verdicts file can't be read, or doesn't match its answers file; "
                            "run make loop-judge CONFIRM=1 again.") from exc
    try:
        for path in sorted(judge_path.parent.glob("*-answers.jsonl")):
            answers_data = path.read_bytes()
            if hashlib.sha256(answers_data).hexdigest() == rows[0].artifact_sha256:
                answers = load_answers(answers_data)
                break
        else:
            raise ValueError("No answers file matches the verdicts file's SHA-256")
    except (OSError, ValueError) as exc:
        raise GroupingError("No readable answers file matches the newest verdicts file; "
                            "run make loop-judge CONFIRM=1 to grade the newest answers.") from exc
    seen: set[int] = set()
    for row in rows:
        index = row.answer_index
        if index >= len(answers) or index in seen:
            raise GroupingError("The newest verdicts file can't be read, or doesn't match its answers file; "
                                "run make loop-judge CONFIRM=1 again.")
        if row.case_id != answers[index].case_id:
            raise GroupingError("The newest verdicts file can't be read, or doesn't match its answers file; "
                                "run make loop-judge CONFIRM=1 again.")
        seen.add(index)
    return data, rows, path, answers_data, answers


def _groups(failures: list[Failure], tags: dict[str, str]) -> list[Group]:
    """Make one group per kind of failure and topic.

    Groups follow the judge's order of kinds, then topics alphabetically, with no topic last.
    """
    grouped: dict[tuple[str, str | None], list[int]] = {}
    for failure in failures:
        for kind in failure.kinds:
            grouped.setdefault((kind, tags.get(failure.question_id)), []).append(failure.answer_index)
    result = []
    for kind, topic in sorted(grouped, key=lambda pair: (FAILURE_KINDS.index(pair[0]), pair[1] is None, pair[1] or "")):
        slug = re.sub(r"[^a-z0-9]+", "-", f"{kind}-{topic or ''}".lower()).strip("-")
        # why: Slug spelling can merge punctuation or a missing topic; the hash keeps those groups distinct.
        suffix = hashlib.sha256(json.dumps([kind, topic]).encode()).hexdigest()[:8]
        result.append(Group(id=f"{slug}-{suffix}", kind=kind, topic=topic, failures=grouped[kind, topic]))
    return result


def _build(judge_path: Path) -> GroupsFile:
    """Put every answer in its bucket, and return what the groups file will hold.

    Raises ValueError with the fix when an input or a setting is missing or can't be read.
    """
    data, rows, answers_path, answers_data, answers = _read_sources(judge_path)
    load_local_env()
    try:
        provider, model = configured_answerer_llm_provider(), configured_llm_model()
    except ValueError as exc:
        raise GroupingError("Answer model settings are missing or invalid; run make loop-check.") from exc
    version = prompt_version()
    current_data = data_version()
    try:
        tags = question_tags()
    except (OSError, ValueError) as exc:
        raise GroupingError("Cannot read evals/datasets/question_categories_v1.jsonl; restore it from Git.") from exc
    counts = dict.fromkeys(("older_prompt", "other_answer_model", "other_data", "not_judged",
                            "no_verdict", "passed", "flag", "grouped"), 0)
    indexed = {row.answer_index: row for row in rows}
    failures: list[Failure] = []
    flags: list[Flag] = []
    for index, answer in enumerate(answers):
        row = indexed.get(index)
        kinds = judge_failure_kinds(row) if row is not None else []
        bucket = answer_bucket(answer, row, version=version, provider=provider, model=model,
                               current_data_version=current_data)
        if bucket == "flag":
            flags.append(Flag(answer_index=index, question_id=answer.case_id, kinds=kinds,
                              reason=answer.trace.escalation_reason or "decline"))
        elif bucket == "grouped":
            failures.append(Failure(answer_index=index, question_id=answer.case_id, kinds=kinds,
                                    prompt_files=_prompt_files(answer)))
        counts[bucket] += 1
    return GroupsFile(
        judge_file=os.path.relpath(judge_path, ROOT), judge_sha256=hashlib.sha256(data).hexdigest(),
        answers_file=os.path.relpath(answers_path, ROOT), answers_sha256=hashlib.sha256(answers_data).hexdigest(),
        data_version=current_data, prompt_version=version, answer_provider=provider, answer_model=model,
        judge_provider=rows[0].judge_provider, judge_model=rows[0].judge_model,
        judge_prompt_version=rows[0].judge_prompt_version, counts=counts,
        failures=failures, flags=flags, groups=_groups(failures, tags))


def print_summary(saved: GroupsFile, path: Path) -> None:
    """Print one line per group and per flag, then the counts, then the groups file's path."""
    questions = {failure.answer_index: failure.question_id for failure in saved.failures}
    for group in saved.groups:
        ids = ", ".join(questions[index] for index in group.failures)
        print(f"{group.kind} / {group.topic or 'no topic'}. Failed answers: {len(group.failures)} ({ids}).")
    if not saved.groups:
        print("No failures to group.")
    for flag in saved.flags:
        print(f"Flag: {flag.question_id}: {flag.reason}")
    print("Not grouped: " + ", ".join(f"{label} {saved.counts.get(key, 0)}" for key, label in (
        ("older_prompt", "older prompt"), ("other_answer_model", "other answer model"),
        ("other_data", "other data"), ("not_judged", "not judged"), ("no_verdict", "no verdict"), ("passed", "passed"), ("flag", "flags"))) + ".")
    print(f"Groups file: {path}")


def saved_groups(judge_path: Path) -> tuple[GroupsFile, Path, bool]:
    """Read or create groups for a judge file; return the groups, path, and whether they already existed.

    Raise GroupingError for unreadable groups or refused inputs. Unexpected storage errors keep their traceback.
    """
    path = judge_path.with_name(judge_path.name.removesuffix("-judge.jsonl") + "-groups.json")
    existed = path.exists()
    if existed:
        try:
            saved = GroupsFile.model_validate_json(path.read_bytes())
        except (OSError, ValueError) as exc:
            raise GroupingError(f"Cannot read {os.path.relpath(path, ROOT)}; "
                                "move it out of evals/results/loop/, then run make loop-group again.") from exc
        _require_current_data(saved, path)
    else:
        saved = _build(judge_path)
        with path.open("x", encoding="utf-8") as stream:
            stream.write(saved.model_dump_json(indent=2) + "\n")
        logger.info("loop_failures_grouped", extra={"counts": saved.counts, "groups_path": str(path)})
    return saved, path, existed


def main(argv: list[str] | None = None) -> int:
    """Run ``make loop-group``: save the groups for the newest judge file, or print the saved ones.

    Returns 0 after printing the groups, and 1 after a one-line refusal that names the fix. Calls
    no model. When the groups file exists, it checks today's data version before printing it.
    It refuses groups from other data without rewriting them or reading model settings.
    """
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    try:
        try:
            judge_path = newest_judge_file(DEFAULT_RESULTS_DIR)
        except ValueError as exc:
            raise GroupingError(str(exc)) from exc
        saved, path, existed = saved_groups(judge_path)
        if existed:
            print("These groups were saved earlier for the newest verdicts file; nothing was rewritten.")
        print_summary(saved, path)
    except GroupingError as exc:
        print(str(exc))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
