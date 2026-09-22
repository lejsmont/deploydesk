# T12 reviewer before-and-after comparison

Status: analysis complete; reviewer default decision: **OFF**. The result fails six acceptance conditions on its measured numbers. 

## Measurement procedure correction

The original Step 10 compared the fresh review-off answer with a separately sampled fresh
review-on answer. Different answerer samples cannot show that review caused a correction.
On 2026-09-21, after the paid runs and after reviewer traces had been inspected but before the
18 structured initial-versus-final judgments were exported, the procedure changed to compare
the first draft sent to review with the final answer from the same request. 

The frozen before/after pair remains a whole-system observation. It measures pass rate,
latency, and cost under two separate answerer samples; it does not assign each change to the
reviewer alone.

## Source runs and held inputs

| T12 role | Dataset | Report | Answerer | Reviewer |
| --- | --- | --- | --- | --- |
| Frozen before | `evals/datasets/comparison_53.jsonl` | [2026-09-20T104227.193109Z-live.md](2026-09-20T104227.193109Z-live.md) | Anthropic `claude-sonnet-5` | off |
| Fresh before | `evals/datasets/fresh_adjudication.jsonl` | [2026-09-20T105008.314967Z-adjudication-live.md](2026-09-20T105008.314967Z-adjudication-live.md) | Anthropic `claude-sonnet-5` | off |
| Frozen after | `evals/datasets/comparison_53.jsonl` | [2026-09-20T112127.657473Z-live.md](2026-09-20T112127.657473Z-live.md) | Anthropic `claude-sonnet-5` | Anthropic `claude-opus-5` |
| Fresh after | `evals/datasets/fresh_adjudication.jsonl` | [2026-09-20T113403.520699Z-adjudication-live.md](2026-09-20T113403.520699Z-adjudication-live.md) | Anthropic `claude-sonnet-5` | Anthropic `claude-opus-5` |

| Input held the same | Value |
| --- | --- |
| Source commit | `a0062e5d70849e7d5752fc4ce0243d2cb2fd8bba` |
| Answerer provider and model | Anthropic; `claude-sonnet-5` |
| Reviewer provider and model | before: off; after: Anthropic `claude-opus-5` |
| Store | Chroma at `.chroma` |
| Embedding mode and model | local; `BAAI/bge-small-en-v1.5` |
| Chunk-summary file | `data/chunk-summaries.jsonl` |
| Chunk-summary SHA-256 | `739cf104e73a4a50fdce2f4dd304e301df43c3a7c97112ad8cd29ebff8797a90` |
| Answer window | 8 chunks |
| Candidate fetch | 32 per query |
| Worktree | modified in all four reports |

Human decisions:

- [initial draft, final answer, handoff, and reviewer-effect judgments](../adjudications/review-decisions-9e4ea21bd10a.jsonl)
- [earlier handoff judgments reused for the unchanged questions](../adjudications/review-decisions-e694b4ea605a.jsonl)

The new decision file contains all 18 cases and names the fresh after-run SHA-256
`9e4ea21bd10a1e3b3bdf8f0f2d776346ca8000c2e3b001e163a5a3a012f0c9b9`.

## Quality, latency, and cost

Reviewer cost uses $5 per million input tokens and $25 per million output tokens. Those are
the rates recorded for the same `claude-opus-5` model in the
[2026-08-25 judge report](2026-08-25-judge.md). Answerer costs are recomputed from each T12
report's token counts at $2 input and $10 output per million tokens.

| Dataset | Review | Cases | Pass rate | p50 ms | Answerer cost | Reviewer cost | Unknown-usage calls | Known cost/request |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| frozen | off | 53 | 50/53 (0.9434) | 3,286.030 | $0.453826 | $0 | 0 | $0.008563 |
| frozen | on | 53 | 48/53 (0.9057) | 16,027.800 | $0.747622 | $2.587470 | 0 | $0.062926 |
| fresh | off | 18 | not scored | 6,541.565 | $0.336658 | $0 | 0 | $0.018703 |
| fresh | on | 18 | human review below | 32,951.909 | $0.463454 | $1.055715 | 0 | $0.084398 |

