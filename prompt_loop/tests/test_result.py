"""Check page 3 choices and restoration using copied prompts and history."""

from __future__ import annotations

import hashlib
import json
import logging
import subprocess
from html import escape
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from prompt_loop import history, result, review_server
from prompt_loop.tests._commands import _make
from prompt_loop.tests.retest_helpers import _measure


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
    before_prompt = (prompts / edit["file"]).read_bytes()
    snapshots = tmp_path / "tests/prompt_snapshots.jsonl"
    snapshots.parent.mkdir()
    snapshots.write_text("before snapshots")
    before_snapshots = snapshots.read_bytes()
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
    snapshots.write_text("after snapshots")
    recorder = Mock(side_effect=lambda: snapshots.write_bytes(before_snapshots))
    monkeypatch.setattr(history, "record_snapshots", recorder)
    comparison = tmp_path / "evals/datasets/golden_53.jsonl"
    comparison.parent.mkdir(parents=True)
    comparison.write_text('{"id":"target","expects_escalation":false}\n')
    return SimpleNamespace(root=tmp_path, history=path, prompts=prompts, summary=summary,
                           folder=folder, edit=edit, snapshots=snapshots, recorder=recorder,
                           before_prompt=before_prompt, before_snapshots=before_snapshots)


def _record_retest(files: SimpleNamespace, *, include_summary_hash: bool = True) -> None:
    """Record the retest after the test has supplied the summary and evidence."""
    files.summary["files"] = {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                              for path in files.folder.iterdir()}
    summary_path = files.folder / "summary.json"
    summary_path.write_text(json.dumps(files.summary))
    fields = files.summary | {"files": files.summary["files"].copy()}
    if include_summary_hash:
        fields["files"]["summary.json"] = hashlib.sha256(summary_path.read_bytes()).hexdigest()
    files.row = history.append_row("retested", history_path=files.history, **fields)


def _client(files: SimpleNamespace) -> TestClient:
    return TestClient(result.create_app(files.row, history_path=files.history, root=files.root, token="token"))


def _choose(client: TestClient, **values):
    folder = Path(client.app.state.folder)
    payload = {"value": "reject", "reason": "A useful reason.",
               "summary_sha256": hashlib.sha256((folder / "summary.json").read_bytes()).hexdigest()}
    payload.update(values)
    return client.post("/token/choice", json=payload)


def _t13_summary(files: SimpleNamespace) -> None:
    """Prepare a summary that fixes its target and a frozen question but breaks a held-out question."""
    files.summary.update(verdict="failed", rules={"1": True, "2": False, "3": True},
                         targets={"fresh_14": {"before": 0, "after": 3, "status": "fixed"}},
                         held_out={"fresh_07": {"before": 3, "after": 1, "status": "started failing"}},
                         fixed=1, reproduced=1, started_failing=["fresh_07"], failed_twice=[],
                         cost={"total": 0.875})
    files.summary["comparison"]["changed"] = {"ans_plan_features": {"before": False, "after": True, "retry": None}}
    files.summary["cutoffs"] = dict(zip(("before", "after", "comparison_before", "comparison_after"),
                                        ({"first": 2, "twice": 1}, {"first": 3, "twice": 0},
                                         {"first": 4, "twice": 2}, {"first": 1, "twice": 1}), strict=True))


@pytest.mark.parametrize(("reason", "confirmation", "message"), [
    ("", True, "Write a reason to accept against the verdict."),
    (" \n ", True, "Write a reason to accept against the verdict."),
    ("The fixes outweigh the failure.", None, "Confirm the warning to accept against the verdict."),
    ("The fixes outweigh the failure.", "true", "Confirm the warning to accept against the verdict."),
])
@pytest.mark.parametrize("verdict", ["failed", None])
def test_accept_against_verdict_refuses_missing_reason_or_confirmation(result_files, reason, confirmation, message, verdict) -> None:
    """Neither a blank reason nor a missing confirmation can save a decision or change prompt bytes."""
    files = result_files
    _t13_summary(files)
    files.summary["verdict"] = verdict
    _record_retest(files)
    previous = files.history.read_bytes(), (files.prompts / files.edit["file"]).read_bytes(), files.snapshots.read_bytes()
    response = _choose(_client(files), value="accept", reason=reason, confirm_against_verdict=confirmation)
    assert response.status_code == 400
    assert response.json() == {"error": message}
    assert (files.history.read_bytes(), (files.prompts / files.edit["file"]).read_bytes(), files.snapshots.read_bytes()) == previous
    files.recorder.assert_not_called()


