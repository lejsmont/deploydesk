"""Serve page 3, the result of one retest, and save the person's decision. Calls no model.

``make loop-result`` opens the newest retest waiting for a decision. Accept adds an ``accepted``
row. Reject and keep put the old text back in the prompt file, re-record the snapshots, and add a
``rejected`` or ``deferred`` row. A decision is final.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import shlex
import subprocess
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse

from prompt_loop import history, retest, review_server
from prompt_loop.review_server import escape

# why: Page 2 and page 3 agreed on 2,000 characters for reasons. Revisit after reading the first run's reasons.
MAX_REASON_CHARS = 2000
NOT_WAITING = "This retest isn't waiting for a decision. Reload the page."
FILES_CHANGED = "The retest's files changed after this page opened. Run make loop-result again."
logger = logging.getLogger(__name__)


def choices(summary: history.Row) -> dict[str, str]:
    """Return the choices this verdict allows, with their labels.

    A failed make check or snapshot check allows only reject. A passed verdict allows accept or
    reject. Otherwise the person can also keep the prompt edit for a later run.
    """
    stopped = summary["verdict"] == "failed" and summary.get("cause") in {"make check", "snapshot check"}
    offered = {} if stopped else {"accept": "Accept the prompt edit"}
    offered["reject"] = "Reject the prompt edit"
    if not stopped and summary["verdict"] != "passed":
        offered["keep"] = "Keep it for a later run"
    return offered


def commit_commands(change_id: str, file: str, value: str) -> str:
    """Return the git commands that commit a decision, for the person to run.

    Accept commits the prompt file, the snapshots and the history file. Reject and keep commit only
    the history file, since the other two are back as they were in the base commit.
    """
    paths = ([f"src/deploydesk/prompts/{file}", "tests/prompt_snapshots.jsonl"] if value == "accept" else [])
    paths.append("prompt_loop/data/history.jsonl")
    return (shlex.join(["git", "add", "--", *paths]) + "\n"
            + shlex.join(["git", "commit", "-m", {
                "accept": f"Accept {change_id}, a prompt edit to {file}",
                "reject": f"Reject {change_id}", "keep": f"Keep {change_id} for a later retest",
            }[value]]))


def _verdict(summary: history.Row) -> str:
    if summary.get("cause") == "snapshot check":
        return "Verdict: failed. A prompt snapshot changed beyond the prompt edit, so the retest stopped before answering again."
    if summary.get("cause") == "make check":
        return "Verdict: failed. make check failed with the prompt edit applied, so the retest stopped before answering again."
    if summary["verdict"] == "passed":
        return "Verdict: passed. The prompt edit met all three rules."
    if summary["verdict"] == "failed":
        broken = [number for number, passed in summary["rules"].items() if not passed]
        if len(broken) == 1:
            return f"Verdict: failed. Rule {broken[0]} broke."
        names = ", ".join(broken[:-1]) + " and " + broken[-1]
        return f"Verdict: failed. Rules {names} broke."
    if summary.get("ungraded"):
        return "No verdict. The judge model couldn't grade these answers: " + ", ".join(summary["ungraded"]) + "."
    return "No verdict. No target question failed in at least 2 of its 3 answers without the prompt edit, so there was nothing to fix."


def _evidence(folder: Path, side: str, case_id: str, *, comparison: bool = False) -> str:
    path = folder / (f"comparison-{side}.jsonl" if comparison else f"{side}-answers.jsonl")
    if not path.exists():
        return ""
    judge_path = folder / f"{side}-judge.jsonl"
    judges = {row["answer_index"]: row for row in retest.read_rows(judge_path)} if judge_path.exists() and not comparison else {}
    heading = ("Answered once more with the prompt edit" if side == "retry"
               else f"{'Without' if side == 'before' else 'With'} the prompt edit")
    parts = [f"<h4>{heading}</h4>"]
    for index, row in enumerate(retest.read_rows(path)):
        if row["case_id"] != case_id:
            continue
        text = row.get("answer_text", "") if comparison else row["answer"]["text"]
        parts.append(f'<h5>Question</h5><pre>{escape(row["question"])}</pre>'
                     f'<h5>Answer</h5><pre>{escape(text)}</pre>')
        checks = row.get("checks", {})
        failed = [name for name, passed in checks.items() if passed is False]
        if comparison and failed:
            parts.append(f'<p>Code checks failed: {escape(", ".join(failed))}.</p>')
            # why: The failed-check line doesn't say whether a handoff was missed or unneeded.
            # escalation_error does. Any value but "over" or "missed" adds no line, not a guess.
            if "escalation_accuracy" in failed:
                if row.get("escalation_error") == "over":
                    parts.append(f'<p>{escape("Unneeded handoff: DeployDesk handed off this question, but its answer key expects no handoff.")}</p>')
                elif row.get("escalation_error") == "missed":
                    parts.append(f'<p>{escape("Missed handoff: DeployDesk didn\'t hand off this question, but its answer key expects a handoff.")}</p>')
        if index in judges:
            parts.append(f'<h5>The judge model&#x27;s reason</h5><pre>{escape(judges[index]["reason"])}</pre>')
    return "".join(parts)


def _money(value: float | str) -> str:
    if value == "unknown":
        return "unknown"
    # why: Six decimal places show token charges; re-measure token prices before changing this precision.
    return f"${value:.6f}".rstrip("0").rstrip(".")


def _total_cost(summary: history.Row) -> str:
    cost = summary["cost"]
    return ("Cost of this retest: unknown, because a model didn't report its token counts."
            if cost["total"] == "unknown" else f'Cost of this retest: {_money(cost["total"])}.')


def _cost_lines(summary: history.Row) -> str:
    cost = summary["cost"]
    lines = [_total_cost(summary)]
    for key, label in (("before_answers", "Answers without the prompt edit"), ("before_judge", "Judge model grading, without the prompt edit"),
                       ("comparison_before", "The frozen 53 eval questions without the prompt edit"), ("after_answers", "Answers with the prompt edit"),
                       ("after_judge", "Judge model grading, with the prompt edit"), ("comparison_after", "The frozen 53 eval questions with the prompt edit"),
                       ("comparison_retry", "The frozen 53 eval questions answered once more")):
        value = "$0, reused" if key == "comparison_before" and summary["comparison"]["reused"] else _money(cost.get(key, "unknown"))
        lines.append(f"{label}: {value}.")
    return "<h2>Cost</h2>" + "".join(f"<p>{escape(line)}</p>" for line in lines)


def _cutoff_lines(summary: history.Row) -> str:
    parts = ['<p>When the answer model reaches its reply limit, DeployDesk asks once more with a larger limit. '
             "If that reply is also cut off, DeployDesk's code hands off the question. The three rules do not read these counts.</p>"]
    for label, before_key, after_key in (("Target questions and held-out questions", "before", "after"),
                                         ("The frozen 53 eval questions", "comparison_before", "comparison_after")):
        before = summary["cutoffs"][before_key]
        after = {"first": "not measured", "twice": "not measured"} if summary.get("cause") else summary["cutoffs"][after_key]
        parts.append(f'<h3>{label}: cut-off replies</h3><p>Answers whose first reply was cut off, without the prompt edit: {before["first"]}. With the prompt edit: {after["first"]}.</p>'
                     f'<p>Answers cut off twice, without the prompt edit: {before["twice"]}. With the prompt edit: {after["twice"]}.</p>')
    return "".join(parts)


def _summary_lines(summary: history.Row) -> str:
    stopped = bool(summary.get("cause"))
    parts = ['<section id="retest-summary"><h2>Retest summary</h2>', f'<p>{escape(_verdict(summary))}</p>']
    for number in ("1", "2", "3"):
        held = summary["rules"].get(number)
        parts.append(f'<p>Rule {number} held: {"not measured" if stopped or held is None else "yes" if held else "no"}.</p>')
    fixed = [key for key, value in summary["targets"].items() if value["status"] == "fixed"]
    not_reproduced = [key for key, value in summary["targets"].items() if value["status"].startswith("not reproduced")]
    changed = summary["comparison"]["changed"]
    # why: A first failure that passes its retry does not break rule 3.
    retry_labels = {True: "passed its retry", False: "failed its retry", None: "no retry"}
    started_failing = [f"{key} ({retry_labels[value.get('retry')]})"
                      for key, value in changed.items() if value["before"] and not value["after"]]
    started_passing = [key for key, value in changed.items() if not value["before"] and value["after"]]
    fixed_line = ("Target questions fixed: not measured." if stopped else
                  f'Target questions fixed: {summary["fixed"]} of {summary["reproduced"]}. Questions: {", ".join(fixed) or "none"}.')
    parts.append(f'<p>{escape(fixed_line)}</p>')
    for label, ids in (("Target questions not reproduced", not_reproduced),
                       ("Held-out questions that started failing", summary.get("started_failing", [])),
                       ("Frozen 53 eval questions that started failing", started_failing),
                       ("Frozen 53 eval questions that started passing", started_passing)):
        text = "not measured" if stopped else ", ".join(ids) or "none"
        parts.append(f'<p>{label}: {escape(text)}.</p>')
    parts.extend((_cutoff_lines(summary), f'<p>{escape(_total_cost(summary))}</p>', '</section>'))
    return "".join(parts)


def _warning_lines(summary: history.Row) -> list[str]:
    lines = []
    if summary["verdict"] is None:
        lines.append("The judge model couldn't grade these answers: " + ", ".join(summary["ungraded"]) + "."
                     if summary.get("ungraded") else "No target question reproduced its failure.")
    for number, held in summary["rules"].items():
        if held:
            continue
        if number == "1":
            ids = [key for key, value in summary["targets"].items() if value["status"] == "not fixed"]
            lines.append("Rule 1: more than half the reproduced target questions must be fixed. "
                         "Target questions not fixed: " + (", ".join(ids) or "none") + ".")
        elif number == "2":
            lines.append("Rule 2: a held-out question started failing: " + ", ".join(summary["started_failing"]) + ".")
        elif number == "3":
            lines.append("Rule 3: frozen 53 eval questions failed twice: " + ", ".join(summary["failed_twice"]) + ".")
    return lines


def _page(summary: history.Row, edit: history.Row, rows: list[history.Row], folder: Path,
          digest: str, token: str) -> str:
    change_id = edit["change_id"]
    newest = retest.change_rows(rows)[change_id][-1]
    waiting = newest["kind"] == "retested"
    parts = [review_server.start_page(f"Retest of {change_id}", f"/{token}/", f'data-summary-sha256="{digest}"',
                                     False, script="result.js", navigation=False),
             _summary_lines(summary)]
    for title, key in (("Old text", "old_text"), ("New text", "new_text")):
        parts.append(f"<h2>{title}</h2><pre>{escape(edit[key])}</pre>")
    if not summary.get("cause"):
        parts.extend([f'<p>Rule 1: more than half the target questions that failed without the prompt edit must be fixed. Target questions fixed: {summary["fixed"]} of {summary["reproduced"]}.</p>',
                      f'<p>Rule 2: no held-out question may go from passing to failing. Held-out questions that started failing: {len(summary["started_failing"])}.</p>',
                      f'<p>Rule 3: no frozen 53 eval question may go from passing to failing. If one fails with the prompt edit, the retest answers it once more, and it breaks this rule only if that answer fails too. Questions that failed twice: {len(summary["failed_twice"])}.</p>'])
    for label, key, explanation in (
        ("Target questions", "targets", "The questions this prompt edit aims to fix. The judge model grades each answer."),
        ("Held-out questions", "held_out", "The proposer model never sees these questions. The judge model grades each answer, so it can see a statement the passages don't support."),
    ):
        if summary[key]:
            parts.append(f"<h2>{label}</h2><p>{explanation}</p>")
        for case_id, count in summary[key].items():
            parts.append(f'<article><h3>{escape(case_id)}</h3><p>Passes without the prompt edit: {count["before"]} of 3. Passes with the prompt edit: {count["after"]} of 3.</p>'
                         f'<p>{escape(count["status"])}</p>')
            parts.extend(_evidence(folder, side, case_id) for side in ("before", "after"))
            parts.append('</article>')
    comparison = summary["comparison"]
    after_passes = ("not measured" if comparison["after_passes"] is None else f'{comparison["after_passes"]} of 53')
    parts.append('<h2>The frozen 53 eval questions</h2><p>Code checks score each answer, with no model. They can catch a changed handoff, citation or look-up that the judge model misses.</p>'
                 f'<p>Passes without the prompt edit: {comparison["before_passes"]} of 53. Passes with the prompt edit: {after_passes}.</p>'
                 f'<p>Run without the prompt edit: {escape(comparison["before_run"])}. Reused: {"yes" if comparison["reused"] else "no"}.</p>')
    for case_id, count in comparison["changed"].items():
        line = f'Passed without the prompt edit: {"yes" if count["before"] else "no"}. Passed with the prompt edit: {"yes" if count["after"] else "no"}.'
        if count.get("retry") is not None:
            line += f' Passed when answered once more: {"yes" if count["retry"] else "no"}.'
        parts.append(f'<article><h3>{escape(case_id)}</h3><p>{line}</p>')
        parts.extend(_evidence(folder, side, case_id, comparison=True) for side in ("before", "after", "retry"))
        parts.append('</article>')
    if summary.get("cause") == "make check":
        output_path = folder / "make-check.txt"
        if output_path.exists():
            tail = "".join(output_path.read_text().splitlines(keepends=True)[-retest.CHECK_OUTPUT_LINES:])
            parts.append(f'<h2>{escape("The end of make check's output")}</h2><pre>{escape(tail)}</pre>')
    parts.append(_cost_lines(summary))
    if waiting:
        parts.append('<fieldset><legend>Decide on this prompt edit</legend>')
        for value, label in choices(summary).items():
            parts.append(f'<label><input type="radio" name="decision" value="{value}">{label}</label>')
        parts.append('</fieldset>')
        against_verdict = summary["verdict"] != "passed" and "accept" in choices(summary)
        if against_verdict:
            parts.append('<section id="against-verdict-warning" hidden><h2>Accept against the verdict?</h2>')
            parts.extend(f'<p>{escape(line)}</p>' for line in _warning_lines(summary))
            parts.append('<p>Reject is suggested. To accept against the verdict, confirm this warning and write a reason.</p>'
                         '<label><input type="checkbox" id="confirm-against-verdict">I confirm the warning and want to accept against the verdict.</label></section>')
        reason_label = "Reason (required when accepting against the verdict)." if against_verdict else "Reason (optional)."
        parts.append(f'<label>{reason_label} The proposer model reads a reject reason the next time it writes a prompt edit for these target questions. Don\'t quote a held-out question.<textarea maxlength="{MAX_REASON_CHARS}"></textarea></label>'
                     '<button id="save" type="button">Save decision</button><p id="status" role="status"></p><pre id="commands"></pre>')
    else:
        parts.append('<p>A decision is already saved for this retest.</p>')
    return "".join(parts) + '</main></body></html>'


def _restore(change_id: str, kind: str, reason: str, *, history_path: Path, root: Path, file: str) -> None:
    prompt = root / "src/deploydesk/prompts" / file
    snapshots = root / "tests/prompt_snapshots.jsonl"
    originals = {path: path.read_bytes() for path in (history_path, prompt, snapshots)}
    try:
        history.undo_edit(change_id, kind, reason=reason, history_path=history_path,
                          prompt_dir=prompt.parent)
        history.record_snapshots()
    except Exception:
        # why: A failed snapshot recorder must not leave a decision saved or only half the files restored.
        for path, data in originals.items():
            path.write_bytes(data)
        raise


def create_app(row: history.Row, *, history_path: Path, root: Path, token: str) -> FastAPI:
    """Build page 3 and its choice route for one ``retested`` row, under ``/<token>/``.

    The route saves a decision only while that row is still the change's newest row, and the
    summary file's SHA-256 is unchanged. The choice must be one the verdict allows, and the reason
    must be text of at most 2,000 characters. Accepting against the verdict also needs a confirmed
    warning and a non-blank reason. It holds the history lock while it restores files and
    adds the row. If restoring fails, the history file, the prompt file and the snapshots get their
    earlier bytes back.
    """
    folder = root / row["folder"]
    path = folder / "summary.json"
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    summary = json.loads(data)
    rows = history.check_chain(history_path)
    edit = next(item for item in rows if item.get("change_id") == row["change_id"] and item["kind"] == "suggested")
    app = review_server.create_app(token, assets=("result.js", "review.css"))
    app.state.folder, app.state.commands = str(folder), ""
    prefix = f"/{token}/"

    @app.get(prefix)
    def page() -> HTMLResponse:
        """Return page 3 with every value escaped, and blank choices or the saved-decision message."""
        return HTMLResponse(_page(summary, edit, history.check_chain(history_path), folder, digest, token))

    @app.post(prefix + "choice")
    async def choice(request: Request) -> JSONResponse:
        """Save one decision after its checks pass; otherwise return the reason and write nothing."""
        payload = await review_server.payload(request)
        with history.history_lock(history_path):
            newest = retest.change_rows(history.check_chain(history_path))[row["change_id"]][-1]
            if newest["kind"] != "retested" or newest["number"] != row["number"]:
                return JSONResponse({"error": NOT_WAITING}, status_code=400)
            try:
                current = hashlib.sha256(path.read_bytes()).hexdigest()
            except OSError:
                current = None
            if current != digest or payload.get("summary_sha256") != digest:
                return JSONResponse({"error": FILES_CHANGED}, status_code=400)
            value = payload.get("value")
            if not isinstance(value, str) or value not in choices(summary):
                return JSONResponse({"error": "Choose one of the choices this page offers."}, status_code=400)
            reason = payload.get("reason")
            if not isinstance(reason, str) or len(reason) > MAX_REASON_CHARS:
                return JSONResponse({"error": "Keep the reason to 2,000 characters or fewer."}, status_code=400)
            against_verdict = value == "accept" and summary["verdict"] != "passed"
            if against_verdict:
                if payload.get("confirm_against_verdict") is not True:
                    return JSONResponse({"error": "Confirm the warning to accept against the verdict."}, status_code=400)
                if not reason.strip():
                    return JSONResponse({"error": "Write a reason to accept against the verdict."}, status_code=400)
            if value == "accept":
                try:
                    history.check_replay(history_path, root / "src/deploydesk/prompts")
                except (OSError, history.HistoryError) as exc:
                    logger.exception("loop_result_not_saved", extra={"change_id": row["change_id"]})
                    return JSONResponse({"error": f"The prompt file no longer matches the history, so nothing was saved: {exc}"}, status_code=400)
            try:
                if value == "accept":
                    history.append_row("accepted", history_path=history_path, change_id=row["change_id"],
                                       reason=reason, against_verdict=against_verdict)
                else:
                    _restore(row["change_id"], "rejected" if value == "reject" else "deferred", reason,
                             history_path=history_path, root=root, file=edit["file"])
            except (OSError, history.HistoryError, subprocess.CalledProcessError) as exc:
                logger.exception("loop_result_not_saved", extra={"change_id": row["change_id"]})
                message = (f"The accept couldn't be saved: {exc}" if value == "accept" else
                           f"The prompt file couldn't be restored, so nothing was saved: {exc}")
                return JSONResponse({"error": message}, status_code=400)
            app.state.saved_choices += 1
            app.state.commands = commit_commands(row["change_id"], edit["file"], value)
        return JSONResponse({"saved": True, "commands": app.state.commands})

    return app


def main(argv: list[str] | None = None) -> int:
    """Run ``make loop-result``: serve page 3 for the waiting retest until Ctrl+C.

    Returns 1 with a one-line message when no retest is waiting or its files can't be read.
    After a saved decision, it prints the git commands, and never runs them.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=history.ROOT)
    args = parser.parse_args(argv)
    try:
        path = args.root / "prompt_loop/data/history.jsonl"
        row = retest.waiting_change(history.check_chain(path), "retested")
        if row is None:
            print("No retest is waiting for a decision. Run make loop-next to see the next step.")
            return 1
        token = review_server.secrets.token_urlsafe(review_server.TOKEN_BYTES)
        app = create_app(row, history_path=path, root=args.root, token=token)
    except (ValueError, OSError) as exc:
        print(str(exc))
        return 1
    review_server.serve(app, token)
    review_server.print_summary(app, app.state.commands)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
