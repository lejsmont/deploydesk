# ADR-0053: Grow the corpus without a new reference run, and compare only runs on the same data

- **Status:** Accepted
- **Date:** 2026-11-21
- **Supersedes:** In part, ADR-0049: which run a report compares with.

## Context

DeployDesk answers billing questions for a made-up software company's support desk. It answers
from made-up data:

- policy documents, which it stores cut into **chunks**, the short pieces its search returns. Each
  chunk has a one-sentence **summary line** that search also reads;
- account records, which its **look-ups** read.

The demo site, a planned public website, needs billing situations that this data didn't cover. So
the policy documents grew from 12 to 30, and their chunks from 32 to 79. The account records grew
from 20 to 42.

DeployDesk's published scores come from the **reference run**
([ADR-0049](0049-measure-on-the-frozen-53-against-a-reference-run.md)): 3 paid runs of the
**frozen 53 eval questions**, a question set that never changes. Each question has an **answer
key**, which says what a good answer must do. The reference run measured the 12 documents. It also
came before `change-0003`, the only prompt edit kept so far. A prompt edit changes DeployDesk's
prompt files, the instructions its language models follow. A new reference run costs 3 paid runs,
and the person who runs DeployDesk chose not to pay for one.

DeployDesk saves answers to score and reuse them later. Each saved answer named its prompt version,
a hash of the prompt files, but not its data. So after the growth, three places could mix answers
on 12 documents with answers on 30:

- the **retest**, which measures one prompt edit. It can reuse a saved run of the frozen 53 eval
  questions as its **before-run**, its answers without the prompt edit;
- the grouping step of the prompt loop, the loop that suggests prompt edits;
- the eval report, which compares a run's scores with an earlier run.

The growth could also change search. Search takes the 32 chunks closest in meaning, and the
**answer model**, the language model that drafts each answer, reads the top 8. With 79 chunks, a
needed chunk could drop out of the top 8. DeployDesk's two search stores, Chroma in the container
image and pgvector in the deployed service, could also disagree.

## Decision

We grow the data without a new reference run; the retest, the grouping and the eval report use only
answers with the same data version.

**The data version** is a 12-character hash of the policy documents, their summary lines and the
account records. A run records it only when its search index holds the same data as its own files.
Otherwise it records `""`, which matches no run. Saved answers, saved runs, index load records and
request log lines now carry it. In the log line it sits beside the fields that
[ADR-0046](0046-request-log-carries-the-evidence.md) lists.

**Where DeployDesk requires it.**

- The retest reuses a saved run only with today's prompt version and data version. No paid run has
  both yet, so the next retest pays for its before-run.
- The grouping leaves out answers from other data, and counts them as "other data".
- An eval report compares only with an earlier run of the same question set and data version.
  ADR-0049's rule needed only the same question set.

**Add, never edit.** Answer keys name chunks by their place in a document. So the growth adds
documents and records, and edits none. A test pins each one that existed before, and the 32 summary
lines.

**Two free checks instead of a paid run.** Neither calls a language model.

- The **rank check** compares where search ranks each chunk an answer key names, before and after
  the growth. None left the top 8. It can't show what the answer model writes from the new chunks.
- The **parity check** searches the frozen 53 eval questions in both stores, inside one container
  image. All 53 returned the same chunks in the same order. It can't show a search on a Mac, which
  can order chunks differently, or the deployed database, which still holds the 12 documents.

**What the reference run still shows:** DeployDesk with the 12 documents and the prompt files
before `change-0003`, and nothing later.

**A new reference run is due** when a page needs a score for DeployDesk as it is now. It is also
due when someone proposes a change to a search setting, or the answer model, a question or an
answer key changes.

**What stays the same:** the search code and its settings, and every question and answer key.

**Edge cases.**

- A run records `""` when its index holds other data. Test:
  `tests/offline/test_eval.py::test_eval_records_only_data_version_matching_loaded_index`.
- A saved answer from before the data version existed reads with `""`, and matches nothing. Test:
  `tests/test_data_version.py::test_old_saved_answer_reads_with_empty_data_version`.

## Before and after

```mermaid
---
title: Before - which saved answers DeployDesk reuses and compares
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart TD
  accDescr: A run searched the index, answered questions, and saved each answer with its prompt version and answer model. The retest's reuse check, the prompt loop's grouping and the next eval report each matched saved answers without knowing their data.
  load["The search index"]
  run["A run answers questions"]
  save["It saves each answer, with its<br>prompt version and answer model"]
  reuse["The retest's reuse check"]
  grouping["The prompt loop's grouping"]
  report["The next eval report"]
  load -- "Chunks" --> run
  run --> save
  save -- "Same question set, prompt<br>version and answer model" --> reuse
  save -- "Same prompt version<br>and answer model" --> grouping
  save -- "Same question set" --> report
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class load,save,reuse,grouping,report focus
  class run container
```

