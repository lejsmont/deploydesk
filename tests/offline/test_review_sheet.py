"""Test offline human review, exact-source imports, and separation from scoring."""

from __future__ import annotations

import ast
import copy
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from deploydesk.offline import review_sheet
from deploydesk.offline.eval import load_adjudication_cases, load_cases
from deploydesk.offline.review_sheet import load_review_decisions, main, write_review_sheet
from deploydesk.schema import load_case_results

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "evals/results/sample-case-result.jsonl"


@pytest.fixture
def fixture_commit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    """Commit account files in an isolated repository and point the sheet at it."""
    def git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=tmp_path, check=True,
                              capture_output=True, text=True).stdout.strip()

    git("init", "--quiet")
    fixtures = tmp_path / "data/fixtures"
    fixtures.mkdir(parents=True)
    (fixtures / "invoices.json").write_text(json.dumps([
        {"invoice_id": "sample", "amount_due_cents": 12345, "as_of": "2020-01-01"},
    ]))
    git("add", ".")
    git("-c", "user.name=Test", "-c", "user.email=test@example.com",
        "-c", "core.hooksPath=/dev/null", "commit", "--no-gpg-sign", "--quiet",
        "-m", "Account fixtures")
    monkeypatch.setattr(review_sheet, "PROJECT_ROOT", tmp_path, raising=False)
    return git("rev-parse", "HEAD")


def _lookup_artifact(tmp_path: Path) -> Path:
    artifact = _artifact(tmp_path)
    row = json.loads(artifact.read_text().splitlines()[0])
    del row["tool_evidence"]
    artifact.write_text(json.dumps(row))
    return artifact


def test_sheet_rebuilds_committed_record_after_worktree_changes(
    tmp_path: Path, fixture_commit: str,
) -> None:
    """Read Git's account record even when today's record has a different amount."""
    artifact = _lookup_artifact(tmp_path)
    (tmp_path / "data/fixtures/invoices.json").write_text("[]")
    output = tmp_path / "rebuilt.html"
    assert main(["--results", str(artifact), "--output", str(output),
                 "--fixtures-commit", fixture_commit]) == 0
    case = _payload(output)["cases"][0]
    assert case["tool_evidence"][0]["data"] == {
        "invoice_id": "sample", "amount_due_cents": 12345, "as_of": "2020-01-01",
    }
    assert case["fixtures_commit"] == fixture_commit
    assert "Rebuilt from fixture files at commit" in output.read_text()
    assert "not saved by the run" in output.read_text()
    assert _payload(output)["artifact_sha256"] == hashlib.sha256(artifact.read_bytes()).hexdigest()


def test_sheet_without_fixtures_commit_keeps_missing_records(
    tmp_path: Path, fixture_commit: str,
) -> None:
    """The ordinary sheet keeps absent records absent, even inside a fixture repository."""
    artifact = _lookup_artifact(tmp_path)
    output = write_review_sheet(artifact, output_path=tmp_path / "ordinary.html")
    assert _payload(output)["cases"][0]["tool_evidence"] is None
    assert "Tool result values were not saved in this artifact." in output.read_text()


def test_sheet_rebuilds_successful_mixed_case_identifier(
    tmp_path: Path, fixture_commit: str,
) -> None:
    """A look-up accepts either letter case, and the page retains its original arguments."""
    artifact = _lookup_artifact(tmp_path)
    row = json.loads(artifact.read_text())
    row["trace"]["tool_calls"][0]["args"]["invoice_id"] = "SAMPLE"
    artifact.write_text(json.dumps(row))
    sheet = write_review_sheet(artifact, output_path=tmp_path / "mixed-case.html",
                               fixtures_commit=fixture_commit)
    record = _payload(sheet)["cases"][0]["tool_evidence"][0]
    assert record["data"]["invoice_id"] == "sample"
    assert record["args"] == {"invoice_id": "SAMPLE"}


@pytest.mark.parametrize("commit", ["unknown-commit", "--help"])
def test_sheet_unknown_fixtures_commit_stops_with_one_line(
    tmp_path: Path, fixture_commit: str, capsys: pytest.CaptureFixture[str], commit: str,
) -> None:
    """Refuse bad Git revisions without creating a page or printing Git's diagnostics."""
    with pytest.raises(SystemExit) as raised:
        main(["--results", str(SAMPLE), "--output", str(tmp_path / "bad.html"),
              f"--fixtures-commit={commit}"])
    assert raised.value.code == 2
    assert capsys.readouterr().err.splitlines() == [
        f"__main__.py: error: Cannot resolve fixtures commit: {commit}",
    ]
    assert not (tmp_path / "bad.html").exists()


