"""Turn one question's scored eval row into the step events that a prototype plays back.

A scored eval row is the line that `make eval-live` saves for each question: its answer, its
trace and its scores. The demo site's player shows a run as step events: a step starts, a step finishes, an arrow is
taken. DeployDesk doesn't send these yet, so the prototypes replay a saved run instead. This
script builds the events from one row of a results file. It calls no model and no network
service.

Three sources decide what it writes:
- `step-events.toml`, the draft event format, names the saved fields that each step's result
  and each arrow's tag show;
- `storyboard.toml` names the steps and arrows, and the two steps each arrow joins;
- `data/fixtures/` at a given commit holds the account records the look-ups read. The row
  doesn't save them, and today's files may differ from the run's.

It stops, rather than guess, on a route it can't rebuild from the row: for example a repair
call, answer review, or a second search.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tomllib
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from deploydesk.offline.review_sheet import rebuild_tool_evidence
from deploydesk.schema import CaseResult

DESIGN = Path(__file__).resolve().parents[1]
# why: the row saves no step times, so the events are spaced evenly. Before changing this,
# play a prototype and check that a viewer can read each step's result before the next one.
EVENT_INTERVAL_MS = 250


def _route(row: CaseResult) -> tuple[list[str], list[str]]:
    """Return the row's steps and the arrows between them, in run order.

    Raises ValueError, naming the reason, on a route this script doesn't rebuild.
    """

    trace = row.trace
    if not row.question.strip():
        raise ValueError("Unsupported route: blank question.")
    if len(trace.retrieval_steps) > 1:
        raise ValueError("Unsupported route: a second search.")
    if any(cause != "planner_fetch" for cause in trace.iteration_causes):
        raise ValueError("Unsupported route: iteration cause other than planner_fetch.")
    if trace.model_calls is None or set(trace.model_calls) != {"draft", "repair", "review"}:
        raise ValueError("Unsupported route: missing model call counts.")
    if trace.model_calls["repair"].application_calls:
        raise ValueError("Unsupported route: a repair call.")
    if (trace.reviews or trace.model_calls["review"].application_calls
            or trace.review_failure_reason or trace.review_skipped):
        raise ValueError("Unsupported route: answer review or a review failure.")
    if any(call.outcome != "ok" for call in trace.tool_calls):
        raise ValueError("Unsupported route: a look-up whose outcome isn't ok.")
    if trace.deficiency is not None:
        raise ValueError("Unsupported route: a deficiency.")
    reason = trace.escalation_reason
    if reason not in {None, "model_chosen", "gate", "off_allowlist_tool_solicitation"}:
        raise ValueError(f"Unsupported route: another handoff reason ({reason}).")
    if reason in {"gate", "off_allowlist_tool_solicitation"}:
        if (trace.tool_calls or trace.retrieval_steps or trace.iteration_causes
                or trace.validation_verdicts or trace.model_calls["draft"].application_calls
                or trace.final_decision != "escalated" or not row.needs_escalation):
            raise ValueError("Unsupported route: work after an early handoff.")
        return (["read", "ticket"], ["read-ticket"]) if reason == "gate" else (
            ["read", "handoff"], ["tool-it-lacks"]
        )
    # why: the row saves only the final answer's text. If the answer model drafted more than
    # once, the earlier drafts are lost, so this route needs exactly one draft.
    # answer._validate_node records "sufficient" only for a draft that doesn't hand off.
    verdicts = [] if reason == "model_chosen" else ["sufficient"]
    decision = "escalated" if reason == "model_chosen" else "answered"
    if (len(trace.retrieval_steps) != 1 or trace.model_calls["draft"].application_calls != 1
            or trace.validation_verdicts != verdicts or trace.final_decision != decision
            or row.needs_escalation != (reason == "model_chosen")
            # why: one cause for each look-up, and one for the search.
            or len(trace.iteration_causes) != len(trace.tool_calls) + 1):
        raise ValueError("Unsupported route: search, draft, check or final decision differs.")
    steps, arrows = ["read", "plan"], ["read-plan"]
    for _call in trace.tool_calls:
        steps.extend(["account", "plan"])
        arrows.extend(["plan-account", "account-plan"])
    steps.extend(["search", "plan", "draft", "check", "review", "answer"])
    arrows.extend(["plan-search", "search-plan", "plan-draft", "draft-check",
                   "check-review", "review-answer"])
    return steps, arrows


def _merge(left: Any, right: Any) -> Any:
    """Return two projected values merged into one.

    A dictionary in `left` is updated in place. Two lists are merged item by item, by position,
    into a new list. Any other pair returns `right`. Raises ValueError if two lists differ in
    length.
    """

    if isinstance(left, dict) and isinstance(right, dict):
        for key, value in right.items():
            left[key] = _merge(left[key], value) if key in left else value
        return left
    if isinstance(left, list) and isinstance(right, list):
        return [_merge(a, b) for a, b in zip(left, right, strict=True)]
    return right


def _branch(value: Any, names: list[str]) -> Any:
    """Return the nesting that leads from `value` to the field `names` spells out."""

    # why: a saved null means "none", such as no deficiency. Kept as null, it can't read as a
    # deficiency whose fields are empty.
    if not names or value is None:
        return value
    if isinstance(value, list):
        return [_branch(item, names) for item in value]
    name, *rest = names
    return {name: _branch(value[name], rest)}


def _put(target: dict[str, Any], path: str, value: Any) -> None:
    """Set the dotted `path` in `target` to `value`, adding the dictionaries it passes through."""

    names = path.split(".")
    for name in names[:-1]:
        target = target.setdefault(name, {})
    target[names[-1]] = value


def _path_values(value: Any, names: list[str]) -> list[Any]:
    """Return every value at the field `names` spells out, one for each list item passed."""

    if not names:
        return [value]
    if isinstance(value, list):
        return [leaf for item in value for leaf in _path_values(item, names)]
    return _path_values(None if value is None else value[names[0]], names[1:])


def project_paths(
    saved: dict[str, Any], paths: Sequence[str], notes: list[str],
    *, lookup_pass: int | None = None, search_pass: int | None = None,
    missing_paths: Sequence[str] = (),
) -> dict[str, Any]:
    """Return the fields of `saved` that `paths` name, each kept at its place in the nesting.

    `saved` has a saved answer's shape. Each path is dotted, such as `trace.retrieval_steps.query`.
    A path through a list keeps that field in every item.
    - `lookup_pass` or `search_pass`, counted from 1, keeps only that look-up or search, as a
      one-item list. A look-up's record in `tool_evidence` is kept the same way.
    - A null field stays null, with nothing added below it.
    - A path under `missing_paths` that comes out null adds one note to `notes`, once: the row
      has no field for it.

    Raises ValueError naming a path that `saved` doesn't have, and IndexError for a pass number
    beyond the last look-up or search.
    """

    selected = dict(saved, trace=dict(saved["trace"]))
    # why: an arrow into a look-up or search carries the one about to run. An arrow out of it
    # carries the one just finished, and the step shows its own. Every other event keeps them all.
    for root, key, number in ((selected["trace"], "tool_calls", lookup_pass),
                              (selected, "tool_evidence", lookup_pass),
                              (selected["trace"], "retrieval_steps", search_pass)):
        if number is not None:
            root[key] = [root[key][number - 1]]
    result: dict[str, Any] = {}
    for path in paths:
        try:
            branch = _branch(selected, path.split("."))
        except (KeyError, TypeError) as exc:
            raise ValueError(f"Saved row has no path: {path}.") from exc
        result = _merge(result, branch)
        if (any(path == missing or path.startswith(missing + ".") for missing in missing_paths)
                and any(value is None for value in _path_values(selected, path.split(".")))):
            note = f"{path} is null because the scored eval row has no field for it."
            if note not in notes:
                notes.append(note)
    return result


def build_events(
    row: CaseResult, fixtures_commit: str, *,
    event_spec: dict[str, Any] | None = None, storyboard: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return the step events for one row, with its question and the notes a viewer needs.

    Each step gives a `step_started` and a `step_finished` event. Each arrow between two steps
    gives an `arrow_taken` event. The returned dictionary holds:
    - `fixtures_commit`: the full hash of the commit that `fixtures_commit` names;
    - `notes`: sentences about values the row doesn't hold, such as the event times;
    - `question`, and `events` in run order.

    `event_spec` and `storyboard` replace the two TOML files, for tests.

    Raises ValueError when:
    - the route is one this script doesn't rebuild;
    - the storyboard lacks a step or an arrow, or an arrow joins two other steps;
    - `fixtures_commit` names no commit, or that commit has no data/fixtures/ folder;
    - a rebuilt look-up outcome differs from the saved one;
    - a path in the event format isn't in the row.

    An OSError from reading a TOML file or rebuilding a look-up record isn't caught.
    """

    spec = event_spec if event_spec is not None else tomllib.loads(
        (DESIGN / "step-events.toml").read_text(encoding="utf-8")
    )
    board = storyboard if storyboard is not None else tomllib.loads(
        (DESIGN / "storyboard.toml").read_text(encoding="utf-8")
    )
    steps, arrows = _route(row)
    known_steps = {item["id"] for item in board["step"]}
    connections = {item["id"]: item for item in board["arrow"] + board["path"]}
    for step in steps:
        if step not in known_steps:
            raise ValueError(f"Unknown storyboard step: {step}.")
    for before, arrow, after in zip(steps, arrows, steps[1:], strict=False):
        if arrow not in connections:
            raise ValueError(f"Unknown storyboard arrow or path: {arrow}.")
        if (connections[arrow]["from"], connections[arrow]["to"]) != (before, after):
            raise ValueError(f"Storyboard arrow {arrow} does not join {before} to {after}.")
    # why: rebuild_tool_evidence fills review sheet cases in place, so the row's look-ups go
    # into one such case.
    case = {"tool_calls": [call.model_dump() for call in row.trace.tool_calls],
            "tool_evidence": None}
    sha = rebuild_tool_evidence([case], fixtures_commit)
    evidence = case["tool_evidence"] or []
    # why: a record whose outcome changed isn't the one the run read, so it can't be shown.
    if any("rebuilt_outcome" in record for record in evidence):
        raise ValueError("Rebuilt look-up outcome differs from the saved outcome.")
    # why: the event format names saved answer paths. A scored eval row keeps some of those
    # fields under other names, such as answer_text for answer.text, and lacks others.
    saved = row.model_dump(mode="json")
    for target, source in spec["scored_eval_row"]["renamed"].items():
        try:
            _put(saved, target, saved[source])
        except KeyError as exc:
            raise ValueError(f"Cannot read path {target}: scored eval row has no field {source}.") from exc
    for path in spec["scored_eval_row"]["lacks"]:
        _put(saved, path, evidence if path == "tool_evidence" else None)
    missing_paths = [path for path in spec["scored_eval_row"]["lacks"] if path != "tool_evidence"]
    notes = [
        f"Event times are spaced evenly, {EVENT_INTERVAL_MS} milliseconds apart, because step times were not saved.",
        f"The look-up record is rebuilt from data/fixtures/ at commit {sha}.",
        "Answer review was off, so the review step is skipped.",
    ]
    results = {item["step"]: item["saved"] for item in spec["result"]}
    carries = {item["arrow"]: item["saved"] for item in spec["carries"]}
    events: list[dict[str, Any]] = []
    passes: Counter[str] = Counter()

    def emit(name: str, **fields: Any) -> None:
        events.append({"event": name, "question_id": row.case_id,
                       "sequence": len(events) + 1, "at": len(events) * EVENT_INTERVAL_MS,
                       **fields})

    for index, step in enumerate(steps):
        passes[step] += 1
        number = passes[step]
        lookup = number if step == "account" else None
        search = number if step == "search" else None
        step_saved = saved
        if step == "plan":
            next_step = steps[index + 1]
            # why: schema.py defines iteration_causes as why each look-up or search was
            # scheduled, one cause each, in run order. So plan pass N chose action N. The
            # draft after the last plan pass isn't an action, so it has no cause.
            causes = saved["trace"]["iteration_causes"][number - 1:number] if next_step != "draft" else []
            step_saved = dict(saved, trace=dict(saved["trace"], iteration_causes=causes))
        result = project_paths(step_saved, results[step], notes,
                               lookup_pass=lookup, search_pass=search, missing_paths=missing_paths)
        if step == "plan":
            result["next_step"] = next_step
        if step == "review":
            result["skipped"] = True
        emit("step_started", step=step, **{"pass": number})
        extra = {}
        if step == "draft":
            draft = saved["trace"]["model_calls"]["draft"]
            extra["tokens"] = {key: draft[key] for key in ("input_tokens", "output_tokens")}
        emit("step_finished", step=step, result=result, **{"pass": number}, **extra)
        if index < len(arrows):
            arrow = arrows[index]
            next_step = steps[index + 1]
            lookup = (passes["account"] + 1 if next_step == "account" else
                      number if step == "account" else None)
            search = (passes["search"] + 1 if next_step == "search" else
                      number if step == "search" else None)
            emit("arrow_taken", arrow=arrow, carries=project_paths(
                saved, carries[arrow], notes, lookup_pass=lookup, search_pass=search,
                missing_paths=missing_paths,
            ))
    return {"fixtures_commit": sha, "notes": notes, "question": row.question, "events": events}


