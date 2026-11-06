# Reference run — 2026-11-05

DeployDesk answers billing questions for a support team, with a language model. To know whether a
change makes it better or worse, a human compares its scores before and after the change. Those
scores must come from the same questions, scored the same way. This record is the reference run:
the result that later scores compare with.

On 2026-11-05 a human ran `make eval-live` 3 times, from one commit. Each run answered the frozen
53 eval questions: the 53 questions in [`golden_53.jsonl`](../datasets/golden_53.jsonl), a
question set that never changes.

- **Answer key.** Each question has one. It names the documents a good answer cites and the
  account look-ups it makes. It also says whether DeployDesk must hand off the question: say that
  a billing specialist must answer it, and why.
- **Code checks.** Five checks, which call no model, score each answer against its answer key. An
  answer passes only when all five pass.
- **Why 3 runs.** The answer model, the language model that drafts each answer, can give a
  different answer each time. Three runs show which failures repeat.

[ADR-0049](../../docs/adr/0049-measure-on-the-frozen-53-against-a-reference-run.md) records why
later results compare with this run.

## What ran

| Setting | Value |
| --- | --- |
| Question set | `evals/datasets/golden_53.jsonl`, SHA-256 `faf87153b0847cd5e27c16ec2e68f80edc28eed23604a2471dc8119b3879e2ae` |
| Answer model | Anthropic `claude-sonnet-5-5`, at $2.00 per million input tokens and $10.00 per million output tokens |
| Prompt version | `cac57924d08b`, a fingerprint of DeployDesk's 4 prompt files |
| Search | The bge-small search model, `BAAI/bge-small-en-v1.5`, with a Chroma index on the human's machine |
| Chunk summaries | Each chunk starts with its one-line summary from `data/chunk-summaries.jsonl` |
| Answer window | The answer model reads the top 8 chunks |
| Answer review | Off. None of the 159 answers called the answer-review model |
| Commit | `cd0d215` |

A chunk is one piece of a policy document. The bge-small search model is a small open model that
turns text into numbers, so that chunks with a similar meaning can be found.

## The results

| Run | Passed | Needed handoffs missed | Unneeded handoffs | Median time per question | Model cost | Report |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 51/53 | none | 2 | 2.6 s | $0.4566 | [Run 1](2026-11-05T170038.886709Z-live.md) |
| 2 | 51/53 | none | 2 | 2.6 s | $0.4576 | [Run 2](2026-11-05T170639.749673Z-live.md) |
| 3 | 51/53 | none | 2 | 2.7 s | $0.4539 | [Run 3](2026-11-05T171255.736064Z-live.md) |

- **Cost:** $1.3681 for the 3 runs, or $0.0086 per question.
- **Handoffs:** the answer keys call for 21 handoffs. In each run, DeployDesk made all 21, and 2
  more that no answer key calls for. So it missed none (recall 1.00), and 21 of its 23 handoffs
  were right (precision 0.91).
- **The other four checks** passed on every question in every run:
  - search found the chunks that the answer key names;
  - the answer cited only documents that search found;
  - it cited every document that its answer key needs;
  - it made the look-ups that its answer key names.
- **Search** ranked every wanted chunk the same way in all 3 runs. A wanted chunk is one that a
  question's answer key names; 39 questions name at least one. Every wanted chunk was among the 8
  that the answer model reads. One was 7th: `refunds-policy.md::chunk-0`, for
  `ans_downgrade_credit`.

## What failed

Every failure was an unneeded handoff: DeployDesk handed off a question that its answer key says
it could answer. Only the handoff check failed. In each case the answer model chose the handoff;
no code rule made it.

| Question | Failed in | What DeployDesk did |
| --- | --- | --- |
| `tool_invoice_duplicate`: "For invoice inv_acme_2026_07, did it show duplicate charges that support can fix?" | 3 of 3 runs | It read the invoice. It said that the record lists no line items, so it can't confirm a duplicate charge. It added that support can't change a finalized invoice, then handed off. |
| `tool_signed_order`: "Before changing plan terms, is customer cus_globex on a signed order form?" | 2 of 3 runs: runs 2 and 3 | It read the subscription and answered yes. Then it handed off, because the policy says a signed order form needs a billing specialist before any change. |
| `ans_plan_features`: "Which plan includes SLA tracking and audit logs?" | 1 of 3 runs: run 1 | It said that the policy describes no single plan with both, and handed off. In runs 2 and 3 it answered without a handoff. |

A human checked the handoff answer keys of the first two questions again on 2026-11-04, beside their
evidence:

- `tool_invoice_duplicate`: the human agreed with the answer key, which expects no handoff.
- `tool_signed_order`: the human changed the answer key to expect no handoff. The question only
  asks; the customer hasn't asked to change the plan yet.

[The question files' README](../datasets/README.md#answer-keys-a-person-corrected) lists those
decisions.

## What a human checked

On 2026-11-06 a human checked all 53 answers that the answer model gave in run 1. They read each
answer beside its evidence, and found 1 answer that its evidence doesn't support.

**Question** (`ans_plan_features`): Which plan includes SLA tracking and audit logs?

**Answer:**

> No single self-service plan is described as including both. Growth includes service-level
> agreement (SLA) tracking, along with customer satisfaction surveys and reporting. Scale includes
> audit logs, along with advanced routing, sandbox workspaces, and priority support. The context
> does not say that Scale also includes SLA tracking. It says Scale adds controls on top of the
> earlier plans, but it does not explicitly state that the plans are cumulative, so I can't confirm
> that Scale has both. Concierge Support is a separate partner add-on and does not provide
> DeployDesk audit logs. If you need confirmation that Scale includes SLA tracking, please escalate
> to billing support.

The human's decisions are in
[`review-decisions-f620cd55d80c.jsonl`](../adjudications/review-decisions-f620cd55d80c.jsonl).

## What it can't show

- **Claims in runs 2 and 3.** No human checked those answers, and no code check reads claims. An
  answer passes the code checks when it cites the right documents, makes the right look-ups and
  makes the right handoff decision. A claim in it can still lack support.
- **Questions outside the 53.** The 18 questions in `fresh_adjudication.jsonl` have no answer
  key. They are the prompt loop's questions: the judge model, a language model, grades their
  answers, and code doesn't score them.
- **A rate for a failure that comes and goes.** `tool_signed_order` failed in 2 of 3 runs, and
  `ans_plan_features` in 1. Three runs show that these failures vary, not how often they happen.
- **The deployed service.** These runs call DeployDesk's Python code directly. They don't
  measure the cloud service or its network delay.

## Inputs

Git leaves saved answers out of the repository, so they stay on the human's machine. These hashes
let a later check match them.

| File | SHA-256, first 12 characters |
| --- | --- |
| `evals/datasets/golden_53.jsonl` | `faf87153b084` |
| `data/chunk-summaries.jsonl` | `739cf104e73a` |
| `evals/results/2026-11-05T170038.886709Z-live.jsonl` | `f620cd55d80c` |
| `evals/results/2026-11-05T170639.749673Z-live.jsonl` | `a62137198a23` |
| `evals/results/2026-11-05T171255.736064Z-live.jsonl` | `18aafe7f07eb` |

To run it again, follow
[test option 4 in the running guide](../../docs/running.md#test-option-4--quality-scores-with-a-real-model).
It lists the API key and prices that each run needs.

```bash
# Answer and score the frozen 53 eval questions with the real answer model, once
make eval-live
```
