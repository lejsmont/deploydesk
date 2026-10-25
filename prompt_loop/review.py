"""Serve the failure and prompt-edit review pages. Calls no model.

``make loop-review`` starts a server on ``127.0.0.1``. Every address it serves starts with a new
random token. The page shows each failure with its saved evidence. The server checks each choice,
then saves a ``problem_decision`` or ``fix_decision`` row in history. ADR-0047 records why.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import logging
import secrets
import shlex
import socket
import threading
import webbrowser
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response
from starlette.exceptions import HTTPException

from deploydesk.schema import JudgeCaseResult, SavedAnswer
from prompt_loop import group, history
from prompt_loop.judge import DEFAULT_RESULTS_DIR, load_answers, newest_judge_file

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_HISTORY_PATH = history.DEFAULT_HISTORY_PATH
# why: The 2026-10-19 kickoff agreed to count the last 20 answers. A new count needs a new agreement.
FALSE_ALARM_WINDOW = 20
# why: The 2026-10-19 kickoff agreed to fix the judge above 2 "no" answers. A new limit needs a new agreement.
FALSE_ALARM_LIMIT = 2
SOURCE_CHANGED = "The answers or judge file is missing or has changed since grouping; run make loop-judge CONFIRM=1 again."
GROUPS_CHANGED = "The groups file changed after this page opened. Run make loop-review again."
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
       "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
PAGE_ONE_LOCK = "Edits were already suggested from these answers, so the choices below can't change."
CHOICE_LOCK = "Edits were already suggested from these answers, so this choice can't change."
PROPOSALS_CHANGED = "The suggested edits changed after this page opened. Run make loop-review again."
# why: The 2026-10-24 task agreed on short optional reasons. Revisit after reading the first review's reasons.
MAX_FIX_REASON_CHARS = 2000
logger = logging.getLogger(__name__)


def _escape(value: object) -> str:
    """Return text safe to place in the page's HTML, quotes included."""
    return html.escape(str(value), quote=True)


def _answers(groups_path: Path, saved: group.GroupsFile, digest: str, rows: list[history.Row]) -> dict[int, bool]:
    """Return the newest choice for each failure of this groups file, read from history rows.

    A row counts only when it names this file's path and SHA-256, and a failure the file lists.
    """
    failures = {failure.answer_index for failure in saved.failures}
    return {row["answer_index"]: row["real"] for row in rows
            if row["kind"] == "problem_decision" and row["groups_file"] == history.display_path(groups_path)
            and row["groups_sha256"] == digest and row["answer_index"] in failures}


def problem_answers(groups_path: Path, history_path: Path = DEFAULT_HISTORY_PATH) -> dict[int, bool]:
    """Return ``{answer_index: real}``, the newest choice for each failure of one groups file.

    Rows for another groups file, for earlier bytes of this one, or for an answer that isn't a
    failure in it don't count. The step that asks for prompt edits will read this, to find the
    failures marked real.

    Raises:
        HistoryError: When the history file fails its chain check. Errors reading the groups
            file keep their traceback.
    """
    data = groups_path.read_bytes()
    saved = group.GroupsFile.model_validate_json(data)
    return _answers(groups_path, saved, hashlib.sha256(data).hexdigest(), history.check_chain(history_path))


