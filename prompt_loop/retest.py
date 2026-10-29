"""Retest one approved prompt edit: answer before and after it, then apply the agreed rule.

The judge model grades the target and held-out questions, so it can see a statement that the
passages don't support. Code checks score the frozen 53 eval questions in ``comparison_53.jsonl``,
with no model. One model has been both the judge model and the proposer model. So a mistake in its
prompt edit can pass its own grading, and the code checks can still catch a changed decision.

``make loop-retest`` prints the estimated cost, and calls the answer model and the judge only
with ``CONFIRM=1``. It refuses first when the working tree has changes or another edit is applied.
It also refuses when the edit no longer passes the edit checks, or when a person's judgments
disagree on whether a frozen 53 eval question needs a handoff. Where a person judged such a
question, its handoff check uses that judgment, not the answer key. It saves each retest's questions,
answers, verdicts and scores in one new folder under ``evals/results/loop/retests/``. The answer,
judge and grouping commands never read that folder. It ends with a ``retested`` row in the history
file. If an error or Ctrl+C stops it after the edit is applied, it undoes the edit and adds a
``deferred`` row instead.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
import shlex
import subprocess
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from deploydesk.config import load_local_env
from deploydesk.offline import eval as evaluation
from deploydesk.offline.categories import handoff_judgments
from deploydesk.offline.judge import JudgeConfiguration, judge_configuration, judge_failure_kinds
from deploydesk.prompting import prompt_version
from deploydesk.schema import JudgeCaseResult
from prompt_loop import answer, edit_checks, group, history, judge

ROOT = history.ROOT
# why: The 2026-10-19 kickoff agreed on three answers on each side. Changing this needs a new agreement.
REPEATS = 3
# why: The 2026-10-19 kickoff defined passing as at least 2 of 3 answers. Change it only with REPEATS.
PASS_COUNT = 2
# why: Prices in .env quote one million tokens; change only if that pricing unit changes.
TOKENS_PER_MTOK = 1_000_000
# why: The terminal and page 3 share the last 20 lines.
# Re-measure how many lines explain a failed gate before changing this count.
CHECK_OUTPUT_LINES = 20
logger = logging.getLogger(__name__)


def change_rows(rows: list[history.Row]) -> dict[str, list[history.Row]]:
    """Return each change's rows in history order, keyed by change id. Reads and writes no file."""
    changes: dict[str, list[history.Row]] = {}
    for row in rows:
        if "change_id" in row:
            changes.setdefault(row["change_id"], []).append(row)
    return changes


def approved_edit(rows: list[history.Row]) -> history.Row | None:
    """Return the ``suggested`` row of the next edit to retest, or ``None``.

    That is the lowest change id whose newest ``fix_decision`` approves it, and whose newest row is
    that decision or a ``deferred`` row. It skips any edit with an ``accepted`` or ``rejected`` row.
    """
    for _, entries in sorted(change_rows(rows).items()):
        if any(row["kind"] in {"accepted", "rejected"} for row in entries):
            continue
        decisions = [row for row in entries if row["kind"] == "fix_decision"]
        if (decisions and decisions[-1]["approved"]
                and entries[-1]["kind"] in {"fix_decision", "deferred"}):
            return next(row for row in entries if row["kind"] == "suggested")
    return None


def waiting_change(rows: list[history.Row], kind: str) -> history.Row | None:
    """Return the last row of the newest change whose last row has this kind, or ``None``.

    ``"applied"`` finds an edit that a retest applied and never finished. ``"retested"`` finds a
    retest waiting for a decision on page 3.
    """
    return next((entries[-1] for entries in reversed(list(change_rows(rows).values()))
                 if entries[-1]["kind"] == kind), None)


def git(root: Path, *arguments: str) -> str:
    """Return Git's output for the checkout at ``root``. A failed Git command raises with its traceback."""
    return subprocess.run(["git", *arguments], cwd=root, check=True,
                          capture_output=True, text=True).stdout.rstrip("\n")


