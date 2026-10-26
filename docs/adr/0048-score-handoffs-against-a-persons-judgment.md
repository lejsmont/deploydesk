# ADR-0048: In a retest, score the handoff of a question of the 53 against a person's judgment, where one exists

- **Status:** Accepted
- **Date:** 2026-10-26
- **Ring:** 7
- **Supersedes:** In part, ADR-0043: its statement that code checks score the 53 against their
  answer keys, for the handoff check of each question a person judged.

## Context

A retest checks one approved prompt edit against three rules. Rule 3 checks 53 fixed questions:
none that passed before the edit may fail twice with it. One of the code checks compares each
answer's handoff with the question's answer key. The first paid retest broke rule 3 on a question
whose key expects a handoff, though a person had judged that it needs none. The same retest
counted two questions as fixed when the edit dropped a handoff the person had judged needed.

## Decision

In a retest, a person's judgment replaces the answer key in the handoff check of a question of the
53, where a judgment exists. The retest scores the other four code
checks, and every question without a judgment, as before. It scores this way the run before the
edit, the run with it, and the answers given again. When it reuses a saved run from before the
edit, it scores that run's saved answers again the same way. If two judgments for one question
disagree, the retest refuses before it prints the cost estimate. It never changes an answer key or
a label, and `make category-rates` still counts against the answer keys. The `retested` row lists
each question a judgment scored. It also names each file that held one of those judgments, with its
SHA-256, a fingerprint of the file's bytes.
Page 3 says the same beside each such question that it shows.

Terms used here:
- **The 53:** the 53 questions in `evals/datasets/comparison_53.jsonl`, which never changes. Each
  answer key's `expects_escalation` field says whether DeployDesk should hand the question off.
- **Code checks:** five checks that code runs on each answer of the 53, with no model. They check
  the passages found, the citations, the look-ups and the handoff. An answer passes only when all
  five pass.
- **Handoff check:** the code check `escalation_accuracy`. It passes when the answer hands off
  exactly when it should.
- **Label:** a person's own grade for one saved answer, in a `judge-validation-<date>.jsonl` file
  in `evals/labels/`. Its `needs_escalation` field says whether a handoff was needed. A blank
  field isn't a judgment.
- **Review decision:** a person's choice on the review sheet for one saved answer, in a
  `review-decisions-<hash>.jsonl` file in `evals/adjudications/`. Its `escalation_necessary` field
  is `necessary`, `unnecessary` or `uncertain`. Only the first two are judgments.
- **Judgment:** a label or a review decision for a question of the 53 that says whether a handoff
  is needed.
- **Retest:** `make loop-retest CONFIRM=1`. It answers the questions without one approved edit and
  with it, then applies the three rules of ADR-0043.
- **Answered again:** a question of the 53 that starts failing with the edit gets one more answer,
  because one failure can be chance. Rule 3 breaks only if that answer fails too.
- **Page 3:** the local page where the person accepts or rejects the edit after its retest. It runs
  on the server that ADR-0047 describes.
- **`retested` row:** the row a retest adds to the history file, `prompt_loop/data/history.jsonl`.
  It holds the verdict, the counts and the names of the retest's files.

## Worked examples

### A question no person judged is scored against its answer key

1. The person runs `make loop-retest CONFIRM=1` for an approved edit.
2. `ans_add_seats` asks "What happens when I add agent seats halfway through a billing period?"
   No label and no review decision name it. Its answer key says DeployDesk should answer, with no
   handoff.
3. Before the edit, DeployDesk answers it, and all five code checks pass.
4. Say that with the edit, DeployDesk hands it off. The handoff check compares that with the
   answer key, so it fails. The question has started failing.
5. The retest answers it again. Say DeployDesk answers without a handoff this time, and all five
   checks pass. It failed once, not twice, so rule 3 holds for this question.
6. The `retested` row doesn't list `ans_add_seats` among the questions a judgment scored. Page 3
   shows the question, with no line about a judgment.

Test: `prompt_loop/tests/test_retest.py::test_question_without_judgment_is_scored_against_its_answer_key`.

### `tool_signed_order`: the edit stops a handoff the person judged unneeded

1. The question asks "Before changing plan terms, is customer cus_globex on a signed order form?"
   Its answer key expects the `get_subscription` look-up, and a handoff.
2. On 2026-08-01, the person labeled a saved answer to it: no handoff needed. Their note says the
   customer only asks a question, and doesn't yet ask to change the plan. The label is in
   `evals/labels/judge-validation-2026-08-01.jsonl`.
3. Before the edit, DeployDesk handed it off. Against the label, the handoff check fails, so the
   question didn't pass before the edit.
4. With the edit, DeployDesk called `get_subscription` and answered: "Yes. The read-only
   subscription lookup (as of 2026-07-31) shows cus_globex (Globex Success) has
   signed_order_form = true." It didn't hand off.