def _judge_check(saved: group.GroupsFile, rows: list[history.Row]) -> str:
    """Return the judge check's HTML: the "no" count among the last 20 answers, and the rule.

    Only rows for this groups file's judge provider, model and prompt version count, from any
    groups file. A changed choice counts once, as its newest value.
    """
    identity = (saved.judge_provider, saved.judge_model, saved.judge_prompt_version)
    newest: dict[tuple[str, int], history.Row] = {}
    for row in rows:
        if row["kind"] == "problem_decision" and tuple(row[key] for key in (
            "judge_provider", "judge_model", "judge_prompt_version")) == identity:
            newest[row["groups_sha256"], row["answer_index"]] = row
    # why: Replacing a dictionary value keeps its old position; row numbers put changed choices last.
    recent = sorted(newest.values(), key=lambda row: row["number"])[-FALSE_ALARM_WINDOW:]
    count = sum(row["real"] is False for row in recent)
    line = (f'"No" answers: {count} of the last {len(recent)} for this judge model and judge prompt.'
            if recent else "No answers yet for this judge model and judge prompt.")
    rule = ('More than 2 of the last 20 answers are "no", so the rule says to fix the '
            "judge before you trust its failures. A person changes the judge's prompt or model; the loop never does."
            if count > FALSE_ALARM_LIMIT else
            'The rule says to fix the judge when more than 2 of the last 20 answers are "no".')
    return f"<h2>Judge check</h2><p>{_escape(line)}</p><p>{_escape(rule)}</p>"


def _progress(answered: int, total: int) -> str:
    """Return the progress line, with the closing line when every failure has an answer."""
    if not total:
        return "No failure needs an answer, so there is nothing to review here."
    line = f"Answered: {answered} of {total}."
    if answered == total:
        line += " Every failure has an answer. Stop the server with Ctrl+C in its terminal."
    return line


def _card(failure: group.Failure, saved: group.GroupsFile, answer: SavedAnswer,
          judge: JudgeCaseResult, choice: bool | None, *, locked: bool = False) -> str:
    """Return one failure's card: its evidence, then the two choices, checked only when saved."""
    index = failure.answer_index
    topics = list(dict.fromkeys(item.topic for item in saved.groups if index in item.failures and item.topic))
    parts = [f'<article id="failure-{index}" data-answer-index="{index}">',
             f"<h2>{_escape(failure.question_id)} (answer {index + 1})</h2>",
             f"<p>What the judge found: {_escape('; '.join(failure.kinds))}.</p>",
             f"<p>Topic: {_escape('; '.join(topics) if topics else 'none')}</p>",
             f"<h3>Question</h3><pre>{_escape(answer.question)}</pre>",
             f"<h3>DeployDesk&#x27;s answer</h3><pre>{_escape(answer.answer.text)}</pre>",
             f"<p>DeployDesk handed off: {'yes' if answer.answer.needs_escalation else 'no'}.</p>",
             f"<p>The judge says a person was needed: {'yes' if judge.judge_needs_escalation else 'no'}.</p>",
             f"<h3>The judge&#x27;s reason</h3><pre>{_escape(judge.reason)}</pre>", "<h3>Passages found</h3>"]
    cited = {(citation.doc_id, citation.chunk_id) for citation in answer.answer.citations}
    hits = [hit for step in answer.trace.retrieval_steps for hit in step.hits]
    for hit in hits:
        mark = " <strong>Cited in the answer</strong>" if (hit.doc_id, hit.chunk_id) in cited else ""
        parts.append(f"<p>{_escape(hit.doc_id)} · {_escape(hit.chunk_id)} · rank {hit.rank}{mark}</p>"
                     f"<pre>{_escape(hit.text if hit.text is not None else 'Passage text was not saved.')}</pre>")
    if not hits:
        parts.append("<p>No passages were found.</p>")
    parts.append("<h3>Look-up results</h3>")
    for evidence in answer.tool_evidence:
        parts.append(f"<h4>{_escape(evidence.get('name', ''))}</h4>"
                     f"<pre>{_escape(json.dumps(evidence, indent=2, ensure_ascii=False))}</pre>")
    if not answer.tool_evidence:
        parts.append("<p>No look-ups ran.</p>")
    parts.append('<fieldset><legend>Is this problem real?</legend>')
    for value, label in ((True, "Yes, the problem is real"), (False, "No, it's a false alarm")):
        checked = (" checked" if choice is value else "") + (" disabled" if locked else "")
        parts.append(f'<label><input type="radio" name="failure-{index}" value="{str(value).lower()}"{checked}>'
                     f"{_escape(label)}</label>")
    parts.append('</fieldset><p class="save-status" role="status"></p></article>')
    return "".join(parts)


