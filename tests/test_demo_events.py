"""Tests for the script that turns a scored eval row into step events, with no model calls.

Each row starts from `evals/results/sample-case-result.jsonl`, a committed scored eval row.
The account records sit in a temporary Git repository, whose working file changes after the
commit. So a test can tell a record from the commit from one in today's files.
"""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import subprocess
import tomllib
from pathlib import Path

import pytest

from deploydesk.offline import review_sheet
from deploydesk.schema import CaseResult

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "dev/demo-design"
SPEC = importlib.util.spec_from_file_location("demo_events", DESIGN / "tools/to_events.py")
assert SPEC is not None and SPEC.loader is not None
events = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(events)
BOARD = tomllib.loads((DESIGN / "storyboard.toml").read_text())
FORMAT = tomllib.loads((DESIGN / "step-events.toml").read_text())


@pytest.fixture
def row():
    """Return the sample row, with one draft call and its token counts recorded."""
    raw = json.loads((ROOT / "evals/results/sample-case-result.jsonl").read_text())
    raw["trace"]["model_calls"] = {
        "draft": {"application_calls": 1, "input_tokens": 23, "output_tokens": 7},
        "repair": {}, "review": {},
    }
    return CaseResult.model_validate(raw)


@pytest.fixture
def commit(tmp_path, monkeypatch):
    """Return a commit that holds two subscription records, then empty the working file.

    The review sheet's Git calls run in that repository.
    """
    repo = tmp_path / "repo"
    fixtures = repo / "data/fixtures"
    fixtures.mkdir(parents=True)
    (fixtures / "subscriptions.json").write_text(json.dumps([
        {"customer_id": "first", "plan": "Growth", "as_of": "2026-01-01"},
        {"customer_id": "second", "plan": "Scale", "as_of": "2026-01-01"},
    ]))
    def git(*args):
        return subprocess.run(["git", *args], cwd=repo, check=True,
                              capture_output=True, text=True).stdout.strip()
    git("init", "--quiet")
    git("add", ".")
    git("-c", "user.name=Test", "-c", "user.email=test@example.com",
        "-c", "core.hooksPath=/dev/null", "commit", "--no-gpg-sign", "--quiet",
        "-m", "Playback account fixtures")
    sha = git("rev-parse", "HEAD")
    (fixtures / "subscriptions.json").write_text("[]")
    monkeypatch.setattr(review_sheet, "PROJECT_ROOT", repo)
    return sha


def _change(row, **updates):
    raw = row.model_dump(mode="json")
    raw["trace"].update(updates)
    return CaseResult.model_validate(raw)


def _lookup(row, identifiers=("first",)):
    return _change(row, tool_calls=[
        {"name": "get_subscription", "args": {"customer_id": identifier}, "outcome": "ok"}
        for identifier in identifiers
    ], iteration_causes=["planner_fetch"] * (len(identifiers) + 1))


def _early(row, reason):
    raw = row.model_dump(mode="json")
    raw["needs_escalation"] = True
    raw["trace"].update(escalation_reason=reason, final_decision="escalated",
                        retrieval_steps=[], iteration_causes=[], validation_verdicts=[],
                        model_calls={"draft": {}, "repair": {}, "review": {}})
    return CaseResult.model_validate(raw)


def _arrows(report):
    return [item["arrow"] for item in report["events"] if item["event"] == "arrow_taken"]


@pytest.mark.parametrize("route,example,expected", [
    ("lookup", "cited-answer-with-look-up", ["read-plan", "plan-account", "account-plan",
     "plan-search", "search-plan", "plan-draft", "draft-check", "check-review", "review-answer"]),
    ("answer", None, ["read-plan", "plan-search", "search-plan", "plan-draft", "draft-check",
                      "check-review", "review-answer"]),
    ("model_handoff", "handoff-the-model-chose", ["read-plan", "plan-search", "search-plan",
     "plan-draft", "draft-check", "check-review", "review-answer"]),
    ("ticket", "ticket-request", ["read-ticket"]),
    ("tool_it_lacks", None, ["read-handoff"]),
])
def test_routes_follow_expected_and_storyboard_arrows(row, commit, route, example, expected):
    """Each route the script rebuilds takes its arrows in run order.

    Where the storyboard walks that route as an example, the arrows match the example's.
    """
    if route == "lookup":
        row = _lookup(row)
    elif route == "model_handoff":
        row = _change(row, escalation_reason="model_chosen", final_decision="escalated",
                      validation_verdicts=[]).model_copy(update={"needs_escalation": True})
    elif route in {"ticket", "tool_it_lacks"}:
        row = _early(row, "gate" if route == "ticket" else "off_allowlist_tool_solicitation")
    arrows = _arrows(events.build_events(row, commit))
    assert arrows == expected, "route arrows differ from the expected run order"
    if example:
        assert arrows == next(item["arrows"] for item in BOARD["example"]
                              if item["id"] == example), "route differs from its storyboard example"