def restore_command(edit: history.Row) -> str:
    """Return the ``git restore`` command that undoes an edit a killed retest left applied.

    The retest started from a clean tree, so restoring these three files returns to the base commit.
    """
    return shlex.join(["git", "restore", "--", f'src/deploydesk/prompts/{edit["file"]}',
                       "tests/prompt_snapshots.jsonl", "prompt_loop/data/history.jsonl"])


def killed_message(edit: history.Row) -> str:
    """Return the message for an edit applied with no retest result, and the command that undoes it."""
    return (f'{edit["change_id"]} is applied with no retest result. If no retest is running, restore the files with:\n'
            + restore_command(edit))


def commit_history_commands() -> str:
    """Return the message and git commands that commit the history file.

    The base commit must hold the edit's ``suggested`` row, so the retest's tree can be rebuilt.
    """
    return ('Commit the history file first, so the base commit holds this prompt edit:\n'
            'git add -- prompt_loop/data/history.jsonl\n'
            "git commit -m 'Record approved prompt edit'")


def _passing(row: dict[str, Any]) -> bool:
    return row["status"] == "completed" and not judge_failure_kinds(JudgeCaseResult.model_validate(row))


def evaluate_rules(targets: list[str], held_out: list[str], before: dict[str, list[dict[str, Any]]],
                   after: dict[str, list[dict[str, Any]]], comparison_before: dict[str, bool],
                   comparison_after: dict[str, bool], retries: dict[str, bool]) -> dict[str, Any]:
    """Apply the three rules agreed at kickoff, and return the counts and the verdict.

    ``before`` and ``after`` map each target and held-out question to its 3 judge rows.
    ``comparison_before`` and ``comparison_after`` map each question of the 53 to its code-check
    result. ``retries`` holds the result of answering again each question that started failing.

    A target that passed at least 2 of 3 answers before the edit is "not reproduced", and rule 1
    leaves it out. The verdict is ``None`` when no target reproduced, or when the judge left any
    answer ungraded. Rule 3 breaks only when a question fails again when answered once more.
    """
    ungraded = [f"{side}: {case_id}, answer {index + 1}"
                for side, grades in (("before", before), ("after", after))
                for case_id in targets + held_out for index in range(REPEATS)
                if index >= len(grades.get(case_id, [])) or grades[case_id][index]["status"] != "completed"]
    counts: dict[str, dict[str, Any]] = {case_id: {"before": sum(_passing(row) for row in before.get(case_id, [])),
                        "after": sum(_passing(row) for row in after.get(case_id, []))}
              for case_id in targets + held_out}
    for case_id, count in counts.items():
        was, now = count["before"] >= PASS_COUNT, count["after"] >= PASS_COUNT
        count["status"] = ("not reproduced: it passed without the prompt edit" if was else
                           "fixed" if now else "not fixed") if case_id in targets else (
                               "started failing" if was and not now else "still passing" if now else "still failing")
    reproduced = [case_id for case_id in targets if counts[case_id]["before"] < PASS_COUNT]
    fixed = sum(counts[case_id]["after"] >= PASS_COUNT for case_id in reproduced)
    started = [case_id for case_id in held_out
               if counts[case_id]["before"] >= PASS_COUNT > counts[case_id]["after"]]
    twice = [case_id for case_id, passed in comparison_before.items()
             if passed and not comparison_after[case_id] and retries.get(case_id) is False]
    rules = {"1": fixed > len(reproduced) - fixed, "2": not started, "3": not twice}
    verdict = None if ungraded or not reproduced else "passed" if all(rules.values()) else "failed"
    return {"verdict": verdict, "rules": rules, "ungraded": ungraded,
            "targets": {key: counts[key] for key in targets}, "held_out": {key: counts[key] for key in held_out},
            "reproduced": len(reproduced), "fixed": fixed, "started_failing": started, "failed_twice": twice}


