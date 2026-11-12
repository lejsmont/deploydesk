"""Build the review sheet: an HTML file a person opens from disk to check saved answers.

The sheet shows each saved answer beside its evidence. With `--judge`, it also shows the judge
model's grade. Building the sheet calls no model.

The person's decisions reach a data file only one way. The sheet exports them, and the person
moves that export into `evals/adjudications/`. Only `make category-rates` reads that folder. It
uses the decisions on the questions in `fresh_adjudication.jsonl`, which have no answer key, so a
person's decision is their only grade.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from deploydesk.offline.judge import judge_failure_kinds
from deploydesk.schema import Answer, AnswerTrace, CaseResult, JudgeCaseResult, TraceToolCall
from deploydesk.tools import (
    FIXTURE_SPECS,
    PROJECT_ROOT,
    READ_ONLY_TOOL_ALLOWLIST,
    READ_ONLY_TOOLS,
    WRITE_TOOL_ALLOWLIST,
    assert_read_only_tool,
    resolve_tool_evidence,
    tool_failure_details,
)

logger = logging.getLogger(__name__)

ClaimSupport = Literal["supported", "unsupported", "uncertain"]
EscalationNecessity = Literal["necessary", "unnecessary", "uncertain"]
ReviewerEffect = Literal["helped", "no_material_change", "harmed", "uncertain"]


class ReviewDecision(BaseModel):
    """Human judgments tied to the exact source JSONL file.

    Optional fields let an earlier handoff judgment prefill a later sheet without copying
    an answer judgment to different text. The browser requires every judgment that applies
    to an edited case before export. Unknown fields and invalid hashes are rejected. Notes
    are copied without trimming so exporting and importing preserves what was typed.
    """

    model_config = ConfigDict(extra="forbid")

    case_id: str = Field(min_length=1)
    # why: Positions count from 0, as the judge file's answer_index does. Change both together.
    answer_index: int | None = Field(default=None, ge=0)
    artifact_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    claims_supported: ClaimSupport | None = None
    escalation_necessary: EscalationNecessity | None = None
    initial_claims_supported: ClaimSupport | None = None
    reviewer_effect: ReviewerEffect | None = None
    note: str


def _rows(data: bytes, path: Path) -> list[dict[str, Any]]:
    try:
        rows = [json.loads(line) for line in data.decode("utf-8").splitlines() if line.strip()]
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid JSONL: {path}") from exc
    if not all(isinstance(row, dict) for row in rows):
        raise ValueError(f"JSONL must contain objects: {path}")
    return rows


def load_review_decisions(
    path: Path, *, artifact_sha256: str, case_ids: set[str],
    answer_ids: set[tuple[str, int | None]] | None = None,
) -> list[ReviewDecision]:
    """Read exported decisions only for the supplied source file and case ids.

    Args:
        path: Human-exported JSONL, independent of eval and judge labels.
        artifact_sha256: SHA-256 of the complete source file's bytes.
        case_ids: Cases present in that source file.
        answer_ids: Optional case ids and file positions for repeated saved answers.

    Returns:
        Validated decisions in file order; an empty export returns an empty list.

    Raises:
        OSError: If the file cannot be read.
        ValueError: If a record is malformed, repeats a case, or names another source.
    """
    decisions: list[ReviewDecision] = []
    seen: set[tuple[str, int | None]] = set()
    for row in _rows(path.read_bytes(), path):
        try:
            decision = ReviewDecision.model_validate(row)
        except ValidationError as exc:
            raise ValueError(f"invalid review decision: {path}") from exc
        if decision.artifact_sha256 != artifact_sha256:
            raise ValueError(f"artifact SHA-256 mismatch: {path}")
        key = (decision.case_id, decision.answer_index)
        if (decision.case_id not in case_ids or key in seen
                or (answer_ids is not None and key not in answer_ids)):
            raise ValueError(f"unknown or duplicate decision case id: {decision.case_id}")
        seen.add(key)
        decisions.append(decision)
    return decisions


def _case(row: dict[str, Any]) -> dict[str, Any]:
    # why: Saved CaseResult rows use category, never defect_class; question-only rows save
    # defect_class. This reads an already saved format rather than choosing how to run an eval.
    if "defect_class" in row:
        answer = Answer.model_validate(row["answer"])
        trace = AnswerTrace.model_validate(row["trace"])
        case_id = row["case_id"]
        question = row["question"]
        tag = row["defect_class"]
        runner = row["runner"]
    else:
        result = CaseResult.model_validate(row)
        answer = Answer(text=result.answer_text, citations=result.citations,
                        confidence=result.answer_confidence,
                        needs_escalation=result.needs_escalation)
        trace = result.trace
        case_id, question, tag, runner = result.case_id, result.question, result.category, result.runner
    if not all(isinstance(value, str) and value.strip() for value in (case_id, question, tag, runner)):
        raise ValueError("review cases require a case id, question, tag, and runner")
    cited = {(citation.doc_id, citation.chunk_id) for citation in answer.citations}
    chunks = [dict(hit.model_dump(), cited=(hit.doc_id, hit.chunk_id) in cited, query=step.query)
              for step in trace.retrieval_steps for hit in step.hits]
    found = {(chunk["doc_id"], chunk["chunk_id"]) for chunk in chunks}
    # why: Old dumps may have ids without text; copying today's policy would change the evidence.
    for chunk_id in trace.retrieved_chunk_ids:
        if not any(chunk["chunk_id"] == chunk_id for chunk in chunks):
            chunks.append({"chunk_id": chunk_id, "text": None,
                           "cited": any(item[1] == chunk_id for item in cited)})
    missing_citations = [citation.model_dump() for citation in answer.citations
                         if (citation.doc_id, citation.chunk_id) not in found]
    initial_answer = trace.reviews[0].reviewed_draft if trace.reviews else None
    review_calls = [
        review.model_dump(mode="json", exclude={"reviewed_draft"})
        for review in trace.reviews
    ]
    return {
        "case_id": case_id, "question": question, "tag": tag, "runner": runner,
        "answer": answer.model_dump(mode="json"), "chunks": chunks,
        "initial_answer": (
            None if initial_answer is None else initial_answer.model_dump(mode="json")
        ),
        "initial_equals_final": initial_answer == answer if initial_answer is not None else None,
        "missing_citations": missing_citations,
        "tool_calls": [call.model_dump() for call in trace.tool_calls],
        "tool_evidence": row.get("tool_evidence"),
        "final_decision": trace.final_decision, "escalation_reason": trace.escalation_reason,
        # why: Drafts have named answer sections; repeating them inside each review made one
        # revision look like several different answers.
        "review_calls": review_calls,
        "review_skipped": trace.review_skipped,
        "review_failure_reason": trace.review_failure_reason,
        "unreviewed_after_revision": trace.unreviewed_after_revision,
    }


def _git(*args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(["git", *args], cwd=PROJECT_ROOT, capture_output=True, check=False)


def rebuild_tool_evidence(cases: list[dict[str, Any]], commit: str) -> str:
    """Rebuild the look-up records that saved cases lack, from data/fixtures/ at `commit`.

    Returns the commit's full hash. Each case is a dictionary with `tool_calls` and
    `tool_evidence`. A case that made a look-up and whose `tool_evidence` is None gets:
    - `tool_evidence`: one record for each look-up, in order, read from the files at `commit`;
    - `fixtures_commit`: the full hash.

    Other cases stay as they are. If a look-up's rebuilt outcome differs from the saved one,
    its record holds `rebuilt_outcome` and no data, so the caller can show the difference or
    stop.

    Raises ValueError if `commit` names no commit, or that commit has no data/fixtures/ folder.
    An OSError from starting Git or writing a temporary fixture file isn't caught.
    """

    resolved = _git("rev-parse", "--verify", "--end-of-options", f"{commit}^{{commit}}")
    if resolved.returncode:
        raise ValueError(f"Cannot resolve fixtures commit: {commit}")
    sha = resolved.stdout.decode().strip()
    tree = _git("cat-file", "-t", f"{sha}:data/fixtures")
    if tree.returncode or tree.stdout.strip() != b"tree":
        raise ValueError(f"No data/fixtures/ at commit: {commit}")
    with TemporaryDirectory(prefix="deploydesk-review-fixtures-") as directory:
        fixtures_dir = Path(directory)
        # why: Only reviewed fixture filenames reach disk; Git supplies bytes without a checkout.
        for filename in {spec[0] for spec in FIXTURE_SPECS.values()}:
            blob = _git("show", f"{sha}:data/fixtures/{filename}")
            if not blob.returncode:
                (fixtures_dir / filename).write_bytes(blob.stdout)
        for case in cases:
            if case["tool_evidence"] is not None or not case["tool_calls"]:
                continue
            evidence = []
            for raw_call in case["tool_calls"]:
                call = TraceToolCall.model_validate(raw_call)
                lookup_call = call
                outcome = "ok"
                try:
                    assert_read_only_tool(call.name)
                    # why: The tools measure age against the file's newest date, never today's date.
                    data = READ_ONLY_TOOLS[call.name](**call.args, fixtures_dir=fixtures_dir)
                    # why: Look-ups ignore letter case; the evidence join needs the record's spelling.
                    _filename, identifier_field = FIXTURE_SPECS[call.name]
                    lookup_call = call.model_copy(update={
                        "args": call.args | {identifier_field: data[identifier_field]},
                    })
                # why: answer.py catches every look-up error the same way, so the rebuilt
                # outcome is decided as it was during the run.
                except Exception as exc:
                    outcome, _reason = tool_failure_details(exc)
                if outcome != call.outcome:
                    record = {"name": call.name, "args": call.args, "outcome": call.outcome,
                              "rebuilt_outcome": outcome}
                else:
                    record = resolve_tool_evidence([lookup_call], fixtures_dir=fixtures_dir)[0]
                    record["args"] = call.args
                evidence.append(record)
            case["tool_evidence"] = evidence
            case["fixtures_commit"] = sha
    return sha


def write_review_sheet(
    results_path: Path, *, output_path: Path,
    judge_path: Path | None = None, decisions_path: Path | None = None,
    fixtures_commit: str | None = None,
    claims_only: bool = False,
) -> Path:
    """Write one self-contained HTML sheet from a saved labeled or question-only run.

    Args:
        results_path: Source JSONL in navigation order; saved answers may repeat a case id.
        output_path: New HTML file. Existing files are not overwritten.
        judge_path: Optional judge JSONL, matched by case id and runner. Saved source hashes must match.
        decisions_path: Optional exported decisions, checked against the source hash.
        fixtures_commit: The run's Git commit. Each look-up with no saved record gets one,
            rebuilt from ``data/fixtures/`` as Git holds it at that commit. A look-up whose
            rebuilt outcome differs from its saved outcome gets both outcomes and no record.
        claims_only: Hide the handoff question and export its choice as null.
            Every source row must carry a boolean ``expects_escalation`` answer key.

    Returns:
        Path of the generated sheet, ready to open from disk without a server.

    Raises:
        OSError: If an input cannot be read or the output cannot be created.
        ValueError: For invalid or empty evidence, repeated case ids, mismatched judge
            runners or cases, or judge hashes or decisions from another source file.
            Also raised if the fixture commit cannot be resolved or has no fixture folder.
            Claims-only review also rejects rows without handoff answer keys.
    """
    source = results_path.read_bytes()
    sha256 = hashlib.sha256(source).hexdigest()
    rows = _rows(source, results_path)
    # why: Without an answer key, the person's handoff choice is the only grade available.
    if claims_only and any(type(row.get("expects_escalation")) is not bool for row in rows):
        raise ValueError("--claims-only requires expects_escalation answer keys in every row.")
    try:
        cases = [_case(row) for row in rows]
    except (ValidationError, KeyError, TypeError) as exc:
        raise ValueError(f"invalid review artifact: {results_path}") from exc
    by_id = {case["case_id"]: case for case in cases}
    repeated = len(by_id) != len(cases)
    if not cases or (repeated and not all("defect_class" in row for row in rows)):
        raise ValueError("review artifact is empty or repeats a case id")
    if fixtures_commit is not None:
        rebuild_tool_evidence(cases, fixtures_commit)
    if repeated:
        # why: A question can have three saved answers. Its file position keeps review choices
        # and judge verdicts attached to the answer the person actually read.
        for index, case in enumerate(cases):
            case["answer_index"] = index
    if judge_path is not None:
        seen: set[tuple[str, int | None]] = set()
        for row in _rows(judge_path.read_bytes(), judge_path):
            if "artifact_sha256" in row and row["artifact_sha256"] != sha256:
                raise ValueError(f"judge artifact SHA-256 mismatch: {judge_path}")
            try:
                judge = JudgeCaseResult.model_validate(row)
            except ValidationError as exc:
                raise ValueError(f"invalid judge artifact: {judge_path}") from exc
            answer_index = row.get("answer_index")
            matched_case: dict[str, Any] | None
            if answer_index is not None:
                if type(answer_index) is not int or not 0 <= answer_index < len(cases):
                    raise ValueError("judge answer index does not match the artifact")
                matched_case = cases[answer_index]
            else:
                matched_case = None if repeated else by_id.get(judge.case_id)
            key = (judge.case_id, answer_index if repeated else None)
            if (matched_case is None or matched_case["case_id"] != judge.case_id or key in seen
                    or judge.source_runner != matched_case["runner"]):
                raise ValueError("judge case id or source runner does not match the artifact")
            seen.add(key)
            matched_case["judge"] = judge.model_dump(mode="json")
            matched_case["judge_artifact_verified"] = "artifact_sha256" in row
            # why: Older rows compare the judge with an answer key, not with DeployDesk's handoff.
            if matched_case["judge_artifact_verified"]:
                matched_case["judge_failure_kinds"] = judge_failure_kinds(judge)
    decisions = [] if decisions_path is None else load_review_decisions(
        decisions_path, artifact_sha256=sha256, case_ids=set(by_id),
        answer_ids={(case["case_id"], case.get("answer_index")) for case in cases},
    )
    payload = {"artifact_sha256": sha256, "cases": cases, "claims_only": claims_only,
               "decisions": [decision.model_dump(exclude={"answer_index"} if decision.answer_index is None else set())
                             for decision in decisions],
               "read_tools": sorted(READ_ONLY_TOOL_ALLOWLIST),
               "approval_tools": sorted(WRITE_TOOL_ALLOWLIST)}
    # why: JSON inside a script element must not let saved text close that element.
    embedded = json.dumps(payload, ensure_ascii=True).replace("<", "\\u003c")
    template = Path(__file__).with_name("review_sheet.html").read_text(encoding="utf-8")
    html = template.replace("__REVIEW_DATA__", embedded)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("x", encoding="utf-8") as stream:
        stream.write(html)
    logger.info("review_sheet_written", extra={"case_count": len(cases), "artifact_sha256": sha256})
    return output_path


def main(argv: list[str] | None = None) -> int:
    """Run the offline sheet command; return zero or report input/output errors to argparse.

    Args:
        argv: CLI arguments, or None to use the process arguments.

    Raises:
        SystemExit: With status two for invalid inputs or failed output creation.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("evals/results/review-sheet.html"))
    parser.add_argument("--judge", type=Path)
    parser.add_argument("--decisions", type=Path)
    parser.add_argument(
        "--claims-only", action="store_true",
        help="Ask only about claim support; requires saved handoff answer keys.",
    )
    parser.add_argument(
        "--fixtures-commit",
        help="Rebuild missing look-up records from data/fixtures/ at the run's Git commit.",
    )
    args = parser.parse_args(argv)
    try:
        path = write_review_sheet(args.results, output_path=args.output, judge_path=args.judge,
                                  decisions_path=args.decisions, fixtures_commit=args.fixtures_commit,
                                  claims_only=args.claims_only)
    except (OSError, ValueError) as exc:
        # why: Refused review options read as one line, without the usage text parser.error adds.
        if args.fixtures_commit is not None or args.claims_only:
            parser.exit(2, f"{parser.prog}: error: {exc}\n")
        parser.error(str(exc))
    print(f"Review sheet: {path}")
    return 0
