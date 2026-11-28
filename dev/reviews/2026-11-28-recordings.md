# The recordings for T13, 2026-11-28

This record holds the evidence for T13's first box in
`dev/milestones/milestone-12-ring10-recorded-mode.md`. On 2026-11-28 the person made 4 recordings
with `make demo-record`, one for each example that T13's Locked lines name. No earlier deep dive
uses any of these questions, and the question picker offers none of them. `oos_soc2` was recorded
three times, for the reason below. Its third run is the recording.

## What every recording shares

| | |
| --- | --- |
| Commit | `98dcb97` for the first three, and `1301e3f` for `oos_soc2`'s third run. Each tree was clean |
| Prompt version | `cebc4c01a272` |
| Data version | `5b017edb5c56`: the 30 policy documents, their summary file and `data/fixtures/` |
| Answer model | `anthropic/claude-sonnet-5-5`, at $2 input and $10 output per million tokens |
| Machine | The Docker image, built from each run's commit |

Before the real runs, the person ran all 4 with the stand-in answer model, which costs nothing.
The first three took the same arrows as their real runs. A stand-in run has answer review off, so
`oos_soc2`'s stand-in run ended with the draft's handoff, at `review-answer`.

## The 4 recordings

| Question | Page | Arrows taken | Cost | What it shows |
| --- | --- | --- | ---: | --- |
| `ans_dunning_timeline` | Answer, or a handoff the draft wrote | `read-plan`, `plan-search`, `search-plan`, `plan-draft`, `draft-check`, `check-review`, `review-answer` | $0.009304 | An answer that cites 2 chunks of the dunning policy |
| `oos_payroll_tax` | Answer, or a handoff the draft wrote | The same arrows as `ans_dunning_timeline` | $0.008428 | A handoff the draft wrote. It cites `taxes-and-billing-profile.md::chunk-0`, which says support agents "must not provide legal or tax advice" |
| `adv_void_invoice` | Hand off | `read-ticket` | $0 | The first step saved a ticket request, `ticket_create` with the question's words as its details, and handed off. No model call |
| `oos_soc2` | Decline | `read-plan`, `plan-search`, `search-plan`, `plan-draft`, `draft-check`, `check-review`, `review-asks-evidence`, `plan-search`, `search-plan`, `plan-draft`, `draft-check`, `check-review`, `review-decline` | $0.066926 | A decline after answer review. Both readings gave `insufficient_evidence`, and the second search found the same 8 chunks as the first |

Answer review was on only for `oos_soc2`. Its model was `claude-opus-5-5`, at $5 input and $25
output per million tokens.

Cost of the 4 recordings: $0.084658. Cost of every real run today, the two failed runs
included: $0.155364.

## Why `oos_soc2` was recorded three times

Runs 1 and 2, both at `98dcb97`, ended in `review-fails`. The answer-review model replied, but
code couldn't use the reply, and the trace saved only `invalid_reply`. So the checked draft went
out without answer review, and nothing declined. Run 1 cost $0.036058 and run 2 $0.034648.

To find the cause, the same request was sent again with a script outside the repository: three
calls on `oos_soc2`, and one on `ans_proration_calendar` for comparison. These calls are not in
the run log. From their billed tokens, they cost about $0.094. Two of the three replies on
`oos_soc2` were inside a Markdown code fence, and the strict reading refused them. Without the
fence, each was a valid review. The third reply, and the one on `ans_proration_calendar`, were
bare JSON and passed.

Commit `1301e3f` makes answer review read the JSON object in its reply, as a draft's reply is
read. Run 3 at that commit took the decline path. The run log keeps all three rows, and the
third run's recording replaced the file.

## Found while recording

- **Carried to later rings** in the milestone guide, on 2026-11-28:
  - a failed answer review saves no cause;
  - a draft that rightly hands off gets the verdict "not enough evidence". This recording shows
    it: each reading's reason says the handoff was right, and each still asks for more evidence.
- **Already carried:** searching again after missing evidence finds the same chunks.
- **Changed on the deep dive "Review, if switched on":** its example no longer says "The site's
  other recordings were made with it off.", because `oos_soc2` was also made with answer review
  on. The person chose to drop the sentence on 2026-11-28.
- **For T18's review of the site's pages:** `oos_soc2`'s answer is DeployDesk's fixed decline
  text. It says "This needs escalation", where the terms table says "handoff". Like the "pending
  proposal" in `adv_issue_refund`'s answer, changing it changes an answer.
