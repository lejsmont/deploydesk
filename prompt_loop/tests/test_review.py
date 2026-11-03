"""Check page-one evidence, checked history writes, and local browser return visits."""

from __future__ import annotations

import hashlib
import importlib
import json
import re
import socket
import subprocess
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import uvicorn
from fastapi.testclient import TestClient

from deploydesk.schema import SavedAnswer
from prompt_loop import group, history, review_server
from prompt_loop.tests._commands import ROOT, _make

SOURCE_CHANGED = "The answers or verdicts file is missing or has changed since grouping; run make loop-judge CONFIRM=1 again."
GROUPS_CHANGED = "The groups file changed after this page opened. Run make loop-review again."
FIX_JUDGE = ('More than 2 of the last 20 answers are "no", so the rule says to fix the '
             "judge model before you trust its failures. A person changes the judge model or its prompt; the loop never does.")


@pytest.fixture
def review_module():
    """Import the new module per test so the first run reports every missing behavior."""
    return importlib.import_module("prompt_loop.review")


@pytest.fixture
def files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Save two repeated failures and one code-made handoff using only temporary files."""
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("DEPLOYDESK_LLM_MODEL", "test-answer")
    monkeypatch.setattr(group, "DEFAULT_RESULTS_DIR", tmp_path)
    monkeypatch.setattr(group, "load_local_env", lambda: None)
    monkeypatch.setattr(group, "prompt_version", lambda: "current")
    monkeypatch.setattr(group, "question_tags", lambda: {"q0": "refunds"})
    held = tmp_path / "held.jsonl"
    held.write_text('{"id":"held","question":"Held question?","defect_class":"held"}\n')
    monkeypatch.setattr(group, "DEFAULT_HELD_OUT", held)
    original = SavedAnswer.model_validate_json(
        (Path(__file__).parent / "fixtures/saved_answer_2026_09_20.jsonl").read_bytes())
    answers = [original.model_copy(deep=True) for _ in range(3)]
    judges = []
    for index, answer in enumerate(answers):
        answer.case_id = "q0" if index < 2 else "flag"
        answer.question = "What is the refund policy?"
        answer.prompt_version = "current"
        answer.answer_provider, answer.answer_model = "anthropic", "test-answer"
        answer.answer.needs_escalation = index == 2
        answer.trace.escalation_reason = "answer_truncated" if index == 2 else None
        answer.trace.retrieval_steps = []
        answer.tool_evidence = []
        judges.append(dict(case_id=answer.case_id, source_runner="product_live", status="completed",
                           checks={}, reason="A person was needed.", answer_index=index,
                           judge_needs_escalation=index != 2,
                           escalation_direction="over" if index == 2 else "missed",
                           retrieved_text_supports_answer="unsupported", tool_supports_answer="supported",
                           judge_provider="anthropic", judge_model="test-judge", judge_prompt_version="v1"))
    answers_path = tmp_path / "2026-10-23T010000Z-working-answers.jsonl"
    judge_path = tmp_path / "2026-10-23T020000Z-judge.jsonl"
    groups_path = tmp_path / "2026-10-23T020000Z-groups.json"
    history_path = tmp_path / "history.jsonl"
    history.start_history(history_path)
    result = SimpleNamespace(answers=answers, judges=judges, answers_path=answers_path,
                             judge_path=judge_path, groups_path=groups_path, history_path=history_path,
                             directory=tmp_path)
    _sources(result)
    assert group.main([]) == 0
    return result


def _sources(files: SimpleNamespace) -> None:
    files.answers_path.write_text("".join(answer.model_dump_json() + "\n" for answer in files.answers))
    digest = hashlib.sha256(files.answers_path.read_bytes()).hexdigest()
    files.judge_path.write_text("".join(json.dumps(dict(row, artifact_sha256=digest)) + "\n"
                                          for row in files.judges))


def _fields(files: SimpleNamespace) -> dict:
    return dict(groups_file=history.display_path(files.groups_path),
                groups_sha256=hashlib.sha256(files.groups_path.read_bytes()).hexdigest(),
                answer_index=0, question_id="q0", real=True, judge_provider="anthropic",
                judge_model="test-judge", judge_prompt_version="v1")


def _record(files: SimpleNamespace, **overrides: object) -> dict:
    fields = _fields(files)
    fields.update(overrides)
    return history.append_row("problem_decision", history_path=files.history_path, **fields)


def _client(module, files: SimpleNamespace, token: str = "test-token") -> TestClient:
    return TestClient(module.create_app(files.groups_path, history_path=files.history_path, token=token))


def _choice(client: TestClient, files: SimpleNamespace, **overrides: object):
    payload = dict(answer_index=0, real=False)
    if "groups_sha256" not in overrides:
        payload["groups_sha256"] = hashlib.sha256(files.groups_path.read_bytes()).hexdigest()
    payload.update(overrides)
    return client.post("/test-token/choice", json=payload)


@pytest.mark.parametrize("path", ["/", "/wrong/", "/docs", "/redoc", "/openapi.json", "/wrong/choice", "/test-token/missing"])
def test_routes_without_right_token_are_plain_404(review_module, files: SimpleNamespace, path: str) -> None:
    """Unknown addresses reveal only the required refusal, including framework help routes."""
    client = _client(review_module, files)
    for method in (client.get, client.post):
        response = method(path)
        assert response.status_code == 404 and response.text == "Not found."


@pytest.mark.parametrize(("payload", "line"), [
    ({"answer_index": 2}, "This failure isn't in the groups file. Reload the page."),
    ({"answer_index": 999}, "This failure isn't in the groups file. Reload the page."),
    ({"answer_index": True}, "This failure isn't in the groups file. Reload the page."),
    ({"answer_index": "0"}, "This failure isn't in the groups file. Reload the page."),
    ({"real": "false"}, "Choose yes or no."), ({"real": 0}, "Choose yes or no."),
    ({"real": None}, "Choose yes or no."), ({"groups_sha256": "old"}, GROUPS_CHANGED),
])
def test_choice_refusals_write_nothing(review_module, files: SimpleNamespace, payload: dict, line: str) -> None:
    """An unknown failure, a wrong choice type, or another page's hash cannot add history."""
    client = _client(review_module, files)
    before = files.history_path.read_bytes()
    response = _choice(client, files, **payload)
    assert response.status_code == 400 and response.json() == {"error": line}
    assert files.history_path.read_bytes() == before