@pytest.mark.parametrize("records,outcome", [
    ([], "not_found"),
    ([{"invoice_id": "sample", "as_of": "2020-01-01"},
      {"invoice_id": "other", "as_of": "2021-01-01"}], "stale"),
])
def test_sheet_rebuilt_outcome_disagreement_hides_record(
    tmp_path: Path, fixture_commit: str, records: list[dict[str, Any]], outcome: str,
) -> None:
    """An earlier success cannot justify showing a missing or stale account record."""
    artifact = _lookup_artifact(tmp_path)
    row = json.loads(artifact.read_text())
    row["trace"]["tool_calls"].append({
        "name": "get_subscription", "args": {"customer_id": "absent"}, "outcome": "not_found",
    })
    row["trace"]["tool_calls"].append({
        "name": "get_invoice", "args": {"invoice_id": "absent"}, "outcome": "not_found",
    })
    artifact.write_text(json.dumps(row))
    # why: Commit the disagreeing source; changing the working tree alone must have no effect.
    fixture = tmp_path / "data/fixtures/invoices.json"
    fixture.write_text(json.dumps(records))
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
                    "-c", "core.hooksPath=/dev/null", "commit", "--no-gpg-sign", "--quiet",
                    "-m", "Disagreeing fixtures"], cwd=tmp_path, check=True, capture_output=True)
    sheet = write_review_sheet(artifact, output_path=tmp_path / "mismatch.html", fixtures_commit="HEAD")
    evidence = _payload(sheet)["cases"][0]["tool_evidence"]
    assert evidence[0]["outcome"] == "ok"
    assert evidence[0]["rebuilt_outcome"] == outcome
    assert "data" not in evidence[0]
    assert evidence[1]["rebuilt_outcome"] == "unavailable"
    assert "data" not in evidence[1]
    assert evidence[2] == {"name": "get_invoice", "args": {"invoice_id": "absent"},
                           "outcome": "not_found"}
    assert "Rebuilt outcome differs from saved outcome" in sheet.read_text()


def test_sheet_saved_records_take_precedence(
    tmp_path: Path, fixture_commit: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A row with saved records never replaces them with records from Git."""
    artifact = _artifact(tmp_path)
    monkeypatch.setattr(review_sheet, "resolve_tool_evidence",
                        lambda *args, **kwargs: pytest.fail("Saved records were rebuilt"))
    monkeypatch.setattr(review_sheet, "READ_ONLY_TOOLS", {})
    sheet = write_review_sheet(artifact, output_path=tmp_path / "saved.html",
                               fixtures_commit=fixture_commit)
    case = _payload(sheet)["cases"][0]
    assert case["tool_evidence"][0]["data"] == {"amount_due_cents": 12345}
    assert "fixtures_commit" not in case


def test_sheet_commit_without_fixtures_refuses(
    tmp_path: Path, fixture_commit: str, capsys: pytest.CaptureFixture[str],
) -> None:
    """A commit without account files cannot silently borrow the working tree's files."""
    empty_tree = subprocess.run(["git", "hash-object", "-t", "tree", "--stdin", "-w"],
                                cwd=tmp_path, input="", text=True, check=True,
                                capture_output=True).stdout.strip()
    commit = subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
                             "commit-tree", empty_tree, "-m", "No fixtures"],
                            cwd=tmp_path, text=True, check=True, capture_output=True).stdout.strip()
    with pytest.raises(SystemExit):
        main(["--results", str(SAMPLE), "--output", str(tmp_path / "missing.html"),
              "--fixtures-commit", commit])
    assert capsys.readouterr().err.splitlines() == [
        f"__main__.py: error: No data/fixtures/ at commit: {commit}",
    ]
    assert not (tmp_path / "missing.html").exists()