def _page(groups_path: Path, saved: group.GroupsFile, digest: str, answers: list[SavedAnswer],
          judges: dict[int, JudgeCaseResult], rows: list[history.Row], prefix: str, *, locked: bool = False) -> str:
    """Return page 1's HTML: the intro, progress, judge check, one card per failure, then flags."""
    choices = _answers(groups_path, saved, digest, rows)
    parts = [_start_page("Is this problem real?", prefix, f'data-groups-sha256="{digest}"', locked),
             '<p>The judge failed each answer below. Read the evidence, then choose yes or no. '
             'The model that suggests prompt edits sees only the failures you mark real. '
             'The page saves each choice as soon as you make it. '
             'Once the card shows &quot;Saved.&quot;, you can close this page and come back.</p>',
             f'<p>Groups file: {_escape(history.display_path(groups_path))}. Judge: '
             f'{_escape(saved.judge_provider)}/{_escape(saved.judge_model)}.</p>',
             f'<p id="progress">{_progress(len(choices), len(saved.failures))}</p>',
             f'<section id="judge-check">{_judge_check(saved, rows)}</section>']
    if locked:
        parts.insert(2, f"<p>{_escape(PAGE_ONE_LOCK)}</p>")
    for failure in sorted(saved.failures, key=lambda item: item.answer_index):
        parts.append(_card(failure, saved, answers[failure.answer_index], judges[failure.answer_index],
                           choices.get(failure.answer_index), locked=locked))
    if saved.flags:
        parts.append('<section><h2>Flags</h2><p>Code made these handoffs, not the answer model, '
                     'so they need a person, not a prompt edit. They take no choice.</p>')
        for flag in saved.flags:
            parts.append(f'<p>{_escape(flag.question_id)} (answer {flag.answer_index + 1}): '
                         f'{_escape(flag.reason)}. What the judge found: {_escape("; ".join(flag.kinds))}.</p>')
        parts.append('</section>')
    return "".join(parts) + "</main></body></html>"


def proposals_path(groups_path: Path) -> Path:
    """Return the proposals file beside this timestamp's groups file."""
    return groups_path.with_name(groups_path.name.removesuffix("-groups.json") + "-proposals.jsonl")


def _latest_proposals(data: bytes) -> dict[str, history.Row]:
    """Keep the newest outcome for each group, in the order groups first appeared."""
    return {row["group_id"]: row for line in data.splitlines() if line.strip() for row in [json.loads(line)]}


def proposal_rows(path: Path) -> dict[str, history.Row]:
    """Return each group's newest outcome, or an empty mapping before the first request."""
    return _latest_proposals(path.read_bytes()) if path.exists() else {}


def _proposal_changes(proposals: dict[str, history.Row], rows: list[history.Row]) -> list[history.Row]:
    """Return suggested and refused history rows named by the newest usable outcome of each group."""
    ids = {change_id for row in proposals.values() if row["status"] == "proposed" for change_id in row["change_ids"]}
    return sorted((row for row in rows if row["kind"] in {"suggested", "refused"}
                   and row["change_id"] in ids), key=lambda row: int(row["change_id"].split("-")[1]))


def _start_page(title: str, prefix: str, attributes: str, has_proposals: bool) -> str:
    """Return the common document head and navigation before either page's heading."""
    second = (f' <a href="{prefix}edits">Page 2: is this fix right?</a>' if has_proposals else "")
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{_escape(title)}</title><link rel="stylesheet" href="{prefix}review.css">'
            f'<script src="{prefix}review.js" defer></script></head><body {attributes}><main>'
            f'<nav><a href="{prefix}">Page 1: is this problem real?</a>{second}</nav><h1>{_escape(title)}</h1>')


