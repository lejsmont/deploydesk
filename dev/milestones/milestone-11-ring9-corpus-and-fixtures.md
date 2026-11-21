# Milestone 11 — Ring 9: One pass of the prompt loop, then a corpus two and a half times larger

**Ring / deliverable:** Ring 9 — two pieces of work, in this order:
1. **one pass of the prompt loop** on today's 12 policy documents, which aims to keep one prompt
   edit;
2. **a corpus and fixtures about two and a half times larger.** The corpus is the set of policy
   documents DeployDesk searches. The fixtures are the account records its look-ups read. The
   ring takes the corpus from 12 documents to 30. It takes the fixtures from 6 subscriptions and
   6 invoices to 15 of each, with failed look-up records to match.

The demo site needs both:
- its deep dive into the prompt loop explains the loop on one prompt edit that the person kept;
- its corpus and fixtures pages need cases worth checking:
  - a current policy beside an archived one;
  - a look-up that disagrees with a policy;
  - two policies that both apply.

On 2026-11-08 the person decided that this ring adds no eval questions and pays for no new
reference run. So two free checks stand in for a paid measurement:
- **a rank check** compares where search ranks each wanted chunk before and after the new
  documents. A wanted chunk is a chunk that a question's answer key names.
- **a parity check** compares the two indexes DeployDesk can search: pgvector, and the Chroma
  index built into the container image.

This ring produces:
- the pass, with its decisions in the history file and a dated report;
- a data version in every saved answer, scored eval row and request log line, which reuse and
  comparison then require. The data version is one hash over the policy documents, their summary
  lines and the account records;
- a corpus plan that the person approves before any new text is written;
- new policy documents, account records and failed look-up records, each held by the corpus
  tests;
- one-line summaries for the new chunks, with the 32 existing lines kept byte for byte;
- the rank check's report and the parity check's record;
- ADR-0053, on growing the corpus without a new reference run.

The search code in `src/deploydesk/retrieve.py` doesn't change, and no search setting changes.

**What this ring is trying to find out.**

> Can the corpus grow two and a half times without changing the right answer to any of the
> frozen 53 eval questions? Can it grow without pushing a wanted chunk out of the 8 chunks the
> answer model reads, and without the two indexes disagreeing? And can the prompt loop keep a
> prompt edit for the demo site to explain?

The plan check in T3, the rank check in T8 and the parity check in T9 are where that is checked
rather than assumed.

**Why, from evidence rather than intuition.**
- **Today, search ranks the whole corpus for every question. After this ring, it won't.**
  - Search first asks the index for the 32 chunks closest in meaning. That is 4 times the answer
    window of 8: `CANDIDATE_MULTIPLIER` in `src/deploydesk/retrieve.py`, `DEFAULT_RETRIEVE_K` in
    `config.py`.
  - The corpus holds 32 chunks (`dev/demo-design/inventory.md` § 6). So today those 32
    candidates are every chunk there is.
  - Search then ranks the candidates a second way, by matching rare words. `_lexical_scores`
    counts how rare a word is among the 32 candidates only.
  - With about 160 chunks, meaning alone picks which 32 the word ranking sees. A wanted chunk
    that only the word ranking placed high can drop out.
  - 39 of the frozen 53 eval questions name wanted chunks: 45 in all, but only 21 different
    ones, because some questions want the same chunk.
- **The summary command would rewrite all 32 summary lines.** A summary line is one
  model-written sentence that search reads before each chunk (ADR-0019).
  - `write_model_chunk_summaries` in `src/deploydesk/offline/chunk_summaries.py` asks the model
    for every chunk that its restart file lacks.
  - The restart file must name the same model and the same corpus as the run. On the grown
    corpus, the command would ask again for all 32 chunks and replace lines that ADR-0019
    measured.
  - The file records one model for all its lines: `claude-haiku-4-5-20251001` wrote the 32 on
    2026-08-16.
- **Neither the image nor `make check` accepts a document without its summary lines.**
  - The Docker build loads its index with the bge-small search model, and that load adds the
    summary lines (`_chunk_summaries_for_load` in `src/deploydesk/ingest.py`).
    `add_chunk_summaries` refuses a summary file that lacks any chunk.
  - In `tests/offline/test_chunk_summaries.py`, three tests tie the summary file to today's
    corpus:
    - `test_checked_in_summary_lines_match_corpus_and_exclude_eval_wording` needs a line for every
      current chunk, and the file's corpus SHA-256 to match today's documents;
    - `test_checked_in_summary_source_matches_adr_and_running_guide` needs the file to name one
      model and one date, the ones ADR-0019 names;
    - `test_t4b_corpus_size_claim_matches_current_documents_and_chunks` needs ADR-0019 and
      milestone 05 to state today's counts, "32 chunks across 12 documents".
  - ADR-0019 and milestone 05 are committed records, which nobody rewrites. So the last two tests
    must change, and every new document needs its summary lines in the same commit.
- **No reuse or comparison knows which corpus a run used.**
  - `reusable_comparison` in `prompt_loop/retest.py` checks a saved run's question file, prompt
    version, answer model and clean tree. It doesn't check the corpus, the summary lines or the
    fixtures.
  - The prompt loop's grouping in `prompt_loop/group.py` leaves out answers from an older prompt
    or another answer model, but not from another corpus.
  - An eval report compares with the newest run of the same question file (ADR-0049).
  - The request log line carries `prompt_version` but no corpus (`src/deploydesk/obs.py`), and
    the log reader copies what the line carries (`prompt_loop/read_logs.py`).
  - After this ring, each of them would compare a run on 30 documents with a run on 12.
- **Some answer keys depend on what the corpus doesn't say.**
  - 6 of the frozen 53 eval questions expect a handoff because no policy covers them. They ask
    about Slack approvals, a SOC 2 auditor, a Python script, payroll tax in France, a lawsuit,
    and WhatsApp support.
  - `tool_invoice_tax_address` expects a handoff because invoice `inv_acme_2026_07` has no
    billing address (`evals/datasets/README.md`).
  - A new document or field could make such an answer key wrong, and no test would fail.
- **The two indexes find neighbours approximately, but have never had to.**
  - pgvector's index here is HNSW (`src/deploydesk/retrieval/pgvector_store.py`), and Chroma's
    default index is HNSW too. HNSW finds the closest chunks quickly, but not always exactly.
  - With 32 chunks, every search returns all 32, so the two indexes can't disagree.
  - Different runs search different indexes:
    - `make eval-live`, `make loop-answer` and T0's stand-in eval search a local Chroma index;
    - the prompt loop's Docker path searches the Chroma index built into the image
      (`docs/prompt-loop.md`, its `docker run` command);
    - the deployed service searches pgvector (`docs/running.md`, the Cloud Run deploy command).
      Live mode will call that service (ADR-0052).
  - The image installs DeployDesk with `pip install .`, not from `uv.lock` (`Dockerfile`). So its
    library versions can differ from a local install.
- **A record far older than the newest one in its file is stale.**
  - A look-up refuses a record that is more than 90 days older than the newest record in its file
    (`MAX_FIXTURE_AGE_DAYS` in `src/deploydesk/tools.py`).
  - All 12 account records are dated 2026-07-31.
  - So a new record dated more than 90 days later would make every existing record stale.
- **The prompt loop has kept no prompt edit yet.**
  - The history file holds two prompt edits, and the person rejected both after their retests.
  - On 2026-11-07 the person said they would have kept the second, `change-0002`. Page 3 then
    offered only reject.
  - Page 3 now lets the person keep a prompt edit against the retest's verdict, with a warning
    and a reason (ADR-0051).
  - On today's corpus, a retest can still use a saved run of the frozen 53 eval questions as its
    before-run. Git doesn't keep saved runs. On 2026-11-15, the person's machine holds two that
    qualify:
    - run 1 of the reference run. Runs 2 and 3 started from a modified tree, so they don't;
    - `change-0002`'s before-run, from 2026-11-07. It is a copy of run 1, so it holds the same
      answers. It is the newer file, so a retest picks it.

