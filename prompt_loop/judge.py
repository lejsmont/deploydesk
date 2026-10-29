"""Estimate judging costs, then grade the newest saved answers only after confirmation."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from pydantic import ValidationError

from deploydesk.config import project_root_from
from deploydesk.llm import build_llm_client
from deploydesk.offline.judge import (
    JudgeConfiguration,
    judge_configuration,
    judge_failure_kinds,
    judge_saved_answer,
)
from deploydesk.prompting import prompt_version
from deploydesk.schema import SavedAnswer

logger = logging.getLogger(__name__)
DEFAULT_RESULTS_DIR = project_root_from(Path(__file__)) / "evals/results/loop"
# why: The averages of the 54 verdicts in these three files, rounded up. Git ignores the files;
# evals/reports/2026-10-21-sonnet-5-5-judge-check.md records the runs:
# evals/results/loop/2026-10-20T183747.792242Z-judge.jsonl
# evals/results/loop/2026-10-20T185509.322475Z-judge.jsonl
# evals/results/loop/2026-10-20T190208.288598Z-judge.jsonl
# Re-measure after changes to the judge model or prompt files.
ESTIMATED_INPUT_TOKENS = 3906
ESTIMATED_OUTPUT_TOKENS = 670


@dataclass(frozen=True)
class JudgmentWriteResult:
    """Counts and failure details from grading answers; the command prints its own advice."""

    completed: int
    failed: int
    failures: list[str]


def newest_file(directory: Path, suffix: str) -> Path:
    """Return the newest timestamped file with this suffix; raise ValueError if none exists."""
    paths = sorted(path for path in directory.glob(f"*-{suffix}.jsonl") if path.is_file())
    if not paths:
        raise ValueError(f"No {'verdicts' if suffix == 'judge' else suffix} file in {directory}; run make loop-{'answer' if suffix == 'answers' else 'judge'} first.")
    return paths[-1]


def newest_judge_file(directory: Path = DEFAULT_RESULTS_DIR) -> Path:
    """Return the judge file with the newest timestamp name for the next loop step.

    Args:
        directory: Folder containing timestamped loop files.

    Returns:
        The last judge path in filename order, independent of filesystem modification times.

    Raises:
        ValueError: If the folder contains no judge file.
    """
    return newest_file(directory, "judge")


def load_answers(data: bytes) -> list[SavedAnswer]:
    """Return saved answers from JSON lines, skipping blank lines.

    Raise ValueError with a fix for invalid answers, an empty file, or missing ids or questions.
    """
    try:
        answers = [SavedAnswer.model_validate_json(line) for line in data.decode("utf-8").splitlines() if line.strip()]
    except (UnicodeDecodeError, ValidationError) as exc:
        raise ValueError("Invalid saved answers; repair the newest answers file or run make loop-answer again.") from exc
    if not answers or any(not answer.case_id.strip() or not answer.question.strip() for answer in answers):
        raise ValueError("Empty saved answers or missing id/question; run make loop-answer again.")
    return answers


def main(argv: list[str] | None = None) -> int:
    """Estimate the newest answer file's judge cost and optionally save new verdicts.

    Args:
        argv: Command arguments; ``None`` reads the process arguments. No path is accepted.

    Returns:
        0 for an estimate or completed judging. 1 for a missing setting, unreadable answers,
        or failed verdicts. A run without any completed verdict leaves no judge file.

    Raises:
        Exception: Unexpected errors retain their traceback and any completed verdicts.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm", default="")
    args = parser.parse_args(argv)
    try:
        source = newest_file(DEFAULT_RESULTS_DIR, "answers")
    except ValueError:
        print("No saved answers in evals/results/loop/. Run make loop-answer first.")
        return 1
    try:
        data = source.read_bytes()
        answers = load_answers(data)
    except (OSError, ValueError) as exc:
        logger.info("loop_judge_answers_refused", extra={"error_type": type(exc).__name__})
        print(f"Cannot read saved answers: {exc}. Run make loop-answer to save a new file.".replace("\n", " "))
        return 1
    try:
        configuration = judge_configuration()
    except ValueError as exc:
        print(f"{exc}. Run make loop-check to see every missing setting.".replace("\n", " "))
        return 1
    cost = len(answers) * (
        ESTIMATED_INPUT_TOKENS * configuration.input_usd_per_mtok
        + ESTIMATED_OUTPUT_TOKENS * configuration.output_usd_per_mtok
    ) / 1_000_000
    print(f"Estimated judge model cost: ${cost:.4f}. Answers to grade: {len(answers)}. "
          f"Judge model: {configuration.provider}/{configuration.model}.", flush=True)
    print(f"Estimate uses {ESTIMATED_INPUT_TOKENS} input and {ESTIMATED_OUTPUT_TOKENS} output tokens per answer; "
          f"prices: ${configuration.input_usd_per_mtok:g} input and "
          f"${configuration.output_usd_per_mtok:g} output per million tokens.", flush=True)
    if args.confirm != "1":
        print("No verdicts requested. Run with CONFIRM=1 to call the judge model.")
        return 0
    timestamp = datetime.now(UTC).strftime("%Y-%m-%dT%H%M%S.%fZ")
    path = DEFAULT_RESULTS_DIR / f"{timestamp}-judge.jsonl"
    result = write_judgments(source, path=path, configuration=configuration)
    print(f"Answers failed by the judge model: {len(result.failures)} of {len(answers)}. Failures: {', '.join(result.failures)}."
          if result.failures else f"Answers failed by the judge model: 0 of {len(answers)}.")
    if result.completed and result.failed:
        print(f"Judge model results: {path}. Answers with no verdict: {result.failed} of {len(answers)}; "
              "run make loop-judge CONFIRM=1 again.")
    else:
        print(f"Judge model results: {path}" if result.completed else "No usable judge model verdicts; check the judge model settings with make loop-check.")
    return int(bool(result.failed))