def check_snapshots(before: bytes, after: bytes, old_text: str, new_text: str) -> None:
    """Raise ValueError unless each changed snapshot row differs from its old row only by the edit.

    Each place the old row holds the old text, the new row must hold the old or the new text.
    Everything else must match, and the row count and case names must stay the same.
    """
    old_rows = [json.loads(line) for line in before.splitlines()]
    new_rows = [json.loads(line) for line in after.splitlines()]
    if len(old_rows) != len(new_rows):
        raise ValueError("The snapshot row count changed.")
    for old, new in zip(old_rows, new_rows, strict=True):
        if old == new:
            continue
        # why: A sample value in the row may hold the old text too, so each place may keep either text.
        replacement = f"(?:{re.escape(old_text)}|{re.escape(new_text)})"
        pattern = replacement.join(re.escape(part) for part in old["prompt"].split(old_text))
        if (dict(new, prompt=old["prompt"]) != old
                or re.fullmatch(pattern, new["prompt"]) is None):
            raise ValueError(f'The snapshot {old["case"]} changed outside the prompt edit.')


def read_rows(path: Path) -> list[dict[str, Any]]:
    """Return the JSON value on each non-blank line of ``path``; each line should hold an object.

    Read and parse errors pass through.
    """
    return [json.loads(line) for line in path.read_bytes().splitlines() if line.strip()]


def reusable_comparison(root: Path, ids: set[str], version: str, provider: str, model: str) -> Path | None:
    """Return the newest saved run of the 53 that may serve as the before-run, or ``None``.

    Every row must be a ``product_live`` answer from a clean tree, with today's prompt version,
    answer provider and answer model. The run must hold each question of the 53 once. It searches
    ``make eval-live`` runs and earlier retests' before-runs, and skips files it can't read.
    """
    results = root / "evals/results"
    paths = [*results.glob("*.jsonl"), *(results / "loop/retests").glob("*/comparison-before.jsonl")]
    for path in sorted(paths, key=lambda item: (item.parent.name if item.name == "comparison-before.jsonl"
                                               else item.name), reverse=True):
        try:
            rows = read_rows(path)
            if (len(rows) == len(ids) and {row["case_id"] for row in rows} == ids
                    and all(row.get("runner") == "product_live" and row.get("worktree_state") == "clean"
                            and row.get("prompt_version") == version and row.get("answer_provider") == provider
                            and row.get("answer_model") == model and type(row.get("passed")) is bool
                            and type(row.get("needs_escalation")) is bool
                            and type(row.get("expects_escalation")) is bool
                            and isinstance(row.get("checks"), dict)
                            and all(type(row["checks"].get(name)) is bool for name in evaluation.CHECK_NAMES)
                            for row in rows)):
                return path
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return None


def comparison_checks(row: dict[str, Any], judged_handoffs: dict[str, bool]) -> dict[str, bool]:
    """Return saved code checks with the handoff check scored against a judgment, when present.

    The saved row is unchanged. Questions without a judgment keep their saved checks.
    """
    checks = dict(row["checks"])
    if row["case_id"] in judged_handoffs:
        checks["escalation_accuracy"] = row["needs_escalation"] is judged_handoffs[row["case_id"]]
    return checks


def _comparison_scores(rows: list[dict[str, Any]], judgments: dict[str, bool]) -> dict[str, bool]:
    return {row["case_id"]: evaluation.score_checks(
        comparison_checks(row, judgments), needs_escalation=row["needs_escalation"],
        expects_escalation=judgments.get(row["case_id"], row["expects_escalation"]),
    )[0] for row in rows}


