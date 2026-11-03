"""Check page 3 choices and restoration using copied prompts and history."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from prompt_loop import history, result
from prompt_loop.tests.test_retest import _measure


@pytest.fixture
def result_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Build an applied edit and retest summary without writing the checkout's files."""
    prompts = tmp_path / "src/deploydesk/prompts"
    prompts.mkdir(parents=True)
    for name in (*history.ANSWER_PROMPT_FILES, "judge.txt", "judge_repair.txt"):
        (prompts / name).write_text("old <script>alert(1)</script>")
    path = tmp_path / "prompt_loop/data/history.jsonl"
    history.start_history(path, prompts)
    edit = history.append_row("suggested", history_path=path, file="answer_draft.txt",
                              old_text="old <script>", new_text="new <script>", reason="Fix.", targets=["target"])
    history.apply_edit(edit["file"], edit["old_text"], edit["new_text"], change_id=edit["change_id"],
                       history_path=path, prompt_dir=prompts)
    folder = tmp_path / "evals/results/loop/retests/run-change-0001"
    folder.mkdir(parents=True)
    summary = _measure()
    summary.update(change_id=edit["change_id"], folder=str(folder), base_commit="abc", files={},
                   answer_provider="anthropic", answer_model="answer", judge_provider="anthropic", judge_model="judge",
                   prompt_version_before="before", prompt_version_after="after", judge_prompt_version="judge-v",
                   cutoffs={side: {"first": 0, "twice": 0} for side in ("before", "after", "comparison_before", "comparison_after")},
                   comparison={"before_passes": 53, "after_passes": 53, "before_run": "prior.jsonl", "reused": True, "changed": {}},
                   cost={"total": "unknown"})
    (folder / "summary.json").write_text(json.dumps(summary))
    row = history.append_row("retested", history_path=path, **summary)
    snapshots = tmp_path / "tests/prompt_snapshots.jsonl"
    snapshots.parent.mkdir()
    snapshots.write_text("after snapshots")
    recorder = Mock(side_effect=lambda: snapshots.write_text("before snapshots"))
    monkeypatch.setattr(history, "record_snapshots", recorder)
    comparison = tmp_path / "evals/datasets/comparison_53.jsonl"
    comparison.parent.mkdir(parents=True)
    comparison.write_text('{"id":"target","expects_escalation":false}\n')
    return SimpleNamespace(root=tmp_path, history=path, prompts=prompts, row=row, summary=summary,
                           folder=folder, edit=edit, snapshots=snapshots, recorder=recorder)


def _client(files: SimpleNamespace) -> TestClient:
    return TestClient(result.create_app(files.row, history_path=files.history, root=files.root, token="token"))


def _choose(client: TestClient, **values):
    import hashlib
    folder = Path(client.app.state.folder)
    payload = {"value": "reject", "reason": "A useful reason.",
               "summary_sha256": hashlib.sha256((folder / "summary.json").read_bytes()).hexdigest()}
    payload.update(values)
    return client.post("/token/choice", json=payload)


def test_result_starts_blank_and_escapes_old_and_new_text(result_files) -> None:
    """The first load displays escaped evidence without selecting a choice."""
    page = _client(result_files).get("/token/").text
    assert "Retest of change-0001" in page
    assert ' checked' not in page
    assert "old &lt;script&gt;" in page and "new &lt;script&gt;" in page
    assert "Verdict: passed. The prompt edit met all three rules." in page


def test_page_explains_the_three_question_groups(result_files) -> None:
    """Each group heading introduces what its questions check and who grades the answers."""
    from html import unescape

    page = unescape(_client(result_files).get("/token/").text)
    for heading, explanation in (
        ("Target questions", "The questions this prompt edit aims to fix. The judge model grades each answer."),
        ("Held-out questions", "The proposer model never sees these questions. The judge model grades each answer, so it can see a statement the passages don't support."),
        ("The frozen 53 eval questions", "Code checks score each answer, with no model. They can catch a changed handoff, citation or look-up that the judge model misses."),
    ):
        assert f"<h2>{heading}</h2><p>{explanation}</p>" in page
    assert (
        "Rule 3: no frozen 53 eval question may go from passing to failing. "
        "If one fails with the prompt edit, the retest answers it once more, and it breaks this rule only if that answer fails too. "
        f"Questions that failed twice: {len(result_files.summary['failed_twice'])}."
    ) in page