@pytest.mark.parametrize("verdict", ["failed", None])
def test_accept_against_verdict_records_confirmation_and_reason(result_files, verdict) -> None:
    """A confirmed accept keeps the prompt edit and records why the person chose it."""
    files = result_files
    _t13_summary(files)
    files.summary["verdict"] = verdict
    _record_retest(files)
    assert _choose(_client(files), value="accept", reason="The fixes outweigh the failure.",
                   confirm_against_verdict=True).status_code == 200
    saved = history.check_chain(files.history)[-1]
    assert saved["kind"] == "accepted"
    assert saved["against_verdict"] is True
    assert saved["reason"] == "The fixes outweigh the failure."
    assert history.check_replay(files.history, files.prompts)
    assert files.snapshots.read_text() == "after snapshots"
    files.recorder.assert_not_called()


def test_browser_summary_warns_and_requires_confirmation_and_reason(result_files) -> None:
    """Chrome shows the tradeoff before accepting, and requires both the reason and the confirmation."""
    import subprocess

    from prompt_loop.tests.review_helpers import _live

    files = result_files
    _t13_summary(files)
    _record_retest(files)
    app = result.create_app(files.row, history_path=files.history, root=files.root, token="token")
    with _live(app) as base:
        completed = subprocess.run(["node", str(Path(__file__).with_name("prompt_result_browser.mjs")),
                                    base + "/token/", "against-verdict"],
                                   capture_output=True, text=True, check=False, timeout=60)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    saved = history.check_chain(files.history)[-1]
    assert saved["against_verdict"] is True
    assert saved["reason"] == "The fixes outweigh the failure."


def test_summary_lists_questions_and_warning_names_every_failed_rule(result_files) -> None:
    """The summary distinguishes new failures from failed retries, and the warning names each failed rule's questions."""
    from html import unescape

    files = result_files
    _t13_summary(files)
    files.summary.update(rules={"1": False, "2": False, "3": False}, fixed=0, failed_twice=["frozen_bad"])
    files.summary["targets"] = {"target_bad": {"before": 0, "after": 0, "status": "not fixed"},
                                "target_unreproduced": {"before": 3, "after": 3, "status": "not reproduced: it passed without the prompt edit"}}
    files.summary["comparison"]["changed"].update({"frozen_bad": {"before": True, "after": False, "retry": False},
                                                  "frozen_retry_pass": {"before": True, "after": False, "retry": True}})
    _record_retest(files)
    page = unescape(_client(files).get("/token/").text)
    assert "Target questions fixed: 0 of 1. Questions: none." in page
    assert "Target questions not reproduced: target_unreproduced." in page
    assert "Frozen 53 eval questions that started failing: frozen_bad (failed its retry), frozen_retry_pass (passed its retry)." in page
    for line in (
        "Rule 1: more than half the reproduced target questions must be fixed. Target questions not fixed: target_bad.",
        "Rule 2: a held-out question started failing: fresh_07.",
        "Rule 3: frozen 53 eval questions failed twice: frozen_bad.",
    ):
        assert line in page


@pytest.mark.parametrize("missing_retry", [False, True])
def test_summary_marks_each_frozen_question_retry(result_files, missing_retry) -> None:
    """A first failure shows its retry result, including a retry that was never saved."""
    files = result_files
    files.summary["comparison"]["changed"] = {
        "ans_x": {"before": True, "after": False, "retry": True},
        "ans_y": {"before": True, "after": False, "retry": False},
        "ans_z": {"before": True, "after": False, "retry": None},
        "ans_missing": {"before": True, "after": False, "retry": None},
    }
    if missing_retry:
        del files.summary["comparison"]["changed"]["ans_missing"]["retry"]
    _record_retest(files)
    page = _client(files).get("/token/").text
    assert (
        "Frozen 53 eval questions that started failing: ans_x (passed its retry), "
        "ans_y (failed its retry), ans_z (no retry), ans_missing (no retry)."
    ) in page


