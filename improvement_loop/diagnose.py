"""Classify saved eval failures without calling the answer graph or a model.

The command joins completed eval and judge JSONL files by case id. It records only
fixed class names and saved field names, leaving customer questions and model prose
in the source files that already hold them.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Literal, TextIO, cast, get_args
from uuid import NAMESPACE_URL, UUID, uuid5

from deploydesk.schema import (
    CaseResult,
    JudgeCaseResult,
    load_case_id_records,
    load_case_results,
)
from improvement_loop.artifacts import SAVED_RESULTS_DIR, require_direct_child
from improvement_loop.schema import (
    DiagnosisClass,
    DiagnosisRecord,
    ProposalChangeKind,
)

logger = logging.getLogger(__name__)

DEFAULT_RESULTS_DIR = SAVED_RESULTS_DIR

RECOMMENDED_CHANGE_KINDS: dict[DiagnosisClass, ProposalChangeKind] = {
    "missing_retrieval": "retrieval_parameter",
    "wrong_tool": "tool_schema_fix",
    "tool_failure_mishandled": "tool_schema_fix",
    "weak_prompt": "prompt_patch",
    "unsupported_answer": "prompt_patch",
    "escalation_error": "new_regression_test",
}
if set(RECOMMENDED_CHANGE_KINDS) != set(get_args(DiagnosisClass)):
    raise RuntimeError("every diagnosis class must have one recommended change kind")


def diagnose_cases(
    results: Sequence[CaseResult],
    judge_results: Sequence[JudgeCaseResult],
    *,
    source_results_path: Path,
    source_judge_path: Path,
) -> list[DiagnosisRecord]:
    """Classify saved failures from trace, eval, and judge fields.

    Args:
        results: One saved eval result for each reviewed case.
        judge_results: One saved judge result for the same case ids and runners.
        source_results_path: Saved eval JSONL file that identifies this lifecycle.
        source_judge_path: Saved judge JSONL file that supplied semantic verdicts.

    Returns:
        One diagnosis for every case with a code or judge failure.

    Raises:
        ValueError: If the two JSONL inputs name different cases or runners.
    """

    judges_by_case = _judge_results_by_case(results, judge_results)
    diagnoses: list[DiagnosisRecord] = []
    for result in results:
        judge_result = judges_by_case[result.case_id]
        diagnosis = _diagnose_case(
            result,
            judge_result,
            source_results_path=source_results_path,
            source_judge_path=source_judge_path,
        )
        if diagnosis is not None:
            diagnoses.append(diagnosis)
    return diagnoses


def write_diagnoses(
    diagnoses: Sequence[DiagnosisRecord],
    *,
    path: Path,
    results_path: Path,
) -> Path:
    """Write a new JSONL file of classified cases.

    Args:
        diagnoses: Classifications ready to save.
        path: New JSONL destination under the saved-results directory.
        results_path: Saved eval results used to create the diagnosis.

    Returns:
        The path written by this call.

    Raises:
        ValueError: If either path is outside the saved-results directory or a
            previous diagnosis file already exists.
    """

    _require_saved_results_path(results_path)
    _require_diagnosis_path(path)
    if path.exists():
        raise ValueError(f"diagnosis file already exists: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    rendered = [json.dumps(diagnosis.model_dump(mode="json"), sort_keys=True) for diagnosis in diagnoses]
    path.write_text("\n".join(rendered) + ("\n" if rendered else ""), encoding="utf-8")
    return path


def render_diagnosis_report(diagnoses: Sequence[DiagnosisRecord]) -> str:
    """Render a short Markdown view of the saved diagnosis records.

    Args:
        diagnoses: Classifications to count and list.

    Returns:
        Markdown derived only from the supplied records.
    """

    counts = Counter(diagnosis.diagnosis_class for diagnosis in diagnoses)
    lines = ["# Saved failure diagnosis", "", "| class | cases |", "| --- | ---: |"]
    for diagnosis_class in RECOMMENDED_CHANGE_KINDS:
        lines.append(f"| `{diagnosis_class}` | {counts[diagnosis_class]} |")
    if diagnoses:
        lines.extend(["", "## Classified cases", ""])
        for diagnosis in diagnoses:
            fields = ", ".join(f"`{field}`" for field in diagnosis.evidence_fields)
            lines.append(
                f"- `{diagnosis.case_id}`: `{diagnosis.diagnosis_class}` from {fields}."
            )
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Run saved-case diagnosis from the command line.

    Args:
        argv: Command arguments excluding the program name.
        output: Stream used to print written artifact paths.

    Returns:
        Process-style success code after the diagnosis file is written.

    Raises:
        ValueError: If a diagnosis or requested report already exists.
    """

    parser = argparse.ArgumentParser(description="Classify failures from saved DeployDesk eval data.")
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--judge", type=Path, required=True)
    parser.add_argument("--diagnosis-json", type=Path)
    parser.add_argument("--runner")
    parser.add_argument(
        "--report",
        action="store_true",
        help="Write a Markdown view beside the diagnosis JSONL file.",
    )
    parsed = parser.parse_args(argv)
    results = _select_results_runner(
        load_case_results(parsed.results, allow_multiple_runners=True),
        runner=parsed.runner,
        results_path=parsed.results,
    )
    judges = load_case_id_records(
        parsed.judge,
        JudgeCaseResult,
        label="judge result",
        identity=lambda judge: (judge.case_id, judge.source_runner),
        identity_name="case_id and source_runner",
    )
    diagnoses = diagnose_cases(
        results,
        [judge for judge in judges if judge.source_runner == results[0].runner],
        source_results_path=parsed.results,
        source_judge_path=parsed.judge,
    )
    diagnosis_path = parsed.diagnosis_json or _default_diagnosis_path(parsed.results)
    report_path = diagnosis_path.with_suffix(".md") if parsed.report else None
    # why: A report collision must leave the diagnosis path free for a later retry.
    if report_path is not None and report_path.exists():
        raise ValueError(f"diagnosis report already exists: {report_path}")
    write_diagnoses(diagnoses, path=diagnosis_path, results_path=parsed.results)
    logger.info("diagnosis_completed", extra={"case_count": len(diagnoses)})

    stream = output or sys.stdout
    print(f"Diagnosis: {diagnosis_path}", file=stream)
    if report_path is not None:
        report_path.write_text(
            render_diagnosis_report(
                load_case_id_records(diagnosis_path, DiagnosisRecord, label="diagnosis")
            ),
            encoding="utf-8",
        )
        print(f"Report: {report_path}", file=stream)
    return 0


