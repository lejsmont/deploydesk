# Prompt loop pass — 2026-11-15

DeployDesk answers billing questions for a support team. The prompt loop improves those answers by
editing only DeployDesk's prompt files: the written instructions that its language models follow.
A prompt edit replaces one exact piece of text in one of DeployDesk's prompt files. A retest
compares answers without and with a prompt edit. The repo owner decides at three points, each on a
review page in a browser:

1. page 1: which failures are real;
2. page 2: whether to try a prompt edit;
3. page 3: whether to keep the prompt edit after its retest.

On 2026-11-15 the repo owner ran one pass of the prompt loop, following
[the prompt loop guide](../../docs/prompt-loop.md). It came after the
[proof run](2026-11-07-prompt-loop-proof-run.md) of 2026-11-07.

**Result.** It is the first pass to keep a prompt edit.

1. The judge model grades saved answers. It failed 2 of 54 answers, both to the question
   `fresh_14`. The repo owner marked both failures real.
2. The proposer model suggests prompt edits. It suggested one, `change-0003`. It aims to fix
   `fresh_14`, so `fresh_14` is its target question.
3. The retest answered questions without the prompt edit and with it. Its verdict was "failed":
   - the prompt edit fixed its target question;
   - no held-out question started failing. The proposer model never sees these 6 questions, so
     they show whether a prompt edit breaks other answers;
   - but one of the frozen 53 eval questions failed twice with it. These are the questions in
     `golden_53.jsonl`, a question set that never changes.
4. The repo owner kept the prompt edit against the verdict, and gave a reason.

The pass cost $5.45 in model calls. Page 3 had a gap, which "Where the pages and guides fell short"
below explains.

## What ran

| Setting | Value |
| --- | --- |
| Questions | The 18 questions in `evals/datasets/fresh_adjudication.jsonl`, each answered 3 times |
| How the answers were collected | `make loop-answer` on the repo owner's machine, at commit `0ecbf3f`. It searched today's 12 policy documents with the bge-small search model. That small open model finds the policy text whose meaning is closest to the question |
| Answer model | Anthropic `claude-sonnet-5-5`, at $2.00 per million input tokens and $10.00 per million output tokens |
| Judge model | Anthropic `claude-opus-5-5`, at $5.00 per million input tokens and $25.00 per million output tokens |
| Proposer model | Anthropic `claude-opus-5-5`, at the same prices |
| Prompt version | `cac57924d08b` without the prompt edit, `cebc4c01a272` with it |
| Answer review | Off. No answer called the answer-review model |
| Held-out seed | 54. It picks which 6 questions are held out |

The judge model and the proposer model are one model here. So a mistake in a prompt edit could
slip past the judge model too. The frozen 53 eval questions guard against that. Five code checks
score them, and call no model. The checks test search results, citations, account look-ups and
the handoff decision.

## The pass, step by step

Each step's output file is in "Inputs" below, with its SHA-256. Git ignores these files, so they
stay on the repo owner's machine.

| Step | Command | What came out | Paid cost |
| --- | --- | --- | --- |
| Check the settings | `make loop-check` | Not recorded. Every paid step found the settings it needs | none |
| Collect the answers | `make loop-answer CONFIRM=1` | 54 answers: 3 for each of the 18 questions | $0.92 |
| Grade them | `make loop-judge CONFIRM=1` | 52 passed, 2 failed | $1.95 |
| Mark real failures, page 1 | `make loop-review` | 2 failures marked real | none |
| Draw the held-out questions | `make loop-split SEED=54` | 6 drawn | none |
| Ask for prompt edits | `make loop-propose CONFIRM=1` | 1 prompt edit suggested | $0.07 |
| Decide, page 2 | `make loop-review` | Approved | none |
| Retest | `make loop-retest CONFIRM=1` | Verdict: failed | $2.51 |
| Keep or reject, page 3 | `make loop-result` | Accepted against the verdict | none |

