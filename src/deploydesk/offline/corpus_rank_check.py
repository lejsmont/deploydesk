"""Compare saved wanted chunk ranks from before and after policy documents are added."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TypedDict

from deploydesk.config import PROJECT_ROOT, safe_evidence_path
from deploydesk.offline.eval_rank_report import (
    EVAL_REPORTS_PATH,
    PRODUCT_MOCK_RUNNER,
    REPORT_MARKER,
    UNRANKED_CHUNK_LABEL,
    answer_window_rank_lines,
    rank_movement_lines,
    wanted_rank_records_by_case,
)
from deploydesk.schema import CaseResult, load_case_results

logger = logging.getLogger(__name__)

_RUN_SETTINGS = ("Embedding model", "Embedding mode", "Answer window", "Candidate fetch")

# why: Recheck the Makefile, docs/running.md and the tests before changing these exit codes.
_PASSED = 0  # why: The shell's success code. docs/running.md names all three codes.
_CHUNK_LEFT = 1  # why: Make stops on it after both reports are written, so the loss is read.
_REFUSED = 2  # why: argparse's code for bad input, so a refusal can't be mistaken for a loss.


@dataclass(frozen=True)
class _Run:
    """Keep the saved rows next to the files and search settings they came from."""

    results_path: Path
    report_path: Path
    results_sha256: str
    settings: dict[str, str]
    results: list[CaseResult]


class _Evidence(TypedDict):
    """Name the files and fingerprint a person can use to check the comparison."""

    results_path: str
    results_sha256: str
    report_path: str


class _WantedChunk(TypedDict):
    """Keep a wanted chunk's candidate rank and window position for both runs."""

    question: str
    chunk_id: str
    rank_before: int | str
    rank_after: int | str
    in_window_before: bool
    in_window_after: bool


class _WindowChunk(TypedDict):
    """Name a chunk the person needs to read and the document where it sits."""

    chunk_id: str
    document: str


class _Comparison(TypedDict):
    """Hold the same comparison for the Markdown and JSON reports."""

    before: _Evidence
    after: _Evidence
    settings: dict[str, str]
    rank_movement: list[str]
    answer_window_edge: list[str]
    wanted_chunks: list[_WantedChunk]
    new_answer_window_chunks: dict[str, list[_WindowChunk]]
    wanted_chunks_that_left: list[_WantedChunk]


def main(argv: Sequence[str] | None = None, *, project_root: Path = PROJECT_ROOT) -> int:
    """Compare the saved runs passed by the Make target.

    Args:
        argv: Command arguments naming the two results files. Defaults to arguments from the shell.
        project_root: Checkout from which to show paths in the saved reports.

    Returns:
        0 when no wanted chunk left the answer window, 1 when one did, and 2 when the command
        refused to compare the runs. It writes both reports unless it refuses.
    """

    parser = argparse.ArgumentParser(description="Compare saved ranks after adding policies.")
    parser.add_argument("--before", default="", help="Results file from before adding policies.")
    parser.add_argument("--after", default="", help="Results file from after adding policies.")
    args = parser.parse_args(argv)
    if not args.before.strip() or not args.after.strip():
        print("Set both BEFORE and AFTER to results files.", file=sys.stderr)
        return _REFUSED

    try:
        before = _load_run(Path(args.before))
        after = _load_run(Path(args.after))
        comparison = _compare(before, after, project_root=project_root)
        markdown_path, json_path = _write_reports(comparison, after.report_path.parent)
    except (OSError, ValueError) as exc:
        logger.info("corpus_rank_check_refused", extra={"error_type": type(exc).__name__})
        print(f"Rank check stopped. {exc}", file=sys.stderr)
        return _REFUSED

    lost_count = len(comparison["wanted_chunks_that_left"])
    gained_count = sum(bool(chunks) for chunks in comparison["new_answer_window_chunks"].values())
    print(f"Wanted chunks that left the answer window: {lost_count}.")
    print(f"Questions whose answer window gained a chunk: {gained_count}.")
    print(f"Markdown report: {markdown_path}")
    print(f"JSON report: {json_path}")
    return _CHUNK_LEFT if lost_count else _PASSED


def _load_run(results_path: Path) -> _Run:
    """Read an eval's results and the report with the same name in the reports folder."""

    report_path = results_path.parent.parent / EVAL_REPORTS_PATH.name / results_path.with_suffix(".md").name
    try:
        results = load_case_results(results_path, allow_multiple_runners=True)
        results_sha256 = hashlib.sha256(results_path.read_bytes()).hexdigest()
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"Could not read results file {results_path}: {type(exc).__name__}.") from exc
    return _Run(results_path, report_path, results_sha256, _read_settings(report_path), results)