def test_second_search_stops(row, commit):
    """A row with a second search stops: each route the script rebuilds has at most one."""
    row = _change(row, retrieval_steps=row.trace.retrieval_steps * 2)
    with pytest.raises(ValueError, match="second search"):
        events.build_events(row, commit)


def test_other_iteration_cause_stops(row, commit):
    """A cause other than planner_fetch, such as a rejected draft, stops the script."""
    with pytest.raises(ValueError, match="iteration cause other than planner_fetch"):
        events.build_events(_change(row, iteration_causes=["validator_rejection"]), commit)


def test_repair_call_stops(row, commit):
    """A repair call stops: the row saves only the final answer, not the draft it replaced."""
    calls = row.model_dump()["trace"]["model_calls"]
    calls["repair"]["application_calls"] = 1
    with pytest.raises(ValueError, match="repair call"):
        events.build_events(_change(row, model_calls=calls), commit)


@pytest.mark.parametrize("signal", ["reviews", "call", "failure", "skipped"])
def test_answer_review_stops(row, commit, signal):
    """Each sign that answer review was on stops the script, which shows the review skipped.

    The signs: a saved review, a review call, a review failure, or review_skipped set.
    """
    raw = row.model_dump(mode="json")
    if signal == "reviews":
        raw["trace"]["reviews"] = [{
            "verdict": "accept", "reason": "Supported", "revision_requested": False,
            "reviewed_draft": {"text": row.answer_text, "citations": raw["citations"],
                               "confidence": .9, "needs_escalation": False},
            "cited_chunk_ids": [], "usage": {"input_tokens": 2, "output_tokens": 1},
        }]
    elif signal == "call":
        raw["trace"]["model_calls"]["review"]["application_calls"] = 1
    elif signal == "failure":
        raw["trace"]["review_failure_reason"] = "timeout"
    else:
        raw["trace"]["review_skipped"] = True
    with pytest.raises(ValueError, match="answer review or a review failure"):
        events.build_events(CaseResult.model_validate(raw), commit)


def test_failed_lookup_stops(row, commit):
    """A failed look-up stops: its route, from the account step to the check, isn't rebuilt."""
    row = _change(_lookup(row), tool_calls=[{
        "name": "get_subscription", "args": {"customer_id": "first"}, "outcome": "timeout",
    }])
    with pytest.raises(ValueError, match="outcome isn't ok"):
        events.build_events(row, commit)


def test_deficiency_stops(row, commit):
    """A deficiency stops the script: it makes the run a decline, which isn't rebuilt."""
    with pytest.raises(ValueError, match="a deficiency"):
        events.build_events(_change(row, deficiency={"kind": "missing_evidence",
                                                     "detail": "No policy found"}), commit)


def test_other_handoff_reason_stops(row, commit):
    """A handoff reason that the script doesn't rebuild stops it, and the error names it."""
    with pytest.raises(ValueError, match="another handoff reason .encoded_state_changing_payload"):
        events.build_events(_change(row, escalation_reason="encoded_state_changing_payload"), commit)


def test_blank_question_stops(row, commit):
    """A blank question stops: DeployDesk's first step saves no ticket request for one."""
    with pytest.raises(ValueError, match="blank question"):
        events.build_events(row.model_copy(update={"question": " \n"}), commit)


@pytest.mark.parametrize("counts", [None, {"draft": {}}])
def test_missing_call_counts_stops(row, commit, counts):
    """Missing model call counts stop: without them, a repair or review call can't be ruled out."""
    with pytest.raises(ValueError, match="missing model call counts"):
        events.build_events(_change(row, model_calls=counts), commit)


