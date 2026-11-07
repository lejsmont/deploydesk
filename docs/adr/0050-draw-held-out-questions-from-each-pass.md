# ADR-0050: Draw the held-out questions from each pass's answers, after page 1

- **Status:** Accepted
- **Date:** 2026-11-07
- **Supersedes:** In part, ADR-0045: when the draw happens, which questions it draws from, and its
  exclusions file. In part, ADR-0044: its exclusions file, and its draw of one question of each
  kind. In part, ADR-0043: its working questions.

## Context

The prompt loop improves DeployDesk's prompt files: the written instructions that its language
models follow. One **pass** of the loop starts from one answers file: DeployDesk's answers to a
batch of questions. The judge model, a language model, grades each answer. On page 1, a browser
page, a person marks which failures are real. The proposer model, another language model, then
suggests a prompt edit for them: one exact change to one prompt file. The person approves it on
page 2, and keeps or rejects it on page 3. The history file, `prompt_loop/data/history.jsonl`,
records every step. Commands only add rows to it, and never change one.

Before anyone keeps a prompt edit, a retest checks that it breaks nothing it didn't aim at. For
that, the loop keeps some questions away from the proposer model: the **held-out questions**. The
retest asks them again, without and with the prompt edit, and the judge model grades each answer.
A held-out question that goes from passing to failing rejects the prompt edit.

Until now the loop drew 6 held-out questions once, before any answers. It drew them from 18
questions written in advance, in `fresh_adjudication.jsonl`, and kept the other 12 as the working
questions. An exclusions file kept 7 questions out of the draw, because earlier readings had
found defects in them (ADR-0045).

In production, each question arrives with its answer. A customer asks, DeployDesk answers, and
the request log holds both. Nobody knows the questions in advance, and no earlier reading exists.
So a draw made before any answers can't work on real traffic. The retest also asked only questions
in the working file. So it couldn't ask again a question that someone typed into the service.

## Decision

We draw the held-out questions from each pass's answers after page 1, taking only questions whose
every answer the judge model passed.

**The traffic.** The loop sends the 18 questions in `fresh_adjudication.jsonl` to the service, as
a support agent would. A support agent is the person who asks DeployDesk a customer's question. A
question that someone types into the service joins the pass when the loop reads the log.

**The draw.** `make loop-split SEED=<number>` waits until every failure has a choice on page 1.
It then picks 6 questions at random among the questions the judge model passed. The seed, a
whole number, makes the draw repeatable. The old draw picked one question for each kind of defect
that the 18 questions probe, their `defect_class`. Real traffic has no such kinds, so the draw no
longer does.

**What stays the same.**

- ADR-0045's rule: the draw never holds out a question with a failed answer, even when the
  person marks the failure not real. The retest reads the judge model's grades, not the person's.
  A question it failed once can fail again by chance, and reject a good prompt edit.
- The judge model, the proposer model, pages 1 to 3, and the retest's three rules.
- The frozen 53 eval questions: a question set in `golden_53.jsonl` that never changes, which
  code checks score in every retest. The retest still reuses a saved run of them.
- Every earlier row of the history file. That includes the retest of `change-0001`, the first
  prompt edit.

**Edge cases and safeguards.**

- The draw never takes a question with one failed answer, even after the person marks it not
  real. Test:
  `prompt_loop/tests/test_split.py::test_draw_takes_only_questions_the_judge_passed`.
- Answers with the same text count as one question, ignoring case and spacing. A failed copy keeps
  every copy out. Test:
  `prompt_loop/tests/test_split.py::test_draw_excludes_passed_question_with_failed_typed_copy`.
- Two copies that both passed take at most one place in the draw. Test:
  `prompt_loop/tests/test_split.py::test_draw_takes_at_most_one_id_for_passed_text_copies`.
- The draw refuses while a failure has no choice on page 1. Test:
  `prompt_loop/tests/test_split.py::test_draw_waits_for_page_1`.
- With fewer than 6 questions that passed, the draw refuses and prints the count. Test:
  `prompt_loop/tests/test_split.py::test_draw_refuses_when_fewer_than_six_passed`.
- Each answers file gets one draw. `make loop-propose` refuses until it exists, so nobody can draw
  again after seeing a prompt edit. Tests:
  `prompt_loop/tests/test_split.py::test_draw_records_history_row_and_refuses_a_second_draw`,
  `prompt_loop/tests/test_propose.py::test_propose_refuses_without_a_draw`.
- The proposer model never gets a held-out question's text under another id. Test:
  `prompt_loop/tests/test_propose.py::test_propose_refuses_held_out_text_under_another_id`.
- The retest refuses when the answers file changed after the draw. Test:
  `prompt_loop/tests/test_retest.py::test_retest_refuses_changed_answers_file`.
- A draw already in the history file still reads if a later draw takes another count. Test:
  `prompt_loop/tests/test_history.py::test_held_out_draw_with_five_ids_survives_count_change`.

**What it records.** A `held_out_drawn` row in the history file holds the answers file's path, its
SHA-256, the seed and the drawn question ids. A SHA-256 is a fingerprint of a file's bytes. Test:
`prompt_loop/tests/test_split.py::test_draw_records_history_row_and_refuses_a_second_draw`.

## Before and after