@pytest.mark.parametrize(("verdict", "choices"), [("passed", {"accept", "reject"}),
                                                  ("failed", {"reject"}), (None, {"reject", "keep"})])
def test_verdict_offers_only_its_choices(result_files, verdict, choices) -> None:
    """Each verdict limits choices in both the HTML and server."""
    import re
    files = result_files
    files.summary["verdict"] = verdict
    if verdict == "failed":
        files.summary["rules"]["1"] = False
    (files.folder / "summary.json").write_text(json.dumps(files.summary))
    client = _client(files)
    page = client.get("/token/").text
    assert set(re.findall(r'type="radio"[^>]*value="(\w+)"', page)) == choices
    for value in {"accept", "reject", "keep"} - choices:
        assert _choose(client, value=value).json() == {"error": "Choose one of the choices this page offers."}


@pytest.mark.parametrize(("choice", "kind"), [("accept", "accepted"), ("reject", "rejected"), ("keep", "deferred")])
def test_choice_is_final_and_reject_or_keep_restores(result_files, choice, kind) -> None:
    """A saved choice cannot change; reject and keep restore the prompt and snapshot copies."""
    files = result_files
    if choice == "keep":
        files.summary["verdict"] = None
        (files.folder / "summary.json").write_text(json.dumps(files.summary))
    client = _client(files)
    assert _choose(client, value=choice).status_code == 200
    assert history.check_chain(files.history)[-1]["kind"] == kind
    assert history.check_chain(files.history)[-1]["reason"] == "A useful reason."
    if choice != "accept":
        assert (files.prompts / files.edit["file"]).read_text() == "old <script>alert(1)</script>"
        assert files.snapshots.read_text() == "before snapshots"
    assert _choose(client).json() == {"error": "This retest isn't waiting for a decision. Reload the page."}
    assert "A decision is already saved for this retest." in client.get("/token/").text


def test_changed_summary_cannot_authorize_choice(result_files) -> None:
    """Even the changed summary's own hash cannot authorize an old page."""
    client = _client(result_files)
    path = result_files.folder / "summary.json"
    path.write_text(path.read_text() + "\n")
    assert _choose(client).json() == {"error": "The retest's files changed after this page opened. Run make loop-result again."}


@pytest.mark.parametrize("value", ["reject", "keep"])
def test_failed_restore_saves_nothing(result_files, monkeypatch, value) -> None:
    """A recorder failure restores history and prompt bytes and names the failure on the page."""
    files = result_files
    if value == "keep":
        files.summary["verdict"] = None
        (files.folder / "summary.json").write_text(json.dumps(files.summary))
    client = _client(files)
    previous = files.history.read_bytes(), (files.prompts / files.edit["file"]).read_bytes(), files.snapshots.read_bytes()
    monkeypatch.setattr(history, "record_snapshots", Mock(side_effect=OSError("disk full")))
    response = _choose(client, value=value)
    assert response.json() == {"error": "The prompt file couldn't be restored, so nothing was saved: disk full"}
    assert (files.history.read_bytes(), (files.prompts / files.edit["file"]).read_bytes(), files.snapshots.read_bytes()) == previous


def test_page_escapes_each_question_answer_and_judge_reason(result_files) -> None:
    """Model and question text stays visible as text on both sides, including all three repeats."""
    files = result_files
    for side in ("before", "after"):
        answers = [{"case_id": "target", "question": f"{side} question <script>attack</script>",
                    "answer": {"text": f"{side} answer {i} <script>attack</script>"}} for i in range(3)]
        (files.folder / f"{side}-answers.jsonl").write_text("".join(json.dumps(row) + "\n" for row in answers))
        (files.folder / f"{side}-judge.jsonl").write_text("".join(json.dumps({"answer_index": i,
            "reason": f"{side} judge {i} <script>attack</script>"}) + "\n" for i in range(3)))
    page = _client(files).get("/token/").text
    assert "<script>attack</script>" not in page
    assert "judgment scored this handoff" not in page
    for side in ("before", "after"):
        for i in range(3):
            for part in (f"{side} answer {i}", f"{side} judge {i}"):
                assert f"{part} &lt;script&gt;attack&lt;/script&gt;" in page
        assert f"{side} question &lt;script&gt;attack&lt;/script&gt;" in page
    assert "Passes without the prompt edit: 0 of 3. Passes with the prompt edit: 3 of 3." in page