**Exit criteria:**
- **The pass ended in a recorded decision.** The person kept or rejected a prompt edit on page 3,
  or marked no failure real on page 1. The history file holds the rows, and
  `evals/reports/<date>-prompt-loop-pass.md` says what happened and what each paid step cost.
- **Every saved answer and scored eval row names its data version,** and so does every request
  log line. Three things refuse a run with another data version, or none:
  - the retest's reuse check;
  - the prompt loop's grouping;
  - the eval report's comparison, unless the kickoff drops it (decision 4).

  Each refusal is seen failing on a planted run from the old corpus.
- **The person approved the corpus plan** before the first new document. For every new document,
  the plan names the frozen 53 eval questions on its topic, and says why their answer keys still
  hold.
- **The new documents and records are in, and every corpus test passes.** The check for words
  that give away how DeployDesk is tested is seen failing once on purpose. A test pins every
  existing document and record by its SHA-256, seen failing on a one-character edit.
- **Every chunk has its summary line,** and every commit in this ring passes `make check`. A test
  asserts that the 32 existing lines are unchanged, byte for byte.
- **The rank check is reported.** No wanted chunk that was inside the answer window of 8 has left
  it, and the report lists every change in rank.
- **The parity check passes.** For each of the frozen 53 eval questions, pgvector and the index
  inside the built image return the same chunk ids, in the same order.
- **ADR-0053** records how the corpus grows without a new reference run.
- `golden_53.jsonl` is unchanged, asserted by its SHA-256 test. `make check` is green locally and
  in CI on the tagged commit.

**Fourteen decisions I pre-made (override at kickoff — you arbitrate):**

1. **The pass runs first, before any data changes.** It measures the prompt files on the corpus
   the reference run measured. Its retest can also reuse a saved run of the frozen 53 eval
   questions as the before-run. After T2, no earlier run can serve as one.

2. **One pass, following `docs/prompt-loop.md`.**
   - The guide changes only where the pass finds a step that doesn't work, as the proof run did.
   - A second pass runs only if the person decides so at the end of the first, before T2.

3. **A kept prompt edit isn't deployed in this ring.** The Docker image and the Cloud Run
   revision keep the older prompt files until the next deploy. That deploy records a `deployed`
   row, as the guide says. Why: no visitor reaches DeployDesk yet, and the next deploy also loads
   the grown corpus.

4. **The data version closes the reuse gap before the corpus changes.** T2 lands after the pass
   and before the first new document.
   - The data version is one SHA-256 over the policy documents, the summary file and the fixture
     files. Like `prompt_version`, it keeps the first 12 hex characters.
   - It is not the summary file's `corpus_sha256`. That one covers the documents only, and proves
     that the summary lines were written for today's text. It can't cover the file it sits in.
   - A run records the data version that its index was loaded from. A person loads Cloud SQL
     separately, so the deployed service can search older data than its image holds.
   - A run that recorded no data version matches nothing.
   - The cost: the next retest can't reuse any earlier run, so it pays for a fresh before-run of
     the frozen 53 eval questions.
   - The ring was planned with two places that require it: the retest's reuse check and the
     prompt loop's grouping. This guide adds a third, the eval report's comparison, for the same
     reason. Drop it at kickoff to keep the original scope.

5. **Add; never edit.** The ring adds documents and records, and changes none that exist.
   - A chunk id names its document and its place in it, such as `refunds-policy.md::chunk-0`.
     Answer keys name chunk ids.
   - So an edited or re-split document would change what an answer key points at.
   - A test pins each existing document, each existing record and each of the 32 summary lines.
     A summary line here is one chunk's record in `data/chunk-summaries.jsonl`. The file's first
     record names the model and the corpus, so it changes as the corpus grows.

6. **No new text changes the right answer to a frozen 53 eval question.**
   - No new document covers the topics of the 6 out-of-scope questions.
   - For every new document, the plan names the frozen 53 eval questions on its topic, and says
     why their answer keys still hold.
   - The rank check then lists every question whose answer window gained a new chunk. The person
     reads each one against its answer key.

7. **`inv_acme_2026_07` stays as it is.** Five frozen 53 eval questions name it.
   - Adding line items or a billing address would change what the answer model sees for
     `tool_invoice_duplicate` and `tool_invoice_tax_address`.
   - The answer key of `tool_invoice_tax_address` expects a handoff because the record has no
     billing address.
   - New invoices carry addresses and line items instead.

8. **The fixture clock stays at 2026-07-31.** A look-up compares each record's `as_of` date with
   the newest one in its file. So every new record's `as_of` is 2026-07-31 or earlier, and no
   more than 90 days earlier. The stale records in `data/fixtures/tool-failures/stale/` are the
   one exception, because they are stale on purpose.

9. **Search settings stay as they are:**
   - the answer window of 8, `RETRIEVE_K`;
   - the 32 candidates, `CANDIDATE_MULTIPLIER`;
   - the word-rarity weights in `retrieve.py`.

   Why: no paid measurement follows to show that a change helped. If a wanted chunk leaves the
   answer window, the new text that pushed it out is reworded or dropped instead.

10. **The summary command learns to add only the missing lines, before any document is written.**
    - It keeps each of the 32 lines byte for byte, and asks the model only for chunks with no
      line.
    - The file records which model wrote which lines, and when.
    - The person runs it once per batch of new documents, before that batch is committed. So every
      commit passes `make check`, and the image builds at every commit.
    - It is paid, and keeps its restart file as today.

11. **The topic list stays at version 1.** `evals/datasets/categories_v1.json` maps each topic to
    its documents, and a change needs a new version. New documents get topics when Ring 12 writes
    version 2.
    - Today, `test_real_category_list_covers_corpus_once_and_rule_proposes_36_tags` needs every
      document in `data/corpus/` in version 1. So the first new document would fail it.
    - In T4, the test changes to check version 1 against the 12 documents it was written for. T4
      commits those 12 documents' names and SHA-256 hashes. The person agreed on 2026-11-15.
    - No frozen 53 eval question names a new document, so no question's category changes.

12. **The new text is written in batches, and the person reads each batch.**
    - Claude Code writes the documents and records to the approved plan.
    - Codex checks each batch against the existing policies and the earlier batches.
    - The person reads and approves each batch before the next one starts.

13. **Two free checks instead of a paid run, and two paid steps only.**
    - The rank check runs the stand-in eval before and after: `python3 -m src.eval`, with the
      stand-in answer model and the bge-small search model. It calls no language model.
    - The parity check runs the same searches against pgvector and against the index inside the
      built image. It calls no language model either.
    - The two paid steps are the pass and the new summary lines. The person runs both.

14. **ADR-0053 records the growth.** Its worked example: after the growth, a retest finds a saved
    run of the frozen 53 eval questions, sees another data version, and pays for a fresh
    before-run. It supersedes
    ADR-0049 in part, where that record says which run a report compares with. If the kickoff
    drops the eval report's part of decision 4, ADR-0053 builds on ADR-0049 and supersedes
    nothing.

**Agreed at kickoff, 2026-11-15:** the person accepted the fourteen decisions above and every
suggested value below.

**Changed on 2026-11-17:** the person chose 18 new documents, for 30 in all. The records shrink
in proportion: 9 subscriptions and 9 invoices, for 15 of each, and 4 failed look-up records, for
12 in all. The cases stay at 3 of each kind, the kickoff's minimum.

**Numbers and choices to agree at kickoff, not to be discovered mid-ring:**
- **New documents:** how many, and on which topics. Suggested: 48, for 60 in all. Every one stays
  inside billing and subscription support, the scope that `data/discovery-brief.md` and
  `data/data-sources.md` set.