def _read_settings(report_path: Path) -> dict[str, str]:
    """Read the search settings from the evaluator's Run details table."""

    try:
        report = report_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"Could not read eval report {report_path}: {type(exc).__name__}.") from exc
    if REPORT_MARKER not in report.splitlines():
        raise ValueError(f"Eval report marker missing in {report_path}.")

    _, _, details_and_rest = report.partition("\n## Run details\n")
    details, _, _ = details_and_rest.partition("\n## ")
    values = {}
    for line in details.splitlines():
        if line.startswith("|"):
            label, _, value = line.strip("|").partition("|")
            values[label.strip()] = value.strip().strip("`")
    for label in _RUN_SETTINGS:
        if values.get(label) in {None, "", "unknown"}:
            raise ValueError(f"Run details missing {label} in {report_path}.")
    return {label: values[label] for label in _RUN_SETTINGS}


def _compare(before: _Run, after: _Run, *, project_root: Path) -> _Comparison:
    """Check that both runs can be compared, then build the evidence for both reports."""

    all_results = before.results + after.results
    # why: Matching question ids alone could hide a change to the answer keys.
    if len({row.dataset_sha256 for row in all_results}) > 1:
        raise ValueError("Results rows have different dataset_sha256 values.")
    for label in _RUN_SETTINGS:
        if before.settings[label] != after.settings[label]:
            raise ValueError(f"Run details differ for {label}: {before.settings[label]} vs {after.settings[label]}.")
    try:
        answer_window = int(after.settings["Answer window"].removesuffix(" chunks"))
    except ValueError as exc:
        raise ValueError(f"Run details have an invalid Answer window in {after.report_path}.") from exc

    wanted_before = wanted_rank_records_by_case(before.results)
    wanted_after = wanted_rank_records_by_case(after.results)
    questions = sorted({row.case_id for row in all_results})
    windows_before = _answer_windows(before, questions)
    windows_after = _answer_windows(after, questions)
    wanted_chunks = _wanted_chunks(wanted_before, wanted_after, answer_window)
    return {
        "before": _evidence(before, project_root=project_root),
        "after": _evidence(after, project_root=project_root),
        "settings": after.settings,
        "rank_movement": rank_movement_lines(wanted_after, wanted_before, before.results_path),
        "answer_window_edge": answer_window_rank_lines(wanted_after, answer_window),
        "wanted_chunks": wanted_chunks,
        "new_answer_window_chunks": {
            question: _window_additions(windows_before[question], windows_after[question])
            for question in questions
        },
        "wanted_chunks_that_left": [
            chunk for chunk in wanted_chunks if chunk["in_window_before"] and not chunk["in_window_after"]
        ],
    }


def _evidence(run: _Run, *, project_root: Path) -> _Evidence:
    """Use paths from the checkout so saved reports can travel between machines."""

    return {
        "results_path": safe_evidence_path(run.results_path, project_root=project_root),
        "results_sha256": run.results_sha256,
        "report_path": safe_evidence_path(run.report_path, project_root=project_root),
    }


def _answer_windows(run: _Run, questions: list[str]) -> dict[str, list[str]]:
    """Keep the chunks DeployDesk had for each question with the stand-in answer model."""

    # why: An early handoff or a search after a look-up can give DeployDesk a different window.
    windows = {
        row.case_id: row.retrieved_chunk_ids for row in run.results if row.runner == PRODUCT_MOCK_RUNNER
    }
    for question in questions:
        if question not in windows:
            raise ValueError(f"{run.results_path} lacks a {PRODUCT_MOCK_RUNNER} row for {question}.")
    return windows


def _window_additions(before: list[str], after: list[str]) -> list[_WindowChunk]:
    """Keep new chunks in the order DeployDesk retrieved them."""

    additions: list[_WindowChunk] = []
    for chunk_id in dict.fromkeys(after):
        if chunk_id not in before:
            document, _, _ = chunk_id.partition("::")
            additions.append({"chunk_id": chunk_id, "document": document})
    return additions


