# Skill: eval-runner 

## Procedure
1. Run `evals/datasets/*.jsonl`.
2. Score: assertions decided in code first, LLM-judge (with a written rubric) second.
3. Report table: pass-rate, retrieval faithfulness, citation support, tool-call correctness, escalation accuracy, total cost, p50 latency.
4. Regression gate: compare to the previous run; flag any drop.
5. Write `evals/reports/<date>.md`; note what failed and the likely cause.

## Corpus authoring (distractors & near-misses)
Every `data/corpus/*.md` document must read as an in-world source: state the
product rule, effective dates, and which products it covers, in ordinary policy prose.
Keep notes on where a document came from, why it is in the eval set, and what role it
plays in
[`data/data-sources.md`](../../data/data-sources.md), not text a model can
retrieve. A superseded policy names its supersession and an adjacent product
names its scope; neither self-labels as a distractor, near-miss, fictional
document, or evaluation artifact. Before accepting corpus changes, satisfy the
[`test_corpus_docs_exclude_editorial_metadata`](../../tests/test_corpus.py)
gate.

## Principle
Prefer code-based grading wherever a check can be written in code. Validate the judge on a small labeled set before trusting it.