- **Cases of each kind:** a current policy beside an archived one; a look-up that disagrees with
  a policy; two policies that both apply. Suggested: at least 3 of each.
- **New account records:** Suggested: 24 subscriptions and 24 invoices, for 30 of each.
- **New failed look-up records:** which outcomes, and how many. Today, 8 records in 2 folders
  make 4 look-ups fail:
  - in `stale/`, one subscription and one invoice, each beside a newer reference record that
    looks up as `ok`;
  - in `ambiguous/`, one subscription id and one invoice id, each held by 2 records.

  `not_found`, `unavailable` and `timeout` need no record. Suggested: one more pair in each of
  the 4 files, for 16 records in all.
- **The model for the new summary lines.** Suggested: `claude-haiku-4-5-20251001`, which wrote the
  32, if Anthropic still serves it. Otherwise the person picks one, and the file records both.
- **"Inside the answer window", for the rank check.** Suggested: a wanted chunk ranked 1 to 8, as
  the stand-in eval's `wanted_chunk_ranks` records it.
- **What the parity check compares.** Suggested: all 32 candidates, in order. The other choice is
  the 8 chunks of the answer window only.
- **Where the pass's answers come from.** `make loop-answer` gives 3 answers to each of the 18
  questions. The Docker image's log gives one answer to each, as in the proof run.
- **The data version's name and files.** Suggested: `data_version`, beside `prompt_version`, over
  `data/corpus/*.md`, `data/chunk-summaries.jsonl` and every file under `data/fixtures/`. A name
  with "corpus" in it would be confused with the summary file's `corpus_sha256` (decision 4).
- **The size of a batch** that the person reads. Suggested: about 10 documents.

> Read `AGENTS.md`, `LEARNINGS.md`, `docs/prompt-loop.md`, `data/data-sources.md`, ADR-0019,
> ADR-0049, ADR-0051, `dev/skills/write-for-readers.md`, `dev/skills/write-adr.md`,
> `dev/skills/write-tests.md`, and this file before starting any task, whether you are Claude Code
> or Codex. One task = one coherent unit. **T0 first.** **T1 before T2**, because after T2 the pass
> could reuse no earlier run. **T2 before T6 and T7**, so the gap is closed before the corpus or
> the fixtures change. **T3 any time after T0, approved before T6 and T7.** **T4 and T5 before
> T6 and T7.** **T8 after T6.** **T9 after T6 and T7.** **T10 after T8.** **T11 after T2.**
> **T13 before T12.** **T12 last.** In T6, each batch gets its summary lines before it is committed, so every commit
> passes `make check`. A task that adds a command adds its `docs/running.md` entry and its
> `.env.example` lines in the same change, as `AGENTS.md` requires.

---

## Tasks

### Groundwork

- [x] **T0 — List what this ring touches, and record today's ranks**
  - Tool: Claude Code reads and writes; Codex reviews the wording · you run the stand-in eval.
  - Why: the last two rings' retros. Read what exists before agreeing a plan's numbers, and test
    each number on today's data. The rank check also needs a before-run on today's corpus, made
    before anything changes.
  - Locked:
    - `dev/corpus-growth/inventory.md` lists, each fact with the file it came from:
      - every test that reads `data/corpus/`, `data/fixtures/` or `data/chunk-summaries.jsonl`,
        and what each one pins;
      - every page that shows a reference-run figure, or a count of documents, chunks or records;
      - the README's three commands, and the output the README says they print;
      - each fact in "Why, from evidence" above, confirmed or corrected at the starting commit;
      - each frozen 53 eval question whose answer key depends on something the corpus or the
        fixtures lack, with the reason.
    - The before-run: you run the stand-in eval from a clean tree at the starting commit. The eval
      counts an untracked file as a change (`_worktree_state` in `src/deploydesk/offline/eval.py`),
      so `git status --porcelain --untracked-files=all` must print nothing.

      ```bash
      # Score the frozen 53 eval questions with the stand-in answer model and the offline fallback, on the bge-small search model, and save a report
      EMBEDDINGS=local VECTOR_STORE=chroma python3 -m src.eval --report
      ```

    - The inventory names the report and its results file, with the results file's SHA-256. Git
      doesn't keep `evals/results/`, so T8 reads that file from your machine.
  - Done when (each asserted):
    - [x] each fact in "Why, from evidence" confirmed with its file, or corrected in this guide —
      `dev/corpus-growth/inventory.md` § 1: 19 confirmed, 4 corrected in `045ab2b`
    - [x] the before-run's report committed, and its results file's SHA-256 in the inventory —
      `evals/reports/2026-11-15T162444.175391Z.md`, run at `045ab2b` with a clean tree; the SHA-256
      is in § 7
    - [x] committed — `f42361c`, "T0 — What growing the corpus touches". This tick is in the
      commit that follows.

### The prompt loop

- [x] **T1 — One pass of the prompt loop, on today's corpus**
  - Tool: you run every step from `docs/prompt-loop.md` · Claude Code writes the report and fixes
    the guide where a step fails · Codex fixes the code where a step fails, and reviews.
  - Why: decisions 1 to 3. The demo site's deep dive into the prompt loop needs a prompt edit that
    the person kept. With none kept, it explains how the loop works and claims no improvement.
  - Locked:
    - The pass starts from a clean, committed tree after T0, checked as in T0. It follows the
      guide's steps in order, with `make loop-next` between them.
    - The answers come from `make loop-answer`: 3 for each of the 18 questions, way a in
      `docs/prompt-loop.md`. The person chose it on 2026-11-15.
    - Each paid step prints its estimate, and calls a model only with `CONFIRM=1`.
    - A step that doesn't work as the guide says is fixed in the guide or the code. Then the step
      runs again.
    - If you keep a prompt edit:
      - commit the prompt file, its snapshots and the history file, as page 3 prints;
      - the report says whether you kept it with the retest's verdict or against it;
      - any sentence in the README or `docs/` that says no prompt edit was kept is corrected in
        the same change.
    - `evals/reports/<date>-prompt-loop-pass.md` records:
      - where the answers came from, and the answer model, judge model and proposer model;
      - each failure the judge model found, and whether you marked it real;
      - each prompt edit, its retest's numbers, and your decision with your reason;
      - what each paid step cost;
      - each step that needed a fix.
    - No deploy (decision 3).
  - Done when (each asserted):
    - [x] the history file ends with page 3's decision. If no failure was marked real, it ends
      with page 1's decisions. `make loop-history` output in the evidence — row 27 is
      `accepted` for `change-0003`. On 2026-11-16, `make loop-history` printed
      `change-0003 answer_draft.txt suggested,fix_decision,applied,retested,accepted`
    - [x] `make check` green after the pass, with the prompt snapshots matching the prompt files —
      `make check` on 2026-11-16 at `cc02841`, clean tree: exit 0, coverage 99.31%, 38/38
      diagrams
    - [x] the report committed — `evals/reports/2026-11-15-prompt-loop-pass.md` in `707bf63`
    - [x] committed — `0ecbf3f`, `7cee2f4`, `ebad829`, `3bdba14`, `707bf63` and `cc02841`. This
      tick is in the commit that follows.

### The data version

