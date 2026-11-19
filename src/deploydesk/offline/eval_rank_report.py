"""Format saved ranks for eval reports and comparisons after adding policies."""

from __future__ import annotations

import statistics
from collections.abc import Iterable, Sequence
from pathlib import Path

from deploydesk.schema import CaseResult, WantedChunkRank

EVAL_REPORTS_PATH = Path("evals") / "reports"
PRODUCT_MOCK_RUNNER = "product_mock"
REPORT_MARKER = "<!-- deploydesk-eval-report -->"
UNRANKED_CHUNK_LABEL = "not in the candidate pool"


def wanted_rank_records_by_case(results: Iterable[CaseResult]) -> dict[str, CaseResult]:
    """Check that each runner recorded the same wanted chunk ranks for a question.

    Args:
        results: Saved rows from one run, including all runners.

    Returns:
        The first row for each question with wanted chunks, keyed by question id.

    Raises:
        ValueError: If a row's ranks do not match its wanted chunks, or runners disagree.
    """

    records_by_case: dict[str, CaseResult] = {}
    for result in results:
        expected_chunk_ids = tuple(result.expected_chunk_ids)
        if tuple(rank.chunk_id for rank in result.wanted_chunk_ranks) != expected_chunk_ids:
            raise ValueError(f"wanted chunk ranks do not match expected chunks for {result.case_id}")
        existing = records_by_case.get(result.case_id)
        if existing is None:
            records_by_case[result.case_id] = result
            continue
        if _wanted_rank_signature(existing) != _wanted_rank_signature(result):
            raise ValueError(f"wanted chunk ranks disagree between runners for {result.case_id}")
    # why: A runner with no wanted chunks can still disagree with another runner's list.
    return {case_id: result for case_id, result in records_by_case.items() if result.expected_chunk_ids}


def _wanted_rank_signature(result: CaseResult) -> tuple[tuple[str, ...], tuple[tuple[str, int | None], ...]]:
    """Return the rank evidence that must match across runner records for one case."""

    return (
        tuple(result.expected_chunk_ids),
        tuple((rank.chunk_id, rank.rank) for rank in result.wanted_chunk_ranks),
    )


def rank_movement_lines(
    current_by_case: dict[str, CaseResult],
    previous_by_case: dict[str, CaseResult],
    previous_results_path: Path | None,
) -> list[str]:
    """Describe how wanted chunk ranks moved between two runs.

    Args:
        current_by_case: Checked rank records for the later run, keyed by question id.
        previous_by_case: Checked rank records for the earlier run, keyed by question id.
        previous_results_path: Earlier results file, or None if its name is unknown.

    Returns:
        Markdown lines with movement counts and the largest changes, or the reason
        the comparison is unavailable.
    """

    if current_by_case.keys() != previous_by_case.keys():
        return [
            "- Movement is not available because the two result files name different "
            "chunk-labeled cases."
        ]
    changed_labels = [
        case_id
        for case_id in current_by_case
        if current_by_case[case_id].expected_chunk_ids
        != previous_by_case[case_id].expected_chunk_ids
    ]
    if changed_labels:
        return [
            "- Movement is not available because wanted chunk ids changed for: "
            + ", ".join(f"`{case_id}`" for case_id in sorted(changed_labels))
            + "."
        ]

    movements: list[tuple[str, float, float]] = []
    missing_ranks: list[str] = []
    for case_id in sorted(current_by_case):
        previous_mean = _complete_case_mean_rank(previous_by_case[case_id])
        current_mean = _complete_case_mean_rank(current_by_case[case_id])
        if previous_mean is None or current_mean is None:
            missing_ranks.append(case_id)
            continue
        movements.append((case_id, previous_mean, current_mean))
    if missing_ranks:
        return [
            "- Movement is not available because a wanted chunk is absent from the candidate "
            "pool for: "
            + ", ".join(f"`{case_id}`" for case_id in missing_ranks)
            + "."
        ]

    improved = [move for move in movements if move[2] < move[1]]
    stayed_level = [move for move in movements if move[2] == move[1]]
    got_worse = [move for move in movements if move[2] > move[1]]
    lines = [
        f"Compared with `{previous_results_path.name if previous_results_path else 'unknown'}`.",
        "",
        "| Movement | Cases |",
        "| --- | ---: |",
        f"| Improved | {len(improved)} |",
        f"| Stayed level | {len(stayed_level)} |",
        f"| Got worse | {len(got_worse)} |",
    ]
    lines.append(_largest_rank_move_line("Largest improvement", improved, improvement=True))
    lines.append(_largest_rank_move_line("Largest loss", got_worse, improvement=False))
    return lines


def _complete_case_mean_rank(result: CaseResult) -> float | None:
    """Return one case's mean wanted rank only when every wanted chunk has a rank."""

    ranks = [wanted.rank for wanted in result.wanted_chunk_ranks]
    if not ranks or any(rank is None for rank in ranks):
        return None
    return statistics.mean(rank for rank in ranks if rank is not None)


def _largest_rank_move_line(
    label: str,
    movements: Sequence[tuple[str, float, float]],
    *,
    improvement: bool,
) -> str:
    """Name the case with the largest change in one direction."""

    if not movements:
        return f"- {label}: none."
    ordered = sorted(
        movements,
        key=lambda move: (
            move[2] - move[1] if improvement else move[1] - move[2],
            move[0],
        ),
    )
    case_id, previous_mean, current_mean = ordered[0]
    return (
        f"- {label}: `{case_id}` moved from {previous_mean:.6f} to {current_mean:.6f}."
    )


def answer_window_rank_lines(
    current_by_case: dict[str, CaseResult],
    answer_window: int | None,
) -> list[str]:
    """Show wanted chunks near the end of the answer window and those beyond it.

    Args:
        current_by_case: Checked rank records for the run, keyed by question id.
        answer_window: Number of chunks the answer model can read, or None if unknown.

    Returns:
        Markdown lines listing the chunks and their ranks, or a note about an unknown window size.
    """

    if answer_window is None:
        return ["- Wanted chunk positions are not available because the window size is unknown."]
    near_edge: list[tuple[str, WantedChunkRank]] = []
    outside: list[tuple[str, WantedChunkRank]] = []
    # why: The window's last two places are its edge, and a window of 1 has only one place. Re-read
    # the edge lines in a saved report before changing this.
    first_edge_rank = max(1, answer_window - 1)
    for case_id in sorted(current_by_case):
        for wanted_rank in current_by_case[case_id].wanted_chunk_ranks:
            if wanted_rank.rank is None or wanted_rank.rank > answer_window:
                outside.append((case_id, wanted_rank))
            elif wanted_rank.rank >= first_edge_rank:
                near_edge.append((case_id, wanted_rank))
    return [
        f"- Wanted chunks at ranks {first_edge_rank} or {answer_window}: "
        + _rank_location_list(near_edge)
        + ".",
        f"- Wanted chunks outside the window of {answer_window}: "
        + _rank_location_list(outside)
        + ".",
    ]


def _rank_location_list(locations: Sequence[tuple[str, WantedChunkRank]]) -> str:
    """Format case and chunk names for answer-window inspection."""

    if not locations:
        return "none"
    return ", ".join(
        f"`{wanted.chunk_id}` in `{case_id}` "
        f"({UNRANKED_CHUNK_LABEL if wanted.rank is None else f'rank {wanted.rank}'})"
        for case_id, wanted in locations
    )