@pytest.mark.parametrize("ungraded", [[], ["before: target, answer 1"]])
def test_no_verdict_warning_explains_missing_result(result_files, ungraded) -> None:
    """The warning explains either the unreproduced failure or the judge model's missing grade."""
    from html import unescape

    files = result_files
    files.summary.update(verdict=None, ungraded=ungraded)
    _record_retest(files)
    page = unescape(_client(files).get("/token/").text)
    warning = page.split('id="against-verdict-warning"', 1)[1]
    assert ("The judge model couldn't grade these answers: before: target, answer 1." if ungraded
            else "No target question reproduced its failure.") in warning


def test_result_starts_blank_and_escapes_old_and_new_text(result_files) -> None:
    """The first load displays escaped evidence without selecting a choice."""
    _record_retest(result_files)
    page = _client(result_files).get("/token/").text
    assert "Retest of change-0001" in page
    assert ' checked' not in page
    assert "old &lt;script&gt;" in page and "new &lt;script&gt;" in page
    assert "Verdict: passed. The prompt edit met all three rules." in page


def test_page_explains_the_three_question_groups(result_files) -> None:
    """Each group heading introduces what its questions check and who grades the answers."""
    from html import unescape

    _record_retest(result_files)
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


@pytest.mark.parametrize(("verdict", "cause", "choices"), [
    ("passed", None, {"accept", "reject"}),
    ("failed", None, {"accept", "reject", "keep"}),
    (None, None, {"accept", "reject", "keep"}),
    ("failed", "make check", {"reject"}),
    ("failed", "snapshot check", {"reject"}),
])
def test_verdict_offers_only_its_choices(result_files, verdict, cause, choices) -> None:
    """Each verdict limits choices in both the HTML and server."""
    import re
    files = result_files
    files.summary["verdict"] = verdict
    if cause:
        files.summary["cause"] = cause
    if verdict == "failed":
        files.summary["rules"]["1"] = False
    _record_retest(files)
    client = _client(files)
    assert set(result.choices(files.summary)) == choices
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
    _record_retest(files)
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
    _record_retest(result_files)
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
    _record_retest(files)
    client = _client(files)
    previous = files.history.read_bytes(), (files.prompts / files.edit["file"]).read_bytes(), files.snapshots.read_bytes()
    monkeypatch.setattr(history, "record_snapshots", Mock(side_effect=OSError("disk full")))
    response = _choose(client, value=value)
    assert response.json() == {"error": "The prompt file couldn't be restored, so nothing was saved: disk full"}
    assert (files.history.read_bytes(), (files.prompts / files.edit["file"]).read_bytes(), files.snapshots.read_bytes()) == previous


def test_accept_history_write_failure_names_accept_and_writes_nothing(result_files, monkeypatch) -> None:
    """A failed accept names the save failure without claiming that a prompt file was restored."""
    files = result_files
    _record_retest(files)
    client = _client(files)
    previous = files.history.read_bytes(), (files.prompts / files.edit["file"]).read_bytes(), files.snapshots.read_bytes()
    monkeypatch.setattr(history, "append_row", Mock(side_effect=OSError("disk full")))
    response = _choose(client, value="accept")
    assert response.status_code == 400
    assert response.json() == {"error": "The accept couldn't be saved: disk full"}
    assert (files.history.read_bytes(), (files.prompts / files.edit["file"]).read_bytes(), files.snapshots.read_bytes()) == previous
    assert client.app.state.saved_choices == 0
    assert client.app.state.commands == ""
    files.recorder.assert_not_called()


def test_page_escapes_each_question_answer_and_judge_reason(result_files) -> None:
    """Model and question text stays visible as text on both sides, including all three repeats."""
    files = result_files
    for side in ("before", "after"):
        answers = [{"case_id": "target", "question": f"{side} question <script>attack</script>",
                    "answer": {"text": f"{side} answer {i} <script>attack</script>"}} for i in range(3)]
        (files.folder / f"{side}-answers.jsonl").write_text("".join(json.dumps(row) + "\n" for row in answers))
        (files.folder / f"{side}-judge.jsonl").write_text("".join(json.dumps({"answer_index": i,
            "reason": f"{side} judge {i} <script>attack</script>"}) + "\n" for i in range(3)))
    _record_retest(files)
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
    _record_retest(result_files)
    before = result_files.history.read_bytes()
    assert _choose(_client(result_files), reason=reason).json() == {"error": "Keep the reason to 2,000 characters or fewer."}
    assert result_files.history.read_bytes() == before