- [x] **T2 — Saved runs name their data version, and reuse and comparison require it**
  - Tool: Codex builds; Claude Code reviews.
  - Why: decision 4. A run on 12 documents must never stand in for a run on 30.
  - Locked:
    - One function in `deploydesk` computes the data version. It works the way `prompt_version`
      does in `prompting.py`: it reads each file's name, length and bytes, in a fixed order. The
      files are the ones agreed at kickoff.
    - `SavedAnswer` and every scored eval row gain `data_version`, defaulted to `""`, so older
      files still read.
    - `reusable_comparison` also requires today's data version. A row with `""` never matches.
    - The prompt loop's grouping leaves out answers with another data version. It counts them as
      "other data", beside "older prompt" and "other answer model".
    - An eval report compares only with a run of the same question file and the same data
      version, unless the kickoff dropped this part.
    - Every request log line gains `data_version`, beside `prompt_version`, and the log reader
      copies it into the saved answer. Without it, the grouping would leave out every answer read
      from a log.
    - Each index load writes the data version into its load record: `IndexLoadRecord` in
      `src/deploydesk/retrieval/store.py`, which both stores keep. Why: the deployed service
      searches Cloud SQL, which a person loads separately. So it can search older data than its
      image holds.
    - A run records the data version only when its index's load record names the same one as its
      own files. Otherwise it records `""`, which matches nothing, and logs a warning. The load
      record alone isn't enough, because the look-ups read the account records from the run's own
      files.
    - `AGENTS.md`'s terms table gains a row for the data version, with its code name.
    - ARCHITECTURE changes where it describes the saved answer, the request log line and the
      retest's reuse, in the same change. `docs/running.md` and `docs/prompt-loop.md` change where they say what a retest
      reuses.
    - No rendered prompt changes, and no answer changes.
  - Done when (each asserted):
    - [x] the data version changes when one byte changes, with one test each: in a policy
      document, in the summary file, and in a fixture file —
      `test_data_version_changes_with_one_byte` in `tests/test_data_version.py`, with one case
      for each of the three
    - [x] a run whose index's load record names another data version records `""`, seen with a
      planted load record — `test_eval_records_only_data_version_matching_loaded_index` in
      `tests/offline/test_eval.py`
    - [x] a planted before-run from the old corpus is refused by the reuse check, and a matching
      one is reused — `test_comparison_reuse_requires_complete_clean_matching_run` in
      `prompt_loop/tests/test_retest.py`
    - [x] a planted saved answer from the old corpus is left out of grouping, and counted as
      "other data" — `test_other_data_is_not_grouped_and_is_counted` in
      `prompt_loop/tests/test_group.py`
    - [x] a log line captured from the service carries the data version, and the log reader's
      saved answer keeps it — `test_service_data_version_reaches_log_reader` in
      `tests/test_app.py`
    - [x] an eval report doesn't compare with a planted run from the old corpus —
      `test_eval_report_compares_only_one_matching_data_version` in `tests/offline/test_eval.py`
    - [x] `prompt_loop/tests/fixtures/saved_answer_2026_09_20.jsonl` still reads, with
      `data_version` empty — `test_old_saved_answer_reads_with_empty_data_version` in
      `tests/test_data_version.py`
    - [x] `make check` green, with every prompt snapshot unchanged — `make check` on 2026-11-16
      on the tree committed as `a9800e7`: exit 0, coverage 99.30%, 38/38 diagrams.
      `test_all_rendered_prompts_match_recorded_bytes` passed, and `a9800e7` changes neither
      `tests/prompt_snapshots.jsonl` nor any file in `src/deploydesk/prompts/`
    - [x] committed — `a9800e7`. This tick is in the commit that follows.

### The corpus plan and its tests

- [x] **T3 — The corpus plan**
  - Tool: Claude Code writes; Codex reviews · you approve.
  - Why: decisions 5 to 8. A document written before its plan is agreed is hard to drop once it
    reads well.
  - Locked:
    - `dev/corpus-growth/plan.md` lists:
      - each new document: its file name, its topic, what it says in one line, and which kind of
        case it adds;
      - each archived document, the document that replaced it, and the sentence each one says
        about the other;
      - for each new document, the existing documents it must agree with;
      - for each new document, the frozen 53 eval questions on its topic, and why their answer
        keys still hold;
      - for each of the 6 out-of-scope questions, the new documents nearest its topic, and why
        none of them answers it;
      - each new account record: its id, what it holds, its date, and the documents it pairs with;
      - each new failed look-up record, and the outcome it causes;
      - the decision on `inv_acme_2026_07`.
    - The cases of each kind, with the counts agreed at kickoff.
    - A topic that `data/discovery-brief.md` doesn't list yet is named in the plan. The brief gains
      it in T6.
  - Done when (each asserted):
    - [x] you approve the plan, and the date is recorded in it — its "Approved:" line reads
      2026-11-18
    - [x] committed — `c6e076b`. This tick is in the commit that follows.

- [x] **T4 — Tests for the new text, before any is written**
  - Tool: Codex writes the tests; Claude Code reviews.
  - Why: scripts first, readers second. Today's corpus tests check the one archived policy by
    name (`tests/test_corpus.py`). 18 new documents need rules that read every document.
  - Locked:
    - A committed list holds the SHA-256 of each existing document, each existing record and each
      of the 32 summary lines. It names the commit it was taken from. A test checks each one.
    - The topic-list test compares the document names in version 1 of the topic list with the
      document names in that SHA-256 list, not with the files in `data/corpus/` (decision 11).
    - A document with a replacement link says that it is superseded and must not be applied. The
      document it names says which one it supersedes. The test accepts the wording that the two
      refund documents use today.
    - Every look-up id is unique in each fixture file: `customer_id` for subscriptions,
      `invoice_id` for invoices. The files in `tool-failures/ambiguous/` repeat ids on purpose, so
      the rule leaves them out.
    - No record's `as_of` is after 2026-07-31. Outside `tool-failures/stale/`, none is more than
      90 days older than the newest one in its file.
    - The check for words that give away how DeployDesk is tested, in `tests/retrievable_text.py`,
      already reads every document and every summary line. This task confirms it.
  - Done when (each asserted):
    - [x] each new rule fails on its own plant, then passes once the plant is removed:
      - one character changed in an existing document —
        `tests/test_existing_data.py::test_pins_reject_one_changed_document_character`;
      - one field changed in an existing record —
        `tests/test_existing_data.py::test_pins_reject_one_changed_field_in_a_record_with_a_repeated_id`;
      - an archived document without its sentence —
        `tests/test_corpus.py::test_archived_pairs_reject_missing_replacement_or_required_wording[no-warning]`;
      - a repeated id outside `tool-failures/ambiguous/` —
        `tests/test_existing_data.py::test_lookup_ids_reject_repeats_outside_ambiguous_files`;
      - a record whose `as_of` is 2026-08-01 —
        `tests/test_existing_data.py::test_lookup_dates_reject_a_record_after_july_even_in_a_stale_file`;
      - a pinned document left out of version 1 of the topic list. The test still passes with a
        new document in `data/corpus/` that version 1 doesn't name —
        `tests/offline/test_categories.py::test_v1_category_list_rejects_a_missing_pinned_document`
        and `tests/offline/test_categories.py::test_v1_category_list_and_pins_allow_a_new_corpus_document`
    - [x] committed — `f05ed8b`. This tick is in the commit that follows.

### The new text

