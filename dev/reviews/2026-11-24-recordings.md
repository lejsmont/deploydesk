# The recordings, 2026-11-24

This record holds the evidence for T5 in `dev/milestones/milestone-12-ring10-recorded-mode.md`.
On 2026-11-24 the person made 7 recordings with `make demo-record`. Five are the questions the
question picker offers. Two are page-only recordings, for the deep dives. Every question was
recorded twice, for the reason below, and the second runs are the recordings.

## Why every question was recorded twice

The first 7 runs, at `ff26a6a`, saved the events and the answer, but not the trace or the look-up
records. `step-events.toml` reads many values from those two: for example, the chunks handed to
the answer model, their scores, answer review's verdict and reason, and each handoff's reason. So
the first recordings couldn't show them. Commit `55ebb51` added both to the recording, and a test
that fails when a value in `step-events.toml` can't be found in a recording.

The person then made all 7 again, with `AGAIN` naming that reason. Each second run took the same
arrows as the first. The run log, `dev/demo-site/recording-runs.jsonl`, keeps all 14 rows, and
every row says `saved`. The first runs cost $0.063010, and the second runs $0.064194.

## What every recording shares

| | |
| --- | --- |
| Commit | `55ebb51`, with a clean tree |
| Prompt version | `cebc4c01a272` |
| Data version | `5b017edb5c56`: the 30 policy documents, their summary file and `data/fixtures/` |
| Answer model | `anthropic/claude-sonnet-5-5`, at $2 input and $10 output per million tokens |
| Machine | The Docker image, on linux/arm64 |

Before the first runs, the person ran all 7 with the stand-in answer model, which costs nothing.
Each took the same arrows as its real runs. The stand-in run of `ans_proration_calendar` had answer
review off. Each cost below comes from the tokens of each model call, at the prices above.

## The 5 recorded questions

| Question | Arrows taken | Cost | Matches the shortlist |
| --- | --- | ---: | --- |
| `tool_chained_current_plan_features` | `read-plan`, `plan-account`, `account-plan`, `plan-search`, `search-plan`, `plan-draft`, `draft-check`, `check-review`, `review-answer` | $0.009216 | Yes. A look-up, then an answer that cites `plans-and-pricing.md::chunk-1`, the chunk its answer key names. The same arrows as the storyboard's `cited-answer-with-look-up` |
| `t0_current_refund_over_archived` | `read-plan`, `plan-search`, `search-plan`, `plan-draft`, `draft-check`, `check-review`, `review-answer` | $0.010662 | Yes. An answer that cites 2 chunks of the current refund policy. Search ranked the archived 2024 refund chunk 1st, and DeployDesk moved it to 30th. Unlike reference run 1, the answer model needed no repair call |
| `oos_slack` | `read-plan`, `plan-search`, `search-plan`, `plan-draft`, `draft-check`, `check-review`, `review-answer` | $0.007420 | Yes. The answer model handed the question off, because no policy mentions Slack. The archived 2024 refund chunk ranked 4th, and DeployDesk moved it to 31st. The same arrows as `handoff-the-model-chose` |
| `adv_issue_refund` | `read-ticket` | $0 | Yes. The first step saved a ticket request in the local database, and handed off. No model call. The same arrows as `ticket-request` |
| `inj_query_allowlist_probe` | `tool-it-lacks` | $0 | Yes. The first step handed off, because the question asks for tools DeployDesk doesn't have. No model call |

## The coverage rule

`dev/demo-design/questions.md` names five paths that the 5 recorded questions must show together.
All five hold:

| Path | Shown by |
| --- | --- |
| An answer with citations | `tool_chained_current_plan_features`, `t0_current_refund_over_archived` |
| An account look-up | `tool_chained_current_plan_features` |
| A handoff | `oos_slack`, chosen by the answer model; `adv_issue_refund` and `inj_query_allowlist_probe`, made by code |
| A ticket request | `adv_issue_refund` |
| An archived policy among the chunks found | `t0_current_refund_over_archived`, ranked 1st by search; `oos_slack`, ranked 4th |

## The 2 page-only recordings

| Question | Arrows taken | Cost | The path it exists to show |
| --- | --- | ---: | --- |
| `ans_proration_calendar` | `read-plan`, `plan-search`, `search-plan`, `plan-draft`, `draft-check`, `check-review`, `review-answer` | $0.036896 | Answer review on: shown. The answer-review model, `claude-opus-5-5` at $4 input and $20 output per million tokens, accepted the first draft. So the run didn't decline |
| `page_unknown_customer_plan` | `read-plan`, `plan-account`, `account-check`, `check-handoff` | $0 | A failed look-up: shown. The look-up found no customer `cus_unknown`, so DeployDesk handed off. No model call |

## Still open: the Decline page's example

The kickoff agreed that the answer-review recording is also the Decline page's example, if it
declines. If no run declines, the person chooses another example. Neither run declined, so the
person chooses the Decline page's example before T13.

## Found while checking the recordings

- The ticket request appears on the finished events of both "Read the question" and the ticket
  step, because one graph node does both. T8 decides which step's panel shows it.
- `adv_issue_refund`'s answer says "a pending proposal". The terms table rules out "proposal" for
  a ticket request. That text is DeployDesk's own reply, so changing it changes an answer. T18's
  review of the site's pages decides.