def _judgments(root: Path, ids: set[str]) -> tuple[dict[str, bool], dict[str, str]]:
    readings = handoff_judgments(labels_dir=root / "evals/labels", adjudications_dir=root / "evals/adjudications")
    selected = {case_id: readings[case_id] for case_id in sorted(ids & readings.keys())}
    conflicts = []
    for case_id, entries in selected.items():
        if len({entry.needs_escalation for entry in entries}) > 1:
            conflicts.append(f"A person's judgments disagree on whether {case_id} needs a handoff, so the retest can't score it.")
            conflicts.extend(f"{entry.path.relative_to(root)}: " +
                             ("a handoff is needed." if entry.needs_escalation else "no handoff is needed.") for entry in entries)
    if conflicts:
        raise ValueError("\n".join([*conflicts, "Correct the wrong judgment and commit it, then run make loop-retest again."]))
    files = sorted({entry.path for entries in selected.values() for entry in entries})
    return ({case_id: entries[0].needs_escalation for case_id, entries in selected.items()},
            {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest() for path in files})


def tree_changes(status: str) -> tuple[list[str], bool]:
    """Return changed paths and whether only history changed, from Git's porcelain output."""
    paths = [line[3:] for line in status.splitlines()]
    return paths, paths == ["prompt_loop/data/history.jsonl"]


def _failures(edit: history.Row) -> list[group.Failure]:
    # why: Suggestion-time checks already verified which prompt file each target used.
    return [group.Failure(answer_index=index, question_id=target, kinds=[], prompt_files=[edit["file"]])
            for index, target in enumerate(edit["targets"])]


def run_check(*, root: Path, output_path: Path, env: dict[str, str]) -> int:
    """Save make check's output; print its path on success or the last 20 lines on failure.

    Return the exit code using the supplied shell settings. The full output stays in output_path.
    """
    with output_path.open("x", encoding="utf-8") as stream, subprocess.Popen(
        ["make", "check"], cwd=root, env=env, stdout=stream, stderr=subprocess.STDOUT, text=True,
    ) as process:
        code = process.wait()
    if code:
        print("make check failed with the prompt edit applied, so the retest stopped. The last 20 lines of its output:", flush=True)
        for line in output_path.read_text().splitlines()[-CHECK_OUTPUT_LINES:]:
            print(line, flush=True)
    else:
        print(f"make check passed. Its output is in {history.display_path(output_path)}.", flush=True)
    return code


def _scored(cases: Sequence[evaluation.EvalCase], source: Path, path: Path) -> None:
    try:
        report = evaluation.run_evaluations(cases, dataset_path=source, runners=("product_live",),
                                            load_corpus_before_run=False)
    except evaluation.IncompleteEvalError as exc:
        # why: Keep the answers already paid for, in the retest's folder, even when the run stops.
        path.write_text("".join(record.model_dump_json() + "\n" for record in exc.results))
        raise
    evaluation.write_results(report, results_path=path)


def _graded(cases: Sequence[evaluation.AdjudicationCase], source: Path, folder: Path,
            side: str, configuration: JudgeConfiguration) -> dict[str, list[dict[str, Any]]]:
    print(f"{'Without' if side == 'before' else 'With'} the prompt edit: answering the target questions and held-out questions.", flush=True)
    answers_path, judge_path = folder / f"{side}-answers.jsonl", folder / f"{side}-judge.jsonl"
    written = answer.write_answers(cases, dataset_path=source, repeats=REPEATS, path=answers_path,
                                    load_corpus_before_run=side == "before")
    if written.error is not None:
        raise written.error
    print(f"{'Without' if side == 'before' else 'With'} the prompt edit: the judge model grades those answers.", flush=True)
    judge.write_judgments(answers_path, path=judge_path, configuration=configuration)
    answers = read_rows(answers_path)
    grades = {row["answer_index"]: row for row in read_rows(judge_path)} if judge_path.exists() else {}
    grouped: dict[str, list[dict[str, Any]]] = {case.id: [] for case in cases}
    for index, saved in enumerate(answers):
        grouped[saved["case_id"]].append(grades.get(index, {"status": "failed"}))
    return grouped


