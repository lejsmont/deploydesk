"""Generate an offline answer review sheet; human decisions never feed a scorer."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from deploydesk.schema import Answer, AnswerTrace, CaseResult, JudgeCaseResult
from deploydesk.tools import READ_ONLY_TOOL_ALLOWLIST, WRITE_TOOL_ALLOWLIST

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
) -> list[ReviewDecision]:
    """Read exported decisions only for the supplied source file and case ids.

    Args:
        path: Human-exported JSONL, independent of eval and judge labels.
        artifact_sha256: SHA-256 of the complete source file's bytes.
        case_ids: Cases present in that source file.

    Returns:
        Validated decisions in file order; an empty export returns an empty list.

    Raises:
        OSError: If the file cannot be read.
        ValueError: If a record is malformed, repeats a case, or names another source.
    """
    decisions: list[ReviewDecision] = []
    seen: set[str] = set()
    for row in _rows(path.read_bytes(), path):
        try:
            decision = ReviewDecision.model_validate(row)
        except ValidationError as exc:
            raise ValueError(f"invalid review decision: {path}") from exc
        if decision.artifact_sha256 != artifact_sha256:
            raise ValueError(f"artifact SHA-256 mismatch: {path}")
        if decision.case_id not in case_ids or decision.case_id in seen:
            raise ValueError(f"unknown or duplicate decision case id: {decision.case_id}")
        seen.add(decision.case_id)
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


def write_review_sheet(
    results_path: Path, *, output_path: Path,
    judge_path: Path | None = None, decisions_path: Path | None = None,
) -> Path:
    """Write one self-contained HTML sheet from a saved labeled or question-only run.

    Args:
        results_path: Source JSONL; one answer per case id, in navigation order.
        output_path: New HTML file. Existing files are not overwritten.
        judge_path: Optional stored judge JSONL, matched by case id and source runner.
        decisions_path: Optional exported decisions, checked against the source hash.

    Returns:
        Path of the generated sheet, ready to open from disk without a server.

    Raises:
        OSError: If an input cannot be read or the output cannot be created.
        ValueError: For invalid or empty evidence, repeated case ids, mismatched judge
            runners or cases, or decisions from another source file.
    """
    source = results_path.read_bytes()
    sha256 = hashlib.sha256(source).hexdigest()
    try:
        cases = [_case(row) for row in _rows(source, results_path)]
    except (ValidationError, KeyError, TypeError) as exc:
        raise ValueError(f"invalid review artifact: {results_path}") from exc
    by_id = {case["case_id"]: case for case in cases}
    if not cases or len(by_id) != len(cases):
        raise ValueError("review artifact is empty or repeats a case id")
    if judge_path is not None:
        seen: set[str] = set()
        for row in _rows(judge_path.read_bytes(), judge_path):
            try:
                judge = JudgeCaseResult.model_validate(row)
            except ValidationError as exc:
                raise ValueError(f"invalid judge artifact: {judge_path}") from exc
            case = by_id.get(judge.case_id)
            if case is None or judge.case_id in seen or judge.source_runner != case["runner"]:
                raise ValueError("judge case id or source runner does not match the artifact")
            seen.add(judge.case_id)
            case["judge"] = judge.model_dump(mode="json")
    decisions = [] if decisions_path is None else load_review_decisions(
        decisions_path, artifact_sha256=sha256, case_ids=set(by_id),
    )
    payload = {"artifact_sha256": sha256, "cases": cases,
               "decisions": [decision.model_dump() for decision in decisions],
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
    args = parser.parse_args(argv)
    try:
        path = write_review_sheet(args.results, output_path=args.output, judge_path=args.judge,
                                  decisions_path=args.decisions)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"Review sheet: {path}")
    return 0