- [x] **T5 — The summary command adds only the missing lines**
  - Tool: Codex changes the command and its tests; Claude Code reviews.
  - Why: decision 10, and the second and third evidence bullets. It comes before any new
    document, so that each batch in T6 can be committed with its summary lines.
  - Locked:
    - The command keeps each of the 32 summary lines byte for byte. It asks the model only for
      chunks that have no line.
    - The file records which model wrote which lines, and on which date. Today's file still reads,
      as one batch.
    - The file's first record names the corpus SHA-256 of today's documents, as now.
    - The command can drop the lines of a named document added in this ring, so that a reworded
      document gets new lines. It refuses to drop any of the 32.
    - Before any call, it prints how many chunks it will ask about, and the most calls it can
      make. It calls a model only with its confirm flag, as today.
    - Its restart file works as today: a stopped run carries on where it stopped.
    - The three tests from the third evidence bullet change:
      - every current chunk still needs a line, and the file's corpus SHA-256 must match today's
        documents;
      - the batch that ADR-0019 measured must still name `claude-haiku-4-5-20251001` and
        2026-08-16, as ADR-0019 and `docs/reference.md` say;
      - "32 chunks across 12 documents" in ADR-0019 and milestone 05 is checked against that
        batch, not against today's corpus.
    - `docs/reference.md` names every batch, and `docs/running.md` says how to add lines for new
      documents.
  - Done when (each asserted):
    - [x] a test runs the command with a test replacement for the model, on a copy of the corpus
      with one new document. The 32 lines stay byte for byte, and only the new chunks get calls —
      `tests/offline/test_chunk_summaries.py::test_summary_command_adds_only_new_document_chunks`
    - [x] a test drops a new document's lines, and another test sees the command refuse to drop
      one of the 32 —
      `tests/offline/test_chunk_summaries.py::test_summary_command_previews_drops_and_rewrites_a_later_document`
      and
      `tests/offline/test_chunk_summaries.py::test_summary_command_refuses_to_drop_a_first_batch_or_unknown_document`
    - [x] a test reads today's summary file as it is —
      `tests/offline/test_chunk_summaries.py::test_checked_in_summary_batches_match_adr_and_reference`
    - [x] `make check` green, with today's corpus — `make check` on 2026-11-18 exited 0, coverage
      99.27%, 38/38 diagrams, on the tree committed as `5704673`
    - [x] committed — `5704673`. This tick is in the commit that follows.

- [x] **T6 — The new policy documents, each batch with its summary lines**
  - Tool: Claude Code writes, in batches; Codex checks each batch · you read and approve each
    batch, then run the summary command for it.
  - Why: decisions 5, 6, 10 and 12.
  - Locked:
    - Each batch follows the approved plan. A change to the plan goes into the plan first, with
      your approval.
    - Codex checks each batch for:
      - a rule that contradicts an existing document or an earlier batch;
      - a number or a name that differs from the one an existing document uses;
      - a sentence that could answer one of the 6 out-of-scope questions.
    - After you approve a batch, you run the summary command for its new chunks, with the model
      agreed at kickoff. The batch, its summary lines and the updated corpus SHA-256 go into one
      commit.
    - A test that reads the real corpus and fails after a batch is read before anything changes.
      `dev/corpus-growth/inventory.md` § 2 sorts these tests by kind. One test can check both
      kinds, so each failing assert is read on its own. The person agreed on 2026-11-15 how each
      kind is handled:
      - **A result of the hash search model (§ 2b).** The tests search with this model, which
        matches words, not meanings. A new document can change its scores, ranks, chunks found,
        citations or answer text. You approve the new expected value once the failure shows which
        questions moved, and the commit message lists them. The new text isn't reworded to keep
        an old value.
      - **A requirement (§ 2c):** the two stores return the same chunks, and a log line fits. A
        failure is a real problem. The assert stays as it is, and the cause is fixed.
      - **Any other assert.** The usual fix is the new text. A change to the test needs your
        approval, and its reason goes in the commit message.
    - `data/data-sources.md` describes the new documents, as it describes the existing ones.
      `data/discovery-brief.md` gains any new topic.
    - Once, on purpose: a word from the list in `tests/retrievable_text.py`, planted in a new
      document, makes `make check` fail. Then it is removed.
  - Done when (each asserted):
    - [x] every document in the plan is in `data/corpus/`, and no other new one — batch 1: 9 of
      the 18, in `30d992f`. Batch 2: the other 9, in `2dd682e`. `git diff --name-status 61ba63b
      2dd682e -- data/corpus` lists 18 added files, each named in the plan, and no other change
    - [x] each batch's approval date recorded in the plan, and each batch's summary run in the
      evidence: the model and the number of calls — batch 1: approved on 2026-11-18, in plan
      § 14. `claude-haiku-4-5-20251001` wrote 24 lines, with at most 48 model calls. The command
      doesn't print its retries, so the exact number isn't known. Batch 2: approved on
      2026-11-18, in plan § 14. `claude-haiku-4-5-20251001` wrote 23 lines in 23 model calls.
      One line said more than its chunk, so `purchase-orders.md`'s 3 lines were written again
      with `--drop-document`, in 3 more calls. The file records them as a batch of their own
    - [x] the planted word seen failing, with the failing line in the evidence — on 2026-11-18,
      "distractor" was added to `late-payment-fees.md`. `make check` failed in
      `tests/test_corpus.py::test_corpus_docs_exclude_editorial_metadata`, at
      `tests/retrievable_text.py:25: AssertionError: late-payment-fees.md`. The document was
      restored byte for byte, and its SHA-256 in `30d992f` matches the one before the plant
    - [x] `make check` green on each batch's commit — batch 1: `make check` on 2026-11-18 exited
      0, coverage 99.27%, 38/38 diagrams, on the tree committed as `30d992f`. Batch 2: `make
      check` on 2026-11-18 exited 0, coverage 99.27%, 38/38 diagrams, on the tree committed as
      `2dd682e`
    - [x] the local index loads with the summary lines, and `docker build` succeeds, on the last
      batch's commit — on 2026-11-19, on `2dd682e`: with `EMBEDDINGS=local`, the search index
      loaded 79 chunks. Its load record names `chunk summaries`, `BAAI/bge-small-en-v1.5`, and the
      committed summary file's SHA-256. `docker build` exited 0, including its step that loads
      the search index inside the image
    - [x] committed — batch 1: `30d992f`. Batch 2: `2dd682e`

- [x] **T7 — The new account records**
  - Tool: Claude Code writes; Codex checks · you approve.
  - Why: decisions 5, 7 and 8. The demo site's fixtures page shows these records, and each
    look-up in an answer links to one.
  - Locked:
    - New records go at the end of each file, and existing records don't move.
    - Every `as_of` date follows decision 8.
    - `inv_acme_2026_07` stays as it is, unless the kickoff decided otherwise and recorded why.
    - `data/data-sources.md` describes the new records, as it describes the Lumen, Solace, Morrow
      and Briar ones.
  - Done when (each asserted):
    - [x] every record in the plan is in its file — in `8c9b25a`:
      - the 9 subscriptions and 9 invoices in plan § 10 follow the existing records, in the
        plan's order;
      - the 4 records in plan § 11 are in `stale/subscriptions.json` and `ambiguous/invoices.json`.
      `tests/test_tools.py::test_account_fixture_ids_stay_in_order_and_look_up_as_ok` asserts
      each file's ids in order, so it also shows that no existing record moved
    - [x] a test looks up every id in `subscriptions.json` and `invoices.json`, and expects `ok` —
      `tests/test_tools.py::test_account_fixture_ids_stay_in_order_and_look_up_as_ok`, with 15
      subscriptions and 15 invoices
    - [x] a test looks up each failing record that the plan names, and expects its outcome. The
      reference records in `stale/` look up as `ok`. —
      `tests/test_tools.py::test_tool_failure_fixtures_report_expected_look_up_outcomes`, with 6
      cases: `cus_stale_edge` is `stale`, `cus_fresh_edge` is `ok`, `inv_ambiguous_case` and
      `INV_AMBIGUOUS_CASE` are `ambiguous`, and `cus_stale_reference` and `inv_stale_reference`
      are `ok`. On 2026-11-19, on `8c9b25a`, both tests passed: 7 of 7
    - [x] `make check` green — on 2026-11-19, `make check` on `8c9b25a` exited 0, coverage 99.27%,
      38/38 diagrams
    - [x] committed — `8c9b25a`

### The checks