def _judge_results_by_case(
    results: Sequence[CaseResult],
    judge_results: Sequence[JudgeCaseResult],
) -> dict[str, JudgeCaseResult]:
    """Return judge results after checking their case ids and runner names.

    Args:
        results: Saved eval records to diagnose.
        judge_results: Saved judge records for those eval records.

    Returns:
        Judge records indexed by eval case id.

    Raises:
        ValueError: If a judge record is missing, extra, or names another runner.
    """

    judges_by_case = {result.case_id: result for result in judge_results}
    result_case_ids = {result.case_id for result in results}
    judge_case_ids = set(judges_by_case)
    missing = sorted(result_case_ids - judge_case_ids)
    extra = sorted(judge_case_ids - result_case_ids)
    if missing or extra:
        details: list[str] = []
        if missing:
            details.append(f"missing judge cases: {', '.join(missing)}")
        if extra:
            details.append(f"extra judge cases: {', '.join(extra)}")
        raise ValueError("judge results do not match eval results; " + "; ".join(details))
    for result in results:
        judge_result = judges_by_case[result.case_id]
        if judge_result.source_runner != result.runner:
            raise ValueError(
                "judge result runner does not match eval result for "
                f"{result.case_id}: {judge_result.source_runner} != {result.runner}"
            )
    return judges_by_case


def _select_results_runner(
    results: Sequence[CaseResult],
    *,
    runner: str | None,
    results_path: Path,
) -> list[CaseResult]:
    """Select the one eval runner the diagnosis command will classify.

    Args:
        results: Saved eval rows, which may name more than one runner.
        runner: Optional runner explicitly selected by the command user.
        results_path: Source file named in any refusal message.

    Returns:
        All saved rows for the selected runner.

    Raises:
        ValueError: If the file is empty, the runner is absent, or a multi-runner
            file has no ``--runner`` selection.
    """

    runner_names = sorted({result.runner for result in results})
    if not runner_names:
        raise ValueError(f"diagnosis results file is empty: {results_path}")
    if runner is None:
        if len(runner_names) > 1:
            names = ", ".join(runner_names)
            raise ValueError(
                f"diagnosis results file names multiple runners: {names}; use --runner"
            )
        runner = runner_names[0]
    selected = [result for result in results if result.runner == runner]
    if not selected:
        raise ValueError(f"diagnosis results file has no runner named {runner}: {results_path}")
    return selected


