# ADR-0041: Remove unused patch-first commands

- **Status:** Accepted
- **Date:** 2026-09-30
- **Ring:** 6
- **Supersedes:** The "Replace the older ledger" alternative in ADR-0023

## Context

The current improvement flow saves a plan before an implementer writes a patch.
Older proposal and ledger commands remained beside that flow because ADR-0023
said existing patch-first records needed a reader. Git history contains no
`ledger.jsonl` at any path and no patch-first proposal under `dev/` or
`improvement_loop/data/`. Keeping commands for records that were never saved
gave readers two apparent ways to run the same review.

## Decision

Remove the unused proposal and ledger commands and require planned proposals
to contain the planner's change and instruction. Keep `retest.py` to calculate
frozen-case rates and changed cases for `improve measure`. The dated
`events.jsonl` file remains the improvement history.

## Worked examples

### A planner saves a plan before code exists

1. A person approves a recommendation for a saved case.
2. The planner supplies a proposed change, an implementer instruction, and an
   expected rate movement to `improve plan`.
3. `improve.py` saves the plan and its dated event without a patch. The person
   can read the saved instruction before approving implementation.

Test: `test_plan_case_writes_a_prompt_without_a_patch_for_an_approved_case`
in [`improvement_loop/tests/test_improve.py`](../../improvement_loop/tests/test_improve.py).

### A measured change uses saved comparison runs

1. An implementer returns an approved patch, and a person supplies two complete
   comparison runs to `improve measure`.
2. `retest.py` reads the frozen case results, calculates before-and-after rates,
   and lists cases whose pass result changed.
3. `improve.py` saves those values in the measurement event. The command reports
   whether the planner's predicted rate moved as expected.

Test: `test_measure_records_all_frozen_rates_prediction_and_case_movements`
in [`improvement_loop/tests/test_improve.py`](../../improvement_loop/tests/test_improve.py).

### An old patch-first proposal cannot load

1. A caller presents proposal JSON with `applied_diff` but no proposed change or
   implementer instruction.
2. `ImprovementProposal` refuses the record because the two plan fields are
   missing.
3. The caller sees a validation error instead of a made-up plan.

Test: `test_improvement_proposal_rejects_a_patch_first_record_without_a_planner_prompt`
in [`improvement_loop/tests/test_proposals.py`](../../improvement_loop/tests/test_proposals.py).

## Alternatives considered

- Keep the old commands in case a record appears later: Git history contains no
  saved record for them, and an unused command suggests a supported review path.
- Convert an old patch-first record to a plan: a patch cannot supply the planner's
  original instruction or the person's earlier decision.

## Consequences

Readers have one command flow for review and one dated event file. The loop still
calculates rates from saved results through `retest.py`. A future imported
patch-first record would need an explicit migration decision before the current
schema could read it.
