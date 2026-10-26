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

from deploydesk.offline.categories import answer_keys_judged_wrong, handoff_labels
from prompt_loop import history, retest, review_server
from prompt_loop.review_server import escape

# why: Page 2 and page 3 agreed on 2,000 characters for reasons. Revisit after reading the first run's reasons.
MAX_REASON_CHARS = 2000
NOT_WAITING = "This retest isn't waiting for a decision. Reload the page."
FILES_CHANGED = "The retest's files changed after this page opened. Run make loop-result again."
logger = logging.getLogger(__name__)


def choices(summary: history.Row) -> dict[str, str]:
    """Return the choices this verdict allows, with their labels.

    Accept needs the verdict "passed". Keep for a later run needs no verdict. Reject is always offered.
    """
    offered = {"accept": "Accept the edit"} if summary["verdict"] == "passed" else {}
    offered["reject"] = "Reject the edit"
    if summary["verdict"] is None:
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
                "accept": f"Accept {change_id}, an edit to {file}",
                "reject": f"Reject {change_id}", "keep": f"Keep {change_id} for a later retest",
            }[value]]))


def _verdict(summary: history.Row) -> str:
    if summary.get("cause") == "snapshot check":
        return "Verdict: failed. A prompt snapshot changed beyond the edit, so the retest stopped before answering again."
    if summary.get("cause") == "make check":
        return "Verdict: failed. make check failed with the edit applied, so the retest stopped before answering again."
    if summary["verdict"] == "passed":
        return "Verdict: passed. The edit met all three rules."
    if summary["verdict"] == "failed":
        broken = [number for number, passed in summary["rules"].items() if not passed]
        if len(broken) == 1:
            return f"Verdict: failed. Rule {broken[0]} broke."
        names = ", ".join(broken[:-1]) + " and " + broken[-1]
        return f"Verdict: failed. Rules {names} broke."
    if summary.get("ungraded"):
        return "No verdict. The judge couldn't grade these answers: " + ", ".join(summary["ungraded"]) + "."
    return "No verdict. No target failed in at least 2 of its 3 answers before the edit, so there was nothing to fix."


def _evidence(folder: Path, side: str, case_id: str, *, comparison: bool = False) -> str:
    path = folder / (f"comparison-{side}.jsonl" if comparison else f"{side}-answers.jsonl")
    if not path.exists():
        return ""
    judge_path = folder / f"{side}-judge.jsonl"
    judges = {row["answer_index"]: row for row in retest.read_rows(judge_path)} if judge_path.exists() and not comparison else {}
    heading = "Answered again with the edit" if side == "retry" else f"{side.capitalize()} the edit"
    parts = [f"<h4>{heading}</h4>"]
    for index, row in enumerate(retest.read_rows(path)):
        if row["case_id"] != case_id:
            continue
        text = row.get("answer_text", "") if comparison else row["answer"]["text"]
        parts.append(f'<h5>Question</h5><pre>{escape(row["question"])}</pre>'
                     f'<h5>Answer</h5><pre>{escape(text)}</pre>')
        failed = [name for name, passed in row.get("checks", {}).items() if passed is False]
        if comparison and failed:
            parts.append(f'<p>Code checks failed: {escape(", ".join(failed))}.</p>')
        if index in judges:
            parts.append(f'<h5>The judge&#x27;s reason</h5><pre>{escape(judges[index]["reason"])}</pre>')
    return "".join(parts)


def _money(value: float | str) -> str:
    if value == "unknown":
        return "unknown"
    # why: Six decimal places show token charges; re-measure token prices before changing this precision.
    return f"${value:.6f}".rstrip("0").rstrip(".")


def _cost_lines(summary: history.Row) -> str:
    cost = summary["cost"]
    total = ("Cost of this retest: unknown, because a model didn't report its token counts."
             if cost["total"] == "unknown" else f'Cost of this retest: {_money(cost["total"])}.')
    lines = [total]
    for key, label in (("before_answers", "Answers before the edit"), ("before_judge", "Judge before the edit"),
                       ("comparison_before", "The 53 before the edit"), ("after_answers", "Answers after the edit"),
                       ("after_judge", "Judge after the edit"), ("comparison_after", "The 53 after the edit"),
                       ("comparison_retry", "The 53 answered again")):
        value = "$0, reused" if key == "comparison_before" and summary["comparison"]["reused"] else _money(cost.get(key, "unknown"))
        lines.append(f"{label}: {value}.")
    return "<h2>Cost</h2>" + "".join(f"<p>{escape(line)}</p>" for line in lines)


def _answer_key_marks(root: Path) -> dict[str, bool]:
    """Combine the existing adjudication marks with label disagreements for the 53."""
    comparison_path = root / "evals/datasets/comparison_53.jsonl"
    marks = {case_id: True for case_id in answer_keys_judged_wrong(
        adjudications_dir=root / "evals/adjudications", comparison_path=comparison_path)}
    expected = {row["id"]: row.get("expects_escalation") for row in retest.read_rows(comparison_path)}
    for case_id, judgments in handoff_labels(labels_dir=root / "evals/labels").items():
        if expected.get(case_id) is None:
            continue
        for judgment in judgments:
            if judgment.needs_escalation != expected[case_id]:
                marks[case_id] = judgment.needs_escalation
    return marks


def _key_mark(case_id: str, marks: dict[str, bool]) -> str:
    if case_id not in marks:
        return ""
    direction = "a handoff is needed." if marks[case_id] else "no handoff is needed."
    return f"<p>A person judged this answer key wrong: {direction}</p>"