def test_work_after_early_handoff_stops(row, commit):
    """A row that hands off at the first step but also has a search stops."""
    row = _change(_early(row, "gate"), retrieval_steps=row.trace.retrieval_steps)
    with pytest.raises(ValueError, match="work after an early handoff"):
        events.build_events(row, commit)


@pytest.mark.parametrize("field,value", [
    ("retrieval_steps", []), ("validation_verdicts", ["validator_rejection"]),
    ("final_decision", "abstained"), ("iteration_causes", []),
    ("model_calls", {"draft": {"application_calls": 2}, "repair": {}, "review": {}}),
])
def test_other_draft_route_stops(row, commit, field, value):
    """Other draft and check routes stop, rather than being guessed.

    The cases: no search, a rejected draft, a decline, no causes, and two drafts.
    """
    with pytest.raises(ValueError, match="search, draft, check or final decision differs"):
        events.build_events(_change(row, **{field: value}), commit)


@pytest.mark.parametrize("fault,expected", [
    ("step", "Unknown storyboard step: search"),
    ("arrow", "Unknown storyboard arrow or path: read-plan"),
    ("handoff-arrow", "Unknown storyboard arrow or path: read-handoff"),
    ("endpoints", "Storyboard arrow read-plan does not join read to plan"),
])
def test_storyboard_errors_stop(row, commit, fault, expected):
    """A storyboard that lacks a step, an arrow or a path stops the script.

    So does an arrow that joins two other steps.
    """
    board = copy.deepcopy(BOARD)
    if fault == "step":
        board["step"] = [item for item in board["step"] if item["id"] != "search"]
    elif fault in {"arrow", "handoff-arrow"}:
        key, name = ("arrow", "read-plan") if fault == "arrow" else ("arrow", "read-handoff")
        board[key] = [item for item in board[key] if item["id"] != name]
        if fault == "handoff-arrow":
            row = _early(row, "off_allowlist_tool_solicitation")
    else:
        next(item for item in board["arrow"] if item["id"] == "read-plan")["to"] = "draft"
    with pytest.raises(ValueError, match=expected):
        events.build_events(row, commit, storyboard=board)


def test_rebuilt_outcome_disagreement_stops(row, commit):
    """A look-up saved as ok stops the script when the commit has no record for it."""
    with pytest.raises(ValueError, match="Rebuilt look-up outcome differs"):
        events.build_events(_lookup(row, ("missing",)), commit)


def test_rebuild_uses_git_and_each_lookup_pass(row, commit):
    """Two look-ups keep their order, and each shows its own record from the commit.

    The records come from the commit, not from the working file, which is empty by then.
    """
    report = events.build_events(_lookup(row, ("first", "second")), commit[:12])
    finished = [item for item in report["events"]
                if item.get("step") == "account" and item["event"] == "step_finished"]
    assert [item["pass"] for item in finished] == [1, 2], "account passes must count each look-up"
    assert [item["result"]["tool_evidence"][0]["data"]["plan"] for item in finished] == [
        "Growth", "Scale",
    ], "each account step must use its own committed record"
    assert [item["result"]["trace"]["tool_calls"][0]["args"]["customer_id"]
            for item in finished] == ["first", "second"]
    assert report["fixtures_commit"] == commit, "source commit must be the full hash"
    carried = [item["carries"]["tool_evidence"][0]["data"]["plan"]
               for item in report["events"] if item.get("arrow") == "account-plan"]
    assert carried == ["Growth", "Scale"], "outgoing arrows must carry the completed look-up"


@pytest.mark.parametrize("causes", [
    ["planner_fetch", "planner_fetch", "planner_fetch"],
    ["planner_fetch", "validator_rejection", "review_evidence_request"],
])
def test_plan_results_choose_next_step_and_one_action_cause(row, commit, monkeypatch, causes):
    """Each plan pass shows the step it chose and that action's cause.

    The last pass chooses the draft, and shows no cause.
    """
    row = _lookup(row, ("first", "second"))
    route = events._route(row)
    # why: every route the script rebuilds has only planner_fetch causes, so an indexing
    # mistake wouldn't show. This test fixes the route and gives three different causes.
    # test_other_iteration_cause_stops checks that the script stops on such causes.
    monkeypatch.setattr(events, "_route", lambda _row: route)
    row = _change(row, iteration_causes=causes)
    report = events.build_events(row, commit)
    plans = [item["result"] for item in report["events"]
             if item.get("step") == "plan" and item["event"] == "step_finished"]
    assert plans == [
        {"trace": {"iteration_causes": [causes[0]]}, "next_step": "account"},
        {"trace": {"iteration_causes": [causes[1]]}, "next_step": "account"},
        {"trace": {"iteration_causes": [causes[2]]}, "next_step": "search"},
        {"trace": {"iteration_causes": []}, "next_step": "draft"},
    ], "each plan must show its next step and only that action's cause"