def write_judgments(source: Path, *, path: Path, configuration: JudgeConfiguration) -> JudgmentWriteResult:
    """Grade every answer in ``source``, and save the verdicts in the new file ``path``.

    Returns counts of completed and ungraded answers, and the failures for the command to print. After an error, the verdicts already
    saved stay, and a file with none is removed. The caller creates the folder. Unexpected errors
    keep their traceback.
    """
    data = source.read_bytes()
    answers = load_answers(data)
    digest = hashlib.sha256(data).hexdigest()
    judge_prompt_version = prompt_version(file_names=("judge.txt", "judge_repair.txt"))
    completed = 0
    failed = 0
    failures: list[str] = []
    # why: Reserve the output before building a paid client; an identical name must never replace a run.
    with path.open("x", encoding="utf-8") as stream:
        try:
            client = build_llm_client(configuration.settings)
            for index, answer in enumerate(answers):
                verdict = judge_saved_answer(answer, opaque_id=str(index), client=client)
                row = verdict.model_dump(mode="json") | {
                    "artifact_sha256": digest, "answer_index": index,
                    "judge_provider": configuration.provider, "judge_model": configuration.model,
                    "judge_prompt_version": judge_prompt_version,
                }
                stream.write(json.dumps(row) + "\n")
                stream.flush()
                completed += verdict.status == "completed"
                failed += verdict.status == "failed"
                kinds = judge_failure_kinds(verdict)
                if kinds:
                    failures.append(f"{answer.case_id} at position {index + 1} ({'; '.join(kinds)})")
        except Exception as exc:
            logger.error("loop_judge_failed", extra={"error_type": type(exc).__name__, "completed_cases": completed})
            if completed:
                print(f"Partial judge model results: {path}. Answers graded: {completed} of {len(answers)}.", flush=True)
            raise
        finally:
            if not completed:
                path.unlink(missing_ok=True)
    logger.info("loop_judge_saved", extra={"results_path": str(path), "completed_cases": completed,
                                          "failed_cases": failed, "artifact_sha256": digest})
    return JudgmentWriteResult(completed, failed, failures)


if __name__ == "__main__":
    raise SystemExit(main())