- [x] **T8 — The rank check**
  - Tool: Codex writes the command; Claude Code reviews · you run it.
  - Why: decision 13, and the first evidence bullet.
  - Locked:
    - `make corpus-rank-check BEFORE=<results file> AFTER=<results file>` reads two stand-in eval
      results files of the frozen 53 eval questions. It calls no language model.
    - It reuses the comparison that the stand-in eval report already makes, in its "Per-case rank
      movement" section (`_wanted_rank_shape_lines` in `src/deploydesk/offline/eval.py`). It
      doesn't write a second copy. Why a separate command: after T2, a report compares only runs
      with the same data version, so it can't compare before and after the growth. This command
      does that on purpose.
    - It refuses two files whose question file differs, by each row's `dataset_sha256`.
    - It refuses two runs whose search settings differ. A results row doesn't record them, so the
      command reads each run's report: the search model and its mode, the answer window, and the
      number of candidates.
    - It lists, for each wanted chunk, its rank before and after, and whether it is inside the
      answer window.
    - It lists, for each question, the new chunks that entered its answer window, with their
      documents.
    - It exits 1 when a wanted chunk that was inside the answer window before is outside it after.
    - It writes `evals/reports/<date>-corpus-growth-ranks.md` and a JSON file beside it. Both name
      each results file's SHA-256, and both are committed.
    - You make the after-run as in T0, from a clean tree after T6.
    - If the check fails, the new text that pushed the chunk out is reworded or dropped
      (decision 9). That document's summary lines are dropped and written again, as in T6. Then
      this check runs again.
  - Done when (each asserted):
    - [x] the command fails on a planted pair where one wanted chunk leaves the answer window, and
      refuses a planted pair whose reports name different settings — in
      `tests/offline/test_corpus_rank_check.py`:
      - `test_rank_check_wanted_chunk_leaves_writes_both_reports`: a wanted chunk 8th before, and
        9th or not in the candidate pool after. Exit 1, with both reports written and the chunk
        named in each;
      - `test_rank_check_search_setting_missing_or_different_refuses`: each of the 4 settings
        missing or different in one report. Exit 2, and no file written.

      On 2026-11-19, on `0e27e95`, both passed: 10 of 10 cases
    - [x] you ran it on T0's before-run and the after-run: exit 0, with the report committed — on
      2026-11-19, `make corpus-rank-check` on the before-run
      `evals/results/2026-11-15T162444.175391Z.jsonl` and the after-run
      `evals/results/2026-11-19T144256.493782Z.jsonl` exited 0. It printed "Wanted chunks that
      left the answer window: 0." and "Questions whose answer window gained a chunk: 41."
      - The after-run was made at `7f480ed`, with a clean tree, the bge-small search model, an
        answer window of 8 and 32 candidates, as in T0.
      - Its report and the check's two files are in `0e27e95`:
        `evals/reports/2026-11-19T144256.493782Z.md` and
        `evals/reports/2026-11-19-corpus-growth-ranks.md`, with its `.json` file. They name the
        results files' SHA-256s: `87a93a1b…` before and `e54550a0…` after.
      - 4 wanted chunks moved down and stayed inside the window. The largest move is
        `t0_current_refund_over_archived`'s, from 2nd to 4th.
    - [x] for each question whose answer window gained a new chunk, the report says whether its
      answer key still holds, as you read it — all 41 say it still holds, each with its reason
      from plan § 4. Claude Code drafted them, and you approved them on 2026-11-19, in
      `0e27e95`
    - [x] committed — `0e27e95`

- [x] **T9 — The parity check**
  - Tool: Codex writes the command; Claude Code reviews · you run it.
  - Why: decision 13, and the evidence on approximate search. The prompt loop's Docker path
    searches the index built into the image, and the deployed service searches pgvector.
  - Locked:
    - `make index-parity` builds the Docker image. Then it runs the frozen 53 eval questions'
      searches twice, with the bge-small search model and the summary lines. Both run in
      containers from that image:
      - against the image's built-in index;
      - against a local pgvector database, which a container from the same image loads from the
        same tree. The database starts as `make test-pgvector` starts it.
    - Changed on 2026-11-20, with your approval. The first run loaded and searched pgvector on
      the Mac, and differed for 33 questions. Searched on the same machine, the two stores agreed
      for all 53. The bge-small search model's numbers differ between macOS and Linux, so that run
      compared the machines, not the stores. `dev/reviews/2026-11-20-index-parity.md` records both
      runs.
    - Each search uses the question's text, as the stand-in eval's ranks do.
    - It builds on `test_pgvector_store_matches_chroma_top_k_with_live_postgres` in
      `tests/test_retrieve.py`, which `make test-pgvector` runs. That test already loads both stores
      from the same tree, and compares the top 8 for 3 questions. The new parts are the image's own
      index, all 53 questions, and the list agreed at kickoff.
    - It compares the list agreed at kickoff, for each question: the chunk ids and their order.
    - It prints each difference, and exits 1 on any. It calls no language model.
    - If the indexes disagree, the output goes to you before anything changes. No search or index
      setting changes in this ring without a measurement (decision 9).
  - Done when (each asserted):
    - [x] the command fails on a planted difference: one chunk left out of the pgvector load — in
      `tests/offline/test_index_parity.py`,
      `test_index_parity_reports_every_question_affected_by_a_missing_chunk`. The pgvector side
      loses its 9th candidate, just outside the answer window, and the next one moves up. Exit 1,
      with each question, the position and the missing chunk named.

      On 2026-11-20, on `141b11a`, it passed, with all 33 tests in the file
    - [x] you ran it: exit 0, with its output in `dev/reviews/<date>-index-parity.md`, beside the
      first run's output and its cause — on 2026-11-20, `make index-parity` on `141b11a`, with a
      clean tree, exited 0. It printed "Questions compared: 53." and "Questions whose candidates
      differ: 0.", with both load records naming data version `5b017edb5c56`.
      - The first run, on `0f07ae4`, exited 1, with 33 questions differing. The bge-small search
        model's numbers differ between the Mac and Linux, while the two stores agreed on one
        machine. You approved the change in `385c82d`.
      - Both outputs, the cause and what it changes are in
        `dev/reviews/2026-11-20-index-parity.md`, in `f77f491`
    - [x] committed — `0f07ae4`, `385c82d`, `141b11a` and `f77f491`

### Documents and records

- [x] **T10 — Pages that show the reference run say which corpus and prompt files it measured**
  - Tool: Claude Code writes; Codex reviews the wording.
  - Why: the reference run measured 12 documents and the prompt files before `change-0003`, and
    no new reference run is planned.
  - Locked:
    - Every sentence or table in T0's list that shows a reference-run figure says what it
      measured: the 12 policy documents and the prompt files before `change-0003`. It links the
      reference run's summary. The summary is a committed record, and doesn't change.
    - The README's three commands run again from a clean clone. The output the README shows
      matches what they print now.
    - ARCHITECTURE and `docs/running.md` change only where a count or a path changed, or where a
      sentence must say what the reference run measured.
  - Done when (each asserted):
    - [x] each page from T0's list updated, listed with its file and line — lines at `5f8db25`.
      Each passage says the run had 12 policy documents, and the prompt files from before the
      first prompt improvement edit that was approved and kept:
      - `README.md`: 275–284, the reference run, which no longer says that later results compare
        with it; 299–302, above the headline table; 252, the diagram's label; 170, the trace
      - `docs/discovery-brief.md`: 118–119, 194 and 203–204
      - `docs/running.md`: 2375–2378 and 2667–2670; 2725–2727, where added policies can stop
        `make demo-rankings`
      - `docs/reference.md`: 719, `make demo-rankings`
      - `dev/demo-design/questions.md`: 25–27; 114–117, the added policies, with the rank check's
        report
      - `dev/demo-design/inventory.md`: 161–162
      - `dev/demo-design/prototypes/results.md`: 15–19
      - `dev/demo-design/sample-deep-dive.md`: 95–97
      - `dev/demo-design/deep-dive/search/index.html`: 630, the false "only 32 chunks today"
        sentence removed
      - `dev/demo-design/directions/`: `1-drawn-and-warm.html` 335,
        `2-technical-and-precise.html` 332 and `3-editorial-and-calm.html` 322
      - Where the summary is linked: directly in the README, the brief, `results.md` and the three
        drafts; in `questions.md` at line 21 and the demo inventory at line 160, as before. The
        two guides link the README's headline instead, because their test refuses dated report
        links. The sample deep dive has no link, because its test refuses file names.
      - Unchanged, because each shows no reference-run figure or stays true:
        `dev/demo-design/step-events.md` 71; `sample-deep-dive.md` 42–52, the 32 candidates; the
        brief's 219, where $0.0086 comes from the September answer review comparison; and
        `docs/ARCHITECTURE.md`
    - [x] the three commands run from a clean clone, with the date — on 2026-11-20, from a clean
      clone of `6c1f2c1`. The install, `python3 -m src.ingest` ("Ingested 79 chunks into chroma.")
      and `python3 -m src.cli` each exited 0. The answer, its 2 citations and confidence 0.60
      were unchanged. 2 of the 8 chunks found were new, so the README's trace at line 170 now
      shows the printed one. A diff of the README's output against the printed output found no
      difference.
    - [x] `make check` green — on 2026-11-21, on the tree committed as `5f8db25`: exit 0,
      coverage 99.27%, 40/40 diagrams
    - [x] committed — `5f8db25`