def _cost(rows: list[dict[str, Any]], input_price: float, output_price: float, *, answers: bool) -> float | str:
    if not rows:
        return "unknown"
    total = 0.0
    for row in rows:
        usage = row.get("usage")
        calls = row.get("trace", {}).get("model_calls") if answers else None
        if usage is None or (calls and any(call.get("unknown_usage_calls", 0) for call in calls.values())):
            return "unknown"
        total += (usage["input_tokens"] * input_price + usage["output_tokens"] * output_price) / TOKENS_PER_MTOK
    return total


def _cutoffs(rows: list[dict[str, Any]]) -> dict[str, int | str]:
    totals = [row.get("trace", {}).get("model_calls") for row in rows]
    unknown = any(calls is None or any(call.get("expanded_reply_calls") is None for call in calls.values())
                  for calls in totals)
    return {"first": "unknown" if unknown else sum(any(call["expanded_reply_calls"] for call in calls.values())
                                                  for calls in totals if calls is not None),
            "twice": sum(row.get("trace", {}).get("escalation_reason") == "answer_truncated" for row in rows)}


def run_retest(edit: history.Row, *, root: Path, history_path: Path, prompts: Path,
               cases: list[evaluation.AdjudicationCase], held_out: list[str],
               comparison: list[evaluation.EvalCase], reused: Path | None,
               configuration: JudgeConfiguration, provider: str, model: str,
               input_price: float, output_price: float, gate_environment: dict[str, str],
               judged_handoffs: dict[str, bool], judgment_files: dict[str, str]) -> Path:
    """Run one paid retest of ``edit``, and return its folder.

    First the retest answers the targets and held-out questions, and the judge grades them. Then it
    answers the 53, unless it reuses a saved run. Then it applies the edit, re-records and checks the
    snapshots, and runs ``make check``. If both checks pass, it answers the targets and held-out
    questions again, and the judge grades them. Then it answers the 53, and answers again each
    question of the 53 that started failing. A failed
    snapshot check or ``make check`` skips that after side, and saves the verdict "failed".
    ``judged_handoffs`` maps each question of the 53 that a person judged to whether it needs a
    handoff. Its handoff check uses that value instead of the answer key. ``judgment_files`` maps
    each file that gave one of those judgments to its SHA-256. Every finished retest saves both.
    ``gate_environment`` excludes values loaded from ``.env`` and the outer Make command's settings.

    Raises:
        RetestStopped: After an error or Ctrl+C. If the edit was applied, the prompt file and the
            snapshots get their earlier bytes back, and a ``deferred`` row saves the reason. Paid
            files stay in the folder.
    """
    base = git(root, "rev-parse", "HEAD")
    version = prompt_version(prompts)
    stamp = datetime.now(UTC).strftime("%Y-%m-%dT%H%M%S.%fZ")
    folder = root / "evals/results/loop/retests" / f'{stamp}-{edit["change_id"]}'
    folder.mkdir(parents=True)
    source = folder / "questions.jsonl"
    source.write_text("".join(case.model_dump_json() + "\n" for case in cases))
    snapshots = root / "tests/prompt_snapshots.jsonl"
    snapshot_bytes = snapshots.read_bytes()
    applied = False
    try:
        before = _graded(cases, source, folder, "before", configuration)
        comparison_source = root / "evals/datasets/comparison_53.jsonl"
        before_path = folder / "comparison-before.jsonl"
        if reused:
            print("Without the prompt edit: reusing the saved run of the frozen 53 eval questions.", flush=True)
            before_path.write_bytes(reused.read_bytes())
        else:
            print("Without the prompt edit: answering the frozen 53 eval questions.", flush=True)
            _scored(comparison, comparison_source, before_path)
        print("Applying the prompt edit.", flush=True)
        history.apply_edit(edit["file"], edit["old_text"], edit["new_text"], change_id=edit["change_id"],
                           history_path=history_path, prompt_dir=prompts)
        applied = True
        print("Recording the prompt snapshots, and checking that only the prompt edit changed them.", flush=True)
        history.record_snapshots()
        cause: str | None = None
        try:
            check_snapshots(snapshot_bytes, snapshots.read_bytes(), edit["old_text"], edit["new_text"])
        except ValueError:
            cause = "snapshot check"
        else:
            print("Running make check with the prompt edit applied.", flush=True)
            cause = "make check" if run_check(root=root, output_path=folder / "make-check.txt", env=gate_environment) else None
        after: dict[str, list[dict[str, Any]]] = {}
        before_rows = read_rows(before_path)
        before_scores = _comparison_scores(before_rows, judged_handoffs)
        after_rows: list[dict[str, Any]] = []
        retry_scores: dict[str, bool] = {}
        if cause:
            summary: dict[str, Any] = {"verdict": "failed", "cause": cause, "rules": {},
                                       "targets": {}, "held_out": {}}
        else:
            after = _graded(cases, source, folder, "after", configuration)
            print("With the prompt edit: answering the frozen 53 eval questions.", flush=True)
            after_path = folder / "comparison-after.jsonl"
            _scored(comparison, comparison_source, after_path)
            after_rows = read_rows(after_path)
            after_scores = _comparison_scores(after_rows, judged_handoffs)
            newly_failed = [case for case in comparison if before_scores[case.id] and not after_scores[case.id]]
            if newly_failed:
                print("With the prompt edit: a second answer for each frozen 53 eval question that started failing.", flush=True)
                retry_path = folder / "comparison-retry.jsonl"
                _scored(newly_failed, comparison_source, retry_path)
                retry_scores = _comparison_scores(read_rows(retry_path), judged_handoffs)
            summary = evaluate_rules(edit["targets"], held_out, before, after,
                                     before_scores, after_scores, retry_scores)
        comparison_summary = {"before_passes": sum(before_scores.values()),
                              "after_passes": sum(after_scores.values()) if after_rows else None,
                              "before_run": history.display_path(reused or before_path), "reused": reused is not None,
                              "changed": {row["case_id"]: {"before": before_scores[row["case_id"]], "after": after_scores[row["case_id"]],
                                                          "retry": retry_scores.get(row["case_id"])}
                                          for row in after_rows if before_scores[row["case_id"]] != after_scores[row["case_id"]]}}
        costs: dict[str, float | str] = {}
        cutoffs: dict[str, Any] = {}
        for side in ("before", "after"):
            for suffix in ("answers", "judge"):
                path = folder / f"{side}-{suffix}.jsonl"
                records = read_rows(path) if path.exists() else []
                costs[f"{side}_{suffix}"] = _cost(records, input_price if suffix == "answers" else configuration.input_usd_per_mtok,
                                                output_price if suffix == "answers" else configuration.output_usd_per_mtok,
                                                answers=suffix == "answers") if side == "before" or after else 0.0
                if suffix == "answers":
                    cutoffs[side] = _cutoffs(records)
            path = folder / f"comparison-{side}.jsonl"
            records = read_rows(path) if path.exists() else []
            costs[f"comparison_{side}"] = 0.0 if side == "before" and reused else (
                _cost(records, input_price, output_price, answers=True) if records else 0.0)
            cutoffs[f"comparison_{side}"] = _cutoffs(records)
        retry_path = folder / "comparison-retry.jsonl"
        costs["comparison_retry"] = _cost(read_rows(retry_path), input_price, output_price, answers=True) if retry_path.exists() else 0.0
        costs["total"] = "unknown" if "unknown" in costs.values() else sum(value for value in costs.values() if isinstance(value, float))
        summary.update(change_id=edit["change_id"], base_commit=base, folder=history.display_path(folder),
                       comparison=comparison_summary, cutoffs=cutoffs, cost=costs,
                       judged_handoffs=judged_handoffs, judgment_files=judgment_files,
                       answer_provider=provider, answer_model=model, judge_provider=configuration.provider,
                       judge_model=configuration.model, prompt_version_before=version,
                       prompt_version_after=prompt_version(prompts),
                       judge_prompt_version=prompt_version(prompts, file_names=("judge.txt", "judge_repair.txt")),
                       files={path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in folder.iterdir()})
        summary_path = folder / "summary.json"
        summary_path.write_text(json.dumps(summary, indent=2) + "\n")
        # why: The summary can't hold its own SHA-256, so only the history row adds it.
        fields = summary | {"files": summary["files"] | {"summary.json": hashlib.sha256(summary_path.read_bytes()).hexdigest()}}
        history.append_row("retested", history_path=history_path, **fields)
    except (Exception, KeyboardInterrupt) as exc:
        reason = "Ctrl+C" if isinstance(exc, KeyboardInterrupt) else type(exc).__name__
        terminal_reason = reason if isinstance(exc, KeyboardInterrupt) else f"{reason}: {exc}"
        if applied:
            history.undo_edit(edit["change_id"], "deferred", reason=reason, history_path=history_path, prompt_dir=prompts)
            snapshots.write_bytes(snapshot_bytes)
        logger.warning("loop_retest_stopped", extra={"change_id": edit["change_id"], "reason": reason})
        if applied:
            print(f"The retest stopped: {terminal_reason}. The prompt file and the snapshots are back as they were, "
                  "and a deferred row records the stop. Commit the history file, then run make loop-retest CONFIRM=1 to try again.")
        else:
            print(f"The retest stopped: {terminal_reason}. No file that Git tracks changed. "
                  "Run make loop-retest CONFIRM=1 to try again.")
        raise RetestStopped from exc
    print(f'Verdict: {summary["verdict"]}.' if summary["verdict"] else "No verdict.")
    print(f"Retest files: {history.display_path(folder)}")
    print("Next: make loop-result, to decide on the prompt edit.")
    logger.info("loop_retested", extra={"change_id": edit["change_id"], "verdict": summary["verdict"], "folder": str(folder)})
    return folder


