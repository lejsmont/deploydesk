# The judge's check of Sonnet 5.5 answers — 2026-10-21

This record answers one question: does the new answer model, `claude-sonnet-5-5`, still fail the
18 new questions in a way the prompt loop could fix? DeployDesk answered each question once, in
three separate runs. The judge graded every answer, and a person checked only the answers the judge
failed. The record decides whether the loop goes on with these 18 questions, and which of them the
held-out draw leaves out. [ADR-0044](../../docs/adr/0044-answer-with-sonnet-5-5.md) explains the
model change, and ADR-0045 the rule for the draw.

## What ran

Every answer came from Anthropic `claude-sonnet-5-5`, with answer review off and the prompt files
at version `cac57924d08b`. Every verdict came from Anthropic `claude-opus-5-5`, with the judge
prompt at version `4d7d67d312f1`. The prices came from the person's `.env`. The answer model cost
$2 per million input tokens and $10 per million output tokens. The judge cost $5 and $25.

| Run | Answers file | Judge file | Answers cost | Judge cost | First replies cut off at 700 tokens |
| --- | --- | --- | --- | --- | --- |
| 1 | `2026-10-20T155839.699570Z-fresh_adjudication-answers.jsonl` | `2026-10-20T183747.792242Z-judge.jsonl` | $0.3462 | $0.6538 | 8 of 18 |
| 2 | `2026-10-20T185258.900753Z-fresh_adjudication-answers.jsonl` | `2026-10-20T185509.322475Z-judge.jsonl` | $0.2996 | $0.6501 | 5 of 18 |
| 3 | `2026-10-20T185946.621209Z-fresh_adjudication-answers.jsonl` | `2026-10-20T190208.288598Z-judge.jsonl` | $0.3298 | $0.6539 | 7 of 18 |

The three runs cost $2.93 in all: $0.98 for the answers and $1.96 for the judge. Each judge file
records the SHA-256 of the answers file it graded: a fingerprint of that file's exact bytes. All
three fingerprints match. The judge gave a usable verdict
on all 54 answers. Every reply cut off at the limit finished on the one larger retry, so code made
no handoff in any run.

## What the judge failed, and what the person found

The person checked each failed answer on a review page that showed the passages, the look-up
results and the judge's reasons beside it. The decisions are in
[`review-decisions-d60f0cb6cf21.jsonl`](../adjudications/review-decisions-d60f0cb6cf21.jsonl)
for run 1, [`review-decisions-a95df26bd1a6.jsonl`](../adjudications/review-decisions-a95df26bd1a6.jsonl)
for run 2, and [`review-decisions-587d1b5b7934.jsonl`](../adjudications/review-decisions-587d1b5b7934.jsonl)
for run 3.

| Question | Runs the judge failed | Kind of failure | The person's verdict |
| --- | --- | --- | --- |
| `fresh_14` | 1, 2 and 3 | unneeded handoff | real, in all 3 |
| `fresh_01` | 1 and 2 | unneeded handoff | real, in both |
| `fresh_02` | 3 | unneeded handoff | real |
| `fresh_04` | 2 | unneeded handoff | real |

The judge passed the other 14 questions in all three runs. In all seven failed answers, the person
found the passages supported every claim, and judged the handoff unnecessary. So the judge raised
no false alarm in 7 failures.

The exclusions test reads the row below. Its column names the rule from ADR-0045: a question the
judge failed in any run is never held out.

| Category | Column | Questions |
| --- | --- | --- |
| Refunds and service credits | judge failure in any run | `fresh_01`, `fresh_02`, `fresh_04`, `fresh_14` |

## What it shows

1. **The loop goes on with these 18 questions.** Two questions fail in at least 2 of 3 runs:
   `fresh_14` in all three, and `fresh_01` in two. The person confirmed both, which meets the rule
   agreed for this check. They are the kind a retest counts as reproduced.
2. **All seven failures are one pattern.** DeployDesk answered each question in full, with
   supported claims, and still marked it for a handoff. The answer model's own reply set each
   handoff, so a prompt edit can reach them.
3. **The draw's list doesn't change.** All four questions are among the seven that the
   [2026-10-15 report](2026-10-15-question-categories.md) already leaves out. So 11 questions of 6
   types remain to draw from.
4. **Two earlier failures look different now.** With `claude-sonnet-5`, people found missed
   handoffs on `fresh_05` and `fresh_06`: a look-up result disagreed with the account's note. Sonnet
   5.5 answered both, explaining the conflict, and the judge passed them. Nobody checked whether a
   person was still needed, so this record can't say whether the model improved or the judge
   missed them.
5. **Sonnet 5.5 often reaches the reply limit.** 20 of 54 first replies stopped at the 700-token
   limit and needed the larger retry. In the 2026-09-12 run with `claude-sonnet-5`, 4 of 18 first
   replies also reached 700 tokens. That run came before the larger retry, so they went through the
   ordinary repair of the reply. A prompt edit that makes answers longer could push some past the
   retry, where code hands them off.
6. **The judge cost more than its estimate.** Rounded up, a verdict averaged 3,906 input and 670
   output tokens, against an assumed 3,106 and 458. An answer averaged 4,669 and 873, also rounded
   up, against an assumed 4,710 and 929. The commit that adds this record changes both estimates to
   these averages.

## Limits

- The person read only the answers the judge failed. A failure the judge missed isn't in these
  counts.
- Each question was answered three times, by one model, and graded by one judge. One person
  checked the failures.
- Seven failures is a small first check of the judge. The planned page for checking the judge's
  failures will count its false alarms from then on.
- The answers and judge files stay out of Git, so only this record and the decision files carry
  the result.