- [x] **T11 — ADR-0053: the corpus grows without a new reference run**
  - Tool: Claude Code writes; Codex reviews the wording.
  - Why: a skeptical engineer will ask two things. Why did the corpus grow two and a half times,
    and a prompt file change, with no new measurement? And what stops an old run from being
    compared with a new one?
  - Locked:
    - Follows `dev/skills/write-adr.md`: before-and-after diagrams, then one worked example with
      its sequence diagram.
    - Records:
      - what the reference run measured, and what it can no longer show. It measured the 12
        policy documents and the prompt files before `change-0003`;
      - that a retest reuses a saved run only at today's prompt version. No saved run is at
        `cebc4c01a272`, so the next retest pays for its run without the prompt edit;
      - the two free checks, and what each one can't show;
      - the data version, and where it is required;
      - the rule to add and never edit;
      - what would make us pay for a new reference run.
    - Supersedes ADR-0049 in part: which run a report compares with. If the kickoff dropped the
      eval report's part of decision 4, it builds on ADR-0049 instead.
    - Records the new `data_version` field in the request log line, beside the fields ADR-0046
      lists.
    - Worked example: after the growth, a retest finds a saved run of the frozen 53 eval
      questions, sees another data version, and pays for a fresh before-run. Test: T2's reuse
      test.
    - Linked from `docs/adr/README.md`, and from ARCHITECTURE's list of further reading.
  - Done when (each asserted):
    - [x] `make diagrams` and `tests/test_adr_structure.py` pass with the ADR in place — on
      2026-11-21, on `155f8f6` with a clean tree: `make diagrams` exited 0, "43/43 diagrams pass.",
      with the ADR's 3; `tests/test_adr_structure.py` exited 0. `make check` exited 0 on the
      shortened ADR, coverage 99.27%. Codex reviewed the wording. The reader test ran 2 times on
      claude-haiku-5-5, both before the ADR was shortened. Codex reported `make check` exit 0 for
      its retest-line change in `155f8f6`
    - [x] committed — `3a911e3`, the ADR with its links from `docs/adr/README.md` and ARCHITECTURE.
      `155f8f6` makes the retest's no-reuse line name the data version, which the review found

- [x] **T13 — CI, the image and `make install` install from `uv.lock`**
  - Tool: Codex changes the CI workflow, the `Dockerfile`, the `Makefile` and their tests; Claude
    Code writes ADR-0054, the running guide's steps and a `LEARNINGS.md` correction, and reviews ·
    you run `docker build` and `make index-parity`.
  - Why: added on 2026-11-21, with your approval, after the close's first CI run failed.
    - CI, the image and a local install each take the newest versions that `pyproject.toml`
      allows, on the day they run.
    - CI got pydantic 2.14.4, while the local `.venv` has 2.13.5. T9's image had onnxruntime
      1.32.0, against 1.30.0 locally.
    - `uv.lock` pins one set of versions, but nothing installs from it.
  - Locked:
    - CI's install step installs from `uv.lock`, with the development tools.
    - The `Dockerfile` installs from `uv.lock`, without the development tools, as now.
    - A new `make install` installs from `uv.lock`, with the development tools, into the Python
      that the `Makefile` uses.
    - Each install stops when `uv.lock` doesn't match `pyproject.toml`.
    - The steps in `docs/running.md` that set up a development install use `make install`. The
      README's three commands stay as they are.
    - An upgrade is `make lock`, then `make install`, then `make check`.
    - ADR-0054 records the choice, within the 450-word limit.
    - `LEARNINGS.md` gains an entry that corrects the 2026-11-21 entry "CI installs newer libraries
      than the lock file". Nothing installed from the lock: the local `.venv` matched it only
      because both were made around the same time.
    - ARCHITECTURE changes only where it says how CI or the image installs.
  - Done when (each asserted):
    - [x] a test fails when CI's install step, the `Dockerfile` or `make install` doesn't install
      from `uv.lock` — `test_ci_runs_the_canonical_quality_gate_on_push_and_pull_request`,
      `test_dockerfile_syncs_runtime_packages_from_current_lock` and
      `test_make_install_syncs_development_tools_from_current_lock`. Codex showed each failing on a
      planted pip-only install, and on a missing `--locked`. The image test also fails on
      `--extra dev`, `--all-extras`, or an environment under `/app`
    - [x] `make install` into a new virtual environment gives the versions in `uv.lock`, checked for
      pydantic and onnxruntime — on 2026-11-21: pydantic 2.13.5, onnxruntime 1.30.0 and uv 0.9.21,
      as in `uv.lock`. With a `pyproject.toml` that no longer matched, it stopped with uv's error,
      and `uv.lock` stayed unchanged. CI's install log on `fac4d47` lists the same versions
    - [x] `docker build` succeeds, and the image's pydantic and onnxruntime match `uv.lock` (you run it)
      — you built image `c00788c73612` through `make index-parity` on 2026-11-21. Inside it:
      pydantic 2.13.5 and onnxruntime 1.30.0. Of the files the build copies, only the `Dockerfile`
      differs between `b114b89` and `fac4d47`, and none changed after the build
    - [x] `make index-parity` exits 0 on the new image (you run it) — "Questions compared: 53." and
      "Questions whose candidates differ: 0.", with both stores on data version `5b017edb5c56`. Your
      output shows no exit code, and no line saying the check stopped
    - [x] `make check` green locally, and CI green on the commit — `make check` exit 0 on the change
      before you committed it: coverage 99.34%, diagrams 43/43, and the new ADR's 3 checked on
      their own. CI: [run 44933350557](https://github.com/lejsmont/deploydesk/actions/runs/44933350557) on `fac4d47` passed, with
      46/46 diagrams
    - [x] committed — `b114b89`, the plan change, and `fac4d47`, the change

- [x] **T12 — Close**
  - Tool: you for the tag · Claude Code writes the `LEARNINGS.md` entries and the retro; Codex
    reviews the wording.
  - Steps:
    - Run `make review-scan` before the tag, and commit its record in `dev/reviews/`.
    - `LEARNINGS.md` records:
      - what the pass found and decided;
      - what the rank check and the parity check showed;
      - what writing to the plan caught;
      - the retro.

    ```bash
    # Create the annotated tag for this ring on the close commit
    git tag -a m11-ring9 -m "Ring 9: one prompt-loop pass, then a corpus two and a half times larger"
    ```
  - Done when (each asserted):
    - [x] the review scan's record committed before the tag — `dev/reviews/2026-11-21-code.md`, in
      `9f8bacd`. The scan ran on 2026-11-21 on `70366ef`, and again after its fixes. It ran once
      more on `dba38cf`, before the tag, with the same counts as the record's "after" column
    - [x] tagged `m11-ring9` (by you) — the annotated tag on `dba38cf`. A first tag on `110cfe7`
      never left this machine. You deleted it when T13 reopened the ring
    - [x] committed — `9f8bacd`, the close; `110cfe7`, the CI fix; `dba38cf`, the `AGENTS.md` trim
      you approved at the close
  - Handoff: implementation stops after staging. A human creates the commit, then the annotated
    tag.

---

## Learnings (append as you go → copy durable ones to `LEARNINGS.md`)
- Carried: **done-when gates the mechanism, not the output shape** — here the pinned sources, the
  replacement rule, the data version and both checks, each seen failing.
- Carried: **read what exists before agreeing a plan's numbers.** Planning this ring found three
  facts that change it:
  - the 32 candidates are the whole corpus today;
  - the summary command would rewrite every line;
  - neither the image nor `make check` accepts a chunk without its summary line.
- Carried: **test each number on today's data, as well as in the code** (Ring 8's retro). "The 32
  chunks closest in meaning" is every chunk today, and a fifth of them after this ring.
