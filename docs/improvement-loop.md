# Using the self-improvement loop

This guide holds the steps for the self-improvement loop, which is parked.
See [the run and test options](running.md) and [the prompt loop guide](prompt-loop.md).

## The self-improvement loop

**Parked:** CI no longer runs this loop's check, and no test keeps the loop working. Its check,
`make improvement-check`, last passed in CI on commit `ad0b08b`.
[ADR-0043](adr/0043-park-coding-agent-loop-and-improve-prompts.md) explains why.

The self-improvement loop is an offline check on the quality of DeployDesk's live answers, run
now and then. It reads saved scoring and judge model results, and sorts a repeated failure into a
class. Then it takes that one improvement case through five stages: propose, approve, implement,
measure and close. It stops at a person before anything ships.

A planner, which is an AI coding assistant, proposes the fix. An implementer, in another
coding-assistant session, writes the code and tests. A person first approves the diagnosis's
recommendation, then approves the written plan, before anyone implements it. Returned work still
needs a person's review; the commands never commit or merge it. The loop is built and tested, but
no case has yet gone all the way through it.
[Its own plan](../dev/milestones/milestone-07-close-the-loop.md) covers that first measured close.

The loop is a separate program, in the `improvement_loop/` folder. Running DeployDesk, or its
`make check`, never touches it. The loop has its own check, `make improvement-check`, which CI no
longer runs. You don't
need the loop to run or test DeployDesk.
[ADR-0028](adr/0028-detach-self-improvement-loop.md), a short record of that decision, explains
why the loop stays separate.

No single command runs the loop. Each stage stops for a person, so it is a short series of
commands, with a review between them. At any point, `python3 -m improvement_loop.improve next`
prints every open case, who must act next, and the exact command to run.

The steps below follow one case, from a finished live run to a closed fix that has been tested
again.

**Optional step 10.** Before you plan a change to the repository, sort the failures of one
finished live run into classes. Diagnosis reads the saved scoring files and verdicts files. It calls no model,
and runs neither DeployDesk nor a tool. It writes a JSONL file of fixed failure classes, and a
Markdown view next to it.

```bash
# Sort the run's failures into fixed classes, and write a report
python3 -m improvement_loop.diagnose \
  --results evals/results/YYYY-MM-DDTHHMMSS.ffffffZ-live.jsonl \
  --judge evals/results/YYYY-MM-DD-judge.jsonl \
  --report
```

`improvement_loop.diagnose` can read a file with more than one runner. Add `--runner <name>` to
choose the saved answers that the judge model graded.

Make a review worksheet for the diagnosed cases. For each case, the command writes the question,
the saved answer, the judge model's reason, the diagnosis evidence and the recommended kind of change.
It calls no model, applies no code, and leaves the fixed question set unchanged.
`improvement_loop.improve scan` needs a result file with a single runner, and has no `--runner`
option.

```bash
# Write a review worksheet for the diagnosed cases
python3 -m improvement_loop.improve scan \
  --results evals/results/YYYY-MM-DD-live.jsonl \
  --judge evals/results/YYYY-MM-DD-judge.jsonl
```

In the new worksheet, `improvement_loop/data/loop/review-YYYY-MM-DD.yaml`, a YAML file of plain-text
fields, fill in `decision` for every
case. Each `decision` starts as `TODO: set to approved or rejected`. Replace it with
`approved` or `rejected`. Leave `comment` empty, or write one sentence if the planner needs
direction. The next command reads only `case_id`, `proposal_id`, `decision` and `comment`. It
ignores edits to the evidence shown, and writes the decision date itself. It refuses a worksheet
with a `TODO` value, or with a decision other than `approved` or `rejected`.

```bash
# Record the decisions from the finished worksheet
python3 -m improvement_loop.improve decide
# Rebuild the case views from the event history
python3 -m improvement_loop.improve view
```

The first command adds diagnosis and decision rows to `improvement_loop/data/loop/events.jsonl`.
The second builds `improvement_loop/data/loop/cases.jsonl` and `improvement_loop/data/loop/cases.md`
from those rows. So one case has one view, even when a later saved run starts another attempt.
The planner writes a change request only after a person approves the recommendation. Scanning the
same saved run again writes a new worksheet, with only the cases that still need a decision. It
never adds another diagnosis row, and never replaces an earlier worksheet.