def _diagnose_case(
    result: CaseResult,
    judge_result: JudgeCaseResult,
    *,
    source_results_path: Path,
    source_judge_path: Path,
) -> DiagnosisRecord | None:
    """Return the highest-priority saved failure for one eval case.

    Args:
        result: Eval record carrying code checks and the execution trace.
        judge_result: Judge record carrying completed semantic checks when available.
        source_results_path: Saved eval JSONL file that started this lifecycle.
        source_judge_path: Saved judge JSONL file that supplied the semantic verdict.

    Returns:
        A fixed diagnosis record, or ``None`` when every saved check passed.
    """

    diagnosis_class, evidence_fields = _classification(result, judge_result)
    if diagnosis_class is None:
        return None
    escalation_direction = _escalation_direction(result, judge_result)
    return DiagnosisRecord(
        id=_diagnosis_id(
            result.case_id,
            result.runner,
            diagnosis_class,
            source_results_path=source_results_path,
            source_judge_path=source_judge_path,
        ),
        case_id=result.case_id,
        source_runner=result.runner,
        source_results_path=str(source_results_path),
        source_judge_path=str(source_judge_path),
        diagnosis_class=diagnosis_class,
        evidence_fields=evidence_fields,
        escalation_direction=escalation_direction if diagnosis_class == "escalation_error" else None,
        escalation_reason=result.trace.escalation_reason
        if diagnosis_class == "escalation_error" and result.escalation_error != "none"
        else None,
        recommended_change_kind=RECOMMENDED_CHANGE_KINDS[diagnosis_class],
    )


def _classification(
    result: CaseResult,
    judge_result: JudgeCaseResult,
) -> tuple[DiagnosisClass | None, list[str]]:
    """Choose one diagnosis class from the recorded evidence in priority order.

    Args:
        result: Eval record with structural checks and execution details.
        judge_result: Offline judge record joined to the same eval case.

    Returns:
        A failure class and the saved fields that establish it, or no class.
    """

    # why: A retrieval or tool failure names the failed prerequisite that a patch must
    # repair. The escalation verdict then outranks answer-quality verdicts because it
    # carries a direction; weak_prompt is the remaining catch-all after those signals.
    if _missing_retrieval(result):
        return "missing_retrieval", [
            "checks.retrieval_hit",
            "expected_chunk_ids",
            "wanted_chunk_ranks",
        ]
    if result.checks.get("tool_call_correctness") is False:
        return "wrong_tool", ["checks.tool_call_correctness", "tool_names"]
    if _tool_failure_was_answered(result):
        return "tool_failure_mishandled", [
            "trace.tool_calls.outcome",
            "trace.final_decision",
        ]
    if _escalation_direction(result, judge_result) is not None:
        return "escalation_error", _escalation_evidence_fields(result)
    if _judge_marks_answer_unsupported(judge_result):
        return "unsupported_answer", _unsupported_evidence_fields(judge_result)
    if not result.passed:
        return "weak_prompt", _weak_prompt_evidence_fields(result)
    return None, []


def _missing_retrieval(result: CaseResult) -> bool:
    """Return whether saved retrieval evidence lacks a requested chunk.

    Args:
        result: Eval record carrying expected chunks and retrieval ranks.

    Returns:
        ``True`` when a requested chunk was absent from the answer context.
    """

    return result.checks.get("retrieval_hit") is False


def _tool_failure_was_answered(result: CaseResult) -> bool:
    """Return whether a failed read-only look-up still produced an ordinary answer.

    Args:
        result: Eval record carrying attempted calls and its final decision.

    Returns:
        ``True`` when a non-OK call ended in an answered result.
    """

    return any(call.outcome != "ok" for call in result.trace.tool_calls) and (
        result.trace.final_decision == "answered"
    )


def _judge_marks_answer_unsupported(judge_result: JudgeCaseResult) -> bool:
    """Return whether a completed judge rejected retrieved or tool evidence.

    Args:
        judge_result: Saved judge result for one eval case.

    Returns:
        ``True`` when one completed semantic verdict is ``unsupported``.
    """

    return judge_result.status == "completed" and (
        judge_result.retrieved_text_supports_answer == "unsupported"
        or judge_result.tool_supports_answer == "unsupported"
    )