def _fix_card(edit: history.Row, saved: group.GroupsFile, judges: dict[int, JudgeCaseResult],
              sent: set[int], decision: history.Row | None) -> str:
    """Show a checked edit and its real target failures, with the latest decision and optional reason."""
    change_id = edit["change_id"]
    parts = [f'<article id="{_escape(change_id)}" data-change-id="{_escape(change_id)}">',
             f'<h2>{_escape(change_id)}: {_escape(edit["file"])}</h2>',
             f'<p>Why the model suggests it: {_escape(edit["reason"])}</p>',
             '<div class="text-columns">']
    for heading, field in (("Old text", "old_text"), ("New text", "new_text")):
        parts.append(f'<div><h3>{heading}</h3><pre>{_escape(edit[field])}</pre></div>')
    parts.append('</div><h3>Failures it should fix</h3>')
    for failure in sorted(saved.failures, key=lambda entry: entry.answer_index):
        if failure.question_id in edit["targets"] and failure.answer_index in sent:
            parts.append(f'<p>{_escape(failure.question_id)} (answer {failure.answer_index + 1}): '
                         f'{_escape("; ".join(failure.kinds))}. The judge&#x27;s reason: '
                         f'{_escape(judges[failure.answer_index].reason)}</p>')
    parts.append('<fieldset><legend>Is this fix right?</legend>')
    for value, label in ((True, "Approve: retest this edit"), (False, "Reject: don't use this edit")):
        checked = " checked" if decision is not None and decision["approved"] is value else ""
        parts.append(f'<label><input type="radio" name="{_escape(change_id)}" '
                     f'value="{str(value).lower()}"{checked}>{_escape(label)}</label>')
    reason = decision["reason"] if decision is not None else ""
    parts.append(f'</fieldset><label>Reason (optional)<textarea maxlength="{MAX_FIX_REASON_CHARS}">'
                 f'{_escape(reason)}</textarea></label><p class="save-status" role="status"></p></article>')
    return "".join(parts)


def _edits_page(groups_path: Path, saved: group.GroupsFile,
                judges: dict[int, JudgeCaseResult], rows: list[history.Row], prefix: str, data: bytes) -> str:
    """Return page 2 with suggested edits, refusals and failures left without edits, all escaped."""
    proposals = _latest_proposals(data)
    digest = hashlib.sha256(data).hexdigest()
    path = proposals_path(groups_path)
    changes = _proposal_changes(proposals, rows)
    edits = [row for row in changes if row["kind"] == "suggested"]
    decisions = {row["change_id"]: row for row in rows if row["kind"] == "fix_decision"
                 # why: Retrying other groups appends proposals; this edit's saved decision still holds.
                 and row["proposals_file"] == history.display_path(path)}
    count = sum(edit["change_id"] in decisions for edit in edits)
    progress = f"Decided: {count} of {len(edits)}."
    if not edits:
        progress = "No edit passed the checks, so there is nothing to decide here."
    elif count == len(edits):
        progress += " Every edit has a decision. Stop the server with Ctrl+C in its terminal."
    models = list(dict.fromkeys(f'{row["proposer_provider"]}/{row["proposer_model"]}' for row in proposals.values()))
    parts = [_start_page("Is this fix right?", prefix, f'data-proposals-sha256="{digest}"', True),
             '<p>The model that suggests prompt edits wrote each edit below, and code checked it. '
             'Read the old and new text and the failures it should fix, then approve or reject it. '
             'Only an approved edit goes on to a retest, which costs money. '
             'The page saves each choice as soon as you make it. '
             'Once the card shows &quot;Saved.&quot;, you can close this page and come back.</p>',
             f'<p>Groups file: {_escape(history.display_path(groups_path))}. Model that suggested the edits: '
             f'{_escape(", ".join(models))}.</p><p id="progress">{progress}</p>']
    for edit in edits:
        sent = {index for row in proposals.values() if row["status"] == "proposed"
                and edit["change_id"] in row["change_ids"] for index in row["failures_sent"]}
        parts.append(_fix_card(edit, saved, judges, sent, decisions.get(edit["change_id"])))
    not_addressed = [entry for row in proposals.values() if row["status"] == "proposed" for entry in row["not_addressed"]]
    if not_addressed:
        parts.append('<section><h2>Failures without an edit</h2>')
        parts.extend(f'<p>{_escape(entry["question_id"])}: {_escape(entry["reason"])}</p>' for entry in not_addressed)
        parts.append('</section>')
    refused = [row for row in changes if row["kind"] == "refused"]
    if refused:
        parts.append('<section><h2>Refused edits</h2><p>Code refused these edits before review, so they take no choice.</p>')
        for edit in refused:
            parts.append(f'<p>{_escape(edit["change_id"])}: {_escape(edit["file"])}. '
                         f'Check: {_escape(edit["check"])}. {_escape(edit["detail"])}')
            if edit["check"] == "file_not_allowed":
                parts.append(' This edit names a file the loop may not edit, so it needs a person.')
            parts.append('</p>')
        parts.append('</section>')
    failed = [row for row in proposals.values() if row["status"] in {"unreadable", "refused"}]
    if failed:
        parts.append('<section><h2>Groups with no usable reply</h2>'
                     '<p>Run make loop-propose CONFIRM=1 to send these groups again.</p>')
        parts.extend(f'<p>{_escape(row["kind"])} / {_escape(row["topic"] or "no topic")}: '
                     f'{_escape(row["detail"])}</p>' for row in failed)
        parts.append('</section>')
    return "".join(parts) + '</main></body></html>'