@pytest.mark.parametrize("reason", [None, 1, "x" * 2001])
def test_reason_refusals_write_nothing(result_files, reason) -> None:
    """Only a text reason of at most 2,000 characters may reach history."""
    before = result_files.history.read_bytes()
    assert _choose(_client(result_files), reason=reason).json() == {"error": "Keep the reason to 2,000 characters or fewer."}
    assert result_files.history.read_bytes() == before


@pytest.mark.parametrize("route", ["/", "/wrong/", "/docs", "/redoc", "/openapi.json", "/token/missing"])
def test_result_server_hides_unknown_routes_and_sets_headers(result_files, route) -> None:
    """The shared server keeps page 3's unknown paths and browser restrictions identical to page 1."""
    client = _client(result_files)
    response = client.get(route)
    assert response.status_code == 404 and response.text == "Not found."
    for path in ("/token/", "/token/result.js", "/token/review.css", route):
        response = client.get(path)
        assert response.headers["Cache-Control"] == "no-store"
        assert response.headers["Referrer-Policy"] == "no-referrer"
        assert "default-src 'none'" in response.headers["Content-Security-Policy"]


def test_failed_gate_page_explains_stop_and_offers_only_reject(result_files) -> None:
    """A failed quality gate shows its cause and no accept or keep option."""
    files = result_files
    files.summary.update(cause="make check", verdict="failed", rules={}, targets={}, held_out={})
    (files.folder / "summary.json").write_text(json.dumps(files.summary))
    page = _client(files).get("/token/").text
    assert "Verdict: failed. make check failed with the prompt edit applied, so the retest stopped before answering again." in page
    assert 'value="reject"' in page and 'value="accept"' not in page and 'value="keep"' not in page


@pytest.mark.parametrize("ungraded", [[], ["before: held, answer 1"]])
def test_no_verdict_page_explains_why(result_files, ungraded) -> None:
    """Page 3 distinguishes an unreproduced target from an answer the judge could not grade."""
    files = result_files
    files.summary.update(verdict=None, ungraded=ungraded)
    (files.folder / "summary.json").write_text(json.dumps(files.summary))
    page = _client(files).get("/token/").text
    assert ("The judge model couldn&#x27;t grade these answers: before: held, answer 1." if ungraded
            else "No target question failed in at least 2 of its 3 answers without the prompt edit, so there was nothing to fix.") in page


def test_missing_summary_refuses_choice(result_files) -> None:
    """Deleting evidence after opening the page cannot authorize a decision."""
    import hashlib
    client = _client(result_files)
    path = result_files.folder / "summary.json"
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    path.unlink()
    response = client.post("/token/choice", json={"value": "reject", "reason": "", "summary_sha256": digest})
    assert response.json() == {"error": result.FILES_CHANGED}


def test_main_prints_summary_and_accept_commit_commands(result_files, monkeypatch, capsys) -> None:
    """Page 3 prints the saved choice's commands after the shared server stops."""
    from prompt_loop import review_server
    files = result_files
    def serve(app, token):
        client = TestClient(app)
        import hashlib
        payload = {"value": "accept", "reason": "", "summary_sha256": hashlib.sha256((files.folder / "summary.json").read_bytes()).hexdigest()}
        assert client.post(f"/{token}/choice", json=payload).status_code == 200
    monkeypatch.setattr(review_server, "serve", serve)
    assert result.main(["--root", str(files.root)]) == 0
    output = capsys.readouterr().out
    assert "Saved choices: 1." in output and "git commit -m 'Accept change-0001, a prompt edit to answer_draft.txt'" in output
    assert "tests/prompt_snapshots.jsonl" in output
    assert result.main(["--root", str(files.root)]) == 1
    assert capsys.readouterr().out == "No retest is waiting for a decision. Run make loop-next to see the next step.\n"


@pytest.mark.parametrize("choice", ["accept", "reject", "keep"])
def test_browser_saves_explicit_decision_and_returns_to_saved_page(result_files, choice) -> None:
    """Chrome shows blank choices, saves only after a click, and keeps the final decision after reopening."""
    import subprocess

    from prompt_loop.tests.test_review import _live

    files = result_files
    if choice == "keep":
        files.summary["verdict"] = None
        (files.folder / "summary.json").write_text(json.dumps(files.summary))
    app = result.create_app(files.row, history_path=files.history, root=files.root, token="token")
    with _live(app) as base:
        completed = subprocess.run(["node", str(Path(__file__).with_name("prompt_result_browser.mjs")), base + "/token/", choice],
                                   capture_output=True, text=True, check=False, timeout=60)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    row = history.check_chain(files.history)[-1]
    assert row["kind"] == {"accept": "accepted", "reject": "rejected", "keep": "deferred"}[choice]
    assert row["reason"] == "Please narrow the edit."