```mermaid
---
title: Before - one pass of the prompt loop
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart TD
  accDescr: make loop-split drew 6 held-out questions once, before any answers, from 18 questions written in advance. The loop collected answers to the other 12, the working questions. The judge model graded each answer, the person marked real failures on page 1, and the proposer model suggested prompt edits. The retest read its target questions from the working file and the held-out questions from the held-out file.
  draw["make loop-split draws 6 held-out<br>questions once, before any answers"]
  collect["Collect answers to<br>the 12 working questions"]
  judge["The judge model<br>grades each answer"]
  page1["Page 1: the person<br>marks the real failures"]
  propose["The proposer model<br>suggests prompt edits"]
  retest["The retest reads its questions<br>from the two question files"]
  draw --> collect
  collect --> judge
  judge --> page1
  page1 --> propose
  propose --> retest
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class draw,collect,retest focus
  class judge,page1,propose container
```

```mermaid
---
title: After - one pass of the prompt loop
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart TD
  accDescr: The loop collects answers to the 18 questions, and to any question typed into the service. The judge model grades each answer, and the person marks real failures on page 1. Then make loop-split draws 6 held-out questions from the questions the judge model passed. The proposer model suggests prompt edits, and the retest reads its target and held-out questions from the drawn answers file.
  collect["Collect answers to the 18 questions,<br>and to any typed-in question"]
  judge["The judge model<br>grades each answer"]
  page1["Page 1: the person<br>marks the real failures"]
  draw["make loop-split draws 6 held-out<br>questions the judge model passed"]
  propose["The proposer model<br>suggests prompt edits"]
  retest["The retest reads its questions<br>from the drawn answers file"]
  collect --> judge
  judge --> page1
  page1 --> draw
  draw --> propose
  propose --> retest
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class draw,collect,retest focus
  class judge,page1,propose container
```

The draw moves from before any answers to after page 1, and the retest asks the questions saved
in the pass.

## Worked example

### A typed-in question becomes a target, and the retest asks it again

This is the case the old draw couldn't handle: a question nobody wrote in advance fails, and a
prompt edit aims at it.

```mermaid
sequenceDiagram
  accDescr: The person collects one pass of answers, including a question typed into the service. The judge model grades them and the person marks the typed question's failure real on page 1. make loop-split draws 6 held-out questions the judge model passed, and the history file records the draw. The proposer model suggests a prompt edit for the typed question, and the person approves it. make loop-retest reads the draw, checks the answers file, and asks the typed question and the 6 held-out questions again.
  actor Person as The person
  participant Service as DeployDesk's service
  participant Judge as The judge model
  participant Split as make loop-split
  participant History as The history file
  participant Proposer as The proposer model
  participant Retest as make loop-retest
  Person->>Service: Send the 18 questions, and type one more
  Service-->>Person: One answers file, read from the request log
  Person->>Judge: make loop-judge
  Judge-->>Person: A failure on the typed question
  Person->>Split: make loop-split SEED=47, after page 1
  Split->>History: A held_out_drawn row with the file's SHA-256
  Person->>Proposer: make loop-propose
  Proposer-->>Person: A prompt edit aimed at the typed question
  Person->>Retest: make loop-retest, after page 2
  Retest->>History: Read the draw
  Retest->>Service: Ask the typed question and the 6 held-out questions again
```

1. The person sends the 18 questions in `fresh_adjudication.jsonl` to DeployDesk's service with
   `make loop-send`. Someone also types a question into the service. `make loop-read-logs` saves
   every answer in one answers file. The typed question's id starts with `log-`, then its
   request id.
2. The judge model grades each answer with `make loop-judge`. It fails the answer to the typed
   question. On page 1, the person marks that failure real.
3. The person runs `make loop-split SEED=47`. It counts the questions whose every answer the
   judge model passed, and draws 6 of them. The typed question failed, so it isn't among them.
4. The history file gains a `held_out_drawn` row. It names the answers file, with its SHA-256,
   the seed 47 and the 6 drawn ids.
5. `make loop-propose` sends the real failure to the proposer model, which suggests a prompt edit
   aimed at the typed question. On page 2, the person approves it.
6. `make loop-retest` reads the draw, and checks the answers file's SHA-256. It takes the text of
   the typed question and of the 6 held-out questions from that file.
7. DeployDesk answers the typed question 6 times: 3 without the prompt edit and 3 with it. The
   judge model grades each answer.

Test: `prompt_loop/tests/test_retest.py::test_retest_asks_typed_question_from_drawn_answers_file`.

## Alternatives considered

- **Keep one draw, made before any answers.** Real traffic gives no questions in advance, and no
  earlier reading to build an exclusions file from.
- **Draw at random as soon as the answers arrive, before grading.** The draw could then hold out a
  real failure, and no prompt edit could aim at it in that pass.
- **Draw from every answer the person didn't mark a real failure.** The draw could then hold out
  a false alarm. The judge model can fail it again by chance in the retest, and reject a good prompt
  edit. ADR-0045 rejected this for the same reason.
- **Let the retest draw the held-out questions itself.** A person could then run the retest again
  until a draw lets the prompt edit pass. Recording the draw before the proposer model runs rules
  that out.

## Consequences

- The loop runs on questions that arrive with their answers, as in production. A failure on a
  question typed into the service can be a target question.
- Each pass gets its own held-out questions, so two passes' retests don't compare held-out
  questions with each other. The frozen 53 eval questions stay the fixed comparison.
- The answers file must stay on the person's machine, unchanged, until the retest. Git ignores it.
- Sending the 18 questions costs 18 answers instead of 12.
- Revisit this when the loop reads real customer traffic. A pass with many questions may need more
  than 6 held-out questions, or a draw that spreads them across topics.