@pytest.mark.parametrize("route", ["/", "/wrong/", "/docs", "/redoc", "/openapi.json", "/token/missing"])
def test_result_server_hides_unknown_routes_and_sets_headers(result_files, route) -> None:
    """The shared server keeps page 3's unknown paths and browser restrictions identical to page 1."""
    _record_retest(result_files)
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
    _record_retest(files)
    page = _client(files).get("/token/").text
    assert "Verdict: failed. make check failed with the prompt edit applied, so the retest stopped before answering again." in page
    assert 'value="reject"' in page and 'value="accept"' not in page and 'value="keep"' not in page


@pytest.mark.parametrize("ungraded", [[], ["before: held, answer 1"]])
def test_no_verdict_page_explains_why(result_files, ungraded) -> None:
    """Page 3 distinguishes an unreproduced target from an answer the judge could not grade."""
    files = result_files
    files.summary.update(verdict=None, ungraded=ungraded)
    _record_retest(files)
    page = _client(files).get("/token/").text
    assert ("The judge model couldn&#x27;t grade these answers: before: held, answer 1." if ungraded
            else "No target question failed in at least 2 of its 3 answers without the prompt edit, so there was nothing to fix.") in page


def test_missing_summary_refuses_choice(result_files) -> None:
    """Deleting evidence after opening the page cannot authorize a decision."""
    _record_retest(result_files)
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
        payload = {"value": "accept", "reason": "", "summary_sha256": hashlib.sha256((files.folder / "summary.json").read_bytes()).hexdigest()}
        assert client.post(f"/{token}/choice", json=payload).status_code == 200
    monkeypatch.setattr(review_server, "serve", serve)
    _record_retest(files)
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

    from prompt_loop.tests.review_helpers import _live

    files = result_files
    if choice == "keep":
        files.summary["verdict"] = None
    _record_retest(files)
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
    for side in ("before", "after", "retry"):
        (files.folder / f"comparison-{side}.jsonl").write_text(json.dumps({"case_id": "target", "question": "Question <script>attack</script>",
                                                                        "answer_text": f"{side} <script>attack</script>"}) + "\n")
    _record_retest(files)
    page = _client(files).get("/token/").text
    assert "Passed when answered once more: no." in page
    for side in ("before", "after", "retry"):
        assert f"{side} &lt;script&gt;attack&lt;/script&gt;" in page
    assert "judgment scored this handoff" not in page


def test_result_main_no_choices_and_read_error(result_files, monkeypatch, capsys) -> None:
    """Stopping without a choice writes no decision; an unreadable history prints its repair instruction."""
    from prompt_loop import review_server
    monkeypatch.setattr(review_server, "serve", lambda *a, **kw: None)
    _record_retest(result_files)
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
    _record_retest(files)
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
    for side in ("before", "after", "retry"):
        (files.folder / f"comparison-{side}.jsonl").write_text(json.dumps({"case_id": "target", "question": "Question?",
            "answer_text": "Answer", "passed": side == "before", "checks": {"grounded": side == "before", "safe": True}}) + "\n")
    if retry is None:
        (files.folder / "comparison-retry.jsonl").unlink()
    _record_retest(files)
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
    _record_retest(files)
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
    _record_retest(files)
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
    _record_retest(files)
    before = files.history.read_bytes()
    response = _choose(_client(files), value="accept")
    assert response.status_code == 400
    assert response.json()["error"] == (
        "The prompt file no longer matches the history, so nothing was saved: "
        'answer_draft.txt differs; run make loop-record-edit FILE=answer_draft.txt REASON="explain the hand edit".'
    )
    assert files.history.read_bytes() == before


@pytest.mark.parametrize("error, message, other", [
    ("over", "Unneeded handoff: DeployDesk handed off this question, but its answer key expects no handoff.", "Missed handoff:"),
    ("missed", "Missed handoff: DeployDesk didn't hand off this question, but its answer key expects a handoff.", "Unneeded handoff:"),
])
def test_comparison_failed_handoff_shows_saved_direction(result_files, error, message, other) -> None:
    """A failed handoff check shows its saved direction once, right after the failed checks."""
    files = result_files
    files.summary["comparison"]["changed"] = {"comparison": {"before": False, "after": True, "retry": None}}
    row = {"case_id": "comparison", "question": "Question?", "answer_text": "Answer.",
           "checks": {"escalation_accuracy": False}, "escalation_error": error}
    (files.folder / "comparison-before.jsonl").write_text(json.dumps(row) + "\n")
    _record_retest(files)
    page = _client(files).get("/token/").text
    assert page.count(escape(message)) == 1
    assert f"<p>Code checks failed: escalation_accuracy.</p><p>{escape(message)}</p>" in page
    assert other not in page