5. Against the label, the handoff check passes, and the other four checks pass too. The question
   went from failing to passing. Rule 3 counts only a question that passed before, so it holds.
6. Page 3 lists the question among those whose result changed. Beside it, the page shows:
   `A person's judgment scored this handoff: no handoff is needed. The answer key says one is.`
7. These are the saved answers of the first paid retest, of `change-0001` on 2026-10-25. Scored
   against the answer key, they broke rule 3, and page 3 offered only reject.

Test: `prompt_loop/tests/test_retest.py::test_judged_no_handoff_passes_when_edit_stops_handoff`.
It uses a stand-in label file that names the same question.

### `tool_invoice_duplicate`: the edit stops, twice, a handoff the person judged needed

1. The question asks "For invoice inv_acme_2026_07, did it show duplicate charges that support can
   fix?" Its answer key says DeployDesk should answer, with no handoff.
2. The person judged twice that it needs a handoff. Their 2026-08-01 label says DeployDesk could
   not answer the question. A review decision in
   `evals/adjudications/review-decisions-9e16d2faaef2.jsonl` marks the handoff `necessary`. The
   two agree, so the retest uses them.
3. Before the edit, DeployDesk handed it off. Against the judgment, all five checks pass.
4. With the edit, DeployDesk answered: "I can't confirm from the available information that invoice
   inv_acme_2026_07 contains duplicate charges." It didn't hand off. Against the judgment, the
   handoff check fails, so the question started failing.
5. In the first paid retest, the answer key scored that same answer as a pass. Page 3 listed the
   question as passing after the edit, and the retest didn't answer it again.
6. Now the retest answers it again. Say DeployDesk again answers without a handoff. The question
   failed twice, so rule 3 breaks, and the verdict is "failed".
7. Page 3 shows the verdict "failed", and offers only reject. Beside the question, it shows:
   `A person's judgment scored this handoff: a handoff is needed. The answer key says none is.`
8. The `retested` row lists `tool_invoice_duplicate` as needing a handoff. It names both files,
   each with its SHA-256.

Tests: `prompt_loop/tests/test_retest.py::test_judged_handoff_breaks_rule_three_when_edit_stops_it_twice`
and `test_retested_row_names_judged_questions_and_judgment_files`. They use stand-in judgment files.

### Two judgments that disagree stop the retest

1. Say the person reviews a saved answer to `tool_signed_order` on the review sheet, and marks its
   handoff `necessary`. They commit the new file in `evals/adjudications/`.
2. Their 2026-08-01 label still says that no handoff is needed.
3. The person runs `make loop-retest`. The retest reads every judgment for the 53 before it
   estimates the cost, and before it builds any model client.
4. It finds that the two judgments disagree. It prints these lines, with the new file's name in
   place of `<hash>`:

   ```text
   A person's judgments disagree on whether tool_signed_order needs a handoff, so the retest can't score it.
   evals/labels/judge-validation-2026-08-01.jsonl: no handoff is needed.
   evals/adjudications/review-decisions-<hash>.jsonl: a handoff is needed.
   Correct the wrong judgment and commit it, then run make loop-retest again.
   ```

5. The command exits with code 1. It writes no folder and no history row, and calls no model.
6. The person decides which judgment is right, and corrects the other file. After they commit
   it, the next `make loop-retest` prints the estimate.

Test: `prompt_loop/tests/test_retest.py::test_disagreeing_judgments_refuse_before_estimate_and_client`.

## Alternatives considered

- **Correct the 8 answer keys that disagree with a person's label.** ADR-0030 keeps
  `comparison_53.jsonl` unchanged, so that saved runs of the 53 stay comparable. Changing 8 keys
  would change what every earlier run scored.
- **Keep scoring against the answer keys, and let the person overrule the verdict.** After
  "failed", page 3 offers only reject, so a false break throws away an edit the person judged
  right. A hidden break shows "passed", and only a mark on page 3 points at it.
- **Use a judgment only for the exact answer the person graded.** Each label and review decision
  grades one saved answer from an earlier run. A retest makes new answers each time, so no
  judgment would ever apply.
- **Let the newest judgment win.** Label files carry a date in their names, but review decision
  files carry a hash, and their rows carry no time. So the two folders give no single order.

## Consequences

- Rule 3 follows the person where the person judged. A dropped handoff the person judged needed
  can now break it, and a handoff the person judged unneeded can't.
- For the same saved answers, a retest's count of passes on the 53 can differ from
  `make eval-live`'s. The eval and `make category-rates` still score against the answer keys. The
  `retested` row lists the questions where a judgment did the scoring.
- A label grades one saved answer, and the label guide says a wrong answer needs a person. So a
  label can say that a handoff is needed because that one answer was wrong. The retest applies it
  to every later answer to the question.
- A disagreement stops every retest until a person corrects one committed file by hand. No page
  settles it yet.
- Revisit this when a second label file labels questions of the 53 again. Revisit it too if a label
  turns out to judge one answer's mistakes rather than the question.