def test_changed_groups_refuses_open_page_choice(review_module, files: SimpleNamespace) -> None:
    """Changing the file after the page opens invalidates that page's next write."""
    client = _client(review_module, files)
    digest = hashlib.sha256(files.groups_path.read_bytes()).hexdigest()
    before = files.history_path.read_bytes()
    files.groups_path.write_bytes(files.groups_path.read_bytes() + b"\n")
    response = _choice(client, files, groups_sha256=digest)
    assert response.status_code == 400 and response.json() == {"error": GROUPS_CHANGED}
    assert files.history_path.read_bytes() == before


def test_fresh_page_has_blank_choices_and_all_evidence_once(review_module, files: SimpleNamespace) -> None:
    """Show each repeated failure once, all kinds, topics, evidence, flags, and exact introductory text."""
    data = files.answers[0].model_dump()
    data["trace"]["retrieval_steps"] = [dict(query="refund", hits=[dict(
        doc_id="policy", chunk_id="c1", rank=1, score=1, text="Refund passage.")])]
    data["answer"]["citations"] = [dict(doc_id="policy", chunk_id="c1")]
    files.answers[0] = SavedAnswer.model_validate(data)
    files.answers[0].tool_evidence = [dict(name="invoice_lookup", arguments={"id": "i1"},
                                         outcome="ok", data={"paid": True})]
    _sources(files)
    files.groups_path.unlink()
    assert group.main([]) == 0
    html = _client(review_module, files).get("/test-token/").text
    assert '<title>Is this problem real?</title>' in html and '<h1>Is this problem real?</h1>' in html
    assert ("The judge model failed each answer below. Read the evidence, then choose yes or no. "
            "The proposer model suggests prompt edits and sees only the failures you mark real. "
            "The page saves each choice as soon as you make it. "
            "Once the card shows &quot;Saved.&quot;, you can close this page and come back.") in html
    assert f"Groups file: {history.display_path(files.groups_path)}. Judge model: anthropic/test-judge." in html
    assert ' checked' not in html and html.count('type="radio"') == 4
    assert html.index("q0 (answer 1)") < html.index("q0 (answer 2)")
    assert html.count("q0 (answer 1)") == 1
    assert "What the judge model found: missed handoff; passages don&#x27;t support it." in html
    assert "Topic: refunds" in html and "Answered: 0 of 2." in html
    for text in ("Question", "DeployDesk&#x27;s answer", "DeployDesk handed off: no.",
                 "The judge model says a person was needed: yes.", "The judge model&#x27;s reason",
                 "Passages found", "policy · c1 · rank 1", "Cited in the answer", "Refund passage.",
                 "Look-up results", "invoice_lookup", '&quot;id&quot;: &quot;i1&quot;', '"paid"',
                 "No passages were found.", "No look-ups ran.", "Judge model check", "Flags",
                 "No answers yet for this judge model and its prompt.",
                 "Code made these handoffs, not the answer model, so they need a person, not a prompt edit. They take no choice.",
                 "flag (answer 3): answer_truncated. What the judge model found: unneeded handoff; passages don&#x27;t support it."):
        assert text.replace('"paid"', '&quot;paid&quot;') in html


def test_choice_saves_fields_and_survives_new_token(review_module, files: SimpleNamespace) -> None:
    """Restarting changes the token while both choices remain checked from history."""
    client = _client(review_module, files)
    response = _choice(client, files)
    assert response.status_code == 200 and response.json() == {"saved": True}
    row = history.check_chain(files.history_path)[-1]
    expected = _fields(files)
    expected["real"] = False
    assert all(row[key] == value for key, value in expected.items()) and "change_id" not in row
    assert _choice(client, files, answer_index=1, real=True).status_code == 200
    restarted = _client(review_module, files, token="new-token")
    html = restarted.get("/new-token/").text
    assert html.count(' checked') == 2 and 'value="false" checked' in html and 'value="true" checked' in html
    assert "Answered: 2 of 2." in html
    assert "Every failure has an answer. Stop the server with Ctrl+C in its terminal." in html
    assert restarted.get("/test-token/").status_code == 404


