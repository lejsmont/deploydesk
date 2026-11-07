"""Answer one question set several times with the answer model, after printing the cost.

The model is called only with ``--confirm 1``, which ``make loop-answer CONFIRM=1`` passes. A
confirmed run that saves any answer writes every repeat into one new file under
``evals/results/loop/``.
"""

from __future__ import annotations

import argparse
import logging
import os
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from deploydesk.config import (
    configured_answerer_llm_provider,
    configured_live_eval_input_cost_per_mtok,
    configured_live_eval_output_cost_per_mtok,
    configured_llm_model,
    load_local_env,
)
from deploydesk.ingest import DEFAULT_CHROMA_DIR
from deploydesk.offline.eval import (
    PROJECT_ROOT,
    AdjudicationCase,
    IncompleteEvalError,
    load_adjudication_cases,
    run_adjudication,
)

logger = logging.getLogger(__name__)
DEFAULT_RESULTS_DIR = PROJECT_ROOT / "evals/results/loop"
# why: The averages of the 54 answers in these three files, rounded up. Git ignores the files;
# evals/reports/2026-10-21-sonnet-5-5-judge-check.md records the runs:
# evals/results/loop/2026-10-20T155839.699570Z-fresh_adjudication-answers.jsonl
# evals/results/loop/2026-10-20T185258.900753Z-fresh_adjudication-answers.jsonl
# evals/results/loop/2026-10-20T185946.621209Z-fresh_adjudication-answers.jsonl
# Re-measure after changes to the answer model or prompt files.
ESTIMATED_INPUT_TOKENS = 4669
ESTIMATED_OUTPUT_TOKENS = 873


@dataclass(frozen=True)
class AnswerWriteResult:
    """Counts and any expected error from writing answers; the command prints its own advice."""

    answer_count: int
    error: IncompleteEvalError | ValueError | None = None


def main(argv: list[str] | None = None) -> int:
    """Print the cost estimate, then save every confirmed repeat in one new file.

    ``--set`` names a file in ``evals/datasets/`` without its folder or ``.jsonl``. Without
    ``--confirm 1``, the function returns before loading the index or building a model client.

    Args:
        argv: Command-line arguments; ``None`` reads them from ``sys.argv``.

    Returns:
        0 when every repeat finished, or when only the estimate was asked for. 1 when the run
        stopped first: answer review on, a bad question set, a missing setting, or an interrupted
        run. An interrupted run keeps the answers already paid for; a run with none leaves no file.

    Raises:
        OSError: If loading the index or reading a prompt file fails. The error passes through
            with its traceback, as it does in ``src.eval``.
    """

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--set", default="fresh_adjudication", dest="question_set")
    parser.add_argument("--repeat", type=int, required=True)
    parser.add_argument("--confirm", default="")
    args = parser.parse_args(argv)
    if args.repeat < 1:
        parser.error("--repeat must be positive")
    load_local_env()
    # why: The prompt loop measures answers with answer review off, as the service is deployed.
    # Review would also add model calls that the estimate leaves out.
    if os.environ.get("REVIEWER_MODEL", "").strip():
        print("Answer review is on; the prompt loop measures answers with it off; blank REVIEWER_MODEL in .env.")
        return 1
    # why: A name, not a path, keeps the command short and the file inside evals/datasets/.
    if re.fullmatch(r"[A-Za-z0-9_-]+", args.question_set) is None:
        print("SET must be a question-set name without a folder or extension.")
        return 1
    dataset_path = PROJECT_ROOT / "evals/datasets" / f"{args.question_set}.jsonl"
    try:
        cases = load_adjudication_cases(dataset_path)
    except FileNotFoundError:
        print(f"Question set not found: evals/datasets/{args.question_set}.jsonl; "
              "check SET and restore the question file from Git.")
        return 1
    except (OSError, ValueError) as exc:
        logger.warning("loop_answer_questions_refused", extra={"error_type": type(exc).__name__})
        print(f"Cannot read question set: {exc}")
        return 1
    try:
        input_price = configured_live_eval_input_cost_per_mtok()
        output_price = configured_live_eval_output_cost_per_mtok()
        provider = configured_answerer_llm_provider()
        model = configured_llm_model()
    except ValueError as exc:
        print(f"{exc}. Run make loop-check to see every missing setting.")
        return 1
    cost = len(cases) * args.repeat * (
        ESTIMATED_INPUT_TOKENS * input_price + ESTIMATED_OUTPUT_TOKENS * output_price
    ) / 1_000_000
    print(f"Estimated answer cost: ${cost:.4f} for {len(cases)} questions x {args.repeat} repeats; "
          f"{provider}/{model}.", flush=True)
    print(f"Estimate uses {ESTIMATED_INPUT_TOKENS} input and {ESTIMATED_OUTPUT_TOKENS} output tokens per answer; "
          f"prices: ${input_price:g} input and ${output_price:g} output per million tokens.", flush=True)
    if args.confirm != "1":
        print("No answers requested. Run with CONFIRM=1 to call the answer model.")
        return 0
    DEFAULT_RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(UTC).strftime("%Y-%m-%dT%H%M%S.%fZ")
    path = DEFAULT_RESULTS_DIR / f"{timestamp}-{args.question_set}-answers.jsonl"
    result = write_answers(cases, dataset_path=dataset_path, repeats=args.repeat, path=path)
    if isinstance(result.error, IncompleteEvalError):
        if result.answer_count:
            print(f"Incomplete results: {path}; {result.error}")
        else:
            print(f"No answers saved; {result.error}.")
    elif result.error is not None:
        print(f"{result.error}. Run make loop-check to see every missing setting.")
    else:
        print(f"Results: {path}")
    return int(result.error is not None)