To add the shared planning prompt to Codex, run this once from the repository's top folder. Then
start a new session, and use `/dd-plan <case-id>`.

```bash
# Link the planning prompt into Codex's prompt folder
mkdir -p "${CODEX_HOME:-$HOME/.codex}/prompts" && ln -sfn "$PWD/dev/prompts/codex/dd-plan.md" "${CODEX_HOME:-$HOME/.codex}/prompts/dd-plan.md"
```

If this Codex version has no custom prompts, open
[`dev/prompts/codex/dd-plan.md`](../dev/prompts/codex/dd-plan.md). Paste its contents into a new
session, and add the case id. The shared procedure reads the judge model's saved reason and the person's
comment. Then it writes a plan with one kind of change, a prompt for the implementer, and one
expected rate on the fixed question set. It writes JSON and Markdown under
`improvement_loop/data/proposals/`, and adds a `planned` row. It writes no code and no patch.

A person then reviews the plan, before any implementation starts:

```bash
# Approve the plan
python3 -m improvement_loop.improve approve-plan --case <case-id> --decision approved
# Or send it back with a reason:
python3 -m improvement_loop.improve approve-plan --case <case-id> --decision rejected --comment "Explain what the next plan must change."
```

A rejected plan adds a `plan_rejected` row, and lets the planner write another plan for the same
case. An approved plan adds `plan_approved`. Only an approved plan can later reach an
implementer.

From a clean `master` branch, create the implementer's brief for the approved plan. This command
creates the branch `fix/<case-id>`, and switches to it. The brief keeps the approved prompt for
the implementer word for word. Then it adds the saved question and answer, and two checks that cost nothing: `make check`
and `python3 -m src.eval --runner product_mock`. Last, it names the four folders that the change
may not touch: `evals/datasets/`, `evals/labels/`, `evals/results/` and `improvement_loop/data/`.

```bash
# Write the implementer's brief, on a new fix/<case-id> branch
python3 -m improvement_loop.improve brief --case <case-id>
```

To add the shared implementer prompt to Codex, run this once from the repository's top folder.
Then start a new session, and use `/dd-implement <brief-path>` with the path that `brief` printed.

```bash
# Link the implementer prompt into Codex's prompt folder
mkdir -p "${CODEX_HOME:-$HOME/.codex}/prompts" && ln -sfn "$PWD/dev/prompts/codex/dd-implement.md" "${CODEX_HOME:-$HOME/.codex}/prompts/dd-implement.md"
```

If this Codex version has no custom prompts, open
[`dev/prompts/codex/dd-implement.md`](../dev/prompts/codex/dd-implement.md). Paste its contents
into a new session, and add the printed brief path. The implementer changes only its
`fix/<case-id>` branch. It runs `make check` and `python3 -m src.eval --runner product_mock`, and
leaves every change uncommitted. The stand-in run only shows that the fixed checks still run.
The later run on the fixed question set measures whether the change helped.