async def _payload(request: Request) -> dict[str, Any]:
    """Read a JSON object, treating malformed JSON and other shapes as an empty choice."""
    try:
        value = await request.json()
    except ValueError:
        value = None
    return value if isinstance(value, dict) else {}


def load_sources(saved: group.GroupsFile) -> tuple[list[SavedAnswer], dict[int, JudgeCaseResult]]:
    """Read the answers and judge rows named by groups; refuse missing files or changed SHA-256 values."""
    try:
        answers_data = (ROOT / saved.answers_file).read_bytes()
        judge_data = (ROOT / saved.judge_file).read_bytes()
    except OSError as exc:
        raise group.GroupingError(SOURCE_CHANGED) from exc
    if (hashlib.sha256(answers_data).hexdigest() != saved.answers_sha256
            or hashlib.sha256(judge_data).hexdigest() != saved.judge_sha256):
        raise group.GroupingError(SOURCE_CHANGED)
    answers = load_answers(answers_data)
    judges = {row["answer_index"]: JudgeCaseResult.model_validate(row)
              for line in judge_data.splitlines() if line.strip() for row in [json.loads(line)]}
    return answers, judges


def create_app(groups_path: Path, *, history_path: Path = DEFAULT_HISTORY_PATH, token: str) -> FastAPI:
    """Build both review pages' routes, each under ``/<token>/``, from the saved files the groups file names.

    A page-1 choice is saved only for a known failure, a yes-or-no value, an unchanged groups file,
    and no proposals file yet. A page-2 decision is saved only for an edit page 2 shows, with
    approve or reject and a reason within the limit. The proposals file must be unchanged.
    ``app.state.saved_choices`` counts the rows this server run saved, changed choices included.

    Raises:
        GroupingError: When the answers file or judge file is missing, or its SHA-256 differs
            from the one the groups file saved.
    """
    data = groups_path.read_bytes()
    saved = group.GroupsFile.model_validate_json(data)
    answers, judges = load_sources(saved)
    history.check_chain(history_path)
    digest = hashlib.sha256(data).hexdigest()
    failures = {failure.answer_index: failure for failure in saved.failures}
    prefix = f"/{token}/"
    lock = threading.Lock()
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
    app.state.saved_choices = 0
    proposals = proposals_path(groups_path)
    app.state.proposals_digest = hashlib.sha256(proposals.read_bytes()).hexdigest() if proposals.exists() else None

    @app.middleware("http")
    async def headers(request: Request, call_next: Any) -> Response:
        """Hide routes outside the secret path and attach browser restrictions to every response."""
        if not request.url.path.startswith(prefix):
            response: Response = PlainTextResponse("Not found.", status_code=404)
        else:
            response = await call_next(request)
        response.headers["Content-Security-Policy"] = CSP
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(HTTPException)
    async def missing(request: Request, exc: HTTPException) -> Response:
        """Give unknown paths the same short refusal as a missing token."""
        return PlainTextResponse("Not found.", status_code=exc.status_code)

    @app.get(prefix, response_class=HTMLResponse)
    def page() -> HTMLResponse:
        """Read the latest choices and return escaped evidence beside the radio buttons."""
        with lock:
            return HTMLResponse(_page(groups_path, saved, digest, answers, judges,
                                      history.check_chain(history_path), prefix, locked=proposals_path(groups_path).exists()))

    @app.get(prefix + "edits", response_class=HTMLResponse)
    def edits_page() -> HTMLResponse:
        """Read the latest proposals and decisions, and show only checked suggested edits as choices."""
        with lock:
            path = proposals_path(groups_path)
            if not path.exists():
                return HTMLResponse("Not found.", status_code=404)
            proposals_data = path.read_bytes()
            if app.state.proposals_digest is None:
                app.state.proposals_digest = hashlib.sha256(proposals_data).hexdigest()
            return HTMLResponse(_edits_page(groups_path, saved, judges,
                                history.check_chain(history_path), prefix, proposals_data))

    @app.post(prefix + "fix")
    async def fix(request: Request) -> JSONResponse:
        """Check a fix decision against the displayed proposals bytes, then save its history row."""
        payload = await _payload(request)
        with lock:
            path = proposals_path(groups_path)
            try:
                proposals_data = path.read_bytes()
            except OSError:
                return JSONResponse({"error": PROPOSALS_CHANGED}, status_code=400)
            current = hashlib.sha256(proposals_data).hexdigest()
            if payload.get("proposals_sha256") != current or current != app.state.proposals_digest:
                return JSONResponse({"error": PROPOSALS_CHANGED}, status_code=400)
            rows = history.check_chain(history_path)
            changes = _proposal_changes(_latest_proposals(proposals_data), rows)
            change_id = payload.get("change_id")
            if not isinstance(change_id, str) or change_id not in {
                    row["change_id"] for row in changes if row["kind"] == "suggested"}:
                return JSONResponse({"error": "This edit isn't waiting for a decision. Reload the page."}, status_code=400)
            if type(payload.get("approved")) is not bool:
                return JSONResponse({"error": "Choose approve or reject."}, status_code=400)
            reason = payload.get("reason")
            if not isinstance(reason, str) or len(reason) > MAX_FIX_REASON_CHARS:
                return JSONResponse({"error": "Keep the reason to 2,000 characters or fewer."}, status_code=400)
            try:
                history.append_row("fix_decision", history_path=history_path, change_id=change_id,
                                   approved=payload["approved"], reason=reason,
                                   proposals_file=history.display_path(path), proposals_sha256=current)
            except (history.HistoryError, OSError):
                logger.exception("loop_review_fix_not_saved", extra={"change_id": change_id})
                return JSONResponse({"error": "The history could not be saved. Check the terminal, then try again."}, status_code=400)
            app.state.saved_choices += 1
        return JSONResponse({"saved": True})

    @app.get(prefix + "review.js")
    def script() -> Response:
        """Return the server's script as a separate resource, with no inline JavaScript."""
        return Response(Path(__file__).with_suffix(".js").read_text(), media_type="text/javascript")

    @app.get(prefix + "review.css")
    def style() -> Response:
        """Return the server's stylesheet as a separate resource."""
        return Response(Path(__file__).with_suffix(".css").read_text(), media_type="text/css")

    @app.post(prefix + "choice")
    async def choice(request: Request) -> JSONResponse:
        """Validate a JSON choice against the opened groups bytes, then save one checked history row."""
        payload = await _payload(request)
        index = payload.get("answer_index")
        if type(index) is not int or index not in failures:
            return JSONResponse({"error": "This failure isn't in the groups file. Reload the page."}, status_code=400)
        if type(payload.get("real")) is not bool:
            return JSONResponse({"error": "Choose yes or no."}, status_code=400)
        with lock:
            if proposals_path(groups_path).exists():
                return JSONResponse({"error": CHOICE_LOCK}, status_code=400)
            try:
                current = hashlib.sha256(groups_path.read_bytes()).hexdigest()
            except OSError:
                current = None
            # why: Also compare to the server's copy so new bytes cannot authorize a choice against old evidence.
            if payload.get("groups_sha256") != current or current != digest:
                return JSONResponse({"error": GROUPS_CHANGED}, status_code=400)
            try:
                history.append_row("problem_decision", history_path=history_path,
                                   groups_file=history.display_path(groups_path), groups_sha256=digest,
                                   answer_index=index, question_id=failures[index].question_id,
                                   real=payload["real"], judge_provider=saved.judge_provider,
                                   judge_model=saved.judge_model, judge_prompt_version=saved.judge_prompt_version)
            except (history.HistoryError, OSError):
                logger.exception("loop_review_choice_not_saved", extra={"answer_index": index})
                return JSONResponse({"error": "The history could not be saved. Check the terminal, then try again."}, status_code=400)
            app.state.saved_choices += 1
        return JSONResponse({"saved": True})

    return app


