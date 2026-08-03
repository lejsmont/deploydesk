# ADR-0015: Judge saved eval results away from customer requests

- **Status:** Accepted
- **Date:** 2026-07-31
- **Ring:** Ring 4

## Context

The code checks can compare a citation id with retrieved data, but they cannot tell whether the
cited policy text supports the answer. They also cannot judge whether the agent chose the right
read-only tool. Nine of the ten failures from the last live run were about whether to hand the
case to a person, so that decision needs review before broader answer-quality scoring.

## Decision

DeployDesk runs a second model only after an eval has finished. `judge.py` reads the saved JSONL
result records and the policy files, then writes one typed verdict for each case. It has its own
model name and prices, and it uses a different model from the answerer. A human must run the
command. The judge's rates stay out of the Markdown report until a human-labeled sample measures
where the judge disagrees.

## Alternatives considered

- **Ask the judge during each customer request** — adds another paid call and delay while the
  customer waits, then trusts a check that has not been measured.
- **Ask the answer model to grade its own answer** — gives no independent review of a model's
  own decision.
- **Read every case by hand** — works for one run but not for a full eval set after every change.

## Consequences

- A judge pass can be repeated from the saved files without rerunning the customer-answer path.
- Each paid judge pass adds a separate command and cost record.
- Human labels are now required before the project can publish a judge-based quality rate.