Before `ingest`, complete step 2 of [the standard check](running.md#test-option-1--the-standard-check), to
install Node, npm and Chrome. `ingest` also runs the diagram check. It records missing browser
tools as a failed check in the case's record.

Back on that branch, record what came back, before you review it. `ingest` refuses changes under
`evals/datasets/`, `evals/labels/`, `evals/results/` or `improvement_loop/data/`. It refuses a
branch that is already merged into `master`. It runs `make check` again, and saves the returned
patch, the list of changed files and the check's result. It doesn't commit or merge anything.

```bash
# Record the returned work and its check result
python3 -m improvement_loop.improve ingest --case <case-id>
# Show the returned changes to files that Git already tracks
git diff master
# List every changed file, including new files that git diff doesn't show
git status --short
```

Review that diff, and any new file that `git status` lists, against the approved plan. A person decides whether to commit it. The next
stage measures an approved change against the fixed comparison run. **The next command calls a
paid model, so a person must choose to run it.** Keep the resulting JSONL file next to the other
saved results. Then compare it with the saved run from before the change.

Both runs use `evals/datasets/comparison_53.jsonl`, the fixed copy for before-and-after numbers.
Count its questions with `wc -l < evals/datasets/comparison_53.jsonl`. Each question makes the
paid calls described above. Ordinary scoring runs use `evals/datasets/golden_53.jsonl`: the
same questions, with 4 handoff answer keys that a person later corrected. `EVAL_DATASET` picks a
different input for `make eval-live`, and defaults to `golden_53.jsonl`. This loop's code still
reads `comparison_53.jsonl`, so both of its runs keep using it.

```bash
# Score the fixed question set after the change; this costs money
EVAL_DATASET=evals/datasets/comparison_53.jsonl make eval-live
# Compare the runs from before and after the change
python3 -m improvement_loop.improve measure --case <case-id> \
  --before evals/results/YYYY-MM-DD-before-live.jsonl \
  --after evals/results/YYYY-MM-DD-after-live.jsonl
```

`measure` prints the six code-check rates from both runs, the six `--expected-metric` names below, and every case whose overall result
changed. It also prints the planner's predicted rate, whether it moved as predicted, and the
current free regression result. It stores the rates in the case's dated history. So later readers
can check a published number without the result files, which Git ignores. The person reviews the
whole comparison, not only the one predicted rate. They can ask the planner for another plan. Or
they can close the case, with the sentence that the fixed answer must contain:

```bash
# Ask the planner for another plan
python3 -m improvement_loop.improve replan --case <case-id> \
  --kind <kind> --proposed-change "<text>" --implementer-prompt "<text>" \
  --expected-metric <name> --expected-effect increase|decrease

# Or close the case, naming the sentence that the fixed answer must contain
python3 -m improvement_loop.improve close --case <case-id> \
  --reviewer-answer-requirement "<sentence>"
# List the open cases, and who acts next
python3 -m improvement_loop.improve next
```

`--kind` takes one of `doc_gap_fill`, `new_regression_test`, `prompt_patch`,
`retrieval_parameter` and `tool_schema_fix`. `--expected-metric` takes one of these six rates:

- `passed`: the question passed every check.
- `check.retrieval_hit`: search found every chunk that the answer key wants. A chunk is a short
  part of a policy document, stored in the search index.
- `check.answer_groundedness`: the answer cites a source, and search found every document it cites.
- `check.citation_support`: the answer cites every document that the answer key requires.
- `check.tool_call_correctness`: the account look-ups match the answer key.
- `check.escalation_accuracy`: the handoff decision matches the answer key.

Only a final close adds a row to `improvement_loop/data/regression_cases.jsonl`. It never changes
the fixed comparison file. The required sentence goes with the new regression case into a later
paid judge model run. For search, tool and handoff failures, closing has two more conditions. The
chosen case must have moved from failed to passed in the paid comparison, and its free check must
pass now.

For a failure in what the answer means, the first close writes one pending case instead, named
`improvement_loop/data/loop/pending-regression-<case-id>.jsonl`. The person then runs these
commands, and repeats the close with the saved judge model result:

```bash
# Answer the pending case with the real model; this costs money
python3 -m src.eval --dataset improvement_loop/data/loop/pending-regression-<case-id>.jsonl \
  --runner product_live --report --results-json /tmp/deploydesk-regression-live.jsonl
# Have the judge model grade that answer; this costs money
python3 -m improvement_loop.judge --results /tmp/deploydesk-regression-live.jsonl \
  --judge-results-json /tmp/deploydesk-regression-judge.jsonl
# Close the case with the judge model's result
python3 -m improvement_loop.improve close --case <case-id> \
  --reviewer-answer-requirement "<sentence>" \
  --after-judge /tmp/deploydesk-regression-judge.jsonl
```

The stand-in check still grades only the existing search, citation, tool and handoff answer keys.
The paid judge model records whether the answer meets the required sentence. It also records whether
the retrieved policy text and the tool result support the answer. The final close needs both
support verdicts to be `supported` or `not_applicable`. A missing or `unsupported` verdict leaves
the pending case in place. `improve replan` sends that case back for another plan.

To try the commands without creating `improvement_loop/data/loop/` or
`improvement_loop/data/proposals/`, set `IMPROVEMENT_LOOP_DIR` to a scratch `loop` folder outside
this repository. The command writes the worksheet, the events and the case views there. The
planner writes its JSON and Markdown to the matching scratch `proposals` folder. Leave the
setting empty for the normal place in the repository.

```bash
# Write the worksheet to a scratch folder instead of the repository
IMPROVEMENT_LOOP_DIR=/tmp/deploydesk-improvement/loop \
  python3 -m improvement_loop.improve scan \
    --results evals/results/YYYY-MM-DD-live.jsonl \
    --judge evals/results/YYYY-MM-DD-judge.jsonl
```