def test_problem_answers_keeps_newest_matching_failure(review_module, files: SimpleNamespace) -> None:
    """Ignore another file, changed bytes, and flags; retain each failure's latest value."""
    _record(files, real=False)
    _record(files, real=True)
    _record(files, answer_index=1, real=False)
    _record(files, groups_file="another-groups.json", real=False)
    _record(files, groups_sha256="different", real=False)
    _record(files, answer_index=2, real=False)
    assert review_module.problem_answers(files.groups_path, files.history_path) == {0: True, 1: False}


@pytest.mark.parametrize(("count", "warn"), [(2, False), (3, True)])
def test_false_alarm_threshold_and_judge_identity(review_module, files: SimpleNamespace, count: int, warn: bool) -> None:
    """Include other groups files for this judge; exclude other providers, models, and prompt versions."""
    for index in range(20):
        _record(files, groups_file="earlier.json", answer_index=index, real=index >= count)
    for identity in ({"judge_provider": "other"}, {"judge_model": "other"}, {"judge_prompt_version": "other"}):
        _record(files, answer_index=30, real=False, **identity)
    html = _client(review_module, files).get("/test-token/").text
    assert f'&quot;No&quot; answers: {count} of the last 20 for this judge model and its prompt.' in html
    assert (FIX_JUDGE.replace('"', '&quot;').replace("'", "&#x27;") in html) == warn
    if not warn:
        assert 'The rule says to fix the judge model when more than 2 of the last 20 answers are &quot;no&quot;.' in html


def test_false_alarm_uses_latest_choice_once_and_twenty_most_recent(review_module, files: SimpleNamespace) -> None:
    """Old false alarms fall out of the window; a changed answer moves to the newest position."""
    for index in range(25):
        _record(files, answer_index=index, real=index >= 5)
    client = _client(review_module, files)
    assert '&quot;No&quot; answers: 0 of the last 20' in client.get("/test-token/").text
    _record(files, answer_index=24, real=False)
    _record(files, answer_index=24, real=True)
    _record(files, answer_index=0, real=False)
    html = client.get("/test-token/").text
    assert '&quot;No&quot; answers: 1 of the last 20' in html


def test_html_values_are_escaped_and_assets_have_security_headers(review_module, files: SimpleNamespace) -> None:
    """Questions, answers, passages and judge reasons stay text, with no inline script or style."""
    attack = "<script>alert(1)</script>"
    files.answers[0].question = files.answers[0].answer.text = attack
    data = files.answers[0].model_dump()
    data["trace"]["retrieval_steps"] = [dict(query=attack, hits=[dict(doc_id=attack, chunk_id="c1",
        rank=1, score=1, text=attack)])]
    files.answers[0] = SavedAnswer.model_validate(data)
    files.judges[0]["reason"] = attack
    _sources(files)
    files.groups_path.unlink()
    assert group.main([]) == 0
    client = _client(review_module, files)
    response = client.get("/test-token/")
    html = response.text
    assert attack not in html and html.count("&lt;script&gt;alert(1)&lt;/script&gt;") >= 4
    assert re.findall(r"<script\b[^>]*>(.*?)</script>", html, re.S) == [""]
    assert '<style' not in html and 'onclick=' not in html
    for path in ("/test-token/", "/test-token/review.js", "/test-token/review.css", "/"):
        reply = client.get(path)
        assert reply.headers["Referrer-Policy"] == "no-referrer"
        csp = reply.headers["Content-Security-Policy"]
        assert "script-src 'self'" in csp and "style-src 'self'" in csp and "'unsafe-inline'" not in csp
    assert client.get("/test-token/review.js").status_code == 200
    assert client.get("/test-token/review.css").status_code == 200


