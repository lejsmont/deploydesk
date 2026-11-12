"""Check question paths from synthetic scored rows, including missing and displaced evidence.

Tests load the script by filename because its parent folder contains a hyphen. All written
results and reports stay in temporary folders.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

from deploydesk.schema import CaseResult, TraceToolCall

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "dev/demo-design/tools/paths.py"
SPEC = importlib.util.spec_from_file_location("demo_paths", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
paths = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(paths)


@pytest.fixture
def row():
    """Return the committed sample row, with a base_rank on its hit and made-up run settings."""

    sample = CaseResult.model_validate_json(
        (ROOT / "evals/results/sample-case-result.jsonl").read_text(encoding="utf-8")
    )
    step = sample.trace.retrieval_steps[0]
    step = step.model_copy(update={"hits": [step.hits[0].model_copy(update={"base_rank": 1})]})
    return sample.model_copy(update={
        "trace": sample.trace.model_copy(update={"retrieval_steps": [step]}),
        "dataset_sha256": "synthetic-question-set-hash",
        "answer_model": "synthetic-answer-model",
        "prompt_version": "synthetic-prompt-version",
    })


def _with_trace(row, **updates):
    """Return a copied sample with only the supplied trace fields changed."""

    return row.model_copy(update={"trace": row.trace.model_copy(update=updates)})


def _step(row, ranks, replaced=()):
    """Copy the sample's search, with made-up chunk ids and the given base ranks."""

    step = row.trace.retrieval_steps[0]
    return step.model_copy(update={"hits": [
        step.hits[0].model_copy(update={
            "chunk_id": f"synthetic-{rank}", "rank": index, "base_rank": rank,
            "status": "replaced" if rank in replaced else "active",
        }) for index, rank in enumerate(ranks, start=1)
    ]})


@pytest.mark.parametrize("decision", ["answered", "escalated", "abstained"])
@pytest.mark.parametrize("has_citations", [False, True])
def test_cited_answer_requires_answered_and_citation(row, decision, has_citations):
    """Only a completed answer with citations counts as a cited answer."""

    changed = _with_trace(row, final_decision=decision, escalation_reason="model_chosen")
    changed = changed.model_copy(update={"citations": row.citations if has_citations else []})
    assert ("cited_answer" in paths.question_paths(changed)["paths"]) == (
        decision == "answered" and has_citations
    ), "cited_answer requires answered and at least one citation"


@pytest.mark.parametrize("outcome", [None, "ok", "timeout"])
def test_account_lookup_uses_attempted_trace_calls(row, outcome):
    """A failed look-up counts too. The path reads trace.tool_calls, not the tool_names copy."""

    calls = [] if outcome is None else [
        TraceToolCall(name="lookup_invoice", args={}, outcome=outcome)
    ]
    changed = _with_trace(row, tool_calls=calls)
    changed = changed.model_copy(update={"tool_names": ["unused_older_name"]})
    assert ("account_lookup" in paths.question_paths(changed)["paths"]) == bool(calls), (
        "account_lookup requires an attempted trace tool call"
    )


@pytest.mark.parametrize(("decision", "reason", "expected"), [
    ("escalated", "model_chosen", True),
    ("escalated", "gate", False),
    ("answered", "model_chosen", False),
    ("abstained", "model_chosen", False),
])
def test_model_handoff_requires_model_chosen_and_handoff(row, decision, reason, expected):
    """A reason alone cannot turn a delivered answer or decline into a model handoff."""

    changed = _with_trace(row, final_decision=decision, escalation_reason=reason)
    assert ("model_handoff" in paths.question_paths(changed)["paths"]) == expected, (
        "model_handoff requires escalated and model_chosen"
    )


@pytest.mark.parametrize(("decision", "reason", "expected"), [
    ("escalated", "gate", True),
    ("escalated", "tool_timeout", True),
    ("escalated", "model_chosen", False),
    ("answered", "gate", False),
    ("abstained", "gate", False),
])
def test_code_handoff_excludes_model_chosen(row, decision, reason, expected):
    """Only a handoff with a cause other than model_chosen counts as code_handoff."""

    changed = _with_trace(row, final_decision=decision, escalation_reason=reason)
    assert ("code_handoff" in paths.question_paths(changed)["paths"]) == expected, (
        "code_handoff requires escalated and a reason other than model_chosen"
    )