def _page(summary: history.Row, edit: history.Row, rows: list[history.Row], folder: Path,
          digest: str, token: str, wrong: dict[str, bool]) -> str:
    change_id = edit["change_id"]
    newest = retest.change_rows(rows)[change_id][-1]
    waiting = newest["kind"] == "retested"
    parts = [review_server.start_page(f"Retest of {change_id}", f"/{token}/", f'data-summary-sha256="{digest}"',
                                     False, script="result.js", navigation=False),
             f'<p>{escape(_verdict(summary))}</p>']
    for title, key in (("Old text", "old_text"), ("New text", "new_text")):
        parts.append(f"<h2>{title}</h2><pre>{escape(edit[key])}</pre>")
    if not summary.get("cause"):
        parts.extend([f'<p>Rule 1: more than half the targets that failed before must be fixed. Targets fixed: {summary["fixed"]} of {summary["reproduced"]}.</p>',
                      f'<p>Rule 2: no held-out question may go from passing to failing. Held-out questions that started failing: {len(summary["started_failing"])}.</p>',
                      f'<p>Rule 3: no question of the 53 that passed before may fail twice with the edit. Questions that failed twice: {len(summary["failed_twice"])}.</p>'])
    for label, key in (("Targets", "targets"), ("Held-out questions", "held_out")):
        if summary[key]:
            parts.append(f"<h2>{label}</h2>")
        for case_id, count in summary[key].items():
            parts.append(f'<article><h3>{escape(case_id)}</h3><p>Passes before: {count["before"]} of 3. Passes after: {count["after"]} of 3.</p>'
                         f'<p>{escape(count["status"])}</p>')
            parts.append(_key_mark(case_id, wrong))
            parts.extend(_evidence(folder, side, case_id) for side in ("before", "after"))
            parts.append('</article>')
    comparison = summary["comparison"]
    after_passes = ("not measured" if comparison["after_passes"] is None else f'{comparison["after_passes"]} of 53')
    parts.append(f'<h2>The 53</h2><p>Passes before the edit: {comparison["before_passes"]} of 53. Passes after: {after_passes}.</p>'
                 f'<p>Run before the edit: {escape(comparison["before_run"])}. Reused: {"yes" if comparison["reused"] else "no"}.</p>')
    for case_id, count in comparison["changed"].items():
        line = f'Passed before the edit: {"yes" if count["before"] else "no"}. Passed after: {"yes" if count["after"] else "no"}.'
        if count["retry"] is not None:
            line += f' Passed when answered again: {"yes" if count["retry"] else "no"}.'
        parts.append(f'<article><h3>{escape(case_id)}</h3><p>{line}</p>')
        parts.append(_key_mark(case_id, wrong))
        parts.extend(_evidence(folder, side, case_id, comparison=True) for side in ("before", "after", "retry"))
        parts.append('</article>')
    for label, before_key, after_key in (("Targets and held-out questions", "before", "after"),
                                         ("The 53", "comparison_before", "comparison_after")):
        before = summary["cutoffs"][before_key]
        after = {"first": "not measured", "twice": "not measured"} if summary.get("cause") else summary["cutoffs"][after_key]
        parts.append(f'<h3>{label}: cut-off replies</h3><p>Answers whose first reply was cut off, before the edit: {before["first"]}. After: {after["first"]}.</p>'
                     f'<p>Answers cut off twice, before the edit: {before["twice"]}. After: {after["twice"]}.</p>')
    if summary.get("cause") == "make check":
        output_path = folder / "make-check.txt"
        if output_path.exists():
            tail = "".join(output_path.read_text().splitlines(keepends=True)[-retest.CHECK_OUTPUT_LINES:])
            parts.append(f'<h2>{escape("The end of make check's output")}</h2><pre>{escape(tail)}</pre>')
    parts.append(_cost_lines(summary))
    if waiting:
        parts.append('<fieldset><legend>Decide on this edit</legend>')
        for value, label in choices(summary).items():
            parts.append(f'<label><input type="radio" name="decision" value="{value}">{label}</label>')
        parts.append(f'</fieldset><label>Reason (optional). The proposer reads a reject reason the next time it writes an edit for these targets, so don\'t quote a held-out question.<textarea maxlength="{MAX_REASON_CHARS}"></textarea></label>'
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
    must be text of at most 2,000 characters. It holds the history lock while it restores files and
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
    wrong = _answer_key_marks(root)
    app = review_server.create_app(token, assets=("result.js", "review.css"))
    app.state.folder, app.state.commands = str(folder), ""
    prefix = f"/{token}/"

    @app.get(prefix)
    def page() -> HTMLResponse:
        """Return page 3 with every value escaped, and blank choices or the saved-decision message."""
        return HTMLResponse(_page(summary, edit, history.check_chain(history_path), folder, digest, token, wrong))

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
            if value == "accept":
                try:
                    history.check_replay(history_path, root / "src/deploydesk/prompts")
                except (OSError, history.HistoryError) as exc:
                    logger.exception("loop_result_not_saved", extra={"change_id": row["change_id"]})
                    return JSONResponse({"error": f"The prompt file no longer matches the history, so nothing was saved: {exc}"}, status_code=400)
            try:
                if value == "accept":
                    history.append_row("accepted", history_path=history_path, change_id=row["change_id"], reason=reason)
                else:
                    _restore(row["change_id"], "rejected" if value == "reject" else "deferred", reason,
                             history_path=history_path, root=root, file=edit["file"])
            except (OSError, history.HistoryError, subprocess.CalledProcessError) as exc:
                logger.exception("loop_result_not_saved", extra={"change_id": row["change_id"]})
                return JSONResponse({"error": f"The prompt file couldn't be restored, so nothing was saved: {exc}"}, status_code=400)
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