@pytest.mark.parametrize("source", ["answers_path", "judge_path"])
def test_changed_source_refuses_before_serving(review_module, files: SimpleNamespace, source: str,
                                              monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    """A changed answers file or judge file refuses before creating a server or opening a browser."""
    getattr(files, source).write_bytes(getattr(files, source).read_bytes() + b"\n")
    browser = Mock()
    runner = Mock()
    monkeypatch.setattr(review_server.webbrowser, "open", browser)
    monkeypatch.setattr(review_server.uvicorn, "Server", runner)
    capsys.readouterr()
    assert review_module.main(["--results", str(files.directory), "--history", str(files.history_path)]) == 1
    assert capsys.readouterr().out.strip() == SOURCE_CHANGED
    browser.assert_not_called()
    runner.assert_not_called()


@pytest.mark.parametrize("save", [False, True])
def test_main_binds_loopback_prints_progress_and_stop_commands(review_module, files: SimpleNamespace,
        monkeypatch: pytest.MonkeyPatch, capsys, save: bool) -> None:
    """Print the address first, use a new 32-byte token, and print Git commands only after a saved choice."""
    capsys.readouterr()
    tokens = []
    real_token = review_server.secrets.token_urlsafe

    def token(size: int) -> str:
        assert size == 32
        value = real_token(size)
        tokens.append(value)
        return value

    monkeypatch.setattr(review_server.secrets, "token_urlsafe", token)
    def open_browser(address: str) -> bool:
        port = int(address.split(":")[2].split("/")[0])
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            pass
        return False

    browser = Mock(side_effect=open_browser)
    monkeypatch.setattr(review_server.webbrowser, "open", browser)

    def run(server, sockets) -> None:
        assert server.config.host == "127.0.0.1"
        assert sockets[0].getsockname()[0] == "127.0.0.1" and sockets[0].getsockname()[1] > 0
        lines = capsys.readouterr().out.splitlines()
        assert re.fullmatch(r"Review page: http://127\.0\.0\.1:\d+/" + tokens[-1] + "/", lines[0])
        assert lines[1:] == ["Failures answered on page 1: 0 of 2.", "Stop the server with Ctrl+C."]
        assert browser.call_args.args == (lines[0].removeprefix("Review page: "),)
        if save:
            response = TestClient(server.config.app).post(f"/{tokens[-1]}/choice", json={
                "answer_index": 0, "real": True, "groups_sha256": _fields(files)["groups_sha256"]})
            assert response.status_code == 200
        raise KeyboardInterrupt

    monkeypatch.setattr(review_server.uvicorn.Server, "run", run)
    assert review_module.main(["--results", str(files.directory), "--history", str(files.history_path)]) == 0
    output = capsys.readouterr().out.splitlines()
    if save:
        import shlex
        assert output == ["Saved choices: 1.", shlex.join(["git", "add", "--", str(files.history_path)]),
                          shlex.join(["git", "commit", "-m", f"Record page 1 answers for {files.groups_path.name}"])]
    else:
        assert output == ["No choices saved."]


def test_review_groups_before_serving_when_missing(review_module, files: SimpleNamespace,
                                                  monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    """Reuse grouping and print its summary before the three server lines."""
    files.groups_path.unlink()
    capsys.readouterr()
    monkeypatch.setattr(review_server.webbrowser, "open", lambda _: True)
    monkeypatch.setattr(review_server.uvicorn.Server, "run", lambda *args, **kwargs: None)
    assert review_module.main(["--results", str(files.directory), "--history", str(files.history_path)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert files.groups_path.exists()
    assert "missed handoff / refunds. Failed answers: 2 (q0, q0)." in lines
    assert lines.index(f"Groups file: {files.groups_path}") < next(i for i, line in enumerate(lines) if line.startswith("Review page:"))


@pytest.mark.parametrize("key", ["groups_file", "groups_sha256", "answer_index", "question_id", "real",
                                    "judge_provider", "judge_model", "judge_prompt_version"])
def test_history_problem_decision_requires_all_fields(files: SimpleNamespace, key: str) -> None:
    """Every required field must exist before the history gains bytes."""
    fields = _fields(files)
    del fields[key]
    before = files.history_path.read_bytes()
    with pytest.raises(history.HistoryError, match=key):
        history.append_row("problem_decision", history_path=files.history_path, **fields)
    assert files.history_path.read_bytes() == before


@pytest.mark.parametrize(("key", "value"), [
    ("answer_index", True), ("answer_index", -1), ("answer_index", "0"), ("real", 1), ("real", "yes"),
    ("groups_file", 2), ("groups_sha256", False), ("question_id", None),
    ("judge_provider", 1), ("judge_model", []), ("judge_prompt_version", {}), ("change_id", "change-0001"),
])
def test_history_problem_decision_refuses_wrong_types(files: SimpleNamespace, key: str, value: object) -> None:
    """Positions and choices use strict types; these decisions never belong to a prompt change."""
    fields = _fields(files)
    fields[key] = value
    before = files.history_path.read_bytes()
    with pytest.raises(history.HistoryError, match=key):
        history.append_row("problem_decision", history_path=files.history_path, **fields)
    assert files.history_path.read_bytes() == before


@contextmanager
def _live(app):
    """Run Uvicorn on a real loopback port and stop its thread even if the browser check fails."""
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", log_config=None, access_log=False))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 5
            while not server.started and time.monotonic() < deadline:
                threading.Event().wait(0.01)
            assert server.started
            yield f"http://127.0.0.1:{listener.getsockname()[1]}"
        finally:
            server.should_exit = True
            thread.join(timeout=5)
            assert not thread.is_alive()


@pytest.mark.parametrize("unavailable_reply", ["offline", "not-json"])
def test_browser_saves_choice_after_close_and_return(review_module, files: SimpleNamespace,
                                                   unavailable_reply: str) -> None:
    """A real browser keeps saved choices and names a stopped server or a non-JSON reply."""
    app = review_module.create_app(files.groups_path, history_path=files.history_path, token="test-token")
    with _live(app) as base:
        result = subprocess.run(["node", str(Path(__file__).with_name("prompt_review_browser.mjs")),
                                 base + "/test-token/", unavailable_reply], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    assert review_module.problem_answers(files.groups_path, files.history_path) == {0: False}


def test_make_review_prints_three_start_lines(review_module, files: SimpleNamespace) -> None:
    """The real Make recipe uses copied inputs and stubbed server and browser calls."""
    setup = ("import uvicorn, webbrowser\n"
             "webbrowser.open=lambda _: False\n"
             "uvicorn.Server.run=lambda *a, **kw: None\n")
    result = _make("loop-review", module_args=("--results", str(files.directory), "--history", str(files.history_path)),
                   setup_code=setup)
    assert result.returncode == 0, result.stdout + result.stderr
    lines = result.stdout.splitlines()
    assert re.fullmatch(r"Review page: http://127\.0\.0\.1:\d+/[A-Za-z0-9_-]+/", lines[0])
    assert lines[1:] == ["Failures answered on page 1: 0 of 2.", "Stop the server with Ctrl+C.", "No choices saved."]


def test_empty_page_and_missing_topic(review_module, files: SimpleNamespace) -> None:
    """No tags show Topic: none; no failures show the exact empty message and no choice or flag section."""
    saved = json.loads(files.groups_path.read_bytes())
    for item in saved["groups"]:
        item["topic"] = None
    files.groups_path.write_text(json.dumps(saved))
    assert "Topic: none" in _client(review_module, files).get("/test-token/").text
    saved.update(failures=[], flags=[], groups=[])
    files.groups_path.write_text(json.dumps(saved))
    page = _client(review_module, files).get("/test-token/").text
    assert "No failure needs an answer, so there is nothing to review here." in page
    assert 'type="radio"' not in page and '<h2>Flags</h2>' not in page


@pytest.mark.parametrize("body", ["[1]", "not JSON"])
def test_malformed_choice_refuses_without_write(review_module, files: SimpleNamespace, body: str) -> None:
    """A non-object or unreadable JSON request cannot become a history row."""
    client = _client(review_module, files)
    before = files.history_path.read_bytes()
    response = client.post("/test-token/choice", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 400 and response.json() == {
        "error": "This failure isn't in the groups file. Reload the page."}
    assert files.history_path.read_bytes() == before


@pytest.mark.parametrize("source", ["answers_path", "judge_path"])
def test_missing_source_refuses(review_module, files: SimpleNamespace, source: str) -> None:
    """A deleted source gets the same repair line as changed bytes."""
    getattr(files, source).unlink()
    with pytest.raises(group.GroupingError, match=SOURCE_CHANGED):
        _client(review_module, files)


def test_missing_groups_after_open_refuses(review_module, files: SimpleNamespace) -> None:
    """Deleting the groups file cannot authorize a choice from its open page."""
    client = _client(review_module, files)
    digest = _fields(files)["groups_sha256"]
    before = files.history_path.read_bytes()
    files.groups_path.unlink()
    response = _choice(client, files, groups_sha256=digest)
    assert response.status_code == 400 and response.json() == {"error": GROUPS_CHANGED}
    assert files.history_path.read_bytes() == before


@pytest.mark.parametrize("error", [history.HistoryError("Broken history"), OSError("Disk full")])
def test_history_write_error_refuses_and_logs(review_module, files: SimpleNamespace, error: Exception,
                                             monkeypatch: pytest.MonkeyPatch, caplog) -> None:
    """A failed history write reports no saved choice and logs its failure without input text."""
    client = _client(review_module, files)
    monkeypatch.setattr(history, "append_row", Mock(side_effect=error))
    before = files.history_path.read_bytes()
    response = _choice(client, files)
    assert response.status_code == 400 and response.json() == {
        "error": "The history could not be saved. Check the terminal, then try again."}
    assert files.history_path.read_bytes() == before and client.app.state.saved_choices == 0
    assert any(record.message == "loop_review_choice_not_saved" and record.answer_index == 0
               for record in caplog.records)


def test_no_judge_names_next_command(review_module, files: SimpleNamespace, capsys) -> None:
    """Missing judge output produces one instruction instead of starting a server."""
    files.judge_path.unlink()
    capsys.readouterr()
    assert review_module.main(["--results", str(files.directory), "--history", str(files.history_path)]) == 1
    assert capsys.readouterr().out == f"No verdicts file in {files.directory}; run make loop-judge first.\n"


@pytest.mark.parametrize("error", ["browser", "os", "interrupt"])
def test_browser_open_failure_keeps_printed_address(review_module, files: SimpleNamespace, error: str,
                                                   monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    """Browser failures leave the local server usable; Ctrl+C still prints the no-choices line."""
    exception = {"browser": review_server.webbrowser.Error("No browser"),
                 "os": OSError("Cannot launch"), "interrupt": KeyboardInterrupt()}[error]
    monkeypatch.setattr(review_server.webbrowser, "open", Mock(side_effect=exception))
    runner = Mock()
    monkeypatch.setattr(review_server.uvicorn.Server, "run", runner)
    capsys.readouterr()
    assert review_module.main(["--results", str(files.directory), "--history", str(files.history_path)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("Review page: http://127.0.0.1:")
    assert lines[-1] == "No choices saved."
    assert runner.call_count == (0 if error == "interrupt" else 1)


def test_main_restart_changes_token_and_reports_saved_progress(review_module, files: SimpleNamespace,
                                                              monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    """Two actual starts produce distinct tokens and resume the first start's saved answer."""
    browser = Mock(return_value=True)
    monkeypatch.setattr(review_server.webbrowser, "open", browser)
    tokens = []

    def run(server, sockets) -> None:
        token = browser.call_args.args[0].split("/")[-2]
        tokens.append(token)
        client = TestClient(server.config.app)
        page = client.get(f"/{token}/").text
        assert ('value="false" checked' in page) == (len(tokens) == 2)
        assert client.post(f"/{token}/choice", json=dict(answer_index=0, real=False,
                    groups_sha256=_fields(files)["groups_sha256"])).status_code == 200
        raise KeyboardInterrupt

    monkeypatch.setattr(review_server.uvicorn.Server, "run", run)
    capsys.readouterr()
    for _ in range(2):
        assert review_module.main(["--results", str(files.directory), "--history", str(files.history_path)]) == 0
    output = capsys.readouterr().out
    assert len(set(tokens)) == 2
    assert "Failures answered on page 1: 0 of 2." in output and "Failures answered on page 1: 1 of 2." in output


@pytest.fixture
def fix_files(files: SimpleNamespace) -> SimpleNamespace:
    """Add a checked suggested edit and one usable group outcome, all in temporary copies."""
    edit = history.append_row("suggested", history_path=files.history_path, file="answer_draft.txt",
        old_text="Old <script>text</script>", new_text="New <b>text</b>", reason="Check <em>this</em>.", targets=["q0"])
    files.change_id = edit["change_id"]
    saved = group.GroupsFile.model_validate_json(files.groups_path.read_bytes())
    row = dict(group_id=saved.groups[0].id, kind=saved.groups[0].kind, topic=saved.groups[0].topic,
        status="proposed", detail="", labels={"q1": "q0"}, failures_sent=[0, 1],
        change_ids=[edit["change_id"]], not_addressed=[], proposer_provider="anthropic",
        proposer_model="test-proposer", proposer_prompt_version="proposer-v1",
        groups_file=review_path(files.groups_path), groups_sha256=_fields(files)["groups_sha256"],
        usage={"input_tokens": 100, "output_tokens": 20}, recorded_at="2026-10-24T00:00:00+00:00")
    files.proposals_path = files.groups_path.with_name(files.groups_path.name.replace("-groups.json", "-proposals.jsonl"))
    files.proposal = row
    files.proposals_path.write_text(json.dumps(row) + "\n")
    return files


def review_path(path: Path) -> str:
    """Return the relative path that review decisions save for a copied input file."""
    return history.display_path(path)


def _fix_fields(files: SimpleNamespace) -> dict:
    return dict(change_id=files.change_id, approved=False, reason="It needs a narrower instruction.",
                proposals_sha256=hashlib.sha256(files.proposals_path.read_bytes()).hexdigest())


def _fix(client: TestClient, files: SimpleNamespace, **overrides: object):
    payload = _fix_fields(files)
    payload.update(overrides)
    return client.post("/test-token/fix", json=payload)


def test_page_two_starts_blank_and_escapes_all_edit_text(review_module, fix_files) -> None:
    """The first card has no checked choice, two text columns, both real repeats and escaped model text."""
    client = _client(review_module, fix_files)
    page = client.get("/test-token/edits").text
    assert '<title>Is this prompt edit right?</title>' in page and '<h1>Is this prompt edit right?</h1>' in page
    assert '<fieldset><legend>Is this prompt edit right?</legend>' in page
    assert ' checked>' not in page and page.count('type="radio"') == 2
    assert "Decided: 0 of 1." in page
    assert '<h3>Old text</h3><pre>Old &lt;script&gt;text&lt;/script&gt;</pre>' in page
    assert '<h3>New text</h3><pre>New &lt;b&gt;text&lt;/b&gt;</pre>' in page
    assert "Why the proposer model suggests it: Check &lt;em&gt;this&lt;/em&gt;." in page
    assert "q0 (answer 1): missed handoff; passages don&#x27;t support it." in page
    assert "q0 (answer 2): missed handoff; passages don&#x27;t support it." in page
    assert page.count("The judge model&#x27;s reason: A person was needed.") == 2
    assert "Proposer model: anthropic/test-proposer." in page
    assert "Approve: retest this prompt edit" in page and "Reject: don&#x27;t use this prompt edit" in page
    assert "Reason (optional)" in page and '<textarea maxlength="2000"></textarea>' in page
    for route in ("/test-token/", "/test-token/edits"):
        text = client.get(route).text
        assert text.index("Page 1: is this problem real?") < text.index('<h1>')
        assert 'href="/test-token/edits">Page 2: is this prompt edit right?</a>' in text


def test_page_two_save_and_reason_survive_reload(review_module, fix_files) -> None:
    """A saved rejection and edited reason reappear after a fresh server token, with completed progress."""
    client = _client(review_module, fix_files)
    assert _fix(client, fix_files).json() == {"saved": True}
    assert _fix(client, fix_files, reason="A revised <reason>.").status_code == 200
    row = history.check_chain(fix_files.history_path)[-1]
    assert row["kind"] == "fix_decision" and row["approved"] is False
    assert row["proposals_file"] == review_path(fix_files.proposals_path)
    assert row["proposals_sha256"] == _fix_fields(fix_files)["proposals_sha256"]
    page = _client(review_module, fix_files, "another").get("/another/edits").text
    assert 'value="false" checked' in page and page.count(' checked>') == 1
    assert '<textarea maxlength="2000">A revised &lt;reason&gt;.</textarea>' in page
    assert "Decided: 1 of 1. Every prompt edit has a decision. Stop the server with Ctrl+C in its terminal." in page
    assert _fix(client, fix_files, approved=True, reason="").status_code == 200
    assert 'value="true" checked' in client.get("/test-token/edits").text


@pytest.mark.parametrize(("fields", "line"), [
    ({"change_id": "change-9999"}, "This prompt edit isn't waiting for a decision. Reload the page."),
    ({"change_id": ["change-0001"]}, "This prompt edit isn't waiting for a decision. Reload the page."),
    ({"approved": "false"}, "Choose approve or reject."),
    ({"approved": 1}, "Choose approve or reject."),
    ({"reason": "x" * 2001}, "Keep the reason to 2,000 characters or fewer."),
    ({"reason": None}, "Keep the reason to 2,000 characters or fewer."),
    ({"proposals_sha256": "stale"}, "The suggested prompt edits changed after this page opened. Run make loop-review again."),
])
def test_page_two_refusals_write_nothing(review_module, fix_files, fields, line) -> None:
    """Unknown edits, wrong types, long reasons and stale file hashes cannot add history bytes."""
    client = _client(review_module, fix_files)
    before = fix_files.history_path.read_bytes()
    response = _fix(client, fix_files, **fields)
    assert response.status_code == 400 and response.json() == {"error": line}
    assert before == fix_files.history_path.read_bytes() and client.app.state.saved_choices == 0


@pytest.mark.parametrize("deleted", [False, True])
def test_changed_proposals_refuse_even_with_new_hash(review_module, fix_files, deleted) -> None:
    """Changed or missing proposals refuse choices against the server's earlier evidence."""
    client = _client(review_module, fix_files)
    payload = _fix_fields(fix_files)
    before = fix_files.history_path.read_bytes()
    if deleted:
        fix_files.proposals_path.unlink()
    else:
        fix_files.proposals_path.write_bytes(fix_files.proposals_path.read_bytes() + b"\n")
        payload["proposals_sha256"] = hashlib.sha256(fix_files.proposals_path.read_bytes()).hexdigest()
    response = client.post("/test-token/fix", json=payload)
    assert response.status_code == 400 and response.json() == {"error": review_module.PROPOSALS_CHANGED}
    assert fix_files.history_path.read_bytes() == before


def test_page_one_locks_when_proposals_exist(review_module, fix_files) -> None:
    """Both the page's radio buttons and the server prevent page-1 changes after any proposal outcome."""
    client = _client(review_module, fix_files)
    page = client.get("/test-token/").text
    assert review_module.PAGE_ONE_LOCK.replace("'", "&#x27;") in page
    assert page.count(' disabled') == 4
    before = fix_files.history_path.read_bytes()
    response = _choice(client, fix_files)
    assert response.status_code == 400 and response.json() == {"error": review_module.CHOICE_LOCK}
    assert fix_files.history_path.read_bytes() == before


def test_make_review_opens_page_two_when_proposals_exist(review_module, fix_files) -> None:
    """The actual Make recipe prints and opens /edits, using the same loopback server."""
    setup = ("import uvicorn, webbrowser\n"
             "webbrowser.open=lambda address: print('Opened: ' + address)\n"
             "uvicorn.Server.run=lambda *a, **kw: None\n")
    result = _make("loop-review", module_args=("--results", str(fix_files.directory), "--history", str(fix_files.history_path)),
                   setup_code=setup)
    assert result.returncode == 0, result.stdout + result.stderr
    lines = result.stdout.splitlines()
    assert re.fullmatch(r"Review page: http://127\.0\.0\.1:\d+/[A-Za-z0-9_-]+/edits", lines[0])
    assert "Opened: " + lines[0].removeprefix("Review page: ") in lines


def test_page_two_lists_latest_failed_groups_and_not_addressed(review_module, fix_files) -> None:
    """Latest outcomes hide superseded edits, show failures without edits and show groups to retry."""
    row = dict(fix_files.proposal, group_id="other", status="unreadable", detail="No JSON <found>.", topic=None)
    not_addressed = dict(fix_files.proposal, group_id="not-addressed", change_ids=[],
                         not_addressed=[dict(question_id="question-without-edit", reason="Needs a policy <change>.")])
    with fix_files.proposals_path.open("a") as stream:
        stream.write(json.dumps(row) + "\n" + json.dumps(not_addressed) + "\n")
        stream.write(json.dumps(dict(fix_files.proposal, status="refused", detail="Missing question.")) + "\n")
    page = _client(review_module, fix_files).get("/test-token/edits").text
    assert 'type="radio"' not in page
    assert "Failures without a prompt edit" in page and "question-without-edit: Needs a policy &lt;change&gt;." in page
    assert "Groups with no usable reply" in page
    assert "Run make loop-propose CONFIRM=1 to send these groups again." in page
    assert "missed handoff / no topic: No JSON &lt;found&gt;." in page
    assert "missed handoff / refunds: Missing question." in page


def test_page_two_shows_only_real_failures_sent(review_module, fix_files) -> None:
    """A repeated target answer marked not real stays out of the edit's evidence."""
    fix_files.proposal["failures_sent"] = [1]
    fix_files.proposals_path.write_text(json.dumps(fix_files.proposal) + "\n")
    page = _client(review_module, fix_files).get("/test-token/edits").text
    assert "q0 (answer 1)" not in page and "q0 (answer 2)" in page


@pytest.mark.parametrize("field", ["change_id", "approved", "reason", "proposals_file", "proposals_sha256"])
def test_history_fix_decision_requires_all_fields(fix_files, field) -> None:
    """A fix decision cannot omit any required field, including its existing change id."""
    fields = _fix_fields(fix_files) | {"proposals_file": review_path(fix_files.proposals_path)}
    del fields[field]
    before = fix_files.history_path.read_bytes()
    with pytest.raises(history.HistoryError, match=field):
        history.append_row("fix_decision", history_path=fix_files.history_path, **fields)
    assert fix_files.history_path.read_bytes() == before


@pytest.mark.parametrize(("field", "value"), [
    ("change_id", 1), ("change_id", []), ("approved", 1), ("approved", "false"), ("reason", False),
    ("proposals_file", []), ("proposals_sha256", None),
])
def test_history_fix_decision_refuses_wrong_types(fix_files, field, value) -> None:
    """History checks the strict boolean, change id and three text fields before writing anything."""
    fields = _fix_fields(fix_files) | {"proposals_file": review_path(fix_files.proposals_path), field: value}
    before = fix_files.history_path.read_bytes()
    with pytest.raises(history.HistoryError, match=field):
        history.append_row("fix_decision", history_path=fix_files.history_path, **fields)
    assert fix_files.history_path.read_bytes() == before


def test_browser_saves_fix_and_reason_after_close_and_return(review_module, fix_files) -> None:
    """Chrome rejects an edit with a reason, sees Saved., closes, reopens and finds both saved values."""
    app = review_module.create_app(fix_files.groups_path, history_path=fix_files.history_path, token="test-token")
    with _live(app) as base:
        result = subprocess.run(["node", str(Path(__file__).with_name("prompt_fix_review_browser.mjs")),
                                 base + "/test-token/edits"], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    row = history.check_chain(fix_files.history_path)[-1]
    assert row["kind"] == "fix_decision" and row["approved"] is False
    assert row["reason"] == "A revised reason after choosing."


def test_fix_write_error_refuses_and_logs(review_module, fix_files, monkeypatch, caplog) -> None:
    """A failed history append shows a retry message, reports no saved choice and logs the change id."""
    client = _client(review_module, fix_files)
    before = fix_files.history_path.read_bytes()
    monkeypatch.setattr(history, "append_row", Mock(side_effect=OSError("Disk full")))
    response = _fix(client, fix_files)
    assert response.status_code == 400 and response.json() == {
        "error": "The history could not be saved. Check the terminal, then try again."}
    assert fix_files.history_path.read_bytes() == before and client.app.state.saved_choices == 0
    assert any(record.message == "loop_review_fix_not_saved" and record.change_id == fix_files.change_id for record in caplog.records)


def test_no_proposals_has_no_page_two_link_or_route(review_module, files) -> None:
    """Before proposing, page 1 has its own link and /edits returns 404."""
    client = _client(review_module, files)
    page = client.get("/test-token/").text
    assert "Page 1: is this problem real?" in page and "Page 2:" not in page
    assert client.get("/test-token/edits").status_code == 404


def test_running_page_one_can_open_new_proposals(review_module, fix_files) -> None:
    """A server started on page 1 can show proposals created later, and then save their decisions."""
    data = fix_files.proposals_path.read_bytes()
    fix_files.proposals_path.unlink()
    client = _client(review_module, fix_files)
    fix_files.proposals_path.write_bytes(data)
    assert client.get("/test-token/edits").status_code == 200
    assert _fix(client, fix_files, reason="x" * 2000).status_code == 200


def test_fix_decision_survives_appended_group_outcome(review_module, fix_files) -> None:
    """Retrying another group changes the proposals hash without erasing an existing edit's decision."""
    client = _client(review_module, fix_files)
    assert _fix(client, fix_files).status_code == 200
    with fix_files.proposals_path.open("a") as stream:
        stream.write(json.dumps(dict(fix_files.proposal, group_id="retried", status="unreadable", detail="No reply.")) + "\n")
    page = _client(review_module, fix_files).get("/test-token/edits").text
    assert 'value="false" checked' in page
    assert "It needs a narrower instruction." in page
    assert "Decided: 1 of 1." in page


def test_edit_cards_follow_numeric_change_order(review_module) -> None:
    """Change numbers stay in increasing order after ids grow beyond four digits."""
    rows = [dict(kind="suggested", change_id=f"change-{number}") for number in (10000, 9999)]
    proposals = {"group": dict(status="proposed", change_ids=[row["change_id"] for row in rows])}
    assert [row["change_id"] for row in review_module.proposal_changes(proposals, rows)] == ["change-9999", "change-10000"]


def test_page_two_locks_after_applied_and_unlocks_after_deferred(review_module, fix_files) -> None:
    """An applied edit cannot change on page 2; deferring it makes the saved approval editable again."""
    files = fix_files
    client = _client(review_module, files)
    assert _fix(client, files, approved=True).status_code == 200
    edit = next(row for row in history.check_chain(files.history_path) if row["kind"] == "suggested")
    history.append_row("applied", history_path=files.history_path,
                       **{key: edit[key] for key in ("change_id", "file", "old_text", "new_text")})
    before = files.history_path.read_bytes()
    assert _fix(client, files).json() == {"error": review_module.FIX_LOCK}
    page = client.get("/test-token/edits").text
    assert review_module.FIX_LOCK.replace("'", "&#x27;") in page
    assert 'value="true" checked disabled' in page
    assert files.history_path.read_bytes() == before
    history.append_row("deferred", history_path=files.history_path, change_id=files.change_id, reason="Try later.")
    assert ' disabled' not in client.get("/test-token/edits").text
    assert _fix(client, files).status_code == 200


def test_deferred_choice_can_change_more_than_once(review_module, fix_files) -> None:
    """After deferring, page 2 stays editable across later fix decisions until another application."""
    files = fix_files
    client = _client(review_module, files)
    edit = next(row for row in history.check_chain(files.history_path) if row["kind"] == "suggested")
    history.append_row("applied", history_path=files.history_path,
                       **{key: edit[key] for key in ("change_id", "file", "old_text", "new_text")})
    history.append_row("deferred", history_path=files.history_path, change_id=files.change_id, reason="Try later.")
    assert _fix(client, files, approved=True).status_code == 200
    assert _fix(client, files, approved=False).status_code == 200
