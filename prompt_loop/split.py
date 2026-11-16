"""Draw held-out questions from the newest graded answers after page 1, and save the draw.

Only questions whose every answer the judge model passed can be drawn. The history file records
which saved-answer bytes supplied the questions, so a retest can ask those same questions again.
"""

from __future__ import annotations

import argparse
import logging
import random
import shlex
from pathlib import Path

from deploydesk.config import configured_answerer_llm_provider, configured_llm_model, load_local_env
from deploydesk.data_version import data_version
from deploydesk.prompting import prompt_version
from prompt_loop import group, history, review
from prompt_loop.history import HELD_OUT_COUNT as HELD_OUT_COUNT
from prompt_loop.judge import DEFAULT_RESULTS_DIR

logger = logging.getLogger(__name__)


def split_questions(results: Path, history_path: Path, *, seed: int) -> tuple[history.Row, int]:
    """Draw ``HELD_OUT_COUNT`` questions from the newest pass, and record the draw.

    Returns the new history row, and how many questions qualified. The history lock stays held from
    the page 1 check until the row is written, so page 1 can't save a choice in between.

    Raises:
        ValueError: A failure has no page 1 choice, too few questions passed, the pass already has
            a draw, or an input file is invalid.
        OSError: A file can't be read or written.
    """
    with history.history_lock(history_path):
        saved, groups_path = group.newest_groups(results)
        answers, judges = review.load_sources(saved)
        rows = history.check_chain(history_path)
        if history.held_out_draw(rows, saved.answers_sha256) is not None:
            raise ValueError("These saved answers already have a held-out draw; keep that draw and run make loop-next.")
        choices = review.problem_answers(groups_path, history_path)
        remaining = len({failure.answer_index for failure in saved.failures} - choices.keys())
        if remaining:
            raise ValueError(f"Failures still without an answer on page 1: {remaining}. Answer them with "
                             "make loop-review, then run make loop-split SEED=<number> again.")
        load_local_env()
        provider, model = configured_answerer_llm_provider(), configured_llm_model()
        version = prompt_version()
        current_data = data_version()
        ids_by_text: dict[str, set[str]] = {}
        failed_ids: set[str] = set()
        failed_texts: set[str] = set()
        for index, answer in enumerate(answers):
            text_key = group.question_hash(answer.question)
            ids_by_text.setdefault(text_key, set()).add(answer.case_id)
            # why: A failed copy excludes its id and text, even when a person calls it a false alarm.
            if group.answer_bucket(answer, judges.get(index), version=version, provider=provider, model=model,
                                   current_data_version=current_data) != "passed":
                failed_ids.add(answer.case_id)
                failed_texts.add(text_key)
        # why: Taking each text's smallest id means neither answer order nor extra copies change the draw.
        eligible = {min(ids) for text_key, ids in ids_by_text.items()
                    if text_key not in failed_texts and ids.isdisjoint(failed_ids)}
        if len(eligible) < HELD_OUT_COUNT:
            raise ValueError(f"Questions the judge model passed: {len(eligible)}. The draw needs {HELD_OUT_COUNT}.")
        chosen = random.Random(seed).sample(sorted(eligible), HELD_OUT_COUNT)
        row = history.append_row("held_out_drawn", history_path=history_path,
                                 answers_file=saved.answers_file, answers_sha256=saved.answers_sha256,
                                 seed=seed, question_ids=chosen)
    logger.info("held_out_questions_drawn", extra={"seed": seed, "answers_file": saved.answers_file,
                                           "held_out_count": len(chosen), "eligible_count": len(eligible)})
    return row, len(eligible)


def main(argv: list[str] | None = None) -> int:
    """Run a seeded draw, and print its counts and the commands that commit it.

    Returns 0 after a draw, and 1 after printing why it refused. Tests pass copies of the results
    folder and the history file. It calls no model and changes no prompt file.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", default="")
    parser.add_argument("--results", type=Path, default=DEFAULT_RESULTS_DIR)
    parser.add_argument("--history", type=Path, default=history.DEFAULT_HISTORY_PATH)
    args = parser.parse_args(argv)
    if not args.seed.strip():
        print("SEED is missing. Run make loop-split SEED=<number>.")
        return 1
    try:
        seed = int(args.seed)
    except ValueError:
        print("SEED must be an integer. Run make loop-split SEED=<number>.")
        return 1
    try:
        row, eligible = split_questions(args.results, args.history, seed=seed)
    except (OSError, ValueError) as exc:
        logger.warning("loop_split_refused", extra={"error_type": type(exc).__name__})
        print(str(exc))
        return 1
    print(f"Questions the judge model passed: {eligible}. Held-out questions drawn: {len(row['question_ids'])}.")
    print(f"Answers file: {row['answers_file']}")
    print(shlex.join(["git", "add", "--", history.display_path(args.history)]))
    print(shlex.join(["git", "commit", "-m", "Record held-out question draw"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
