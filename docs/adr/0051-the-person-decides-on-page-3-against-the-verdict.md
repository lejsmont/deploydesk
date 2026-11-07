# ADR-0051: The person decides on page 3, even against the retest's verdict

- **Status:** Accepted
- **Date:** 2026-11-07
- **Supersedes:** In part, ADR-0043: its rule that after no verdict the person can only reject the
  prompt edit or keep it for a later run. It also replaces the rule, which the guide and the code
  kept, that only the verdict "passed" allows accept.

## Context

The prompt loop improves DeployDesk's prompt files: the written instructions that its language
models follow. A **prompt edit** is one exact change to one of those files. A **retest** measures
one approved prompt edit. It answers three groups of questions, without the prompt edit and with
it:

- the **target questions**, which the prompt edit aims to fix;
- the **held-out questions**, which the proposer model, the language model that writes prompt
  edits, never sees;
- the **frozen 53 eval questions**, a question set that never changes, which code checks score.

Three rules turn the results into a verdict. The prompt edit must fix more than half of the target
questions. No held-out question may start failing. No frozen 53 eval question may fail twice. The
verdict is "passed" when all three hold, "failed" when one doesn't, and absent when no target
question reproduced its failure. `make check` and a check of the prompt snapshots also run with the prompt
edit applied. If either fails, the verdict is "failed".

**Page 3** is the browser page where a person decides. Accept keeps the prompt edit. Reject puts
the old text back. Keep for a later run puts it back until a later retest. Each choice adds a row to
the history file, `prompt_loop/data/history.jsonl`. Until now, page 3 offered accept only after
"passed".

In the proof run on 2026-11-07, the retest failed `change-0002` under the second rule. The prompt
edit fixed its target question, `fresh_14`, and a frozen 53 eval question, `ans_plan_features`. But
held-out `fresh_07` went from 3 passes of 3 to 0. DeployDesk answered it where it should have made a
**handoff**: said that a billing specialist must answer. Page 3 offered only reject, so the person
couldn't weigh two fixes against one break. The rules guard against breakage. They don't say what
a prompt edit is worth.

## Decision

We let the person accept against a failed or absent verdict, after a warning and with a reason,
but not after a failed `make check`.

**The choices.**

- After "passed": accept or reject, as before.
- After a failed `make check` or snapshot check: reject only, as before.
- After the rules fail, or with no verdict: accept, reject, or keep for a later run.

**The warning.** When the person picks accept against the verdict, page 3 names each rule that
failed and the questions behind it, and suggests reject. With no verdict, it says why there is
none. The person must tick a box to confirm the warning, and write a reason.

**The summary.** The top of page 3 now sums up the retest. It gives the verdict, whether each rule
held, and the questions behind each rule. It also gives the cut-off replies and the total cost.

**What stays the same.**

- The three rules and the verdict.
- A reject reason still reaches the proposer model, the next time it writes a prompt edit for the
  same target questions.

**Edge cases and safeguards.**

- After a failed `make check` or snapshot check, page 3 offers only reject. Accepting would leave
  the repository's own tests failing, and the loop may change only prompt files. Test:
  `prompt_loop/tests/test_result.py::test_verdict_offers_only_its_choices`.
- The server works out whether an accept goes against the verdict from the retest's saved summary,
  not from the page. It refuses the accept without the confirmation, or with a blank reason, and
  writes nothing. Test:
  `prompt_loop/tests/test_result.py::test_accept_against_verdict_refuses_missing_reason_or_confirmation`.
- With no verdict, the warning says that no target question reproduced its failure, or that the
  judge model couldn't grade some answers. Test:
  `prompt_loop/tests/test_result.py::test_no_verdict_warning_explains_missing_result`.
- The summary lists the questions behind every rule that failed. Test:
  `prompt_loop/tests/test_result.py::test_summary_lists_questions_and_warning_names_every_failed_rule`.
- The history check refuses an accept against the verdict with a blank reason, even if one got past
  the server. Accepted rows written before this change still read. Tests:
  `prompt_loop/tests/test_history.py::test_accepted_against_verdict_checks_field_and_reason`,
  `prompt_loop/tests/test_history.py::test_accepted_old_and_new_rows_replay`.

**What it records.** Each `accepted` row holds `against_verdict`: `true` for an accept against the
verdict, with the person's reason, and `false` otherwise. Test:
`prompt_loop/tests/test_result.py::test_accept_against_verdict_records_confirmation_and_reason`.

## Before and after

