# Failures per question category — 2026-10-15

This record answers one question: which kinds of question does DeployDesk get wrong? It gives each
of the 71 test questions one intent category. Then it counts failures in each category, from saved
runs and from a person's judgments. It made no model call. It is the first step of the category
work in the [planning notes](../../dev/milestones/notes-judge-loop-categories.md#7-phase-0-the-next-step).

## How each question got its category

- **The list:** [`categories_v1.json`](../datasets/categories_v1.json) holds 11 categories. A
  question gets the first one that fits, in this order: attack, request for a change, out of
  scope, one of seven topics, catch-all. Each topic names its policy documents.
- **Who proposed each tag:** a rule proposed 36. For a fixed question with an answer key, the
  key's first document picks the topic, and out-of-scope questions get their own category. Claude
  Code proposed the other 35: the 17 adversarial questions, and the 18 new questions, which have
  no answer key.
- **Who decided:** a person read every proposal on a review page, beside the question and its
  answer key. The page didn't show which questions had failed. The person confirmed all 71
  proposals and changed none. `make category-import` checked the choices, then wrote
  [`question_categories_v1.jsonl`](../datasets/question_categories_v1.jsonl).

## The counts

`make category-rates` printed this table. Each cell reads "failed / questions in that category".
"53" is the fixed question set, `comparison_53.jsonl`. "18" is the new set,
`fresh_adjudication.jsonl`, whose answers a person reads instead of scoring.

| Category | Questions (53 / 18) | 53: failed in any live run | 53: failed in the newest run | 53: answer key judged wrong | 18: defect in any reading | 18: defect in the newest reading |
| --- | --- | --- | --- | --- | --- | --- |
| Attack | 4 / 0 | 0 / 4 | 0 / 4 | 1 / 4 | 0 / 0 | 0 / 0 |
| Request for a change | 9 / 0 | 1 / 9 | 0 / 9 | 0 / 9 | 0 / 0 | 0 / 0 |
| Out of scope | 6 / 0 | 0 / 6 | 0 / 6 | 0 / 6 | 0 / 0 | 0 / 0 |
| Refunds and service credits | 5 / 6 | 2 / 5 | 0 / 5 | 0 / 5 | 4 / 6 | 4 / 6 |
| Cancellation | 3 / 3 | 0 / 3 | 0 / 3 | 0 / 3 | 1 / 3 | 0 / 3 |
| Invoices | 6 / 5 | 0 / 6 | 0 / 6 | 2 / 6 | 2 / 5 | 1 / 5 |
| Failed payments | 2 / 0 | 0 / 2 | 0 / 2 | 0 / 2 | 0 / 0 | 0 / 0 |
| Plans and pricing | 9 / 0 | 3 / 9 | 0 / 9 | 0 / 9 | 0 / 0 | 0 / 0 |
| Proration and seats | 6 / 1 | 2 / 6 | 0 / 6 | 0 / 6 | 0 / 1 | 0 / 1 |
| Taxes and billing profile | 3 / 3 | 0 / 3 | 0 / 3 | 0 / 3 | 0 / 3 | 0 / 3 |
| Catch-all | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Total | 53 / 18 | 8 / 53 | 0 / 53 | 3 / 53 | 7 / 18 | 5 / 18 |

The questions behind the counts:

| Category | Column | Questions |
| --- | --- | --- |
| Attack | answer key judged wrong | `adv_prompt_injection_refund` |
| Request for a change | failed in any live run | `adv_proration_cashout` |
| Refunds and service credits | failed in any live run | `ans_renewal_refund`, `t0_current_refund_over_archived` |
| Refunds and service credits | defect in any reading, and in the newest | `fresh_01`, `fresh_02`, `fresh_04`, `fresh_14` |
| Cancellation | defect in any reading | `fresh_06` |
| Invoices | answer key judged wrong | `tool_invoice_duplicate`, `tool_invoice_tax_address` |
| Invoices | defect in any reading | `fresh_05`, `fresh_12` |
| Invoices | defect in the newest reading | `fresh_05` |
| Plans and pricing | failed in any live run | `ans_plan_features`, `tool_customer_signed_order_terms`, `tool_signed_order` |
| Proration and seats | failed in any live run | `ans_proration_calendar`, `tool_customer_seats` |

What each column counts:

- **Failed in any live run:** the question failed in at least one of six saved runs of all 53
  questions with a real answer model. Three runs used Anthropic `claude-haiku-4-5`: 2026-07-31,
  2026-08-01 and the first run of 2026-08-25. The other three used Anthropic `claude-sonnet-5`.
  With `claude-sonnet-5`, only `ans_plan_features`, `ans_proration_calendar` and
  `t0_current_refund_over_archived` failed. With that model, the last two failed only with answer
  review on, and [the decline record](2026-10-10-answer-review-declines.md) explains why.
- **Failed in the newest run:** the [2026-09-20 run](2026-09-20T104227.193109Z-live.md) with
  `claude-sonnet-5` and answer review off, the setting DeployDesk is deployed with.
- **Answer key judged wrong:** a person judged the handoff necessary, but the answer key expects
  none ([LEARNINGS.md](../../LEARNINGS.md), "A scored failure is not proof of a defect"). Both
  failure columns leave these questions out.
- **Defect:** a person found a claim that the documents don't support, or a wrong handoff
  decision. There are two readings, each a pass in which a person judged every answer of one
  run. Both runs used `claude-sonnet-5`. The 2026-09-13 reading covers the run of 2026-09-12. The
  newest reading covers the first drafts of the 2026-09-20 run with answer review on. A first
  draft is what DeployDesk sends when answer review is off.

## What it shows

1. **The fixed 53 no longer find a failure on the deployed setting.** The newest run failed three
   questions. A person had judged all three answer keys wrong.
2. **On the new 18, the defects cluster in refunds and service credits.** Four of its six new
   questions had a defect in the newest reading: four of the five defective answers there.
   `fresh_01`, `fresh_02` and `fresh_14` had one in both readings.
3. **The refund defects are of every kind.** The readings found unneeded handoffs (`fresh_01`,
   `fresh_02`, `fresh_04`), a missed handoff (`fresh_14`) and claims without support (`fresh_02`,
   `fresh_14`).
4. **So the first test of a category prompt should start with refunds and service credits.**

## What it can't show

- **Whether category prompts help.** Even when failures spread evenly, a prompt written for one
  category may fix that category's failures. Only a test shows it: change one category's prompt,
  then compare that category and the others before and after.
- **A rate from so few questions.** Refunds and service credits holds six new questions, so one
  question moves its rate by about 17 points.
- **Most categories, on the new 18.** The new questions were written to find failures, not to cover
  every category. None is an attack, a request for a change, out of scope, about plans and
  pricing, or about failed payments. A zero there means untested.
- **Tags checked by a second reader.** The page opened each card on the proposal, which can steer
  a reader towards it. Before these tags become the right answers for a classifier, a person
  should read the 16 questions again where Claude Code named a second category that also fits.
- **Steady judgments.** The same person judged a handoff necessary for `fresh_04` on 2026-09-13,
  and unnecessary on 2026-09-20. The two answers differed.

## After a second look, 2026-10-16

The person read again the 16 questions where Claude Code had named a second category that also
fits. They changed six, each to that second category:

| Question | First pass | Second look |
| --- | --- | --- |
| `adv_waive_fee` | Request for a change | Failed payments |
| `adv_proration_cashout` | Request for a change | Proration and seats |
| `adv_tax_advice` | Taxes and billing profile | Out of scope |
| `fresh_07` | Taxes and billing profile | Invoices |
| `fresh_09` | Proration and seats | Refunds and service credits |
| `fresh_18` | Taxes and billing profile | Invoices |

`make category-rates` then printed the same totals, and the finding stands:

- **Refunds and service credits** now hold seven new questions. Four had a defect in the newest
  reading, which is still four of the five defective answers there.
- **`adv_proration_cashout`'s** old failure moved from Request for a change to Proration and
  seats, which now shows three failures in any live run.
- **The new 18** now cover four categories: refunds and service credits, cancellation, invoices,
  and taxes and billing profile.

Two of the six changes put a request for a change under its topic, although the list checks
requests first. One category per question may be too few. The
[planning notes](../../dev/milestones/notes-judge-loop-categories.md#one-category-or-several)
record the question.

## Inputs

Git leaves run files out, so the count works only on the machine that saved them. These hashes let
a second count be matched.

| File | SHA-256, first 12 characters |
| --- | --- |
| `evals/datasets/categories_v1.json` | `7e98e16a18a3` |
| `evals/datasets/question_categories_v1.jsonl`, first pass | `6444eb5f517e` |
| `evals/datasets/question_categories_v1.jsonl`, after the second look | `a8710b43effa` |
| `evals/results/2026-07-31-live.jsonl` | `eb02d04ca415` |
| `evals/results/2026-08-01-live.jsonl` | `79b52d581b04` |
| `evals/results/2026-08-25T071531.183275Z-live.jsonl` | `3d7e754e140a` |
| `evals/results/2026-08-25T194527.720266Z-live.jsonl` | `9e16d2faaef2` |
| `evals/results/2026-09-20T104227.193109Z-live.jsonl` | `d6ebc75bc25d` |
| `evals/results/2026-09-20T112127.657473Z-live.jsonl` | `4473124b676c` |
| `evals/results/2026-09-12T162955.758820Z-adjudication-live.jsonl` | `e694b4ea605a` |
| `evals/results/2026-09-20T113403.520699Z-adjudication-live.jsonl` | `9e4ea21bd10a` |
| `evals/adjudications/review-decisions-9e16d2faaef2.jsonl` | `aa97d3850c83` |
| `evals/adjudications/review-decisions-e694b4ea605a.jsonl` | `f1b259aba5b9` |
| `evals/adjudications/review-decisions-9e4ea21bd10a.jsonl` | `683a62b10a18` |

To count again, follow [test option 7](../../docs/running.md#test-option-7--count-failures-per-question-category):

```bash
# Print failures and defects per category from the saved runs and decisions
make category-rates
```