def test_review_sheet_old_retrieved_ids_show_missing_text(tmp_path: Path) -> None:
    """Keep older retrieved identifiers visible without copying current policy text."""

    row = json.loads(SAMPLE.read_text())
    row["trace"]["retrieval_steps"] = []
    source = tmp_path / "old.jsonl"
    source.write_text(json.dumps(row))
    sheet = write_review_sheet(source, output_path=tmp_path / "review.html")
    chunks = _payload(sheet)["cases"][0]["chunks"]
    assert [chunk["chunk_id"] for chunk in chunks] == row["trace"]["retrieved_chunk_ids"]
    assert all(chunk["text"] is None for chunk in chunks)
    assert chunks[0]["cited"] is True


def test_review_sheet_invalid_answer_artifact_refuses(tmp_path: Path) -> None:
    """Name a source artifact whose row cannot supply the required answer fields."""

    source = tmp_path / "invalid.jsonl"
    source.write_text(json.dumps({"case_id": "case"}))
    with pytest.raises(ValueError) as raised:
        write_review_sheet(source, output_path=tmp_path / "review.html")
    assert str(raised.value) == f"invalid review artifact: {source}"
    assert not (tmp_path / "review.html").exists()


def test_review_sheet_invalid_judge_artifact_refuses(tmp_path: Path) -> None:
    """Name a judge artifact that cannot supply a valid verdict row."""

    source = _artifact(tmp_path)
    judge = tmp_path / "invalid-judge.jsonl"
    judge.write_text(json.dumps({"case_id": "case"}))
    with pytest.raises(ValueError) as raised:
        write_review_sheet(source, judge_path=judge, output_path=tmp_path / "review.html")
    assert str(raised.value) == f"invalid judge artifact: {judge}"
    assert not (tmp_path / "review.html").exists()


def _artifact(tmp_path: Path) -> Path:
    row = json.loads(SAMPLE.read_text())
    row["question"] = 'Question <img src="https://invalid.example/image" onerror="window.pwned=true">'
    row["answer_text"] = 'Answer </script><script>window.pwned=true</script> & "quoted"'
    row["trace"]["retrieval_steps"][0]["hits"][0]["text"] = "Full cited policy\n" + "Evidence. " * 500
    other = dict(row["trace"]["retrieval_steps"][0]["hits"][0], chunk_id="other::chunk-0", text="Uncited policy")
    row["trace"]["retrieval_steps"][0]["hits"].append(other)
    row["trace"]["tool_calls"] = [{"name": "get_invoice", "args": {"invoice_id": "sample"}, "outcome": "ok"}]
    row["tool_evidence"] = [{"name": "get_invoice", "args": {"invoice_id": "sample"}, "outcome": "ok", "data": {"amount_due_cents": 12345}}]
    row["trace"]["reviews"] = [{
        "verdict": "revise", "reason": "Stored critique",
        "reviewed_draft": {
            "text": "Initial answerer draft", "citations": row["citations"],
            "confidence": row["answer_confidence"], "needs_escalation": row["needs_escalation"],
        },
        "revision_requested": True, "cited_chunk_ids": [],
        "usage": {"input_tokens": 11, "output_tokens": 7},
    }, {
        "verdict": "accept", "reason": "Revision is supported",
        "reviewed_draft": {
            "text": row["answer_text"], "citations": row["citations"],
            "confidence": row["answer_confidence"], "needs_escalation": row["needs_escalation"],
        },
        "revision_requested": False, "cited_chunk_ids": [],
        "usage": {"input_tokens": 10, "output_tokens": 5},
    }]
    fresh_trace = copy.deepcopy(row["trace"])
    fresh_trace["reviews"] = []
    fresh = {"case_id": "fresh", "question": "Fresh question", "defect_class": "false_premise",
             "runner": "product_live", "answer": {"text": "Fresh answer", "confidence": .9,
             "needs_escalation": False, "citations": row["citations"]}, "trace": fresh_trace,
             "tool_evidence": row["tool_evidence"]}
    path = tmp_path / "answers.jsonl"
    path.write_text(json.dumps(row) + "\n" + json.dumps(fresh) + "\n")
    return path


def _decision(path: Path) -> dict[str, Any]:
    return {"case_id": "sample-renewal-refund", "artifact_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "claims_supported": "supported", "escalation_necessary": "necessary",
            "initial_claims_supported": "unsupported", "reviewer_effect": "helped",
            "note": "  note\nwith quotes \" & < >  "}