def test_projection_uses_renames_and_draft_tokens(row, commit):
    """A renamed row field lands at its saved answer path, and only the draft has token counts."""
    spec = copy.deepcopy(FORMAT)
    # why: pointing answer.text at the question shows that the script reads the renames from
    # the event format, rather than having them written into its code.
    spec["scored_eval_row"]["renamed"]["answer.text"] = "question"
    report = events.build_events(row, commit, event_spec=spec)
    draft = next(item for item in report["events"] if item.get("step") == "draft"
                 and item["event"] == "step_finished")
    assert draft["result"]["answer"]["text"] == row.question, "renamed field missed answer.text"
    assert draft["result"]["answer"]["citations"] == [
        {"chunk_id": citation.chunk_id} for citation in row.citations
    ]
    assert draft["tokens"] == {"input_tokens": 23, "output_tokens": 7}
    assert all("tokens" not in item for item in report["events"] if item is not draft)


def test_projection_selects_search_pass():
    """Choosing search 2 keeps only that search, and only the fields asked for."""
    saved = {"trace": {"retrieval_steps": [
        {"query": "first", "hits": [{"chunk_id": "a", "rank": 1, "text": "First"}]},
        {"query": "second", "hits": [{"chunk_id": "b", "rank": 1, "text": "Second"}]},
    ]}}
    projected = events.project_paths(saved, ["trace.retrieval_steps.query",
                                            "trace.retrieval_steps.hits.chunk_id"], [], search_pass=2)
    assert projected == {"trace": {"retrieval_steps": [
        {"query": "second", "hits": [{"chunk_id": "b"}]},
    ]}}, "projection must select the second search and omit unrequested fields"


def test_projection_preserves_saved_null_parents(row, commit):
    """A saved null deficiency stays null, not a deficiency whose fields are null."""
    report = events.build_events(row, commit)
    finished = {item["step"]: item["result"] for item in report["events"]
                if item["event"] == "step_finished"}
    assert finished["check"]["trace"]["deficiency"] is None, "null parent must stay null"


def test_projection_notes_only_missing_fields(row, commit):
    """A saved null means "none" and gets no note. Only a field the row lacks gets one."""
    report = events.build_events(row, commit)
    finished = {item["step"]: item["result"] for item in report["events"]
                if item["event"] == "step_finished"}
    assert finished["read"]["trace"]["escalation_reason"] is None
    assert finished["review"]["trace"]["review_failure_reason"] is None
    assert report["notes"][3:] == [
        "answer.proposal_id is null because the scored eval row has no field for it.",
    ], "only paths under scored_eval_row.lacks may get null notes"


@pytest.mark.parametrize("entry", ["result", "carries", "renamed"])
def test_missing_spec_path_raises_value_error_and_cli_names_path(
    row, commit, tmp_path, monkeypatch, capsys, entry,
):
    """A path the row doesn't have gives one error naming the whole path, and writes no file.

    The path can be in a step's result, an arrow's tag or a rename.
    """
    spec = copy.deepcopy(FORMAT)
    path = "trace.retrieval_steps.hits.missing_field"
    if entry == "renamed":
        path = "answer.text"
        spec["scored_eval_row"]["renamed"][path] = "missing_answer_text"
        message = f"Cannot read path {path}: scored eval row has no field missing_answer_text."
    else:
        spec[entry][0]["saved"].append(path)
        message = f"Saved row has no path: {path}."
    build = events.build_events
    def build_bad_spec(row, fixtures_commit):
        return build(row, fixtures_commit, event_spec=spec)
    monkeypatch.setattr(events, "build_events", build_bad_spec)
    with pytest.raises(ValueError) as raised:
        events.build_events(row, commit)
    assert str(raised.value) == message, "projection error must name the full requested path"
    results, output = tmp_path / "rows.jsonl", tmp_path / "events.json"
    results.write_text(row.model_dump_json())
    assert events.main([str(results), "--question", row.case_id,
                        "--fixtures-commit", commit, "--out", str(output)]) == 1
    printed = capsys.readouterr()
    assert printed.err.splitlines() == [message], "CLI must print one line naming the full path"
    assert printed.out == ""
    assert not output.exists()