def write_answers(cases: Sequence[AdjudicationCase], *, dataset_path: Path, repeats: int, path: Path,
                  load_corpus_before_run: bool = True) -> AnswerWriteResult:
    """Answer each question ``repeats`` times, and save every answer in the new file ``path``.

    Returns the answer count and any expected error. A stopped run keeps the answers already paid
    for, and a run that saved none leaves no file. The caller creates the folder.
    Unexpected errors keep their traceback.
    """
    # why: Creating the file before any paid call means a run can never replace another file.
    # Every repeat goes in this one file, because make loop-judge grades only the newest file.
    stream = path.open("x", encoding="utf-8")
    answer_count = 0
    try:
        with stream:
            for repeat in range(repeats):
                try:
                    report = run_adjudication(
                        cases, dataset_path=dataset_path, chroma_dir=DEFAULT_CHROMA_DIR,
                        load_corpus_before_run=load_corpus_before_run and repeat == 0,
                    )
                except IncompleteEvalError as exc:
                    for record in exc.results:
                        stream.write(record.model_dump_json() + "\n")
                        answer_count += 1
                    logger.error("loop_answer_interrupted", extra={"error_type": exc.error_type,
                                                                  "completed_cases": answer_count})
                    return AnswerWriteResult(answer_count, exc)
                except ValueError as exc:
                    logger.warning("loop_answer_configuration_refused", extra={"error_type": type(exc).__name__})
                    return AnswerWriteResult(answer_count, exc)
                except Exception as exc:
                    logger.error("loop_answer_failed", extra={"error_type": type(exc).__name__})
                    raise
                for result in report.results:
                    stream.write(result.model_dump_json() + "\n")
                    answer_count += 1
    finally:
        # why: make loop-judge grades the newest answers file, so a run that saved no answer leaves no file.
        if not answer_count:
            path.unlink(missing_ok=True)
    logger.info("loop_answers_saved", extra={"results_path": str(path), "repeats": repeats,
                                            "answer_count": answer_count})
    return AnswerWriteResult(answer_count)


if __name__ == "__main__":
    raise SystemExit(main())