```mermaid
---
title: After - which saved answers DeployDesk reuses and compares
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart TD
  accDescr: A run searches an index whose load record names a data version, then answers questions. It saves each answer with its prompt version, answer model and data version. It saves an empty data version when the index and its own files differ. The retest's reuse check, the prompt loop's grouping and the next eval report each also need the same data version.
  load["The search index: its load<br>record names a data version"]
  run["A run answers questions"]
  save["It saves each answer, with its<br>prompt version, answer model<br>and data version"]
  reuse["The retest's reuse check"]
  grouping["The prompt loop's grouping"]
  report["The next eval report"]
  load -- "Chunks" --> run
  run --> save
  save -- "Same question set, prompt<br>version, answer model<br>and data version" --> reuse
  save -- "Same prompt version,<br>answer model and<br>data version" --> grouping
  save -- "Same question set<br>and data version" --> report
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class load,save,reuse,grouping,report focus
  class run container
```

Each saved answer now names its data version, and all three places use an answer only when its
data version matches.

## Worked example

### After the corpus grows, a retest pays for its before-run

This is the mix-up the data version exists to stop: a saved run that matches in every other way,
but comes from older data.

```mermaid
sequenceDiagram
  accDescr: Suppose a paid saved run on the 12 documents, at today's prompt version, meets every other reuse condition. The person runs make loop-retest, which finds that run in evals/results/ and skips it, because its data version differs. Its estimate counts the frozen 53 eval questions twice. With CONFIRM=1, DeployDesk answers each question without the prompt edit, and the answer model drafts each answer. The retest saves the before-run with today's data version. The history file gets a retested row whose comparison.reused is false.
  actor Person as The person
  participant Retest as make loop-retest
  participant Results as evals/results/
  participant DeployDesk
  participant Model as The answer model
  participant History as The history file
  Person->>Retest: make loop-retest
  Retest->>Results: Find a saved run of the frozen 53 eval questions
  Results-->>Retest: Suppose: a paid run on the 12 documents, at today's prompt version
  Retest->>Retest: Its data version differs, so skip it
  Retest-->>Person: No run to reuse, and the cost estimate
  Person->>Retest: make loop-retest CONFIRM=1
  Retest->>DeployDesk: Ask each question, without the prompt edit
  DeployDesk->>Model: The question and its chunks
  Model-->>DeployDesk: A draft answer
  DeployDesk-->>Retest: The answer
  Retest->>Results: Save the before-run, with data version 5b017edb5c56
  Retest->>History: A retested row, with comparison.reused false
```

1. Today's files give data version `5b017edb5c56`. The prompt files give prompt version
   `cebc4c01a272`.
2. Suppose a person ran `make eval-live` after keeping `change-0003`, before the new documents
   arrived. That run matches today's prompt version and answer model. Its rows name the 12
   documents' data version.
3. The person approves a new prompt edit and runs `make loop-retest`. The reuse check finds that
   run first, as the newest, and skips it: its data version differs. No older run qualifies.
4. The retest prints that it found no run to reuse. Its cost estimate counts the frozen 53 eval
   questions twice: without the prompt edit and with it.
5. With `CONFIRM=1`, DeployDesk answers each question without the prompt edit. The retest saves
   those answers as its before-run, each row naming `5b017edb5c56`.
6. The `retested` row it adds to the history file has `comparison.reused: false`.

Test: `prompt_loop/tests/test_retest.py::test_comparison_reuse_requires_complete_clean_matching_run[data_version]`.
It plants a newer saved run with another data version, and the reuse check skips it. The test
stops at the reuse check.

## Alternatives considered

- **Pay for a new reference run.** It costs 3 paid runs. It would also measure the growth and
  `change-0003` together, so a moved score couldn't show its cause.
- **Use the summary file's hash of the policy documents.** It doesn't cover the summary lines or
  the account records.
- **Take the data version from the index alone.** The look-ups read the account records from the
  run's own files, not from the index.
- **Edit the 12 documents instead of adding new ones.** An edit could move what an answer key
  points at.
- **Warn about other data instead of refusing it.** A person can miss a warning. A refusal costs
  one paid run.

## Consequences

- No answer from other data stands in for today's, in a retest, the grouping or an eval report.
- The next retest pays for its before-run.
- Nothing has measured DeployDesk's answers with the 30 documents. The README's scores describe the
  12 documents, and say so.
- The data version names the files, not the machine. A Mac and the container image share one, yet
  3 frozen 53 eval questions got a different top 8 on each.
- `make category-rates` still counts runs across data versions. A later decision says which runs it
  may count together.
- Revisit this when a new reference run is due, or when an existing document must change.