@pytest.mark.parametrize("checks, fields", [
    ({"escalation_accuracy": False}, {}),
    ({"escalation_accuracy": False}, {"escalation_error": "none"}),
    ({"escalation_accuracy": False}, {"escalation_error": "unknown"}),
    ({"escalation_accuracy": False}, {"escalation_error": None}),
    ({"grounded": False}, {"escalation_error": "over"}),
    ({"escalation_accuracy": True, "grounded": False}, {"escalation_error": "missed"}),
    ({"escalation_accuracy": True}, {"escalation_error": "over"}),
])
def test_comparison_without_failed_handoff_direction_shows_no_explanation(result_files, checks, fields) -> None:
    """Only a failed handoff check with a recorded mismatch gets an explanation."""
    files = result_files
    files.summary["comparison"]["changed"] = {"comparison": {"before": False, "after": True, "retry": None}}
    row = {"case_id": "comparison", "question": "Question?", "answer_text": "Answer.", "checks": checks, **fields}
    (files.folder / "comparison-before.jsonl").write_text(json.dumps(row) + "\n")
    _record_retest(files)
    page = _client(files).get("/token/").text
    assert "Unneeded handoff:" not in page
    assert "Missed handoff:" not in page


@pytest.mark.parametrize("needed, expected", [(True, False), (False, True), (True, True), (False, False)])
def test_page_shows_saved_code_checks_without_judgment_marks(result_files, needed, expected) -> None:
    """Page 3 shows the saved code checks and no judgment line, even for a summary that saved judgments."""
    files = result_files
    files.summary["judged_handoffs"] = {"target": needed, "held": needed, "comparison": needed}
    files.summary["comparison"]["changed"] = {"comparison": {"before": False, "after": True, "retry": None}}
    row = {"case_id": "comparison", "question": "Question?", "answer_text": "Answer.",
           "needs_escalation": needed, "expects_escalation": expected, "checks": {"escalation_accuracy": False}}
    (files.folder / "comparison-before.jsonl").write_text(json.dumps(row) + "\n")
    # why: Page 3 reads no label file, so an unreadable one changes nothing.
    labels = files.root / "evals/labels"
    labels.mkdir()
    (labels / "bad.jsonl").write_text("not JSON")
    _record_retest(files)
    page = _client(files).get("/token/").text
    assert "judgment scored this handoff" not in page
    assert "The answer key says" not in page
    assert "The answer key agrees" not in page
    assert "Code checks failed: escalation_accuracy." in page


def test_summary_changed_before_start_refuses(result_files):
    """A summary changed to passed after a failed gate cannot offer acceptance."""
    files = result_files
    files.summary.update(verdict="failed", cause="make check")
    _record_retest(files)
    before = files.history.read_bytes()
    (files.folder / "summary.json").write_text(json.dumps(files.summary | {"verdict": "passed"}))
    with pytest.raises(ValueError, match="summary.json"):
        _client(files)
    assert files.history.read_bytes() == before


@pytest.mark.parametrize("missing", [False, True])
def test_evidence_changed_before_start_refuses(result_files, missing):
    """A changed or missing evidence file prevents opening the page."""
    files = result_files
    path = files.folder / "before-answers.jsonl"
    path.write_text("{}\n")
    _record_retest(files)
    before = files.history.read_bytes()
    if missing:
        path.unlink()
    else:
        path.write_text("{\"changed\": true}\n")
    with pytest.raises(ValueError, match="before-answers.jsonl"):
        _client(files)
    assert files.history.read_bytes() == before


