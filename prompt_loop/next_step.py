"""Print where the prompt loop stands, and the next command. Calls no model and writes no file."""

from __future__ import annotations

import argparse
from pathlib import Path

from prompt_loop import group, history, judge, retest, review
from prompt_loop.retest import git


def _paid(target: str) -> str:
    return f"make {target}, to see the cost, then make {target} CONFIRM=1."


def next_step(root: Path) -> tuple[str, str]:
    """Return a line saying where the loop stands, and the next command.

    It checks states in order, and returns the first that applies. The first four come from
    the history file: a prompt file that differs from it, an applied edit with no result, a retest
    waiting for page 3, and an approved edit. The rest follow the newest saved answers through the
    judge, page 1, the held-out draw, the proposer and page 2. With nothing waiting, the next step is new answers.

    Raises:
        ValueError: The history file is missing or broken, or a saved file is invalid.
        OSError: A file can't be read.
    """
    path = root / "prompt_loop/data/history.jsonl"
    prompts = root / "src/deploydesk/prompts"
    rows = history.check_chain(path)
    for name, text in history.replay(path).items():
        if (prompts / name).read_bytes() != text.encode():
            return "A prompt file differs from the history", f'make loop-record-edit FILE={name} REASON="explain the hand edit"'
    applied = retest.waiting_change(rows, "applied")
    if applied:
        return f'{applied["change_id"]} is applied with no retest result; a retest may be running', "if no retest is running, " + retest.restore_command(applied)
    waiting = retest.waiting_change(rows, "retested")
    if waiting:
        return f'{waiting["change_id"]} is waiting for your decision on page 3', "make loop-result"
    approved = retest.approved_edit(rows)
    if approved:
        command = _paid("loop-retest")
        paths, history_only = retest.tree_changes(git(root, "status", "--porcelain", "--untracked-files=all"))
        if history_only:
            commands = retest.commit_history_commands().splitlines()[1:]
            command = " && ".join(commands) + ", then " + command
        elif paths:
            command = "commit or remove these first: " + ", ".join(paths) + ", then " + command
        return f'{approved["change_id"]} is approved and waiting for a retest', command
    results = root / "evals/results/loop"
    try:
        judge.newest_file(results, "answers")
    except ValueError:
        return "No saved answers", _paid("loop-answer")
    _, judge_path = group.newest_pass(results)
    if judge_path is None:
        return "The newest saved answers have no verdicts file", _paid("loop-judge")
    groups_path = judge_path.with_name(judge_path.name.removesuffix("-judge.jsonl") + "-groups.json")
    if not groups_path.exists():
        return "The newest failures need review on page 1", "make loop-review"
    saved = group.GroupsFile.model_validate_json(groups_path.read_bytes())
    choices = review.problem_answers(groups_path, path)
    if any(failure.answer_index not in choices for failure in saved.failures):
        return "A failure has no answer on page 1", "make loop-review"
    real = {failure.answer_index for failure in saved.failures if choices[failure.answer_index]}
    proposals = review.proposal_rows(review.proposals_path(groups_path))
    # why: Proposer outcomes without a draw come from passes run before draws existed.
    if real and not proposals and history.held_out_draw(rows, saved.answers_sha256) is None:
        return "The newest saved answers need a held-out draw", "make loop-split SEED=<number>"
    if any(real.intersection(item.failures) and proposals.get(item.id, {}).get("status") != "proposed"
           for item in saved.groups):
        return "A group with a real failure has no usable reply", _paid("loop-propose")
    decisions = {row["change_id"] for row in rows if row["kind"] == "fix_decision"}
    if any(row["kind"] == "suggested" and row["change_id"] not in decisions
           for row in review.proposal_changes(proposals, rows)):
        return "A suggested prompt edit has no choice on page 2", "make loop-review"
    return "The saved answers have no further step waiting", _paid("loop-answer")


def main(argv: list[str] | None = None) -> int:
    """Run ``make loop-next``: print the two lines, or the reason a file can't be read and return 1."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=history.ROOT)
    args = parser.parse_args(argv)
    try:
        state, command = next_step(args.root)
    except (ValueError, OSError) as exc:
        print(str(exc))
        return 1
    print(f"Where the loop stands: {state}.")
    print(f"Next: {command}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