def test_spec_controls_results_carries_and_missing_fields(row, commit):
    """The paths come from the event format.

    The test adds a field to the format and lists it as one the row lacks. The events show
    that field as null, with one note explaining why. The review step shows as skipped.
    """
    spec = copy.deepcopy(FORMAT)
    spec["result"][0]["saved"].append("answer.new_field")
    spec["scored_eval_row"]["lacks"].append("answer.new_field")
    spec["carries"][0]["saved"] = ["answer.confidence"]
    report = events.build_events(row, commit, event_spec=spec)
    read = report["events"][1]["result"]
    assert read["answer"]["new_field"] is None, "missing fields must be projected as null"
    assert report["events"][2]["carries"] == {"answer": {"confidence": row.answer_confidence}}
    assert "answer.new_field is null because the scored eval row has no field for it." in report["notes"]
    assert len(report["notes"]) == len(set(report["notes"])), "notes must not repeat"
    review = next(item for item in report["events"] if item.get("step") == "review"
                  and item["event"] == "step_finished")
    assert review["result"]["skipped"] is True, "answer review off must mark the step skipped"


@pytest.mark.parametrize("count", [0, 2])
def test_question_match_count_stops(row, commit, tmp_path, count):
    """The question must be in exactly one row. None, or two, stops the script."""
    results = tmp_path / "rows.jsonl"
    results.write_text((row.model_dump_json() + "\n") * count)
    with pytest.raises(ValueError, match=f"matches: {count}; expected exactly one"):
        events.read_events(str(results), row.case_id, commit)


def test_invalid_row_stops(row, commit, tmp_path):
    """A line that isn't a scored eval row stops the script, even after the question's row.

    The error names the line.
    """
    results = tmp_path / "rows.jsonl"
    results.write_text(row.model_dump_json() + '\n{"case_id": "broken"}\n')
    with pytest.raises(ValueError, match="rows.jsonl:2: not a valid scored eval row"):
        events.read_events(str(results), row.case_id, commit)


def test_cli_writes_source_and_prints_counts(row, commit, tmp_path, capsys):
    """The command records the file's name, without folders, and its SHA-256.

    It prints the event count, the arrows and the file written.
    """
    results, output = tmp_path / "rows.jsonl", tmp_path / "new/events.json"
    results.write_text("\n" + row.model_dump_json() + "\n")
    assert events.main([str(results), "--question", row.case_id,
                        "--fixtures-commit", commit[:12], "--out", str(output)]) == 0
    report = json.loads(output.read_text())
    assert report["source"] == {"results_file": "rows.jsonl",
        "results_sha256": hashlib.sha256(results.read_bytes()).hexdigest(),
        "question_id": row.case_id, "fixtures_commit": commit}
    assert capsys.readouterr().out.splitlines() == [
        "Events written: 23.", "Arrows: " + ", ".join(_arrows(report)), f"Written: {output}.",
    ]


@pytest.mark.parametrize("failure", ["read", "write", "commit"])
def test_cli_failure_prints_one_line_and_keeps_output(row, commit, tmp_path, capsys, failure):
    """A read, write or commit error prints one line on stderr and nothing else.

    For a read or commit error, a file already at the output path stays as it was.
    """
    results, output = tmp_path / "rows.jsonl", tmp_path / "existing.json"
    results.write_text(row.model_dump_json())
    output.write_text("keep this")
    if failure == "read":
        results.unlink()
    elif failure == "write":
        output = tmp_path
    else:
        commit = "unknown-commit"
    assert events.main([str(results), "--question", row.case_id,
                        "--fixtures-commit", commit, "--out", str(output)]) == 1
    printed = capsys.readouterr()
    assert len(printed.err.splitlines()) == 1, "failures must print one line"
    assert printed.out == ""
    assert (tmp_path / "existing.json").read_text() == "keep this"