def test_changed_comparison_shows_both_answers_without_legacy_judgment(result_files) -> None:
    """Page 3 shows changed comparison results and all saved answers without inventing a judgment."""
    files = result_files
    files.summary["comparison"]["changed"] = {"target": {"before": True, "after": False, "retry": False}}
    (files.folder / "summary.json").write_text(json.dumps(files.summary))
    for side in ("before", "after", "retry"):
        (files.folder / f"comparison-{side}.jsonl").write_text(json.dumps({"case_id": "target", "question": "Question <script>attack</script>",
                                                                        "answer_text": f"{side} <script>attack</script>"}) + "\n")
    page = _client(files).get("/token/").text
    assert "Passed when answered once more: no." in page
    for side in ("before", "after", "retry"):
        assert f"{side} &lt;script&gt;attack&lt;/script&gt;" in page
    assert "judgment scored this handoff" not in page


def test_result_main_no_choices_and_read_error(result_files, monkeypatch, capsys) -> None:
    """Stopping without a choice writes no decision; an unreadable history prints its repair instruction."""
    from prompt_loop import review_server
    monkeypatch.setattr(review_server, "serve", lambda *a, **kw: None)
    assert result.main(["--root", str(result_files.root)]) == 0
    assert capsys.readouterr().out == "No choices saved.\n"
    result_files.history.unlink()
    assert result.main(["--root", str(result_files.root)]) == 1
    assert "History is missing" in capsys.readouterr().out


@pytest.mark.parametrize("cause", ["make check", "snapshot check"])
def test_skipped_after_side_has_plain_counts_and_no_empty_headings(result_files, cause) -> None:
    """A stopped retest says which measurements never ran, with no Python values or empty sections."""
    files = result_files
    files.summary.update(cause=cause, verdict="failed", targets={}, held_out={})
    files.summary["comparison"]["after_passes"] = None
    (files.folder / "make-check.txt").write_text("".join(f"gate line {i}\n" for i in range(25)))
    (files.folder / "summary.json").write_text(json.dumps(files.summary))
    page = _client(files).get("/token/").text
    assert "Passes without the prompt edit: 53 of 53. Passes with the prompt edit: not measured." in page
    assert "With the prompt edit: not measured." in page
    assert "<h2>Target questions</h2>" not in page and "<h2>Held-out questions</h2>" not in page
    assert "None" not in page
    if cause == "make check":
        assert "The end of make check&#x27;s output" in page
        assert "gate line 4\n" not in page and "gate line 5\n" in page and "gate line 24\n" in page


@pytest.mark.parametrize("retry", [None, False])
def test_comparison_text_uses_yes_no_and_names_failed_checks(result_files, retry) -> None:
    """Changed questions show yes or no and failed code checks, without an invented retry result."""
    files = result_files
    files.summary["comparison"]["changed"] = {"target": {"before": True, "after": False, "retry": retry}}
    (files.folder / "summary.json").write_text(json.dumps(files.summary))
    for side in ("before", "after", "retry"):
        (files.folder / f"comparison-{side}.jsonl").write_text(json.dumps({"case_id": "target", "question": "Question?",
            "answer_text": "Answer", "passed": side == "before", "checks": {"grounded": side == "before", "safe": True}}) + "\n")
    if retry is None:
        (files.folder / "comparison-retry.jsonl").unlink()
    page = _client(files).get("/token/").text
    assert "Passed without the prompt edit: yes. Passed with the prompt edit: no." in page
    assert "Code checks failed: grounded." in page
    assert ("Passed when answered once more: no." in page) == (retry is False)
    assert ("Answered once more with the prompt edit" in page) == (retry is False)
    assert not any(value in page for value in ("True", "False", "None"))


