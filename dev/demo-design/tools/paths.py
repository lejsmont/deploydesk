"""Read a file of scored eval rows, and write the paths each question took as JSON.

It reads only the saved rows, and calls no model and no network service. It stops on a row
that lacks a fact one of the path rules needs, rather than guess the path.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import TypedDict

from pydantic import ValidationError

from deploydesk.schema import CaseResult, RetrievalStep

RUN_FIELDS = ("dataset_sha256", "answer_model", "prompt_version")
PATH_LABELS = {
    "cited_answer": "Cited answer",
    "account_lookup": "Account look-up",
    "model_handoff": "Handoff the answer model chose",
    "code_handoff": "Handoff code made",
    "decline": "Decline",
    "ticket_request": "Ticket request",
    "replaced_chunk_found": "Replaced chunk found",
}


class ReplacedChunks(TypedDict):
    """One search: the replaced chunks among the hits it kept, and the ranks of those moved out."""

    step: int
    in_window: list[str]
    moved_out_base_ranks: list[int]


class QuestionPaths(TypedDict):
    """One question: the facts its row records, and the paths it took, in the rules' order."""

    case_id: str
    category: str
    question: str
    final_decision: str
    escalation_reason: str | None
    look_ups: list[str]
    cited_chunk_ids: list[str]
    replaced_chunks: list[ReplacedChunks]
    paths: list[str]


class RunPaths(TypedDict):
    """One results file: its SHA-256, the settings every row shares, and its questions in order."""

    results_file: str
    results_sha256: str
    dataset_sha256: str
    answer_model: str
    prompt_version: str
    questions: list[QuestionPaths]


def _replaced_chunks(step: RetrievalStep, number: int) -> ReplacedChunks:
    """Return one search's replaced chunks, numbered `number`; every hit must have a base_rank.

    A hit's base_rank is its search rank before replaced chunks were moved down.
    """

    base_ranks = {hit.base_rank for hit in step.hits}
    # why: retrieve._apply_supersession_order moves only replaced chunks, and keeps every other
    # chunk in its order. So a base rank missing before the last active hit belonged to a
    # replaced chunk that was moved out of the hits the trace keeps.
    last_active_rank = max(
        (hit.base_rank for hit in step.hits
         if hit.status != "replaced" and hit.base_rank is not None),
        default=0,
    )
    return {
        "step": number,
        "in_window": [hit.chunk_id for hit in step.hits if hit.status == "replaced"],
        "moved_out_base_ranks": [rank for rank in range(1, last_active_rank + 1)
                                if rank not in base_ranks],
    }


def question_paths(row: CaseResult) -> QuestionPaths:
    """Return the paths one scored eval row took, with the facts that show them.

    Path names come in the order of the rules below. Searches, look-ups and citations keep
    their saved order. Every hit must have a base_rank. A blank question is accepted here, so
    a test can check the gate's rule; read_paths refuses one.
    """

    trace = row.trace
    replaced = [_replaced_chunks(step, number)
                for number, step in enumerate(trace.retrieval_steps, start=1)]
    paths = []
    # why: answer._answer_run sets answered when there is no decline and no handoff. That answer
    # may still cite nothing, so a citation is checked too.
    if trace.final_decision == "answered" and row.citations:
        paths.append("cited_answer")
    # why: answer._act_tool_node records every look-up it tries, including one that fails.
    if trace.tool_calls:
        paths.append("account_lookup")
    # why: answer._validate_node sets model_chosen when the answer model asks for a handoff and
    # code has set no reason.
    if trace.final_decision == "escalated" and trace.escalation_reason == "model_chosen":
        paths.append("model_handoff")
    # why: code sets every other reason. Today it hands off only at the gate, for a ticket
    # request or hostile wording. Runs saved before ADR-0059 also hold failed look-ups and spent
    # limits here. EscalationReason in schema.py lists every reason.
    if trace.final_decision == "escalated" and trace.escalation_reason != "model_chosen":
        paths.append("code_handoff")
    # why: answer._answer_run sets abstained whenever a deficiency is recorded, even when a
    # handoff reason such as review_rejected is set too.
    if trace.final_decision == "abstained":
        paths.append("decline")
    # why: the row keeps no proposal_id. The reason gate now always means a saved ticket request.
    # Runs saved before ADR-0059 also gave it to a blank question, which saved none.
    if trace.escalation_reason == "gate" and row.question.strip():
        paths.append("ticket_request")
    # why: retrieve._apply_supersession_order can leave a replaced chunk among the hits the
    # trace keeps, or move it out of them. _replaced_chunks finds both.
    if any(step["in_window"] or step["moved_out_base_ranks"] for step in replaced):
        paths.append("replaced_chunk_found")
    return {
        "case_id": row.case_id,
        "category": row.category,
        "question": row.question,
        "final_decision": trace.final_decision,
        "escalation_reason": trace.escalation_reason,
        "look_ups": [call.name for call in trace.tool_calls],
        "cited_chunk_ids": [citation.chunk_id for citation in row.citations],
        "replaced_chunks": replaced,
        "paths": paths,
    }