@pytest.mark.parametrize("missing", ["RESULTS", "QUESTION", "FIXTURES_COMMIT"])
def test_make_requires_each_input(missing):
    """Leaving out any of the three Make variables prints the usage line and runs nothing."""
    supplied = {"RESULTS": "unused", "QUESTION": "unused", "FIXTURES_COMMIT": "unused"}
    supplied[missing] = ""
    # why: with PYTHON=echo, a check that let the command through would print the command,
    # and the output assertion would fail.
    result = subprocess.run(["make", "--no-print-directory", "demo-sample-run", "PYTHON=echo",
                             *(f"{key}={value}" for key, value in supplied.items())],
                            cwd=ROOT, capture_output=True, text=True)
    assert result.returncode != 0, f"missing {missing} must stop the Make target"
    assert result.stdout.splitlines() == [
        "run: make demo-sample-run RESULTS=<file> QUESTION=<id> FIXTURES_COMMIT=<commit>",
    ]


def _leaves(value, path):
    if not path or value is None:
        return [value]
    if isinstance(value, list):
        return [leaf for item in value for leaf in _leaves(item, path)]
    assert isinstance(value, dict) and path[0] in value, f"missing projected path: {'.'.join(path)}"
    return _leaves(value[path[0]], path[1:])


def test_kept_sample_matches_storyboard_and_event_format():
    """The committed sample run takes its storyboard example's arrows.

    Its events are in order and evenly spaced, and hold every path the event format names.
    Its source is reference run 1's file and commit, and its notes and plan results are these.
    """
    report = json.loads((DESIGN / "prototypes/sample-run.json").read_text())
    example = next(item for item in BOARD["example"]
                   if item["question_id"] == report["source"]["question_id"])
    assert _arrows(report) == example["arrows"], "sample arrows differ from its storyboard example"
    known_steps = {item["id"] for item in BOARD["step"]}
    connections = {item["id"]: item for item in BOARD["arrow"] + BOARD["path"]}
    entries = report["events"]
    assert [item["sequence"] for item in entries] == list(range(1, len(entries) + 1)), "sequence has a gap"
    intervals = {after["at"] - before["at"]
                 for before, after in zip(entries, entries[1:], strict=False)}
    assert len(intervals) == 1 and min(intervals) > 0, "event times are not evenly spaced"
    results = {item["step"]: item["saved"] for item in FORMAT["result"]}
    carries = {item["arrow"]: item["saved"] for item in FORMAT["carries"]}
    counts = {}
    for index, item in enumerate(entries):
        assert item["question_id"] == report["source"]["question_id"]
        if item["event"] == "arrow_taken":
            arrow = connections[item["arrow"]]
            assert (arrow["from"], arrow["to"]) == (entries[index - 1]["step"], entries[index + 1]["step"])
            for path in carries[item["arrow"]]:
                _leaves(item["carries"], path.split("."))
        else:
            assert item["step"] in known_steps, f"unknown sample step: {item['step']}"
            if item["event"] == "step_started":
                counts[item["step"]] = counts.get(item["step"], 0) + 1
                assert entries[index + 1]["event"] == "step_finished"
                assert entries[index + 1]["step"] == item["step"]
            else:
                for path in results[item["step"]]:
                    _leaves(item["result"], path.split("."))
            assert item["pass"] == counts[item["step"]], "step pass differs from run order"
    assert entries[0]["at"] == 0
    assert report["source"]["fixtures_commit"] == "cd0d2153471ea7adce9543c664b09f68d3f2d08d"
    assert report["source"]["results_sha256"] == "f620cd55d80c13f2188bb4ef785c2734cc6b68a423753765a926f5a82aaae345"
    assert report["notes"] == [
        "Event times are spaced evenly, 250 milliseconds apart, because step times were not saved.",
        "The look-up record is rebuilt from data/fixtures/ at commit cd0d2153471ea7adce9543c664b09f68d3f2d08d.",
        "Answer review was off, so the review step is skipped.",
        "answer.proposal_id is null because the scored eval row has no field for it.",
    ], "sample notes must explain gaps, without treating saved nulls as missing fields"
    plans = [item["result"] for item in entries
             if item.get("step") == "plan" and item["event"] == "step_finished"]
    assert plans == [
        {"trace": {"iteration_causes": ["planner_fetch"]}, "next_step": "account"},
        {"trace": {"iteration_causes": ["planner_fetch"]}, "next_step": "search"},
        {"trace": {"iteration_causes": []}, "next_step": "draft"},
    ], "sample plan results must explain each chosen step"