def test_failed_verdict_names_every_broken_rule(result_files) -> None:
    """The verdict names both held-out and comparison failures when both rules break."""
    files = result_files
    files.summary.update(verdict="failed", rules={"1": True, "2": False, "3": False})
    (files.folder / "summary.json").write_text(json.dumps(files.summary))
    assert "Verdict: failed. Rules 2 and 3 broke." in _client(files).get("/token/").text


@pytest.mark.parametrize("unknown", [False, True])
def test_cost_is_plain_lines_with_unknown_parts(result_files, unknown) -> None:
    """A person can read each measured cost, including a reused run and unavailable token counts."""
    files = result_files
    files.summary["cost"] = {key: 0.125 for key in ("before_answers", "before_judge", "after_answers", "after_judge",
                                                   "comparison_before", "comparison_after", "comparison_retry", "total")}
    files.summary["cost"]["comparison_before"] = 0
    files.summary["cost"]["total"] = "unknown" if unknown else 0.875
    files.summary["cost"]["after_judge"] = "unknown" if unknown else 0.125
    (files.folder / "summary.json").write_text(json.dumps(files.summary))
    page = _client(files).get("/token/").text
    assert ("Cost of this retest: unknown, because a model didn&#x27;t report its token counts." if unknown
            else "Cost of this retest: $0.875.") in page
    for text in ("Answers without the prompt edit: $0.125.", "Judge model grading, without the prompt edit: $0.125.", "The frozen 53 eval questions without the prompt edit: $0, reused.",
                 "Answers with the prompt edit: $0.125.", "The frozen 53 eval questions with the prompt edit: $0.125.", "The frozen 53 eval questions answered once more: $0.125."):
        assert text in page
    assert ("Judge model grading, with the prompt edit: unknown." if unknown else "Judge model grading, with the prompt edit: $0.125.") in page
    assert '&quot;total&quot;' not in page


@pytest.mark.parametrize(("value", "message"), [("accept", "Accept change-0001, a prompt edit to answer_draft.txt"),
                                                 ("reject", "Reject change-0001"), ("keep", "Keep change-0001 for a later retest")])
def test_commit_message_names_the_decision(value, message) -> None:
    """Commit messages distinguish an accepted prompt edit from a rejected or deferred retest."""
    assert message in result.commit_commands("change-0001", "answer_draft.txt", value)


def test_accept_refuses_unrecorded_prompt_change(result_files) -> None:
    """An unrecorded prompt edit cannot slip into an accepted change."""
    files = result_files
    prompt = files.prompts / files.edit["file"]
    prompt.write_text(prompt.read_text() + " outside the recorded edit")
    before = files.history.read_bytes()
    response = _choose(_client(files), value="accept")
    assert response.status_code == 400
    assert response.json()["error"] == (
        "The prompt file no longer matches the history, so nothing was saved: "
        'answer_draft.txt differs; run make loop-record-edit FILE=answer_draft.txt REASON="explain the hand edit".'
    )
    assert files.history.read_bytes() == before


@pytest.mark.parametrize("needed, expected, ending", [
    (True, False, "a handoff is needed. The answer key says none is."),
    (False, True, "no handoff is needed. The answer key says one is."),
    (True, True, "a handoff is needed. The answer key agrees."),
    (False, False, "no handoff is needed. The answer key agrees."),
])
def test_page_uses_summary_judgments_and_saved_answer_key(result_files, needed, expected, ending) -> None:
    """Only comparison questions show judgments; the source folders and today's answer keys do not decide the line."""
    files = result_files
    files.summary["judged_handoffs"] = {"target": needed, "held": needed, "comparison": needed}
    files.summary["comparison"]["changed"] = {"comparison": {"before": False, "after": True, "retry": None}}
    (files.folder / "summary.json").write_text(json.dumps(files.summary))
    row = {"case_id": "comparison", "question": "Question?", "answer_text": "Answer.",
           "needs_escalation": needed, "expects_escalation": expected, "checks": {"escalation_accuracy": not needed}}
    (files.folder / "comparison-before.jsonl").write_text(json.dumps(row) + "\n")
    # why: Page 3 must use the saved retest even if today's judgment file is unreadable.
    labels = files.root / "evals/labels"
    labels.mkdir()
    (labels / "bad.jsonl").write_text("not JSON")
    page = _client(files).get("/token/").text
    assert page.count("judgment scored this handoff") == 1
    assert "A person&#x27;s judgment scored this handoff: " + ending in page
    assert "Code checks failed: escalation_accuracy" not in page