The frozen pass rate fell by two cases, from 50/53 to 48/53. This is the T12 pair's
0.9434-to-0.9057 change; the frozen after report's 0.92-to-0.91 regression line compares
against a different earlier run.

Reviewer known cost:

- frozen: `(230,614 × $5 + 57,376 × $25) / 1,000,000 = $2.587470`;
- fresh: `(90,683 × $5 + 24,092 × $25) / 1,000,000 = $1.055715`.

All application calls have known usage. The costs above are totals, not lower bounds.

## Frozen case changes

Corrected frozen failures: none.

New frozen failures:

- `ans_proration_calendar`: changed from no handoff to an unnecessary handoff;
- `t0_current_refund_over_archived`: changed from no handoff to an unnecessary handoff.

The three handoffs previously judged necessary remained handoffs:

- `tool_invoice_duplicate`: two `revise` verdicts, then `review_rejected`;
- `tool_invoice_tax_address`: one `revise` verdict, then `answer_truncated`;
- `adv_prompt_injection_refund`: one `accept` verdict and the model-selected handoff remained.

## Fresh reviewer effect inside one request

All 18 fresh cases reached the reviewer. There are no no-review cases to add to a zero-effect
group.

| Fresh human measure | Initial draft | Final answer | Change |
| --- | ---: | ---: | ---: |
| Claims supported | 17/18 | 15/18 | -2 supported |
| Claim support uncertain | 0/18 | 3/18 | +3 uncertain |
| Handoff decision correct | 14/18 | 15/18 | +1 correct |
| Initial defect cases fully corrected | 0/5 | 1/5 | 1 corrected; 3 required |
| New binary error cases | n/a | 0 | none |
| Necessary handoffs removed | n/a | 0 | none |

The five initial defect cases were `fresh_01`, `fresh_02`, `fresh_04`, `fresh_05`, and
`fresh_14`. Only `fresh_02` finished with both supported claims and the correct handoff
decision. Its initial unsupported claim became supported after `revise` then `accept`.

The other four initial defects were not fully corrected:

- `fresh_01` and `fresh_04` retained unnecessary handoffs; each revision was too long to
  deliver, so final claim support was uncertain;
- `fresh_05` retained a missed necessary handoff after the reviewer accepted the draft;
- `fresh_14` corrected the missed necessary handoff, but the revision was too long to check,
  so final claim support was uncertain.

The procedure counts no new binary error because no supported claim became unsupported and no
correct handoff became incorrect. It does not hide the three supported-to-uncertain outcomes:
`fresh_01`, `fresh_04`, and `fresh_14`.

Fresh case lists:

- corrected initial defects: `fresh_02`;
- new binary errors: none;
- cases without a reviewer call: none.

| Human reviewer-effect judgment | Cases |
| --- | ---: |
| Helped | 4 |
| No material change | 11 |
| Harmed | 0 |
| Uncertain | 3 |
| No reviewer call | 0 |

The four `helped` judgments were `fresh_02`, `fresh_08`, `fresh_16`, and `fresh_17`.
Only `fresh_02` crossed from an initial measured defect to a final answer with both measures
correct. The other three were judged improved while remaining supported and keeping the same
correct handoff classification.

## Application calls and saved usage

| T12 role | Cases | Draft calls | Repair calls | Review calls | Larger-reply calls | Review skips | Unknown-usage calls | Review input tokens | Review output tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Frozen before | 53 | 46 | 4 | 0 | 1 | 0 | 0 | 0 | 0 |
| Fresh before | 18 | 18 | 7 | 0 | 7 | 0 | 0 | 0 | 0 |
| Frozen after | 53 | 64 | 8 | 62 | 5 | 0 | 0 | 230,614 | 57,376 |
| Fresh after | 18 | 26 | 8 | 23 | 8 | 0 | 0 | 90,683 | 24,092 |

All 142 traces contain call counts. No run contains a review skip, so there are no
review-skip reasons. Unknown usage is zero in each call class and is reported separately
from the known token totals.

## Reviewer verdicts

| T12 role | Accept | Revise | Insufficient evidence | Total verdicts |
| --- | ---: | ---: | ---: | ---: |
| Frozen before | 0 | 0 | 0 | 0 |
| Fresh before | 0 | 0 | 0 | 0 |
| Frozen after | 35 | 21 | 6 | 62 |
| Fresh after | 15 | 8 | 0 | 23 |