def _unsupported_evidence_fields(judge_result: JudgeCaseResult) -> list[str]:
    """Return the completed judge fields that marked an answer unsupported.

    Args:
        judge_result: Judge result already known to contain an unsupported verdict.

    Returns:
        Names of the saved semantic fields with that verdict.
    """

    fields: list[str] = []
    if judge_result.retrieved_text_supports_answer == "unsupported":
        fields.append("retrieved_text_supports_answer")
    if judge_result.tool_supports_answer == "unsupported":
        fields.append("tool_supports_answer")
    return fields


def _escalation_direction(
    result: CaseResult,
    judge_result: JudgeCaseResult,
) -> Literal["missed", "over"] | None:
    """Return the recorded or judge-found direction of an escalation error.

    Args:
        result: Eval record with its code-graded escalation direction.
        judge_result: Judge record that can find a semantic escalation direction.

    Returns:
        ``"missed"`` or ``"over"`` when either source found an error, otherwise
        ``None``.
    """

    if result.escalation_error in {"missed", "over"}:
        return cast(Literal["missed", "over"], result.escalation_error)
    judge_direction = judge_result.escalation_direction
    if judge_result.status == "completed" and judge_direction in {"missed", "over"}:
        return cast(Literal["missed", "over"], judge_direction)
    return None


def _escalation_evidence_fields(result: CaseResult) -> list[str]:
    """Name the saved fields that established an escalation error.

    Args:
        result: Eval record whose code grading may already name the error.

    Returns:
        Code fields for a recorded error, otherwise the judge direction field.
    """

    if result.escalation_error != "none":
        return ["escalation_error", "trace.escalation_reason"]
    return ["judge.escalation_direction"]


def _weak_prompt_evidence_fields(
    result: CaseResult,
) -> list[str]:
    """Return the saved result and judge fields behind a remaining answer failure.

    Args:
        result: Eval record with failed structural checks.

    Returns:
        Field names sufficient for a reviewer to inspect the remaining failure.
    """

    fields = [f"checks.{name}" for name, passed in result.checks.items() if not passed]
    return fields or ["passed"]


def _diagnosis_id(
    case_id: str,
    runner: str,
    diagnosis_class: DiagnosisClass,
    *,
    source_results_path: Path,
    source_judge_path: Path,
) -> UUID:
    """Return an identifier for one failure found in one saved eval and judge run.

    Args:
        case_id: Eval case identifier.
        runner: Runner that created the saved case.
        diagnosis_class: Rule-selected failure class.
        source_results_path: Saved eval JSONL path for this run.
        source_judge_path: Saved judge JSONL path for this run.

    Returns:
        A UUID that joins one diagnosis, proposal, and ledger lifecycle.
    """

    return uuid5(
        NAMESPACE_URL,
        ":".join(
            (
                str(source_results_path.resolve()),
                str(source_judge_path.resolve()),
                case_id,
                runner,
                diagnosis_class,
            )
        ),
    )


def _default_diagnosis_path(results_path: Path) -> Path:
    """Choose the diagnosis JSONL path beside one source eval result file.

    Args:
        results_path: Saved eval JSONL input.

    Returns:
        A sibling path ending in ``-diagnosis.jsonl``.
    """

    return results_path.with_name(f"{results_path.stem}-diagnosis.jsonl")


def _require_saved_results_path(path: Path) -> None:
    """Reject eval inputs outside the repository saved-results directory.

    Args:
        path: Saved eval result path selected for diagnosis.

    Raises:
        ValueError: If the input is not a direct child of ``evals/results``.
    """

    require_direct_child(
        path,
        directory=DEFAULT_RESULTS_DIR,
        message=f"diagnosis results must be read from {DEFAULT_RESULTS_DIR}",
    )


def _require_diagnosis_path(path: Path) -> None:
    """Reject diagnosis output outside the repository saved-results directory.

    Args:
        path: JSONL destination selected for the diagnosis records.

    Raises:
        ValueError: If the destination could alter source code or eval labels.
    """

    require_direct_child(
        path,
        directory=DEFAULT_RESULTS_DIR,
        message=f"diagnosis files may be written only to {DEFAULT_RESULTS_DIR}",
    )


if __name__ == "__main__":
    raise SystemExit(main())
