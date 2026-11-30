# The recording of `oos_soc2`, made again on 2026-11-29

This record holds the evidence for the recording that the deep dive "Decline" now shows. It
follows `dev/reviews/2026-11-28-recordings.md`. That record's `oos_soc2` run took a path that the
code no longer has.

## Why it was made again

- Commit `2282601` made each question search at most once
  ([ADR-0057](../../docs/adr/0057-each-question-searches-once.md)). Answer review's verdict
  `insufficient_evidence` now declines at once, on either reading. A reading is one time the
  answer-review model reads a draft.
- The run of 2026-11-28 took the path `review-asks-evidence`, then searched again with the same
  words. That path is gone, so the run no longer shows what DeployDesk does.
- The run log, `dev/demo-site/recording-runs.jsonl`, keeps both rows. The new row gives the
  reason: "The code changed: not enough evidence now declines at once, without a second search".

## The run

| | |
| --- | --- |
| Commit | `2282601`. The tree was clean |
| Recorded at | 2026-11-29T16:09:39.652865Z |
| Prompt version | `cebc4c01a272` |
| Data version | `5b017edb5c56` |
| Answer model | `anthropic/claude-sonnet-5-5`, at $2 input and $10 output per million tokens |
| Answer-review model | `claude-opus-5-5`, at $5 input and $25 output per million tokens |
| Machine | The Docker image `sha256:e3b1bfac6ea3`, built from that commit, Linux on arm64 |

## What it shows

- **Arrows taken:** `read-plan`, `plan-search`, `search-plan`, `plan-draft`, `draft-check`,
  `check-review`, `review-decline`.
- **The search** found 8 chunks. They are the 8 that both searches of the earlier run found, in
  the same order. None mentions SOC 2, audits or auditors.
- **The draft** handed off and cited no chunk. The check passed it, because a draft that hands
  off may cite none.
- **The reading** gave `insufficient_evidence`. Its reason says that the draft is right not to
  name an auditor. It adds that no policy among the chunks requires the handoff, so "the
  escalation rests on the absence of evidence rather than on a policy rule".
- **The reply** is the fixed text for missing evidence: "I do not have the retrieved policy
  evidence required to answer this safely. This needs escalation to a human billing
  specialist."
- **Model calls:** 1 draft and 1 review. **Cost:** $0.035363.

## Compared with the run of 2026-11-28

| | 2026-11-28, at `1301e3f` | 2026-11-29, at `2282601` |
| --- | ---: | ---: |
| Arrows taken | 13 | 7 |
| Searches | 2, which found the same 8 chunks | 1 |
| Drafts | 2 | 1 |
| Readings | 2 | 1 |
| Cost | $0.066926 | $0.035363 |

Both runs end with the same reply.

## What is still carried

The draft rightly handed off, and the question still declined. So the item "A draft that rightly
hands off gets the verdict 'not enough evidence'" stays in the milestone 12 guide's "Carried to
later rings". The earlier readings called the handoff reasonable. This reading says that it
rests on missing evidence, not on a policy rule.