def read_events(results_file: str, question_id: str, fixtures_commit: str) -> dict[str, Any]:
    """Read a results file and return the step events for one question in it.

    The file holds scored eval rows, one JSON object per line; blank lines are skipped. The
    result adds a `source`: the file's name, the SHA-256 of its exact bytes, the question id,
    and the fixtures commit's full hash. It keeps only the name, because a full path can carry
    a home folder's user name into a committed file.

    Raises ValueError, naming the line, on a line that isn't a scored eval row. Also raises
    ValueError unless exactly one row has `question_id`, and OSError if the file can't be read.
    build_events raises the rest.
    """

    data = Path(results_file).read_bytes()
    matches = []
    for number, line in enumerate(data.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = CaseResult.model_validate_json(line)
        except ValidationError as exc:
            raise ValueError(f"{Path(results_file).name}:{number}: not a valid scored eval row.") from exc
        if row.case_id == question_id:
            matches.append(row)
    if len(matches) != 1:
        raise ValueError(f"Question {question_id}: matches: {len(matches)}; expected exactly one.")
    report = build_events(matches[0], fixtures_commit)
    return {"source": {"results_file": Path(results_file).name,
                       "results_sha256": hashlib.sha256(data).hexdigest(),
                       "question_id": question_id, "fixtures_commit": report.pop("fixtures_commit")},
            **report}


def main(argv: Sequence[str] | None = None) -> int:
    """Write the step events as JSON, print the event count and the arrows, and return 0.

    `argv` holds RESULTS, --question, --fixtures-commit and --out; None reads the command line.
    The file is written only after every check passes. On a ValueError, OSError, KeyError or
    IndexError, prints one line on stderr and returns 1; any other exception isn't caught. A
    missing argument exits through argparse, with its usage message.
    """

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results")
    parser.add_argument("--question", required=True)
    parser.add_argument("--fixtures-commit", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    try:
        report = read_events(args.results, args.question, args.fixtures_commit)
        output = Path(args.out)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    except (ValueError, OSError, KeyError, IndexError) as exc:
        print(str(exc).replace("\n", " ").replace("\r", " "), file=sys.stderr)
        return 1
    print(f"Events written: {len(report['events'])}.")
    print("Arrows: " + ", ".join(event["arrow"] for event in report["events"]
                                 if event["event"] == "arrow_taken"))
    print(f"Written: {args.out}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