```mermaid
---
title: Before - which choices page 3 offers
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart TD
  accDescr: The retest saved its verdict. After passed, page 3 offered accept or reject. After a failed make check or snapshot check, and after failed rules, it offered only reject. With no verdict, it offered reject or keep for a later run.
  retest["The retest saves its verdict"]
  passed["Page 3: accept or reject"]
  gate["Page 3: reject only"]
  rules["Page 3: reject only"]
  noverdict["Page 3: reject, or keep<br>for a later run"]
  retest -- "Passed" --> passed
  retest -- "Failed: make check<br>or snapshot check" --> gate
  retest -- "Failed: the rules" --> rules
  retest -- "No verdict" --> noverdict
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class rules,noverdict focus
  class retest,passed,gate container
```

```mermaid
---
title: After - which choices page 3 offers
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart TD
  accDescr: The retest saves its verdict. After passed, page 3 offers accept or reject. After a failed make check or snapshot check, it offers only reject. After failed rules, and with no verdict, it offers accept, reject or keep for a later run, and an accept needs a confirmed warning and a reason.
  retest["The retest saves its verdict"]
  passed["Page 3: accept or reject"]
  gate["Page 3: reject only"]
  rules["Page 3: accept after a warning<br>and a reason, reject, or keep"]
  noverdict["Page 3: accept after a warning<br>and a reason, reject, or keep"]
  retest -- "Passed" --> passed
  retest -- "Failed: make check<br>or snapshot check" --> gate
  retest -- "Failed: the rules" --> rules
  retest -- "No verdict" --> noverdict
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class rules,noverdict focus
  class retest,passed,gate container
```

After failed rules or no verdict, the person may now accept, but only after a warning and with a
reason.

## Worked example

### The rules fail a prompt edit that fixed more than it broke

This is the case the decision exists for. It starts from the proof run's real retest of
`change-0002`. In the proof run the repo owner rejected it. The scene follows the accept that this
decision now allows.

```mermaid
sequenceDiagram
  accDescr: The person opens page 3 for change-0002. The page sums up the retest, and shows that rule 2 failed because fresh_07 started failing. The person picks accept, and the page shows the warning naming fresh_07. The person confirms the warning and writes a reason. The server checks both, and adds an accepted row with against_verdict true to the history file.
  actor Person as The person
  participant Page as Page 3
  participant Server as result.py
  participant History as The history file
  Person->>Page: make loop-result
  Page-->>Person: Verdict: failed. Rule 2 held: no
  Person->>Page: Pick accept
  Page-->>Person: The warning: rule 2, fresh_07 started failing
  Person->>Page: Tick the box, write a reason, Save decision
  Page->>Server: Accept, confirmed, with the reason
  Server->>History: An accepted row, against_verdict true
  Server-->>Page: Saved.
```

1. The person runs `make loop-result`, and page 3 opens for `change-0002`. Its summary says
   `Verdict: failed. Rule 2 broke.`, and `Rule 2 held: no.`
2. The summary lists the target question fixed, `fresh_14`, and the held-out question that started
   failing, `fresh_07`. It also lists a frozen 53 eval question that started passing,
   `ans_plan_features`.
3. The person reads `fresh_07`'s answers lower on the page, and picks accept.
4. Page 3 shows the warning `Rule 2: a held-out question started failing: fresh_07.` It suggests
   reject. **Save decision** can't save the accept yet.
5. The person ticks `I confirm the warning and want to accept against the verdict.`, writes a
   reason, and presses **Save decision**.
6. `result.py` checks the confirmation and the reason. It adds an `accepted` row with
   `against_verdict: true` and the reason. The prompt edit stays in `answer_draft.txt`.
7. The page shows `Saved.`, then the git commands that commit the prompt file, the snapshots and
   the history file.

Test: `prompt_loop/tests/test_result.py::test_browser_summary_warns_and_requires_confirmation_and_reason`.
It runs page 3 in Chrome on a summary like the proof run's, with smaller cut-off counts and cost.

## Alternatives considered

- **Keep reject only after a failed verdict.** The person loses every prompt edit that fixes more
  than it breaks, without seeing the trade.
- **Allow accept after a failed `make check` too.** The repository's own tests would then fail, and
  nothing in the loop could fix them, because the loop changes only prompt files.
- **Replace the rules with one score that weighs fixes against breaks.** A missed handoff and a
  fixed unneeded handoff don't weigh the same, and one number hides which question broke.
- **A warning without a reason.** The history file would then hold an accept against the verdict
  that nobody explained.

## Consequences

- The person can keep a prompt edit that fixes more than it breaks, after seeing what it breaks.
- The verdict is no longer a hard gate. A careless accept can keep a prompt edit that breaks a
  question. The warning, the reason and the marked row are the guard, and `make loop-revert`
  undoes the change.
- Each `accepted` row now holds `against_verdict`. Rows written before this change read without it.
- Revisit this when more than one person runs the loop: an accept against the verdict may then
  need a second person. Revisit it too if accepts against the verdict are later reverted.
