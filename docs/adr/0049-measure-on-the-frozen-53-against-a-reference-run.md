# ADR-0049: Measure DeployDesk on the frozen 53 eval questions, against a reference run

- **Status:** Accepted
- **Date:** 2026-11-04
- **Supersedes:** ADR-0048 in full. In part, ADR-0030 and ADR-0043, where they name another file
  for these 53 questions.

## Context

DeployDesk answers billing questions for a support desk. To know whether a change made it better
or worse, a person compares its scores before and after the change.

A score comes from a question set: questions that each have an answer key. An answer key says
what a good answer to one question must do. It names the documents to cite and the account
look-ups to make. It also says whether DeployDesk must hand the question to a billing specialist.
`make eval-live` asks DeployDesk every question in a question set, with a real language model.
Five code checks, which call no model, then score each answer against its answer key.

Two scores compare only when they come from the same questions and the same answer keys. Until
now, a saved run didn't record which file scored it. So a report compared its scores with the
previous run of the same 53 questions, even when that run's answer keys differed.

## Decision

We measure DeployDesk on the frozen 53 eval questions in `evals/datasets/golden_53.jsonl`, and
compare later results with a reference run of them.

**The question set.** `golden_53.jsonl` holds 53 questions, each with its answer key, and it
never changes. `make eval-live` scores it by default. Any other command that scores these 53
questions uses its answer keys too.
[The question files' README](../../evals/datasets/README.md) says where the file came from.

**The reference run.** A person runs `make eval-live` 3 times on the frozen 53 eval questions.
Each run comes from a checkout with no uncommitted changes, with answer review off: no second
language model reads the drafts. The answer model, the language model that drafts each answer,
doesn't give the same answer every time. So 3 runs show which failures repeat. One summary,
`evals/reports/<date>-reference-run.md`, brings together what the 3 runs measured. It is the only
eval result the README cites.

**Which run a report compares with.** Each saved run records the SHA-256 of the question set file
that scored it. A SHA-256 is a fingerprint of a file's bytes, so a changed answer key gives a
different one. When `make eval-live` writes a report, it compares the scores with the most recent
earlier run that has the same SHA-256. Right after the reference run, that is the last of its 3
runs. A report never compares with a run of any other file.

**What stays the same.**

- The five code checks, and what each one checks.
- Earlier reports stay in `evals/reports/` as records.

**Edge cases and safeguards.**

- Someone may run `make eval-live` on another question file in between. The next report of
  `golden_53.jsonl` still compares with the most recent run of `golden_53.jsonl`. Test:
  `tests/offline/test_eval.py::test_report_uses_newest_earlier_matching_hash_instead_of_latest_report`.
- A run saved before this change records no SHA-256, so no report compares with it. Test:
  `tests/offline/test_eval.py::test_live_report_compares_only_results_with_same_question_set_hash[missing]`.
- Changing a question or an answer key needs a new file and a new reference run. A test pins the
  SHA-256 of `golden_53.jsonl`. Test:
  `tests/offline/test_golden_questions.py::test_golden_questions_sha256_is_fixed`.

**What it records.**

- Each saved run holds the question set file's SHA-256 in every row, as `dataset_sha256`. Test:
  `tests/offline/test_eval.py::test_eval_rows_record_question_set_bytes`.
- The reference run's summary is in `evals/reports/`.

## Before and after

```mermaid
---
title: Before - which run a report compared with
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart TD
  accDescr: make eval-live scored a question file and saved a run. The next make eval-live report compared with the previous run of the same 53 questions, whatever answer keys had scored it.
  eval["make eval-live scores<br>a question file"]
  save["It saves a run"]
  next["The next make eval-live<br>report compares with it"]
  eval --> save
  save -- "The previous run of<br>the same 53 questions" --> next
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class eval,save focus
  class next container
```

```mermaid
---
title: After - which run a report compares with
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart TD
  accDescr: make eval-live scores golden_53.jsonl and saves a run with the file's SHA-256. The first 3 such runs, from a clean checkout with answer review off, are the reference run, and the README cites its summary. The next make eval-live report compares with the most recent run that has the same SHA-256.
  eval["make eval-live scores<br>golden_53.jsonl"]
  save["It saves a run with<br>the file's SHA-256"]
  ref["The reference run:<br>the README cites its summary"]
  next["The next make eval-live<br>report compares with it"]
  eval --> save
  save -- "The first 3 runs, from a clean<br>checkout, answer review off" --> ref
  save -- "The most recent run<br>with the same SHA-256" --> next
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class eval,save,ref focus
  class next container
```

Every run now records which file scored it, and a report compares only with a run of the same
file.

## Worked example

### After a change, a new report compares with the reference run

This is the comparison the reference run exists for: DeployDesk has changed, and the person wants
to know whether its scores moved.

```mermaid
sequenceDiagram
  accDescr: The person runs make eval-live after a change. DeployDesk answers each of the frozen 53 eval questions, and the code checks score each answer against its answer key. The run saves each answer with the SHA-256 of golden_53.jsonl, finds the most recent earlier run with the same SHA-256, and the report compares with it.
  actor Person as The person
  participant Eval as make eval-live
  participant DeployDesk
  participant Model as The answer model
  participant Checks as The code checks
  participant Results as evals/results/
  Person->>Eval: make eval-live
  Eval->>DeployDesk: Ask each of the frozen 53 eval questions
  DeployDesk->>Model: The question and the chunks
  Model-->>DeployDesk: A draft answer
  DeployDesk-->>Eval: The answer
  Eval->>Checks: Score it against its answer key in golden_53.jsonl
  Checks-->>Eval: Five check results
  Eval->>Results: Save each answer with the SHA-256 of golden_53.jsonl
  Eval->>Results: Find the most recent earlier run with the same SHA-256
  Results-->>Eval: The last of the reference run's 3 runs
  Eval-->>Person: A report that compares with that run
```

1. The person has already made the reference run: 3 `make eval-live` runs of the frozen 53 eval
   questions. Each run records the SHA-256 of `golden_53.jsonl`.
2. A person changes DeployDesk, then runs `make eval-live`.
3. DeployDesk answers each of the frozen 53 eval questions. It searches the policy documents for
   chunks, the short pieces that search returns. The answer model drafts an answer from them.
4. The code checks score each answer against its answer key in `golden_53.jsonl`. The run saves
   each answer with the file's SHA-256.
5. The report looks for the most recent earlier run with that SHA-256. Here that is the last of
   the reference run's 3 runs.
6. The report compares each pass rate with that run, and where search ranked the chunks each
   answer key names. It prints "Compared with" and that run's report name. It then says either
   "no pass-rate drop detected" or "Regression flagged", naming the pass rate that dropped.

Test: `tests/offline/test_eval.py::test_live_report_compares_only_results_with_same_question_set_hash`.
With no matching run, the report says "No earlier report scored the same question set file; no
comparison was made."

## Alternatives considered

- **Compare with the previous run, whatever file scored it.** Its answer keys may differ, so a
  score could move because of an answer key rather than because of DeployDesk.
- **Make the reference run a single run.** The answer model's answers vary, so one failure can be
  chance. Three runs show which failures repeat.
- **Correct a wrong answer key in place.** Every earlier run scored against the file would then
  mean something else, with nothing to show it. A new file has a new SHA-256, so the break shows.
- **Let the judge model grade these 53 questions too.** The judge model, a language model that
  grades saved answers, gives grades that vary between runs. Code checks against fixed answer keys
  give the same answer the same score every time.

## Consequences

- Every comparison uses the same 53 questions and the same answer keys. So when a score moves,
  DeployDesk's answers changed.
- The README cites one result, the reference run's summary.
- A reference run costs 3 paid runs of 53 questions each. Changing a question or an answer key
  needs a new file and a new reference run.
- Reports from before this change don't compare with the reference run. They stay in
  `evals/reports/` as records.
- Nothing checks that answer review was off in a run. The person who makes a run leaves
  `REVIEWER_MODEL` blank, as
  [the running guide](../running.md#test-option-4--quality-scores-with-a-real-model) says.
- Revisit this when a person finds a wrong answer key. Revisit it too if DeployDesk starts failing
  a kind of question that none of the frozen 53 eval questions covers.
