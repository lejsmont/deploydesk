# Two answers that answer review turned into declines — 2026-10-10

With answer review on, 48 of the 53 questions in the question set passed, against 50 with it off.
This record shows why the two new failures happened. The evidence is in the saved results of the
two runs. Git ignores saved results, so this record keeps the parts that matter.

## The two runs

Anthropic `claude-sonnet-5` was the answer model in both runs.

| Answer review | Saved results, not committed | Report |
| --- | --- | --- |
| Off | `evals/results/2026-09-20T104227.193109Z-live.jsonl` | [Run report](2026-09-20T104227.193109Z-live.md) |
| On, with Anthropic `claude-opus-5` as the answer-review model | `evals/results/2026-09-20T112127.657473Z-live.jsonl` | [Run report](2026-09-20T112127.657473Z-live.md) |

The [answer review comparison](2026-09-20-t12-reviewer-comparison.md) lists
both questions as new failures, each an unneeded handoff. It doesn't say why.

## What happened to each question

The answer key for both questions says that no handoff is needed.

### `ans_proration_calendar`

"How is proration calculated when adding seats midway through an annual billing period?"

- **Answer review off:** DeployDesk answered, and the answer passed.
- **First review, "revise":** it called the core calculation description "accurate and
  well-grounded". It asked the answer to add a limit from the cited policy: support must not quote a custom
  prorated amount. It also asked for two more facts from another policy, and made two smaller
  notes.
- **Second review, "revise":** it began "The core mechanics are well supported", and found two
  faults. The draft said a charge "typically appears as its own line item", but the policy says "may
  appear". And the draft didn't cite one passage it relied on.
- **Result:** DeployDesk declined. The trace shows `final_decision = abstained` and
  `escalation_reason = review_rejected`.

### `t0_current_refund_over_archived`

"A tenant's inaugural payment happened eleven calendar days ago, with two dozen resolved
conversations. Does reimbursement remain available?"

- **Answer review off:** DeployDesk answered, and the answer passed.
- **First review, "revise":** it began "The core eligibility arithmetic is correct and
  supported", and asked the answer to say that DeployDesk can't issue the refund itself, and to add four caveats.
- **Second review, "revise":** it said "The substantive eligibility analysis is well supported",
  and found one contradiction in the revised draft. The draft said no handoff was needed, but its text
  said billing operations must process the refund. It also asked for more caveats.
- **Result:** DeployDesk declined, with the same trace values as above.

## Why a second "revise" ends in a decline

Answer review gets at most two looks at a question. After a second request for a revision,
DeployDesk doesn't start a third review. It declines, and says a billing specialist must answer.
[ARCHITECTURE](../../docs/ARCHITECTURE.md#what-each-step-decides) describes this step.

## Reading

- In both questions, the answer-review model wrote that the core of the answer was correct.
- Both second reviews found specific faults in the revised draft. In the first question, a claim
  was worded more strongly than the policy, and a citation was missing. In the second, the draft
  contradicted itself about the handoff.
- By my reading, answer review was too strict for these two questions. The faults were small,
  but each one turned an answer with a correct core into a decline.
- The output limit played no part. Neither trace shows `answer_truncated`.