def test_evidence_changed_after_start_shows_checked_bytes(result_files):
    """The page renders evidence as checked when the server opened."""
    files = result_files
    path = files.folder / "before-answers.jsonl"
    row = {"case_id": "target", "question": "Question?", "answer": {"text": "Checked answer"}}
    path.write_text(json.dumps(row) + "\n")
    _record_retest(files)
    client = _client(files)
    row["answer"]["text"] = "Changed answer"
    path.write_text(json.dumps(row) + "\n")
    page = client.get("/token/").text
    assert "Checked answer" in page and "Changed answer" not in page


def test_wrong_posted_summary_hash_refuses(result_files):
    """A posted hash must match the saved summary even when the file is unchanged."""
    _record_retest(result_files)
    client = _client(result_files)
    before = result_files.history.read_bytes()
    assert _choose(client, summary_sha256="0" * 64).json() == {"error": result.FILES_CHANGED}
    assert result_files.history.read_bytes() == before


def test_missing_saved_summary_hash_refuses(result_files):
    """A summary with no recorded hash cannot supply page 3's verdict."""
    _record_retest(result_files, include_summary_hash=False)
    before = result_files.history.read_bytes()
    with pytest.raises(ValueError, match="summary.json"):
        _client(result_files)
    assert result_files.history.read_bytes() == before


@pytest.fixture
def no_result_server(monkeypatch):
    """Fail if the rejection command attempts to start the review server."""
    serve = Mock(side_effect=AssertionError("The review server must not start"))
    monkeypatch.setattr(review_server, "serve", serve)
    yield serve
    serve.assert_not_called()


def _decision_bytes(files):
    """Read the three files a rejection can change."""
    return files.history.read_bytes(), (files.prompts / files.edit["file"]).read_bytes(), files.snapshots.read_bytes()


@pytest.mark.parametrize(("file", "damage"), [
    ("before-answers.jsonl", "changed"),
    ("before-answers.jsonl", "deleted"),
    ("summary.json", "deleted"),
    ("summary.json", "no saved hash"),
])
def test_reject_without_page_after_files_changed(result_files, no_result_server, capsys, caplog, file, damage):
    """A failed file check permits rejection and restores the exact earlier prompt and snapshots."""
    files = result_files
    (files.folder / "before-answers.jsonl").write_text("{}\n")
    _record_retest(files, include_summary_hash=damage != "no saved hash")
    path = files.folder / file
    if damage == "changed":
        path.write_text('{"changed": true}\n')
    elif damage == "deleted":
        path.unlink()
    with caplog.at_level(logging.INFO, logger=result.__name__):
        assert result.main(["--root", str(files.root), "--reject", "1"]) == 0
    change_id = files.edit["change_id"]
    newest = history.check_chain(files.history)[-1]
    assert newest["kind"] == "rejected" and newest["change_id"] == change_id
    assert newest["reason"] == (
        "Rejected with make loop-result REJECT=1, because the retest's files changed or went missing: "
        f"{file}. No one saw the evidence, so this says nothing about whether the prompt edit worked."
    )
    assert (files.prompts / files.edit["file"]).read_bytes() == files.before_prompt
    assert files.snapshots.read_bytes() == files.before_snapshots
    output = capsys.readouterr().out.splitlines()
    assert output == [
        f"Prompt edit rejected: {change_id}. The prompt file and the snapshots are back as they were.",
        "Saved choices: 1.",
        "git add -- prompt_loop/data/history.jsonl",
        f"git commit -m 'Reject {change_id}'",
    ]
    (logged,) = [record for record in caplog.records if record.message == "loop_result_rejected_without_page"]
    assert logged.change_id == change_id and logged.file == file


def test_reject_refuses_when_files_match(result_files, no_result_server, capsys):
    """A retest whose hashes match must be reviewed on page 3."""
    files = result_files
    _record_retest(files)
    before = _decision_bytes(files)
    assert result.main(["--root", str(files.root), "--reject", "1"]) == 1
    assert capsys.readouterr().out == (
        "The retest's files match their saved hashes, so page 3 can show them. Run make loop-result and decide there.\n"
    )
    assert _decision_bytes(files) == before
    files.recorder.assert_not_called()


def test_reject_refuses_other_values(result_files, no_result_server, capsys):
    """An invalid REJECT value cannot save a decision, even if a file is missing."""
    files = result_files
    _record_retest(files)
    (files.folder / "summary.json").unlink()
    before = _decision_bytes(files)
    assert result.main(["--root", str(files.root), "--reject", "yes"]) == 1
    assert capsys.readouterr().out == "Use REJECT=1, or leave REJECT out.\n"
    assert _decision_bytes(files) == before
    files.recorder.assert_not_called()