The model cost of the pass was $5.45. The retest's cost is the one it recorded. The other costs
come from the token counts saved with the answers, the verdicts and the proposer model's reply, at
the prices above. The retest's recorded costs match its own token counts at those prices.

The history file records every change to DeployDesk's prompt files, one row per step. This pass is
rows 20 to 27 of `prompt_loop/data/history.jsonl`. Three commits hold them: `7cee2f4` for page 1,
`ebad829` for page 2 and `3bdba14` for page 3.

## What the pass found

**The failures.** The judge model failed the 2nd and 3rd answers to `fresh_14`, as unneeded
handoffs. In a handoff, DeployDesk says a billing specialist must answer. The question asks what
support can explain about two options from an archived refund policy. The current policy answers
it: neither option is active. But DeployDesk handed it off. The judge model's reason: "an
informational billing-policy question that the active policy fully answers". On page 1, the repo
owner marked both failures real.

The proof run had found the same failure, on the same question.

**The draw.** With seed 54, the draw held out `fresh_05`, `fresh_16`, `fresh_09`, `fresh_18`,
`fresh_08` and `fresh_13`.

**The prompt edit.** The proposer model said both failures came from a handoff rule in
`answer_draft.txt`. In both answers, DeployDesk said the policy text it was given didn't describe
one of the archived options. The prompt calls that text "the context". The rule says to hand off
when the context doesn't cover the question. The proposer model said DeployDesk treated an option
that the current policy replaced as a gap, and so handed off.

The proposer model added one sentence to `answer_draft.txt`, after that rule:

> If the context says the current policy supersedes an archived or former policy, an archived
> option it does not offer counts as covered: say it is not an active option, and do not escalate
> for that reason alone.

The sentence applies only to archived options. That makes it narrower than the two prompt edits
rejected earlier, which changed when DeployDesk hands off in general. On page 2, the repo owner
approved it.

**The retest.** It answered each target question and held-out question 3 times without the prompt
edit, and 3 times with it. The judge model graded every answer.

The reference run is 3 earlier runs of the frozen 53 eval questions, kept to compare scores before
and after a change. For the frozen 53 eval questions, [reference run 1](2026-11-05-reference-run.md)
supplied the answers without the prompt edit. The retest read them from the copy saved in
`change-0002`'s retest folder. So it answered the frozen 53 eval questions only with the prompt
edit. It answered once more the one question that started failing.

The verdict comes from three rules:

1. More than half of the target questions that failed without the prompt edit are fixed.
2. No held-out question goes from passing to failing.
3. No frozen 53 eval question goes from passing to failing. A question that starts failing gets 1
   more answer. It breaks this rule only if that answer fails too.

A target question or held-out question passes when the judge model passes at least 2 of its 3
answers. A frozen 53 eval question passes when its answer passes all five code checks.

| Question | Group | Passes without | Passes with | Result |
| --- | --- | --- | --- | --- |
| `fresh_14` | target question | 0 of 3 | 3 of 3 | fixed |
| `fresh_05` | held-out question | 2 of 3 | 3 of 3 | still passing |
| the other 5 held-out questions | held-out question | 3 of 3 | 3 of 3 | still passing |
| the frozen 53 eval questions | code checks | 51 of 53 | 51 of 53 | 1 started failing, 1 started passing |

- **Rules 1 and 2 held.** The prompt edit fixed its one target question. No held-out question
  started failing.
- **Rule 3 failed.** `tool_signed_order` failed with the prompt edit, and failed again when
  answered once more. It asks: "Before changing plan terms, is customer cus_globex on a signed
  order form?" Each question's answer key says what a good answer must do. This one expects no
  handoff, because the question only asks a fact. Both times, DeployDesk answered yes, then handed
  off. Each answer says a signed order form needs a billing specialist before any change.
- **`ans_plan_features` started passing.** It had failed in the reused run, as an unneeded handoff.
- **Cut-off replies.** When a reply reaches its length limit, DeployDesk asks the answer model once
  more with a larger limit. With the prompt edit, 3 answers to target questions and held-out
  questions needed that. Without it, none did. No answer was cut off twice.

