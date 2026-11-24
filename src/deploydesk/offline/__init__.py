"""Offline evaluation, review, validation, and summary commands."""

from pathlib import Path

FROZEN_QUESTIONS_PATH = Path("evals/datasets/golden_53.jsonl")

# why: The averages of the 54 answers in these three files, rounded up. Git ignores the files;
# evals/reports/2026-10-21-sonnet-5-5-judge-check.md records the runs:
# evals/results/loop/2026-10-20T155839.699570Z-fresh_adjudication-answers.jsonl
# evals/results/loop/2026-10-20T185258.900753Z-fresh_adjudication-answers.jsonl
# evals/results/loop/2026-10-20T185946.621209Z-fresh_adjudication-answers.jsonl
# Re-measure after changes to the answer model or prompt files.
ESTIMATED_INPUT_TOKENS = 4669
ESTIMATED_OUTPUT_TOKENS = 873