@pytest.mark.parametrize("decision", ["answered", "escalated", "abstained"])
def test_decline_requires_abstained(row, decision):
    """The trace's final decision identifies a decline, even with no handoff reason."""

    changed = _with_trace(row, final_decision=decision)
    assert ("decline" in paths.question_paths(changed)["paths"]) == (decision == "abstained"), (
        "decline requires abstained"
    )


@pytest.mark.parametrize(("question", "reason", "expected"), [
    ("", "gate", False),
    (" \t\n", "gate", False),
    ("Please change my subscription.", "gate", True),
    ("Please change my subscription.", "model_chosen", False),
])
def test_ticket_request_requires_gate_and_nonblank_question(row, question, reason, expected):
    """The gate saves a ticket request only after its blank-question early return."""

    changed = _with_trace(row, final_decision="escalated", escalation_reason=reason)
    changed = changed.model_copy(update={"question": question})
    found = paths.question_paths(changed)["paths"]
    assert ("ticket_request" in found) == expected, "ticket_request requires gate and a question"
    if expected:
        assert found == ["code_handoff", "ticket_request"], (
            "a nonblank gate follows both paths, in rule order"
        )


@pytest.mark.parametrize(("ranks", "replaced", "in_window", "moved"), [
    (range(2, 10), (), [], [1]),
    (range(1, 9), (), [], []),
    (range(1, 9), (3,), ["synthetic-3"], []),
    ([1, 2, 3, 4, 5, 6, 7, 20], (20,), ["synthetic-20"], []),
    ([3, 4, 5, 6, 7, 8, 9, 10], (), [], [1, 2]),
    ([20, 21], (20, 21), ["synthetic-20", "synthetic-21"], []),
    ([], (), [], []),
])
def test_replaced_chunk_found_tracks_window_and_missing_ranks(row, ranks, replaced, in_window, moved):
    """Missing ranks stop at the last active hit; replaced hits do not imply later gaps."""

    changed = _with_trace(row, retrieval_steps=[_step(row, ranks, replaced)])
    found = paths.question_paths(changed)
    assert found["replaced_chunks"] == [{
        "step": 1, "in_window": in_window, "moved_out_base_ranks": moved,
    }], "replaced chunks must keep in-window ids and sorted missing original ranks"
    assert ("replaced_chunk_found" in found["paths"]) == bool(in_window or moved), (
        "replaced_chunk_found requires an in-window chunk or a moved-out rank"
    )


def _refused(tmp_path, capsys, data, reason, line):
    """Require one error with the source location, no counts, and no output change."""

    source = tmp_path / "results.jsonl"
    source.write_bytes(data)
    output = tmp_path / "paths.json"
    output.write_text("keep previous report\n", encoding="utf-8")
    assert paths.main([str(source), "--out", str(output)]) == 1, reason
    captured = capsys.readouterr()
    assert captured.out == ""
    location = f"{source}:{line}" if line is not None else str(source)
    assert captured.err.splitlines() == [f"{location}: {reason}."]
    assert output.read_text(encoding="utf-8") == "keep previous report\n"


@pytest.mark.parametrize("data", [b"", b" \n\t\r\n"])
def test_read_paths_refuses_empty_file(tmp_path, capsys, data):
    """Files without scored rows cannot describe a run, even when whitespace is present."""

    _refused(tmp_path, capsys, data, "empty results file", None)


@pytest.mark.parametrize("bad", [b"not json", b"{}", b"null", b"[]", b"\xff"])
def test_read_paths_refuses_invalid_scored_row(row, tmp_path, capsys, bad):
    """Malformed JSON, wrong record shapes, and invalid UTF-8 name the physical line."""

    data = row.model_dump_json().encode() + b"\n\n" + bad + b"\n"
    _refused(tmp_path, capsys, data, "not a valid scored eval row", 3)