def read_paths(results_file: str) -> RunPaths:
    """Read and check a file of scored eval rows, one JSON object per line, in UTF-8.

    Returns each question's paths, and the SHA-256 of the file's exact bytes. Skips blank
    lines. Raises ValueError, naming the file, on a file it can't read or one with no rows.
    Also raises ValueError, naming the file and the line, on a row with any of these:
    - not a scored eval row;
    - a case_id seen before;
    - a blank question;
    - a hit with no base_rank;
    - a handoff with no reason;
    - a run setting that differs from the first row's.
    """

    try:
        data = Path(results_file).read_bytes()
    except OSError as exc:
        raise ValueError(f"{results_file}: cannot read results file ({exc.strerror}).") from exc
    rows: list[CaseResult] = []
    seen = set()
    for number, line in enumerate(data.splitlines(), start=1):
        if not line.strip():
            continue
        location = f"{results_file}:{number}"
        try:
            row = CaseResult.model_validate_json(line)
        except ValidationError as exc:
            raise ValueError(f"{location}: not a valid scored eval row.") from exc
        if row.case_id in seen:
            raise ValueError(f"{location}: duplicate case_id.")
        if not row.question.strip():
            raise ValueError(f"{location}: blank question.")
        if any(hit.base_rank is None for step in row.trace.retrieval_steps for hit in step.hits):
            raise ValueError(f"{location}: hit has no base_rank.")
        if row.trace.final_decision == "escalated" and row.trace.escalation_reason is None:
            raise ValueError(f"{location}: escalated row has no escalation_reason.")
        for field in RUN_FIELDS:
            if rows and getattr(row, field) != getattr(rows[0], field):
                raise ValueError(f"{location}: run field {field} differs between rows.")
        seen.add(row.case_id)
        rows.append(row)
    if not rows:
        raise ValueError(f"{results_file}: empty results file.")
    return {
        # why: a full path can carry a home folder's user name into a committed file. The
        # SHA-256 already identifies the file.
        "results_file": Path(results_file).name,
        "results_sha256": hashlib.sha256(data).hexdigest(),
        "dataset_sha256": rows[0].dataset_sha256,
        "answer_model": rows[0].answer_model,
        "prompt_version": rows[0].prompt_version,
        "questions": [question_paths(row) for row in rows],
    }


def main(argv: Sequence[str] | None = None) -> int:
    """Write the JSON file and print the count of questions per path, then return 0.

    argv holds RESULTS and --out OUT; None reads the command line. The JSON file is written
    only after every row passes the checks. If reading or writing fails, prints one line on
    stderr and returns 1.
    """

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results")
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    try:
        report = read_paths(args.results)
        Path(args.out).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    except (ValueError, OSError) as exc:
        print(str(exc).replace("\n", " ").replace("\r", " "), file=sys.stderr)
        return 1
    print(f"Questions read: {len(report['questions'])}.")
    print("Questions per path:")
    for path, label in PATH_LABELS.items():
        count = sum(path in question["paths"] for question in report["questions"])
        print(f"- {label}: {count}.")
    print(f"Written: {args.out}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