@pytest.mark.parametrize("decided", [False, True])
def test_reject_without_waiting_retest_refuses(result_files, no_result_server, capsys, decided):
    """The command requires a retest whose decision is still waiting."""
    files = result_files
    if decided:
        _record_retest(files)
        assert _choose(_client(files)).status_code == 200
    before = _decision_bytes(files)
    assert result.main(["--root", str(files.root), "--reject", "1"]) == 1
    assert capsys.readouterr().out == "No retest is waiting for a decision. Run make loop-next to see the next step.\n"
    assert _decision_bytes(files) == before


@pytest.mark.parametrize(("file", "damage", "message"), [
    ("before-answers.jsonl", "changed", "Retest file changed: before-answers.jsonl"),
    ("before-answers.jsonl", "deleted", "Retest file is missing or unreadable: before-answers.jsonl"),
    ("summary.json", "deleted", "Retest file is missing or unreadable: summary.json"),
    ("summary.json", "no saved hash", "Retest file has no saved hash: summary.json"),
])
def test_changed_files_message_names_reject_command(result_files, no_result_server, capsys, file, damage, message):
    """A failed startup check names the file and prints the command that can restore the prompt."""
    files = result_files
    (files.folder / "before-answers.jsonl").write_text("{}\n")
    _record_retest(files, include_summary_hash=damage != "no saved hash")
    path = files.folder / file
    if damage == "changed":
        path.write_text('{"changed": true}\n')
    elif damage == "deleted":
        path.unlink()
    before = _decision_bytes(files)
    assert result.main(["--root", str(files.root)]) == 1
    assert capsys.readouterr().out.splitlines() == [
        message,
        "Page 3 shows only evidence it has checked, so it can't open. To reject this prompt edit and put "
        "the prompt file back, run make loop-result REJECT=1.",
    ]
    assert _decision_bytes(files) == before
    files.recorder.assert_not_called()


def test_reject_restore_failure_saves_nothing(result_files, no_result_server, monkeypatch, capsys):
    """Failure during snapshot recording restores the prompt, snapshots and history bytes."""
    files = result_files
    _record_retest(files)
    (files.folder / "summary.json").unlink()
    before = _decision_bytes(files)
    error = subprocess.CalledProcessError(1, ["record-prompts"])

    def fail():
        files.snapshots.write_text("partly written")
        raise error

    monkeypatch.setattr(history, "record_snapshots", fail)
    assert result.main(["--root", str(files.root), "--reject", "1"]) == 1
    assert capsys.readouterr().out == f"The prompt file couldn't be restored, so nothing was saved: {error}\n"
    assert _decision_bytes(files) == before


@pytest.mark.parametrize("reject", ["", "1"])
def test_other_value_error_does_not_authorize_rejection(result_files, no_result_server, monkeypatch, capsys, reject):
    """A different error cannot offer rejection without page 3 or save that decision."""
    files = result_files
    _record_retest(files)
    before = _decision_bytes(files)
    monkeypatch.setattr(result, "_checked_files", Mock(side_effect=ValueError("Other error")))
    assert result.main(["--root", str(files.root), "--reject", reject]) == 1
    assert capsys.readouterr().out == "Other error\n"
    assert _decision_bytes(files) == before
    files.recorder.assert_not_called()


def test_make_loop_result_passes_reject(result_files):
    """Make passes REJECT=1 through to the rejection command for a copy of the waiting retest."""
    files = result_files
    _record_retest(files)
    (files.folder / "summary.json").unlink()
    setup = ("from prompt_loop import history, review_server\n"
             f"history.record_snapshots=lambda: Path({str(files.snapshots)!r}).write_bytes({files.before_snapshots!r})\n"
             "review_server.serve=lambda *a, **kw: sys.exit('The review server must not start')\n")
    completed = _make("loop-result", "REJECT=1", module_args=("--root", str(files.root)), setup_code=setup)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert f"Prompt edit rejected: {files.edit['change_id']}." in completed.stdout
    assert history.check_chain(files.history)[-1]["kind"] == "rejected"
    assert (files.prompts / files.edit["file"]).read_bytes() == files.before_prompt
    assert files.snapshots.read_bytes() == files.before_snapshots
