# ADR-0027: Keep closed cases separate from the before-and-after comparison

- **Status:** Accepted
- **Date:** 2026-08-26

## Context

Closing an improvement case needs a lasting local check. Adding that case to
`evals/datasets/ring1_cases.jsonl` would also change the denominator used to compare the run before
the change with the run after it. The newly added case would make the later rate easier to improve
even if the product behaviour did not change.

Some repaired answers also need a reviewer-written sentence about what the answer must say. The
stand-in answerer returns the labels it was given, so it cannot judge that sentence. The paid offline
judge can read it with the saved result instead.

## Decision

`evals/datasets/ring1_cases.jsonl` remains the source for all before-and-after rates. `improve
measure` reads two complete runs of that file and saves the six rates plus whole-case changes in its
`measured` event.

`improve close` reads the original comparison case, then writes one new row to
`evals/datasets/regression_cases.jsonl` with those labels and the reviewer's required-answer
sentence. It stops a retrieval, tool, or escalation case unless the paid comparison shows that case
changed from failed to passed and the current free check passes. `make check` runs the file and
fails when a closed case fails. An answer-meaning case first uses a loop-local input for its paid
judge run. Only a passed reviewer-sentence check adds that case to the regression file; a failed
check can return to planning without leaving an unconfirmed row behind.

## Alternatives considered

- **Add the closed case to the comparison file** — rejected because the denominator changes at the
  same time as the product change.
- **Keep a Python test instead of a data row** — rejected because a new case would need a source
  edit for every closure, while the evaluator already reads labels from JSONL.
- **Ask the implementer to supply the answer sentence** — rejected because the code author could
  choose a sentence that matches the change rather than the customer-facing answer a reviewer wants.

## Consequences

- A comparison remains readable even as the regression file grows.
- `dev/loop/cases.jsonl` keeps the published rates without depending on ignored eval artifacts.
- The free check covers the existing retrieval, citation, tool, and escalation labels. Meaning-level
  reviewer sentences wait for the paid offline judge.
