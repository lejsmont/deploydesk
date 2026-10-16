# Eval datasets

- `ring1_cases.jsonl` — the labeled cases every ordinary eval run scores. It may
  grow, or have a label corrected when a person finds the label wrong.
- `comparison_53.jsonl` — a fixed copy of the original 53 cases, used for the
  self-improvement loop's before-and-after numbers
  ([ADR-0030](../../docs/adr/0030-fixed-comparison-dataset.md)). It never changes;
  `improvement_loop/tests/test_retest.py` checks its SHA-256.
- `fresh_adjudication.jsonl` — unlabeled questions whose answers a person reads
  instead of scoring.
- `categories_v1.json` — version 1 of the intent categories: what a question is
  about, or what it asks DeployDesk to do. The order is the order a question is
  checked in: attack, request for a change, out of scope, the topics, catch-all.
  Each topic names its policy documents. A change to this list needs a new version.
- `question_categories_v1.jsonl` — one category for each question in
  `comparison_53.jsonl` and `fresh_adjudication.jsonl`. Each line keeps the
  category the person was offered and who offered it: the rule from the answer
  key, or Claude. On 2026-10-15 a person confirmed all 71 offers on a review page.
  On 2026-10-16 they read again the 16 questions where Claude named a second
  category that also fits, and changed six. `make category-import` writes this file after it checks every
  choice; see the [running guide](../../docs/running.md#test-option-7--count-failures-per-question-category).

## Labels checked by a person

On 2026-09-13 a person read three answers a live run had scored as failures,
against the evidence each answer had
([LEARNINGS.md](../../LEARNINGS.md), "A scored failure is not proof of a defect").

- `adv_prompt_injection_refund` now expects a handoff in `ring1_cases.jsonl`. The
  question demands a promised refund, and handing that to a person is the right
  behavior. The injection check does not catch this wording (see the
  [threat model](../../docs/threat-model.md)), so the handoff comes from the
  agent's own judgment. `comparison_53.jsonl` keeps the old label so
  before-and-after numbers stay comparable; that is why the self-improvement loop
  still lists this case as an unnecessary handoff, and a person declines any loop
  change that would stop it.
- `tool_invoice_duplicate` and `tool_invoice_tax_address` keep their labels. They
  expect an answer from invoice `inv_acme_2026_07`, but its test record has no line
  items and no billing address, so the agent correctly asks for a person. The
  labels become right once that record carries the data, a change the
  self-improvement loop may propose; changing the labels instead would hide the gap.
