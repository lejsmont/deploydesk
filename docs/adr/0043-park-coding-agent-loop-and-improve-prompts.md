# ADR-0043: Park the coding-agent loop, and improve the prompt files instead

- **Status:** Accepted
- **Date:** 2026-10-20
- **Ring:** 7
- **Supersedes:** ADR-0024 and ADR-0025 in full. In part, ADR-0026 (the judge's model) and
  ADR-0028 (the loop's check in CI, and `make check` running no loop code).

## Context

DeployDesk's self-improvement loop turns one failed question into a code change, with a person
approving the plan and reviewing the code.
Two stages of work built and tested the loop, but no failed question has gone all the way
through it.
CI still ran the loop's own check on every push, so every change to DeployDesk also had to keep
the loop working.
Meanwhile, a check on 2026-10-19 traced the five defective first drafts among 18 new questions to
the answer model's own reply.
A change to the prompt files can reach that reply.

## Decision

We park the coding-agent loop and build a smaller loop, the prompt loop, that changes only
DeployDesk's prompt files.

The coding-agent loop is the loop described above, in `improvement_loop/`.
Parked means that CI no longer runs its check, `make improvement-check`, and no test keeps it
working.
Its code, data and commands stay, and anyone may still run them.
ADR-0028's import rule still holds: no `deploydesk` module imports `improvement_loop`.
`make record-prompts` rewrites the prompt snapshots, the saved copies of every rendered prompt
that `make check` compares byte for byte.
It no longer rewrites the parked loop's copy, so a break in parked code can't stop a prompt edit.

The prompt loop lives in its own package, `prompt_loop/`, and imports `deploydesk`.
No `deploydesk` module imports it, and it never imports `improvement_loop`.
Unlike the parked loop, `make check` lints it, type-checks it and runs its tests.
The coverage floor in `make check` counts its code too.
This replaces ADR-0028's rule that `make check` runs no loop code, for this package only.

The prompt loop runs in this order, and a person starts each step:
1. The judge grades saved answers without an answer key, and code groups the failures by kind.
2. On the first review page, the person decides whether each failure is real.
3. A second model, the proposer, suggests exact text edits to the prompt files.
   It sees only the failures the person marked real, so no paid call goes to a false alarm.
   Each edit names its targets: the failed questions it should fix.
4. Code checks every edit before a person sees it.
   A refused edit, or a suggestion to change anything outside the prompt files, becomes a flag:
   a note the person reads, which nothing ever applies.
5. On the second review page, the person decides whether each edit is right.
6. A retest applies one approved edit and measures the answers before and after it.
   The third review page shows that before and after, with the rule's verdict.
7. The person keeps or rejects the change.

A history file, `prompt_loop/data/history.jsonl`, records the old and new text of every change.
So a person can read back, or revert, any change from that one file.

The loop may edit four files: `answer_draft.txt`, `answer_repair.txt`, `answer_revision.txt` and
`reviewer.txt`.
Code holds that list, so adding a file needs a reviewed change.
The loop never edits the judge's prompts, the proposer's own prompt, a question set, an answer key
or the scoring code.
A loop that could change its own grading could pass without getting better.

The retest rule protects against an edit that fixes its own targets and breaks something else.
It reads two kinds of question besides the targets.
The 6 held-out questions are new questions the proposer never sees.
The 53 are the fixed questions in `comparison_53.jsonl`, scored by code checks against their
answer keys.
A target counts as fixed when the judge passes at least 2 of its 3 answers with the edit.
Without the edit, the judge passed at most 1 of 3.
A target that passes at least 2 of 3 without the edit didn't reproduce its failure.
The retest reports it as not reproduced, and leaves it out of rule 1.
An edit passes only if all three hold:
1. more than half of its reproduced targets are fixed;
2. no held-out question goes from passing at least 2 of 3 answers to passing at most 1 of 3;
3. no question of the 53 that passed without the edit fails twice with it.

If no target reproduces, the retest gives no verdict.
The person can then only reject the edit, or keep it for a later run.

The judge and the proposer both run Anthropic `claude-opus-5-5`.
This replaces ADR-0026's judge model, `claude-opus-5`.
The answer model stays `claude-sonnet-5`.

## Worked examples

### An approved edit passes its retest, and the person keeps it

1. DeployDesk answers the working questions with the current prompt files, and the loop saves
   each answer.
2. For a question where an invoice look-up disagrees with a refund policy, the judge says a
   billing specialist was needed. DeployDesk answered it instead, so code records a missed
   handoff.
3. Code groups that failure with the other missed handoffs.
4. On the first review page, the person marks that failure real. The person marks one other
   failure in the group not real, so the proposer never sees it.
5. The proposer suggests one edit to `answer_draft.txt`: a sentence telling the answer model to
   hand off when a look-up contradicts a policy.
6. Code checks the edit. The file is on the list, and the old text appears exactly once.
7. Code also checks the placeholders and the size. A placeholder, such as `@{question}`, marks
   where code inserts text. The edit keeps every placeholder and adds at most 300 characters.
8. On the second review page, the person approves the edit.
9. The retest answers each target and each held-out question 3 times without the edit, and 3
   times with it. The judge grades every answer.
10. For the 53 without the edit, the retest reuses a saved run. That run used the same prompt
    files, from a checkout with no uncommitted changes. Without such a run, the retest makes one.
11. The retest answers the 53 once with the edit. Code checks score both runs of the 53.
12. Every target still fails without the edit, so each one counts. More than half of them are
    fixed, no held-out question starts failing, and no question of the 53 fails twice.
    The third review page shows the verdict "passed".
13. The person keeps the change. The history file gains an `accepted` row with the old and new
   text, and the command prints the commit command for the person to run.

Test: `prompt_loop/tests/test_retest.py::test_edit_meeting_all_three_rules_passes`.
It doesn't exist yet; the task that builds the retest writes it.

### An edit fixes its targets, but breaks a question of the 53

1. The person approves an edit to `answer_draft.txt`. It tells the answer model to hand off
   whenever two policies apply.
2. With the edit, more than half of its targets are fixed, and no held-out question starts
   failing. Judging the targets alone would keep this edit.
3. One question of the 53 passed its code checks without the edit. With the edit, DeployDesk
   hands it off, but its answer key says DeployDesk should answer.
4. The retest answers that question once more, because one failure can be chance. It fails again,
   so rule 3 fails.
5. The third review page shows the verdict "failed", with that question's answer before and
   after the edit.
6. The person rejects the change and writes a reason. Code puts the old text back in
   `answer_draft.txt` and in the prompt snapshots. The history file gains a `rejected` row.
7. The next time the proposer writes an edit for the same targets, its prompt includes that
   reason.

Test: `prompt_loop/tests/test_retest.py::test_edit_failing_a_passing_question_twice_is_rejected`.
It doesn't exist yet; the task that builds the retest writes it.

### The proposer suggests an edit to the judge's prompt

1. For a group of unneeded handoffs, the proposer's reply includes an edit to `judge.txt`. The edit
   would tell the judge to accept a handoff on any refund question.
2. Code checks the edit before any person sees it. `judge.txt` is not on the list of files the
   loop may edit.
3. Code refuses the edit. The history file gains a `refused` row that names the check, and code
   saves the suggestion as a flag for the person.
4. `judge.txt` stays unchanged, the person can't approve the edit, and no retest runs.

Test: `prompt_loop/tests/test_edit_checks.py::test_edit_to_judge_prompt_is_refused`.
It doesn't exist yet; the task that builds the edit checks writes it.

### A change to DeployDesk breaks the parked loop

1. A developer changes a field in `src/deploydesk/schema.py` that the coding-agent loop reads.
2. On the push, CI runs `make check`. It passes, because `make check` runs no code from
   `improvement_loop/`.
3. CI no longer runs `make improvement-check`, so no CI step fails.
4. A person who later runs `make improvement-check` sees it fail. Whoever restarts the parked loop
   fixes it then.

Test: `tests/test_tooling.py::test_ci_runs_the_canonical_quality_gate_on_push_and_pull_request`
checks that CI runs `make check` and not `make improvement-check`.

## Alternatives considered

- **Keep the coding-agent loop's check in CI.** Every change to DeployDesk would keep paying to
  maintain a loop that has not yet closed one question.
- **Delete the coding-agent loop.** We would lose its tested code and records. Parking costs
  nothing while CI doesn't run it.
- **Close one question with the coding-agent loop first, as its own plan says.** A code change
  needs a planner, an implementer, a branch and a code review. The newest defects need only a
  prompt edit.
- **Give the prompt loop its own check outside `make check`, like the parked loop.** A separate
  check is easy to skip. The history file's replay test must run whenever a prompt file changes.
  That test rebuilds every allowed prompt file from the history file, byte for byte.
- **Review the problems and the edits on one page, after the proposer runs.** The person would
  sit down once instead of twice. But the proposer would spend a paid call writing edits for
  failures that the person then rejects as false alarms.
- **Keep an edit whenever its targets pass.** The second example shows an edit that fixes its
  targets and breaks a question that passed before.
- **Keep the judge on `claude-opus-5`.** Earlier judge verdicts would still compare with new ones.
  The person chose one newer model, `claude-opus-5-5`, for the judge and the proposer.
- **Use a different model for the proposer than for the judge.** A different model is less likely
  to write text that only suits its own grading. The person chose one model for both.

## Consequences

- CI no longer runs the parked loop's tests. `make check` still lints its code and reads some of
  its files, so an edit inside `improvement_loop/` can still fail `make check`.
- A change elsewhere that breaks the parked loop shows only when someone runs the loop's own tests.
- Restarting the coding-agent loop means fixing whatever broke while it was parked. It also means
  recording its prompt copy again, with `python3 -m improvement_loop.tests.record_prompt_snapshots`.
- Only prompt text changes. A failure caused by search, a fixture or a policy document becomes a
  flag for the person, never an edit.
- Earlier judge verdicts no longer compare with the loop's, and no person has checked the new
  judge yet. The false-alarm count on the first review page is that first check.
- One model grades the answers and writes the edits. The judge also grades the held-out
  questions, so only the 53's code checks measure an edit without that model.
- Replace this decision if a person can't take one failure to a kept or rejected change using only
  the running guide.
- Restart the coding-agent loop when a failure needs a code change that no prompt edit can make.