- Carried: **billable commands are human-run.** Here, the pass and the new summary lines.
- Watch: **text that changes an answer key.** A new document can make an answer key wrong while
  every test passes. The plan's list per document and the rank check's list of new chunks are
  where it is caught.
- Watch: **text written to trip search.** The word check catches a word such as "distractor". It
  can't catch a document written to look like the test. Each document reads as a policy.
- Watch: **corpus sprawl.** The counts agreed at kickoff are the limit. Anything else goes to a
  list for later.
- 2026-11-15: **compare SHA-256 before counting saved runs.** `change-0002`'s before-run is a
  byte-for-byte copy of reference run 1. Counted as two runs, it made `tool_signed_order` look like
  2 passes in 4 without the prompt edit. It was 1 pass in 3.
- 2026-__-__: …

## Carried to later rings

- **The reference run describes the 12 policy documents and the prompt files before
  `change-0003`.** No new reference run is planned, and every page that shows it says so (T10).
- **Cloud SQL still holds the 12-document load.** The next deploy check loads the grown corpus
  into it first.
- **The sample deep dive's rankings come from reference run 1, on 12 documents.**
  `make demo-rankings` stops when it can't reproduce run 1's order, so it can stop on the grown
  corpus. Ring 10 rebuilds the rankings from its new recordings.
- **Ring 10's kickoff confirms the question shortlist** in `dev/demo-design/questions.md`. All 15
  questions are frozen 53 eval questions, so the rank check's report shows how search changed for
  each.
- **New documents get topics in version 2 of the topic list,** when Ring 12 writes it.
- **A kept prompt edit reaches the image and Cloud Run at the next deploy,** which records a
  `deployed` row.
- **`make category-rates` counts failures across every saved run of the frozen 53 eval
  questions,** whatever data version or prompt version each run recorded. Once the corpus grows,
  its rates can mix runs on 12 documents with runs on more. Every run saved before T2 records
  `""`, so requiring today's data version now would leave it no run to read. A later ring decides
  which runs it may count together, once saved runs record a data version.

## Close checklist
- [x] All tasks checked, or marked carried with a reason — T0 to T13 checked; none carried
- [x] Exit criteria met, each with its evidence beside it — in the order of the exit criteria. All
  are met, except that one commit failed `make check` in CI. The fifth item says which.
  - The pass: you kept `change-0003` against the verdict on page 3. The history file's row 27 is
    `accepted`, and `evals/reports/2026-11-15-prompt-loop-pass.md` gives each paid step's cost.
    T1's boxes, committed in `3bdba14` and `707bf63`.
  - The data version: each refusal failed on a planted run from the old corpus. The tests are
    `test_comparison_reuse_requires_complete_clean_matching_run`,
    `test_other_data_is_not_grouped_and_is_counted` and
    `test_eval_report_compares_only_one_matching_data_version`. The log line keeps it, in
    `test_service_data_version_reaches_log_reader`. T2's boxes, committed in `a9800e7`.
  - The corpus plan: you approved it on 2026-11-18, in `c6e076b`, before the first new document
    in `30d992f`. Plan § 4 names the frozen 53 eval questions on each new document's topic, and
    why their answer keys hold. T3's box.
  - The new documents and records: 18 documents in `30d992f` and `2dd682e`, and the records in
    `8c9b25a`. The planted word "distractor" made `make check` fail on 2026-11-18.
    `test_pins_reject_one_changed_document_character` fails on one changed character. T4, T6 and
    T7's boxes.
  - The summary lines: the local index loaded all 79 chunks with their lines on 2026-11-19, and
    `test_existing_data_matches_pins` asserts the 32 existing lines. Each task's tick records
    `make check` green on its commit. CI failed on `9f8bacd`, the ring's first push, because it
    installed pydantic 2.14.4 ([run 44919582370](https://github.com/lejsmont/deploydesk/actions/runs/44919582370)).
    `110cfe7` fixed the type error. T13 then made CI, the image and `make install` install from
    `uv.lock`.
  - The rank check: "Wanted chunks that left the answer window: 0.", and the report lists each
    wanted chunk's rank before and after. T8's boxes, committed in `0e27e95`.
  - The parity check: on `141b11a`, all 53 questions matched, with exit 0. The record is in
    `f77f491`. T9's boxes. T13's image matched all 53 again.
  - ADR-0053: committed in `3a911e3`. T11's boxes.
  - `golden_53.jsonl` and `make check`: see the boxes below.
- [x] `make review-scan` run before the tag, and its record committed in `dev/reviews/` — the scan
  ran on 2026-11-21, on `70366ef`. `dev/reviews/2026-11-21-code.md` records it, in `9f8bacd`. On
  `dba38cf` it found 16 long sentences, 134 passives, no unused code, no similar code, and 54
  unrun lines: the record's "after" column
- [x] `make check` green locally — command and result beside this box — and in CI — run URL beside
  this box — `make check` exit 0 on 2026-11-21, on `dba38cf` with a clean tree: coverage 99.34%,
  diagrams 46/46. CI: [run 44934270481](https://github.com/lejsmont/deploydesk/actions/runs/44934270481) on `dba38cf`, the tagged commit,
  passed
- [x] `golden_53.jsonl` unchanged since `m10-ring8`, asserted by its SHA-256 test —
  `git diff m10-ring8 dba38cf -- evals/datasets/golden_53.jsonl` prints nothing, and
  `test_golden_questions_sha256_is_fixed` passed in that `make check`
- [x] No search setting changed since `m10-ring8` — `git diff m10-ring8 -- src/deploydesk/retrieve.py`
  prints nothing, and `DEFAULT_RETRIEVE_K` is still 8 — both checked on `dba38cf`; the setting is
  in `config.py`, unchanged since `m10-ring8`
- [x] ADR-0053 committed and linked from `docs/adr/README.md` — committed in `3a911e3`, with its row
  in that file's list of ADRs
- [x] Durable lessons in `LEARNINGS.md` — three 2026-11-21 entries in `9f8bacd`: "What the prompt
  loop's pass found and decided", "What the rank check and the parity check showed" and "What
  writing to the plan caught". One in `110cfe7`: "CI installs newer libraries than the lock
  file". One in `fac4d47`, which corrects it: "Nothing installed from the lock file, and now CI,
  the image and make install do"
- [x] Process retro: classify this ring's reviewer misses, false positives and implementer misses;
  apply the cheapest durable prevention for each recurring one; prune any dead check — the
  2026-11-21 entry "Process retro for this ring", in `9f8bacd`. You approved its two additions: the
  ADR Decision limit in `tests/test_adr_structure.py`, and the rule in `AGENTS.md`'s Definition
  of done. At the close, you also approved cutting repeated and stale rules from `AGENTS.md`, in
  `dba38cf`
- [x] Tagged `m11-ring9` — the annotated tag on `dba38cf`
