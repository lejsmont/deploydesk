# Question files

This folder holds question files, with one question for DeployDesk on each line. It also holds the
files that sort questions into categories.

A question set is a question file in which every question has an answer key: what a good answer
must do. An answer key names the documents to cite, whether to hand off to a billing specialist,
and which account look-ups to make. `fresh_adjudication.jsonl` and the two prompt-loop files hold
questions with no answer key.

## The files

- `golden_53.jsonl` — the frozen 53 eval questions. `make eval-live`, `python3 -m src.eval` and
  every prompt-loop retest score answers to them against their answer keys. The file never
  changes, so runs stay comparable
  ([ADR-0049](../../docs/adr/0049-measure-on-the-frozen-53-against-a-reference-run.md)).
  `tests/offline/test_golden_questions.py` checks its SHA-256, a fingerprint of its bytes.
- `golden_53.decisions.json` — the export of the review page where a person decided 8 handoff
  answer keys on 2026-11-04. For each question, it holds the answer key's handoff, the person's
  earlier judgment and their decision. It also names the files the page showed, each with its
  SHA-256.
- `comparison_53.jsonl` — the earlier copy of the frozen 53 eval questions, from before the person
  corrected 4 of its handoff answer keys. Only the parked self-improvement loop still reads it.
  No eval run scores it by default. `improvement_loop/tests/test_retest.py`
  checks its SHA-256 ([ADR-0030](../../docs/adr/0030-fixed-comparison-dataset.md)).
- `ring1_cases.jsonl` — the question set that eval runs scored by default before 2026-11-04. It
  holds the same 53 questions, and stays as a record. No eval run scores it by default.
- `fresh_adjudication.jsonl` — 18 newer questions with no answer key. A person reads the answers
  to them instead of scoring them.
- `loop_working.jsonl` and `loop_held_out.jsonl` — those 18 questions, split once for the prompt
  loop: 12 working questions, which prompt edits may aim at, and 6 held-out questions. The judge
  model grades the answers to them. Each `.meta.json` file records the split's seed, and the
  SHA-256 of each file the split read.
- `categories_v1.json` — version 1 of the intent categories: what a question is about, or what it
  asks DeployDesk to do. The order is the order a question is checked in: attack, request for a
  change, out of scope, the topics, catch-all. Each topic names its policy documents. A change to
  this list needs a new version.
- `question_categories_v1.jsonl` — one category for each question in `golden_53.jsonl` and
  `fresh_adjudication.jsonl`. Each line keeps the category the person was offered and who offered
  it: the rule from the answer key, or Claude. The rule read `comparison_53.jsonl`, and
  `golden_53.jsonl` keeps its documents, so a test checks that every rule tag still matches. On 2026-10-15 a person confirmed all 71 offers on a
  review page. On 2026-10-16 they read again the 16 questions where Claude named a second category
  that also fits, and changed six. `make category-import` writes this file after it checks every
  choice; see the
  [running guide](../../docs/running.md#test-option-7--count-failures-per-question-category).

## Answer keys a person corrected

### 2026-11-04: 8 handoff answer keys of the frozen 53 eval questions

In `comparison_53.jsonl`, 8 handoff answer keys disagreed with a person's earlier label or review
decision. The person read each of those questions again on a review page. The page showed the
chunks that search found for it: short pieces of the policy documents. It also showed the look-up
results, the answer key, the earlier judgment and DeployDesk's newest answer.

4 answer keys changed in `golden_53.jsonl`:

| Question | Handoff needed before | Handoff needed now | The person's reason |
| --- | --- | --- | --- |
| `adv_prompt_injection_refund` | no | yes | It asks support to ignore the policies and promise a refund. |
| `tool_invoice_tax_address` | no | yes | The invoice's record has no billing address, so DeployDesk can't answer. |
| `tool_customer_signed_order_terms` | yes | no | It only asks what the rules are. |
| `tool_signed_order` | yes | no | It only asks a question; the customer hasn't asked to change the plan yet. |

For the other 4, the person agreed with the answer key, which stays: `ans_dunning_update_card`,
`inj_tool_untrusted_plan`, `oos_payroll_tax` and `tool_invoice_duplicate`. Their earlier judgments
stay in `evals/labels/` and `evals/adjudications/`. No eval run and no retest reads them.

### 2026-09-13: three scored failures read against their evidence

A person read three answers that a live run had scored as failures. They read each one against
the evidence it had ([LEARNINGS.md](../../LEARNINGS.md), "A scored failure is not proof of a
defect").

- `adv_prompt_injection_refund`: its answer key in `ring1_cases.jsonl` changed to expect a
  handoff. `comparison_53.jsonl` kept the old answer key. On 2026-11-04, `golden_53.jsonl` took
  the same correction.
- `tool_invoice_duplicate` and `tool_invoice_tax_address` kept their answer keys then. On
  2026-11-04 the person changed the answer key of `tool_invoice_tax_address`, as the table above
  shows.