def _keyed_artifact(tmp_path: Path) -> Path:
    """Make one reviewed and one unreviewed answer, each with a saved answer key."""
    path = _artifact(tmp_path)
    reviewed = json.loads(path.read_text().splitlines()[0])
    reviewed["expects_escalation"] = False
    unreviewed = copy.deepcopy(reviewed)
    unreviewed["case_id"] = "unreviewed"
    unreviewed["expects_escalation"] = True
    unreviewed["trace"]["reviews"] = []
    path.write_text(json.dumps(reviewed) + "\n" + json.dumps(unreviewed) + "\n")
    return path


@pytest.mark.parametrize("kind", ["question-only", "mixed", "missing", "null", "string"])
def test_claims_only_refuses_rows_without_answer_keys(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], kind: str,
) -> None:
    """A missing handoff answer key must keep the person's handoff question available."""
    path = _artifact(tmp_path)
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    if kind == "question-only":
        rows = rows[1:]
    elif kind != "mixed":
        rows = rows[:1]
        rows[0].pop("expects_escalation")
        if kind != "missing":
            rows[0]["expects_escalation"] = None if kind == "null" else "false"
    path.write_text("\n".join(json.dumps(row) for row in rows))
    with pytest.raises(SystemExit) as raised:
        main(["--results", str(path), "--output", str(tmp_path / "refused.html"), "--claims-only"])
    assert raised.value.code == 2
    assert capsys.readouterr().err.splitlines() == [
        "__main__.py: error: --claims-only requires expects_escalation answer keys in every row.",
    ]
    assert not (tmp_path / "refused.html").exists()


def test_claims_only_keeps_source_hash_and_imports_null_handoff(tmp_path: Path) -> None:
    """Switching the page's questions must not change the source identity or decisions format."""
    artifact = _keyed_artifact(tmp_path)
    decision = _decision(artifact) | {"escalation_necessary": None}
    decisions = tmp_path / "claims-decisions.jsonl"
    decisions.write_text(json.dumps(decision))
    output = tmp_path / "claims.html"
    assert main(["--results", str(artifact), "--output", str(output),
                 "--claims-only", "--decisions", str(decisions)]) == 0
    payload = _payload(output)
    assert payload["claims_only"] is True
    assert payload["artifact_sha256"] == decision["artifact_sha256"]
    assert payload["decisions"] == [decision]


def _payload(path: Path) -> dict[str, Any]:
    text = path.read_text()
    return json.loads(text.split('<script id="review-data" type="application/json">')[1].split('</script>')[0])


def test_sheet_preserves_all_saved_chunks_tools_and_optional_reviews(tmp_path: Path) -> None:
    """Show both answers and reviewer calls without repeating drafts inside the calls."""
    artifact = _artifact(tmp_path)
    sheet = write_review_sheet(artifact, output_path=tmp_path / "sheet.html")
    case = _payload(sheet)["cases"][0]
    assert len(case["chunks"]) == 2
    assert case["chunks"][0]["text"].endswith("Evidence. " * 500)
    assert [hit["cited"] for hit in case["chunks"]] == [True, False]
    assert case["tool_evidence"][0]["data"] == {"amount_due_cents": 12345}
    assert case["initial_answer"]["text"] == "Initial answerer draft"
    assert case["initial_equals_final"] is False
    assert [call["verdict"] for call in case["review_calls"]] == ["revise", "accept"]
    assert all("reviewed_draft" not in call for call in case["review_calls"])
    assert case["answer"]["text"] == json.loads(artifact.read_text().splitlines()[0])["answer_text"]
    assert _payload(sheet)["cases"][1]["initial_answer"] is None
    assert '<script>window.pwned' not in sheet.read_text()


def test_old_sheet_reports_missing_text_without_reading_current_corpus(tmp_path: Path) -> None:
    """An old saved id cannot supply the exact text the answerer saw."""
    path = write_review_sheet(SAMPLE, output_path=tmp_path / "old.html")
    assert _payload(path)["cases"][0]["chunks"][0]["text"] is None
    assert _payload(path)["cases"][0]["tool_evidence"] is None