def test_read_paths_refuses_duplicate_case_id(row, tmp_path, capsys):
    """A repeated question id cannot silently become another entry in the report."""

    data = (row.model_dump_json() + "\n\n" + row.model_dump_json() + "\n").encode()
    _refused(tmp_path, capsys, data, "duplicate case_id", 3)


@pytest.mark.parametrize("question", ["", " \t\n", None])
def test_read_paths_refuses_blank_or_missing_question(row, tmp_path, capsys, question):
    """An older row without question text cannot prove whether the gate saved a ticket request."""

    bad = row.model_copy(update={"case_id": "second", "question": question or ""}).model_dump()
    if question is None:
        bad.pop("question")
    data = (row.model_dump_json() + "\n\n" + json.dumps(bad) + "\n").encode()
    _refused(tmp_path, capsys, data, "blank question", 3)


def test_read_paths_refuses_hit_without_base_rank(row, tmp_path, capsys):
    """A missing rank in a later search must stop rather than hide a replaced chunk."""

    missing = _step(row, [None])
    bad = _with_trace(row, retrieval_steps=[row.trace.retrieval_steps[0], missing])
    bad = bad.model_copy(update={"case_id": "second"})
    data = (row.model_dump_json() + "\n\n" + bad.model_dump_json() + "\n").encode()
    _refused(tmp_path, capsys, data, "hit has no base_rank", 3)


def test_read_paths_refuses_handoff_without_reason(row, tmp_path, capsys):
    """A handoff without its cause cannot be assigned to either handoff path."""

    bad = _with_trace(row, final_decision="escalated", escalation_reason=None)
    bad = bad.model_copy(update={"case_id": "second"})
    data = (row.model_dump_json() + "\n\n" + bad.model_dump_json() + "\n").encode()
    _refused(tmp_path, capsys, data, "escalated row has no escalation_reason", 3)


@pytest.mark.parametrize("field", ["dataset_sha256", "answer_model", "prompt_version"])
def test_read_paths_refuses_different_run_field(row, tmp_path, capsys, field):
    """Every shared run setting must agree, including on later rows."""

    bad = row.model_copy(update={"case_id": "second", field: "different"})
    data = (row.model_dump_json() + "\n\n" + bad.model_dump_json() + "\n").encode()
    _refused(tmp_path, capsys, data, f"run field {field} differs between rows", 3)


def test_main_writes_ordered_json_hash_and_counts(row, tmp_path, capsys):
    """The JSON file hashes the source's exact bytes, and keeps rows, facts and paths in order."""

    first = _with_trace(row, retrieval_steps=[
        _step(row, range(2, 10)), _step(row, [4, 3, 2, 1], (4, 3)),
    ], tool_calls=[
        TraceToolCall(name="lookup_subscription", args={}, outcome="ok"),
        TraceToolCall(name="lookup_invoice", args={}, outcome="timeout"),
    ])
    first = first.model_copy(update={"citations": [
        row.citations[0].model_copy(update={"chunk_id": "second-citation"}), row.citations[0],
    ]})
    second = _with_trace(row, final_decision="escalated", escalation_reason="gate",
                         retrieval_steps=[], tool_calls=[])
    second = second.model_copy(update={"case_id": "second", "citations": []})
    source = tmp_path / "results with spaces.jsonl"
    # why: Blank lines and CRLF make a hash of rewritten JSON differ from the source hash.
    data = ("\r\n" + first.model_dump_json() + "\r\n \r\n" + second.model_dump_json() + "\r\n").encode()
    source.write_bytes(data)
    output = tmp_path / "paths.json"
    given_source = f"{tmp_path}/./{source.name}"
    assert paths.main([given_source, "--out", str(output)]) == 0
    expected = {
        "results_file": source.name,
        "results_sha256": hashlib.sha256(data).hexdigest(),
        "dataset_sha256": row.dataset_sha256,
        "answer_model": row.answer_model,
        "prompt_version": row.prompt_version,
        "questions": [{
            "case_id": first.case_id,
            "category": first.category,
            "question": first.question,
            "final_decision": "answered",
            "escalation_reason": None,
            "look_ups": ["lookup_subscription", "lookup_invoice"],
            "cited_chunk_ids": ["second-citation", row.citations[0].chunk_id],
            "replaced_chunks": [
                {"step": 1, "in_window": [], "moved_out_base_ranks": [1]},
                {"step": 2, "in_window": ["synthetic-4", "synthetic-3"], "moved_out_base_ranks": []},
            ],
            "paths": ["cited_answer", "account_lookup", "replaced_chunk_found"],
        }, {
            "case_id": "second",
            "category": second.category,
            "question": second.question,
            "final_decision": "escalated",
            "escalation_reason": "gate",
            "look_ups": [],
            "cited_chunk_ids": [],
            "replaced_chunks": [],
            "paths": ["code_handoff", "ticket_request"],
        }],
    }
    written = output.read_text(encoding="utf-8")
    assert json.loads(written)["results_sha256"] == hashlib.sha256(data).hexdigest(), (
        "results_sha256 must hash the exact source bytes"
    )
    assert written == json.dumps(expected, indent=2) + "\n", (
        "JSON must keep the specified fields, order, formatting, and search step numbers"
    )
    assert capsys.readouterr() == (
        "Questions read: 2.\nQuestions per path:\n"
        "- Cited answer: 1.\n- Account look-up: 1.\n"
        "- Handoff the answer model chose: 0.\n- Handoff code made: 1.\n"
        "- Decline: 0.\n- Ticket request: 1.\n- Replaced chunk found: 1.\n"
        f"Written: {output}.\n", "",
    )