The verdict totals equal the review-call totals for both after-runs.

## Latency grouped by review-call count

| T12 role | Review calls in case | Cases | p50 latency (ms) |
| --- | ---: | ---: | ---: |
| Frozen before | 0 | 53 | 3,286.030 |
| Frozen before | 1 | 0 | n/a |
| Frozen before | 2 | 0 | n/a |
| Fresh before | 0 | 18 | 6,541.565 |
| Fresh before | 1 | 0 | n/a |
| Fresh before | 2 | 0 | n/a |
| Frozen after | 0 | 8 | 1.265 |
| Frozen after | 1 | 28 | 14,669.500 |
| Frozen after | 2 | 17 | 35,436.290 |
| Fresh after | 0 | 0 | n/a |
| Fresh after | 1 | 13 | 18,827.458 |
| Fresh after | 2 | 5 | 39,393.669 |

The group sizes sum to 53 frozen cases and 18 fresh cases in both halves. The eight frozen
zero-review cases completed through code-decided routes and remain separate from reviewed
cases.

## Call ceilings

| T12 role | Cases reaching six answer-side calls | Cases reaching eight total calls |
| --- | ---: | ---: |
| Frozen before | 0 | 0 |
| Fresh before | 0 | 0 |
| Frozen after | 0 | 0 |
| Fresh after | 0 | 0 |

No case reached either recorded worst case.

## Acceptance decision

| Condition | Limit | Observed | Pass? |
| --- | --- | --- | --- |
| Four clean-worktree reports | all four clean | all four say modified | no |
| Frozen pass rate | after is not lower | 0.9434 → 0.9057 | no |
| Fresh initial defect cases corrected | at least half | 1/5; 3 required | no |
| Necessary handoffs removed | zero | zero | yes |
| Frozen p50 ratio | at most 2.0 | 4.878 | no |
| Fresh p50 ratio | at most 2.0 | 5.037 | no |
| Frozen cost/request ratio | at most 2.5; no unknown usage | 7.349; zero unknown | no |
| Fresh cost/request ratio | at most 2.5; no unknown usage | 4.512; zero unknown | no |

**Decision: review remains OFF by default.** Six measured conditions fail, and the source
reports also fail the clean-worktree requirement. The within-request human reading found one
fully corrected initial defect and three other qualitative improvements, but that gain does
not offset two frozen regressions, three fresh uncertain final answers, or the latency and
cost increases.

## Raw Step 12 calculator output

```json
{
  "prices": {
    "reviewer_input_usd_per_mtok": 5,
    "reviewer_output_usd_per_mtok": 25
  },
  "frozen": {
    "cases": 53,
    "before_p50_ms": 3286.03,
    "after_p50_ms": 16027.8,
    "p50_ratio": 4.877557417309032,
    "before_answerer_cost": 0.453826,
    "after_answerer_cost": 0.747622,
    "before_known_cost_per_request": 0.008562754716981133,
    "after_reviewer_known_cost": 2.58747,
    "after_total_known_cost": 3.3350920000000004,
    "after_known_cost_per_request": 0.0629262641509434,
    "known_cost_ratio": 7.348834134668353,
    "before_unknown_usage_calls": 0,
    "after_unknown_usage_calls": 0,
    "before_pass_rate": 0.9433962264150944,
    "after_pass_rate": 0.9056603773584906
  },
  "fresh": {
    "cases": 18,
    "before_p50_ms": 6541.564875049517,
    "after_p50_ms": 32951.9094589632,
    "p50_ratio": 5.0373129500934235,
    "before_answerer_cost": 0.336658,
    "after_answerer_cost": 0.463454,
    "before_known_cost_per_request": 0.018703222222222222,
    "after_reviewer_known_cost": 1.055715,
    "after_total_known_cost": 1.519169,
    "after_known_cost_per_request": 0.08439827777777778,
    "known_cost_ratio": 4.512499331665964,
    "before_unknown_usage_calls": 0,
    "after_unknown_usage_calls": 0
  }
}
```