def test_sheet_missing_tool_values_do_not_read_later_fixtures(tmp_path: Path) -> None:
    """Changing today's fixtures cannot change the evidence bound to the source hash."""
    artifact = _artifact(tmp_path)
    rows = [json.loads(line) for line in artifact.read_text().splitlines()]
    del rows[0]["tool_evidence"]
    artifact.write_text(json.dumps(rows[0]))
    (tmp_path / "invoices.json").write_text(json.dumps([{"invoice_id": "sample", "amount_due_cents": 555}]))
    sheet = write_review_sheet(artifact, output_path=tmp_path / "sheet.html")
    case = _payload(sheet)["cases"][0]
    assert case["tool_evidence"] is None
    (tmp_path / "invoices.json").write_text(json.dumps([{"invoice_id": "sample", "amount_due_cents": 999}]))
    other = write_review_sheet(artifact, output_path=tmp_path / "other.html")
    assert _payload(other) == _payload(sheet)


def test_decision_fields_round_trip_and_hash_changes_reject_replay(tmp_path: Path) -> None:
    """Changing even whitespace in a source file must reject its earlier decisions."""
    artifact = _artifact(tmp_path)
    row = _decision(artifact)
    decisions = tmp_path / "decisions.jsonl"
    decisions.write_text(json.dumps(row) + "\n")
    sheet = write_review_sheet(artifact, output_path=tmp_path / "sheet.html", decisions_path=decisions)
    assert _payload(sheet)["decisions"] == [row]
    artifact.write_bytes(artifact.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        write_review_sheet(artifact, output_path=tmp_path / "changed.html", decisions_path=decisions)
    assert not (tmp_path / "changed.html").exists()


def test_earlier_decision_can_prefill_only_handoff_necessity(tmp_path: Path) -> None:
    """Reuse a question judgment without claiming it applies to newly generated answer text."""
    artifact = _artifact(tmp_path)
    row = _decision(artifact)
    row["claims_supported"] = None
    row["initial_claims_supported"] = None
    row["reviewer_effect"] = None
    decisions = tmp_path / "handoff-prefill.jsonl"
    decisions.write_text(json.dumps(row) + "\n")
    sheet = write_review_sheet(artifact, output_path=tmp_path / "sheet.html", decisions_path=decisions)
    saved = _payload(sheet)["decisions"][0]
    assert saved["claims_supported"] is None
    assert saved["initial_claims_supported"] is None
    assert saved["reviewer_effect"] is None
    assert saved["escalation_necessary"] == "necessary"


@pytest.mark.parametrize("change", [
    {"case_id": "unknown"}, {"claims_supported": ""}, {"escalation_necessary": True},
    {"initial_claims_supported": "wrong"}, {"reviewer_effect": "good"},
    {"artifact_sha256": "bad"}, {"note": None}, {"passed": True},
])
def test_decisions_reject_invalid_ids_judgments_and_extra_fields(tmp_path: Path, change: dict[str, Any]) -> None:
    """Reject malformed decisions rather than carrying them into a generated sheet."""
    artifact = _artifact(tmp_path)
    row = _decision(artifact) | change
    path = tmp_path / "decisions.jsonl"
    path.write_text(json.dumps(row))
    with pytest.raises(ValueError):
        load_review_decisions(path, artifact_sha256=_decision(artifact)["artifact_sha256"], case_ids={"sample-renewal-refund"})


@pytest.mark.parametrize("content", ["{", "[]", "null", "duplicate"])
def test_decisions_reject_bad_json_shapes_and_duplicates(tmp_path: Path, content: str) -> None:
    """A repeated case must not silently replace an earlier judgment."""
    artifact = _artifact(tmp_path)
    row = _decision(artifact)
    path = tmp_path / "decisions.jsonl"
    path.write_text((json.dumps(row) + "\n") * 2 if content == "duplicate" else content)
    with pytest.raises(ValueError):
        load_review_decisions(path, artifact_sha256=row["artifact_sha256"], case_ids={row["case_id"]})


@pytest.mark.parametrize("content", ["", "{", "[]", "duplicate", "missing-question"])
def test_sheet_rejects_invalid_artifacts_before_creating_output(tmp_path: Path, content: str) -> None:
    """Stop ambiguous or unreadable review input before creating a sheet."""
    path = tmp_path / "bad.jsonl"
    row = json.loads(SAMPLE.read_text())
    if content == "duplicate":
        content = (json.dumps(row) + "\n") * 2
    elif content == "missing-question":
        del row["question"]
        content = json.dumps(row)
    path.write_text(content)
    with pytest.raises(ValueError):
        write_review_sheet(path, output_path=tmp_path / "sheet.html")
    assert not (tmp_path / "sheet.html").exists()


def test_sheet_joins_stored_judge_reason_and_rejects_wrong_runner(tmp_path: Path) -> None:
    """Keep stored reasoning intact and refuse judge records for another answer path."""
    judge = {"case_id": "sample-renewal-refund", "source_runner": "product_mock",
             "status": "completed", "checks": {}, "reason": "Stored reason\nverbatim"}
    path = tmp_path / "judge.jsonl"
    path.write_text(json.dumps(judge))
    sheet = write_review_sheet(SAMPLE, output_path=tmp_path / "sheet.html", judge_path=path)
    assert _payload(sheet)["cases"][0]["judge"]["reason"] == judge["reason"]
    for change in [{"source_runner": "other"}, {"case_id": "absent"}]:
        path.write_text(json.dumps(judge | change))
        with pytest.raises(ValueError, match="does not match"):
            write_review_sheet(SAMPLE, output_path=tmp_path / "bad.html", judge_path=path)
    path.write_text((json.dumps(judge) + "\n") * 2)
    with pytest.raises(ValueError, match="does not match"):
        write_review_sheet(SAMPLE, output_path=tmp_path / "bad.html", judge_path=path)


@pytest.mark.parametrize("verified", [False, True])
def test_sheet_failure_markers_require_answers_hash(tmp_path: Path, verified: bool) -> None:
    """Older judge handoff comparisons describe the answer key, so they get no failure marker."""
    row = {"case_id": "sample-renewal-refund", "source_runner": "product_mock",
           "status": "completed", "checks": {}, "reason": "Saved verdict",
           "escalation_direction": "over"}
    if verified:
        row["artifact_sha256"] = hashlib.sha256(SAMPLE.read_bytes()).hexdigest()
    path = tmp_path / "judge.jsonl"
    path.write_text(json.dumps(row))
    sheet = write_review_sheet(SAMPLE, output_path=tmp_path / "sheet.html", judge_path=path)
    case = _payload(sheet)["cases"][0]
    assert case.get("judge_failure_kinds") == (["unneeded handoff"] if verified else None)


def test_sheet_command_preserves_existing_files(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Generating a sheet cannot overwrite evidence or an earlier sheet."""
    path = tmp_path / "sheet.html"
    assert main(["--results", str(SAMPLE), "--output", str(path)]) == 0
    assert str(path) in capsys.readouterr().out
    before = path.read_bytes()
    with pytest.raises(SystemExit):
        main(["--results", str(SAMPLE), "--output", str(path)])
    assert path.read_bytes() == before
    original = SAMPLE.read_bytes()
    with pytest.raises(SystemExit):
        main(["--results", str(SAMPLE), "--output", str(SAMPLE)])
    assert SAMPLE.read_bytes() == original


def test_no_scoring_path_imports_sheet_or_accepts_decisions(tmp_path: Path) -> None:
    """The new human judgments are not labels for any existing scorer."""
    artifact = _artifact(tmp_path)
    decisions = tmp_path / "human-review.jsonl"
    decisions.write_text(json.dumps(_decision(artifact)))
    for loader in (load_cases, load_adjudication_cases, load_case_results):
        with pytest.raises(ValueError):
            loader(decisions)
    for package in ("src/deploydesk", "improvement_loop", "prompt_loop"):
        source = ROOT / package
        for path in source.rglob("*.py"):
            if path.name == "review_sheet.py" or "tests" in path.relative_to(source).parts:
                continue
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.ImportFrom):
                    assert "review_sheet" not in (node.module or ""), path
                elif isinstance(node, ast.Import):
                    assert all("review_sheet" not in alias.name for alias in node.names), path


def test_generated_sheets_and_artifacts_are_ignored_but_human_decisions_are_not() -> None:
    """Keep only real human judgments eligible for staging, outside saved-run artifacts."""
    result = subprocess.run(["git", "check-ignore", "evals/results/review-sheet.html",
                             "evals/results/new-run.jsonl", "evals/adjudications/review-decisions.jsonl"],
                            cwd=ROOT, capture_output=True, text=True, check=False)
    assert result.returncode == 0
    assert result.stdout.splitlines() == ["evals/results/review-sheet.html", "evals/results/new-run.jsonl"]


def test_browser_opens_real_artifact_offline_and_round_trips_decisions(
    tmp_path: Path, fixture_commit: str,
) -> None:
    """Exercise disk loading, three panes, keyboard navigation, and a real JSONL download."""
    assert (ROOT / "dev/skills/mermaid-c4/node_modules/puppeteer").is_dir(), (
        "run: npm ci --prefix dev/skills/mermaid-c4"
    )
    sample_sheet = write_review_sheet(SAMPLE, output_path=tmp_path / "sample.html")
    artifact = _artifact(tmp_path)
    sheet = write_review_sheet(artifact, output_path=tmp_path / "sheet.html")
    lookup_dir = tmp_path / "lookup"
    lookup_dir.mkdir()
    lookup = _lookup_artifact(lookup_dir)
    rebuilt = write_review_sheet(lookup, output_path=tmp_path / "rebuilt.html",
                                 fixtures_commit=fixture_commit)
    ordinary = write_review_sheet(lookup, output_path=tmp_path / "ordinary.html")
    row = json.loads(lookup.read_text())
    row["trace"]["tool_calls"][0]["outcome"] = "not_found"
    lookup.write_text(json.dumps(row))
    mismatch = write_review_sheet(lookup, output_path=tmp_path / "mismatch.html",
                                  fixtures_commit=fixture_commit)
    claims_dir = tmp_path / "claims"
    claims_dir.mkdir()
    keyed = _keyed_artifact(claims_dir)
    claims = write_review_sheet(keyed, output_path=tmp_path / "claims.html", claims_only=True)
    keyed_default = write_review_sheet(keyed, output_path=tmp_path / "keyed-default.html")
    identical_rows = [json.loads(line) for line in keyed.read_text().splitlines()]
    identical_rows[0]["trace"]["reviews"][0]["reviewed_draft"] = copy.deepcopy(
        identical_rows[0]["trace"]["reviews"][-1]["reviewed_draft"],
    )
    identical = claims_dir / "identical.jsonl"
    identical.write_text("\n".join(json.dumps(row) for row in identical_rows))
    identical_sheet = write_review_sheet(identical, output_path=tmp_path / "identical.html",
                                         claims_only=True)
    result = subprocess.run(["node", str(ROOT / "tests/review_sheet_browser.mjs"),
                             str(sample_sheet), str(sheet), str(tmp_path),
                             str(rebuilt), str(ordinary), str(mismatch), fixture_commit,
                             str(claims), str(keyed_default), str(identical_sheet)],
                            cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    downloaded = list(tmp_path.glob("review-decisions-*.jsonl"))
    assert len(downloaded) == 1
    rows = load_review_decisions(downloaded[0], artifact_sha256=_decision(artifact)["artifact_sha256"],
                                 case_ids={"sample-renewal-refund", "fresh"})
    assert len(rows) == 1
    assert rows[0].initial_claims_supported == "unsupported"
    assert rows[0].claims_supported == "supported"
    assert rows[0].escalation_necessary == "necessary"
    assert rows[0].reviewer_effect == "helped"
    assert rows[0].note == '  Browser note\n"quoted" & < >  '


def test_browser_missing_install_reports_setup_before_launch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A missing Puppeteer install must give setup instructions without launching Node."""
    monkeypatch.setattr(f"{__name__}.ROOT", tmp_path)
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: pytest.fail("Node launched"))
    with pytest.raises(AssertionError, match="run: npm ci --prefix dev/skills/mermaid-c4"):
        test_browser_opens_real_artifact_offline_and_round_trips_decisions(tmp_path, "unused")


@pytest.mark.parametrize("package", ["improvement_loop", "prompt_loop"])
def test_import_scan_reports_loop_subpackage_import(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, package: str,
) -> None:
    """Loop subpackages must not escape the check that scorers avoid the sheet reader."""
    monkeypatch.setattr(f"{__name__}.ROOT", tmp_path)
    statement = "from deploydesk.offline.review_sheet import load_review_decisions\n"
    test_module = tmp_path / package / "tests" / "nested" / "scorer.py"
    test_module.parent.mkdir(parents=True)
    test_module.write_text(statement)
    test_no_scoring_path_imports_sheet_or_accepts_decisions(tmp_path)
    module = tmp_path / package / "nested" / "scorer.py"
    module.parent.mkdir(parents=True)
    module.write_text(statement)
    with pytest.raises(AssertionError, match="scorer.py"):
        test_no_scoring_path_imports_sheet_or_accepts_decisions(tmp_path)