def test_main_reports_missing_source(tmp_path, capsys):
    """A missing source returns one stderr line containing its path."""

    source = tmp_path / "missing.jsonl"
    output = tmp_path / "paths.json"
    assert paths.main([str(source), "--out", str(output)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert len(captured.err.splitlines()) == 1
    assert str(source) in captured.err
    assert "cannot read results file" in captured.err
    assert not output.exists()


def test_main_reports_output_write_error(row, tmp_path, capsys):
    """An unavailable output folder returns one stderr line and prints no success counts."""

    source = tmp_path / "results.jsonl"
    source.write_text(row.model_dump_json(), encoding="utf-8")
    output = tmp_path / "missing" / "paths.json"
    assert paths.main([str(source), "--out", str(output)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert len(captured.err.splitlines()) == 1
    assert str(output) in captured.err
    assert not output.exists()


def test_script_exits_one_for_invalid_input(tmp_path):
    """The command-line entry point returns exit code 1 and one located stderr line."""

    source = tmp_path / "bad.jsonl"
    source.write_text("{}\n", encoding="utf-8")
    output = tmp_path / "paths.json"
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(source), "--out", str(output)],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr == f"{source}:1: not a valid scored eval row.\n"
    assert not output.exists()


def test_make_target_requires_results():
    """The target prints its usage before running the script when RESULTS is absent."""

    result = subprocess.run(
        ["make", "--no-print-directory", "demo-question-paths", "RESULTS="],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert result.stdout == (
        "run: make demo-question-paths RESULTS=evals/results/<run>-live.jsonl\n"
    )


def test_make_target_passes_results_and_fixed_output(tmp_path):
    """The target passes paths with spaces to Python and names the agreed report file."""

    executable = tmp_path / "capture"
    arguments = tmp_path / "arguments.json"
    executable.write_text(
        f"#!{sys.executable}\n"
        "import json, sys\nfrom pathlib import Path\n"
        f"Path({str(arguments)!r}).write_text(json.dumps(sys.argv[1:]))\n",
        encoding="utf-8",
    )
    executable.chmod(0o755)
    source = tmp_path / "results with spaces.jsonl"
    result = subprocess.run(
        ["make", "--no-print-directory", "demo-question-paths",
         f"RESULTS={source}", f"PYTHON={executable}"],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert result.returncode == 0
    assert json.loads(arguments.read_text(encoding="utf-8")) == [
        "dev/demo-design/tools/paths.py", str(source), "--out", "dev/demo-design/question-paths.json",
    ]