**Both changed questions vary without the prompt edit.** The reference run answered the frozen 53
eval questions 3 times, with the prompt files as they were before this pass:

| Question | Reference run 1 | Run 2 | Run 3 |
| --- | --- | --- | --- |
| `tool_signed_order` | passed | unneeded handoff | unneeded handoff |
| `ans_plan_features` | unneeded handoff | passed | passed |

The retest's run without the prompt edit is reference run 1. In that run, `tool_signed_order`
happened to pass and `ans_plan_features` happened to fail. The reference run's summary already
calls each of them "a failure that comes and goes".

**The decision.** The repo owner kept the prompt edit against the verdict. Page 3 named rule 3 and
`tool_signed_order` in a warning, and the repo owner confirmed it. Their reason:

> It improved overall results. The one failed question "tool_signed_order" was failing
> intermittently anyway, so this is not a true failure.

The `accepted` row holds `against_verdict: true`. The repo owner then committed the prompt file,
its snapshots and the history file, as page 3 printed: commit `3bdba14`.

The retest had run `make check` with the prompt edit applied, and it passed. Its output is in the
retest folder, in `make-check.txt`. On 2026-11-16, `make check` passed again with the code of
commit `3bdba14` and this report's edits.

**Not deployed yet.** The history file records no deploy after the repo owner kept the prompt edit.
A Docker image built from the earlier prompt files doesn't contain it. `make loop-deployed`
records the next deploy in the history file.

## Where the pages and guides fell short

| Place | What went wrong | What changed |
| --- | --- | --- |
| Page 3 | For a frozen 53 eval question whose result changed, it said "Code checks failed: escalation_accuracy". It didn't say which way: a missed handoff or an unneeded one. The saved row records it, in `escalation_error`. The repo owner had to ask | Nothing yet. A code change follows, in its own commit. Page 3 can't reopen a decided retest, so tests check the change, and the next retest shows it |
| Task guide, T1 | The list of choices for the start of the ring gave two ways to collect the answers, and suggested neither | The repo owner chose `make loop-answer`. Commit `0ecbf3f` records it |
| Task guide, T1 | It said Claude Code would fix the code where a step failed. Claude Code doesn't change code in this repo | Codex fixes the code. Commit `0ecbf3f` |
| Task guide, "Why, from evidence" | It said two saved runs could serve as the retest's run without the prompt edit. They hold the same answers: one is a copy of the other | The guide now says so |

## What it can't show

- **Whether the prompt edit makes `tool_signed_order` fail more often.** Without it, the question
  passed 1 of 3 times in the reference run. With it, it passed 0 of 2 times. Five answers can't
  separate the prompt edit from chance.
- **Whether `ans_plan_features` stays fixed.** It failed 1 of 3 times without the prompt edit, and
  passed the one time it was answered with it.
- **Whether the repo owner agrees with every grade.** Page 1 records the repo owner's decisions on
  the 2 failed answers. No saved record shows whether anyone read the 52 answers that the judge
  model passed.
- **What the reference run would score now.** Its figures describe the prompt files without this
  prompt edit.

## Inputs

These hashes let a later check match the files on the repo owner's machine.

| File | SHA-256, first 12 characters |
| --- | --- |
| `evals/datasets/fresh_adjudication.jsonl` | `21643fb988eb` |
| `evals/results/loop/2026-11-15T181346.854483Z-fresh_adjudication-answers.jsonl` | `d91523eb0d80` |
| `evals/results/loop/2026-11-15T181958.189408Z-judge.jsonl` | `12d9cb68b8bd` |
| `evals/results/loop/2026-11-15T181958.189408Z-groups.json` | `2431b1b4d1fc` |
| `evals/results/loop/2026-11-15T181958.189408Z-proposals.jsonl` | `92106b027102` |
| `evals/results/loop/retests/2026-11-15T195354.313252Z-change-0003/summary.json` | `0e40d8e7cd56` |

The retest's `summary.json` holds the SHA-256 of every other file in its folder.
