# ADR-0030: Give before-and-after runs a fixed dataset file

- **Status:** Accepted
- **Date:** 2026-09-06

## Context

The agent evaluation dataset gains cases as the product grows. Checking an older paid run
against that growing file rejects the run as incomplete after the first new case.
The loop needs to compare saved runs across later product changes.

## Decision

Use `evals/datasets/comparison_53.jsonl`, a byte-for-byte copy of the current 53 cases,
for loop measurement and original comparison labels. This supersedes only ADR-0027's
clause that `evals/datasets/ring1_cases.jsonl` supplies all before-and-after rates.
[ADR-0027](0027-separate-regression-and-comparison-sets.md) otherwise remains unchanged,
subject to the package and regression-path changes in
[ADR-0028](0028-detach-self-improvement-loop.md).

The agent evaluator keeps its growing dataset default. A person selects the comparison
copy through `EVAL_DATASET` when running paid loop evaluations.

## Alternatives considered

- **A Git tag:** identifies the old dataset but requires extracting it before each run.
  A named file works directly with the existing evaluator and measurement reader.
- **A version field per row:** requires version selection and validation in readers that
  currently accept one dataset file. That machinery is unnecessary for one fixed set.
- **Read the dataset at the fix commit:** ties selection to each change's Git history and
  may select different cases for later fixes. The same named copy keeps runs comparable.

## Consequences

- New agent evaluation cases do not invalidate saved loop comparisons.
- The repository stores two initially identical files; they serve different purposes and
  must not be synchronized as the agent set grows.
- Tests pin the comparison copy's original contents. Replacing its cases requires a new
  comparison decision and new measurements rather than silently changing older rates.