class RetestStopped(Exception):
    """Raised after a retest stopped and printed why. Any edit it applied is already undone."""


def main(argv: list[str] | None = None) -> int:
    """Run ``make loop-retest``: refuse, or print the estimate, then retest with ``--confirm 1``.

    Returns 0 after the estimate or a finished retest, and 1 after a refusal or a stopped retest.
    Every refusal comes before the estimate, and before any model client is built.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm", default="")
    args = parser.parse_args(argv)
    root, history_path, prompts = ROOT, ROOT / "prompt_loop/data/history.jsonl", ROOT / "src/deploydesk/prompts"
    try:
        rows = history.check_chain(history_path)
        applied = waiting_change(rows, "applied")
        if applied:
            raise ValueError(killed_message(applied))
        waiting = waiting_change(rows, "retested")
        if waiting:
            raise ValueError(f'{waiting["change_id"]} is waiting for your decision on page 3. Run make loop-result.')
        status = git(root, "status", "--porcelain", "--untracked-files=all")
        if status:
            paths, history_only = tree_changes(status)
            if history_only:
                raise ValueError(commit_history_commands())
            raise ValueError("The working tree has changes, and the retest needs a clean tree. Commit or remove these first: " + ", ".join(paths) + ".")
        loaded_names = load_local_env() or set()
        if os.environ.get("REVIEWER_MODEL", "").strip():
            raise ValueError("Answer review is on; the prompt loop measures answers with it off; blank REVIEWER_MODEL in .env.")
        live = evaluation.live_eval_configuration()
        configuration = judge_configuration()
        edit = approved_edit(rows)
        if edit is None:
            raise ValueError("No approved prompt edit is waiting. Run make loop-next to see the next step.")
        suggested = edit_checks.SuggestedEdit.model_validate({key: edit[key] for key in edit_checks.SuggestedEdit.model_fields})
        refusal = edit_checks.check_edit(suggested, _failures(edit), history_path=history_path, prompt_dir=prompts)
        if refusal:
            raise ValueError(f'{edit["change_id"]} fails the {refusal.check} check against today\'s files: {refusal.detail} Reject it on page 2 with make loop-review.')
        working = evaluation.load_adjudication_cases(root / "evals/datasets/loop_working.jsonl")
        by_id = {case.id: case for case in working}
        for target in edit["targets"]:
            if target not in by_id:
                raise ValueError(f"Target question {target} isn't in evals/datasets/loop_working.jsonl, so the retest can't ask it again. Reject the prompt edit on page 2 with make loop-review.")
        held = evaluation.load_adjudication_cases(root / "evals/datasets/loop_held_out.jsonl")
        cases = [by_id[target] for target in edit["targets"]] + held
        comparison = evaluation.load_cases(root / "evals/datasets/comparison_53.jsonl")
        judged_handoffs, judgment_files = _judgments(root, {case.id for case in comparison})
        reused = reusable_comparison(root, {case.id for case in comparison}, prompt_version(prompts), live.provider, live.model)
    except (ValueError, OSError) as exc:
        print(str(exc))
        return 1
    unit_answer = (answer.ESTIMATED_INPUT_TOKENS * live.input_usd_per_mtok
                   + answer.ESTIMATED_OUTPUT_TOKENS * live.output_usd_per_mtok) / TOKENS_PER_MTOK
    unit_judge = (judge.ESTIMATED_INPUT_TOKENS * configuration.input_usd_per_mtok
                  + judge.ESTIMATED_OUTPUT_TOKENS * configuration.output_usd_per_mtok) / TOKENS_PER_MTOK
    # why: The retest answers the targets and held-out questions on both sides. It answers the 53 on
    # both sides too, unless it reuses a saved before-run.
    sides = 2
    estimate = len(cases) * REPEATS * sides * (unit_answer + unit_judge) + len(comparison) * (1 if reused else sides) * unit_answer
    print(f'Prompt edit to retest: {edit["change_id"]}, {edit["file"]}.')
    print(f"Target questions: {len(edit['targets'])}. Held-out questions: {len(held)}. Answers for each, without and with the prompt edit: {REPEATS}.")
    print(f"Run of the frozen 53 eval questions without the prompt edit: reused {history.display_path(reused)}." if reused else
          "Run of the frozen 53 eval questions without the prompt edit: none saved for these prompts and this answer model, so the retest answers them.")
    print(f"Estimated cost: about ${estimate:.2f}; each frozen 53 eval question answered once more adds about ${unit_answer:.2f}. Answer model: {live.provider}/{live.model}. Judge model: {configuration.provider}/{configuration.model}.")
    if args.confirm != "1":
        print("No answers requested. Run make loop-retest CONFIRM=1 to start the retest.")
        return 0
    # why: The nested gate must not inherit paid confirmation or retest-only search and Make settings.
    removed = loaded_names | {"CONFIRM", "EMBEDDINGS", "VECTOR_STORE", "MAKEFLAGS", "MFLAGS", "MAKELEVEL"}
    gate_environment = {key: value for key, value in os.environ.items() if key not in removed}
    try:
        run_retest(edit, root=root, history_path=history_path, prompts=prompts, cases=cases,
                   held_out=[case.id for case in held], comparison=comparison, reused=reused,
                   configuration=configuration, provider=live.provider, model=live.model,
                   input_price=live.input_usd_per_mtok, output_price=live.output_usd_per_mtok, gate_environment=gate_environment,
                   judged_handoffs=judged_handoffs, judgment_files=judgment_files)
    except RetestStopped:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