def _wanted_chunks(
    before: dict[str, CaseResult], after: dict[str, CaseResult], answer_window: int,
) -> list[_WantedChunk]:
    """Pair each wanted chunk's saved candidate rank and mark whether the rank fits the window."""

    chunks: list[_WantedChunk] = []
    for question in sorted(before.keys() | after.keys()):
        before_ranks = _ranks_for_question(before.get(question))
        after_ranks = _ranks_for_question(after.get(question))
        for chunk_id in sorted(before_ranks.keys() | after_ranks.keys()):
            old = before_ranks.get(chunk_id)
            new = after_ranks.get(chunk_id)
            chunks.append({
                "question": question,
                "chunk_id": chunk_id,
                "rank_before": old if old is not None else UNRANKED_CHUNK_LABEL,
                "rank_after": new if new is not None else UNRANKED_CHUNK_LABEL,
                "in_window_before": old is not None and old <= answer_window,
                "in_window_after": new is not None and new <= answer_window,
            })
    return chunks


def _ranks_for_question(result: CaseResult | None) -> dict[str, int | None]:
    """Join the ranks by chunk id so the order of the saved records does not matter."""

    return {wanted.chunk_id: wanted.rank for wanted in result.wanted_chunk_ranks} if result else {}


def _write_reports(comparison: _Comparison, report_dir: Path) -> tuple[Path, Path]:
    """Prepare both reports before replacing the files for this UTC date."""

    stem = f"{datetime.now(UTC).date()}-corpus-growth-ranks"
    markdown_path = report_dir / f"{stem}.md"
    json_path = report_dir / f"{stem}.json"
    # why: Keep the JSON readable in Git so a person can follow a rank change in the diff.
    json_report = json.dumps(comparison, indent=2) + "\n"
    files = ((markdown_path, _markdown_report(comparison)), (json_path, json_report))
    with TemporaryDirectory(dir=report_dir) as temporary:
        for path, contents in files:
            if path.is_dir():
                raise ValueError(f"Report path is a directory: {path}.")
            (Path(temporary) / path.name).write_text(contents, encoding="utf-8")
        for path, _ in files:
            (Path(temporary) / path.name).replace(path)
    return markdown_path, json_path


def _markdown_report(comparison: _Comparison) -> str:
    """Put input evidence and rank movement above the questions a person needs to read."""

    lines = [
        "# Corpus growth rank check", "", "## Saved runs", "",
        "| Run | Results file | Results SHA-256 | Eval report |", "| --- | --- | --- | --- |",
    ]
    for run, evidence in (("Before", comparison["before"]), ("After", comparison["after"])):
        lines.append(
            f"| {run} | `{evidence['results_path']}` | `{evidence['results_sha256']}` | "
            f"`{evidence['report_path']}` |"
        )
    lines.extend(["", "## Shared search settings", "", "| Field | Value |", "| --- | --- |"])
    lines.extend(f"| {label} | {value} |" for label, value in comparison["settings"].items())
    lines.extend([
        "", "## Per-case rank movement", "", *comparison["rank_movement"],
        "", "## Answer-window edge after the change", "", *comparison["answer_window_edge"],
        "", "## Wanted chunks", "", *_wanted_table(comparison["wanted_chunks"]),
        "", "## New chunks in DeployDesk's answer window", "",
        "| Question | New chunk and its document | Answer key still holds (person's reading) |",
        "| --- | --- | --- |",
    ])
    for question, chunks in comparison["new_answer_window_chunks"].items():
        additions = "<br>".join(f"`{chunk['chunk_id']}` (`{chunk['document']}`)" for chunk in chunks)
        reading = "not yet read" if chunks else ""
        lines.append(f"| `{question}` | {additions or 'None'} | {reading} |")
    lines.extend([
        "", "## Wanted chunks that left the answer window", "",
        *_wanted_table(comparison["wanted_chunks_that_left"]), "",
    ])
    return "\n".join(lines)


def _wanted_table(chunks: list[_WantedChunk]) -> list[str]:
    """Show each chunk's two ranks beside the two answers about its window position."""

    if not chunks:
        return ["None."]
    lines = [
        "| Question | Wanted chunk | Rank before | Rank after | In window before | In window after |",
        "| --- | --- | ---: | ---: | --- | --- |",
    ]
    for chunk in chunks:
        before = "yes" if chunk["in_window_before"] else "no"
        after = "yes" if chunk["in_window_after"] else "no"
        lines.append(
            f"| `{chunk['question']}` | `{chunk['chunk_id']}` | {chunk['rank_before']} | "
            f"{chunk['rank_after']} | {before} | {after} |"
        )
    return lines