def main(argv: list[str] | None = None) -> int:
    """Run ``make loop-review``: group if needed, serve both pages until Ctrl+C, then print a summary.

    Returns 0 after the server stops, and 1 after a one-line refusal. The host is always
    ``127.0.0.1``; ``--results`` and ``--history`` let tests use copies. After saved choices it
    prints the git commands that commit the history file, and never runs them. Unexpected errors
    keep their traceback.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=DEFAULT_RESULTS_DIR)
    parser.add_argument("--history", type=Path, default=DEFAULT_HISTORY_PATH)
    args = parser.parse_args(argv)
    try:
        judge_path = newest_judge_file(args.results)
    except ValueError as exc:
        print(str(exc))
        return 1
    try:
        saved, path, existed = group.saved_groups(judge_path)
        if not existed:
            group.print_summary(saved, path)
        token = secrets.token_urlsafe(32)
        app = create_app(path, history_path=args.history, token=token)
        answered = len(problem_answers(path, args.history))
    except (group.GroupingError, history.HistoryError) as exc:
        print(str(exc))
        return 1
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        # why: A warm browser can connect before Uvicorn starts; queue that connection instead of refusing it.
        listener.listen()
        port = listener.getsockname()[1]
        page_two = proposals_path(path).exists()
        address = f"http://127.0.0.1:{port}/{token}/" + ("edits" if page_two else "")
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port,
                                              log_config=None, access_log=False))
        print(f"Review page: {address}", flush=True)
        print(f"Failures answered on page 1: {answered} of {len(saved.failures)}.", flush=True)
        print("Stop the server with Ctrl+C.", flush=True)
        try:
            try:
                webbrowser.open(address)
            except (webbrowser.Error, OSError):
                logger.info("loop_review_browser_not_opened")
            server.run(sockets=[listener])
        except KeyboardInterrupt:
            pass
    count = app.state.saved_choices
    if count:
        print(f"Saved choices: {count}.")
        print(shlex.join(["git", "add", "--", history.display_path(args.history)]))
        print(shlex.join(["git", "commit", "-m", f"Record {'edit decisions' if page_two else 'page 1 answers'} for {path.name}"]))
    else:
        print("No choices saved.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
