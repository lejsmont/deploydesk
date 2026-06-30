# Skill: eval-runner 

## Procedure
1. Run `evals/datasets/*.jsonl`.
2. Score: deterministic assertions first, LLM-judge (with a written rubric) second.
3. Report table: pass-rate, retrieval faithfulness, citation support, tool-call correctness, escalation accuracy, cost/run, p50 latency.
4. Regression gate: compare to the previous run; flag any drop.
5. Write `evals/reports/<date>.md`; note what failed and the likely cause.

## Principle
Prefer code-based grading where a deterministic check exists. Validate the judge on a small labeled set before trusting it.