# ADR-0026: Run the answerer on Sonnet 5 and the judge on Opus 5

- **Status:** Accepted
- **Date:** 2026-08-25
- **Builds on:** ADR-0022, which made the model a run-time choice

## Context

The answerer ran on `claude-haiku-4-5-20251001`. On the 53-case comparison set it answered one
refund question with "No" and then, three sentences later, said the customer would be eligible.
One answer held a conclusion and its opposite. All five graded checks passed, because every check
compares ids and labels and none of them reads what the answer says.

A review cycle classified this as an unsupported answer and added a rule to the answerer prompt:
apply every condition in the retrieved policy before writing a conclusion, give one conclusion
first, and read the answer back before returning it. A paid re-run of the 53 produced the same
contradiction and the same pass rate of 0.87. A test shows the rule reaches the model, so the model
read the instruction and did not follow it.

The same question run against `claude-sonnet-5`, on the same index with the same prompt, was
answered correctly with and without that rule.

## Decision

The answerer runs `claude-sonnet-5`. The offline judge runs `claude-opus-5`. Both are set through
the environment values ADR-0022 introduced, so no code changed.

## Alternatives considered

- **Keep Haiku 4.5 and fix the prompt** — tried, measured, and rejected. The rule reached the model
  and the answer still reversed itself; the pass rate did not move.
- **Keep Haiku 4.5 and add a check that reads the answer** — rejected for now. Every graded check
  compares ids and labels, and the free mock runner replies from those same labels, so a text check
  there would grade the mock instead of the answerer.
- **Leave the judge on Sonnet 5** — rejected. `judge.py` refuses a judge whose provider and model
  match the answerer, and a model reviewing its own output is not an independent read.

## Consequences

- Measured on one run of the 53 with the same index. Retrieval ranks were identical for all 39
  cases that carry chunk labels, so the model is the only thing that changed:
  - pass rate 0.87 to 0.92
  - missed escalations: escalation recall 0.86 to 1.00, so no expected escalation is missed
  - hallucination rate 0.06 to 0.00
  - citation support 0.98 to 1.00
  - escalation precision 0.86 to 0.84, so the model now escalates a few requests that did not
    need it
- One run of the 53 costs $0.1364 to $0.4516, and the median answer takes 2465 ms to 4106 ms.
- One offline judge run costs $1.4296 at Opus 5 prices, against $0.4572 for the previous judge.
- Every published judge agreement rate was measured with Sonnet 5 grading Haiku answers. Those
  numbers do not carry over. Nobody may quote them for this pair until a person labels a fresh
  sample and `python3 -m src.validate report` recomputes them.
- Revisit this when a cheaper model reaches the same escalation recall, or when the cost of a
  comparison run stops being worth the answer quality.
