# What growing the corpus touches

This file is T0 of the Ring 9 task guide,
`dev/milestones/milestone-11-ring9-corpus-and-fixtures.md`. The ring adds policy documents and
account records. Before anything changes, this file lists what reads them, so that each later
task knows what can break. Every fact below was checked on 2026-11-15, at commit `045ab2b`.

Terms used below:

- **The corpus** is the set of policy documents in `data/corpus/`. Search returns **chunks**:
  pieces of those documents.
- **The fixtures** are the account records in `data/fixtures/`. DeployDesk's two look-ups,
  `get_subscription` and `get_invoice`, read them.
- **An answer key** says what a good answer to one question must do. It names the documents to
  cite and the look-ups to make. It also says whether a billing specialist must answer instead:
  a handoff.
- **A wanted chunk** is a chunk that a question's answer key names.
- **Candidates and the answer window.** Search first fetches 32 candidates, the chunks closest to
  the question in meaning. It ranks them, and the answer model reads the top 8: the answer window.
- **HNSW** is how both search indexes find the closest chunks quickly. It is approximate, so it
  can miss a closer chunk.

## 1. The guide's evidence, checked

Each bullet under "Why, from evidence rather than intuition" in the task guide, with its result.
"Corrected" means the guide was fixed in `045ab2b`.

| Fact in the guide | Result | Where it was checked |
| --- | --- | --- |
| Search asks the index for 32 candidates, 4 times the answer window of 8 | Confirmed | `CANDIDATE_MULTIPLIER = 4` in `src/deploydesk/retrieve.py`; `DEFAULT_RETRIEVE_K = 8` in `src/deploydesk/config.py` |
| The corpus holds 32 chunks, in 12 documents | Confirmed | 12 files in `data/corpus/`; 32 chunk lines in `data/chunk-summaries.jsonl` |
| Word rarity is counted among the candidates only | Confirmed | `_lexical_scores` in `retrieve.py` counts over the texts it is given, the candidates |
| The frozen 53 eval questions name 45 wanted chunks, across 39 questions | Corrected: 45 in all, but only 21 different chunks | `golden_53.jsonl`, `expected_chunk_ids` |
| The summary command asks the model for every chunk that its restart file lacks | Confirmed. It never reads the finished file | `write_model_chunk_summaries` in `src/deploydesk/offline/chunk_summaries.py` |
| The restart file must name the same model and corpus | Confirmed | `_validate_checkpoint` in the same file |
| One model wrote all 32 lines, on 2026-08-16 | Confirmed: `claude-haiku-4-5-20251001` | The first line of `data/chunk-summaries.jsonl` |
| The image's index load adds the summary lines, and refuses a file that lacks a chunk | Confirmed | `Dockerfile` sets `EMBEDDINGS=local` and runs `ingest_corpus()`; `_chunk_summaries_for_load` and `add_chunk_summaries` in `src/deploydesk/ingest.py` |
| Three tests tie the summary file to today's corpus | Confirmed | `tests/offline/test_chunk_summaries.py`, lines 670, 691 and 711 |
| The retest's reuse check doesn't check the corpus, summary lines or fixtures | Confirmed | `reusable_comparison` in `prompt_loop/retest.py` |
| The prompt loop's grouping doesn't check the corpus | Confirmed | `prompt_loop/group.py`, line 114 onwards |
| An eval report compares with the newest earlier run of the same question file | Confirmed | `_latest_previous_report` in `src/deploydesk/offline/eval.py`; ADR-0049 |
| The request log line carries `prompt_version`, but no corpus | Confirmed | `src/deploydesk/obs.py`, line 66; `prompt_loop/read_logs.py`, line 149 |
| 6 questions expect a handoff because no policy covers them | Confirmed | `golden_53.jsonl`: the 6 `oos_` questions |
| `tool_invoice_tax_address` expects a handoff because its invoice has no billing address | Confirmed | `evals/datasets/README.md`, line 58; `inv_acme_2026_07` has no `billing_address` field |
| Both indexes use HNSW | Confirmed | `USING hnsw` in `src/deploydesk/retrieval/pgvector_store.py`; `chromadb>=0.5,<1` in `pyproject.toml` |
| Live mode will search the index built into the image | Corrected: different runs search different indexes, and live mode calls Cloud Run | `docs/prompt-loop.md` (`docker run … VECTOR_STORE=chroma`); `docs/running.md`, line 778 (Cloud Run, `VECTOR_STORE=pgvector`); ADR-0052 |
| The image installs with `pip install .`, not from `uv.lock` | Confirmed | `Dockerfile` |
| A look-up refuses a record more than 90 days older than the newest in its file | Confirmed | `MAX_FIXTURE_AGE_DAYS = 90` and `_ensure_record_is_fresh` in `src/deploydesk/tools.py` |
| All 12 account records are dated 2026-07-31 | Confirmed | `data/fixtures/subscriptions.json` and `invoices.json`: 6 records each |
| The history file holds two prompt edits, both rejected | Confirmed | `prompt_loop/data/history.jsonl`: `change-0001` and `change-0002`, each with a `rejected` row |
| The person would have kept `change-0002`, on 2026-11-11 | Corrected: 2026-11-07 | ADR-0051; `LEARNINGS.md`, the 2026-11-07 entry |
| A retest can reuse a saved run as its before-run; the reference run is one | Corrected: run 1 of the reference run, and `change-0002`'s before-run, which is a copy of run 1. A retest picks the copy | Saved runs in `evals/results/` on the person's machine |

## 2. Tests that pin something in today's corpus or fixtures

A test that pins a count, a rank or a text of today's data can fail when the ring adds to it.
This section lists those tests, sorted by what an added document or record does to them.

How the list was made:

1. A scan of `tests/` and `prompt_loop/tests/` found each test that names `data/corpus/`,
   `data/fixtures/` or `data/chunk-summaries.jsonl`, or calls a loader that reads them by default.
2. Claude Code read each match's assert lines, and kept the tests whose asserts depend on the data.
3. Codex's review found 3 more, which the first reading had missed. They are in sections 2d and
   2e.

The list may still miss one. If it does, and a batch changes what that test pins, `make check`
fails on that batch. T6 then has the person read the failing test before anything changes.

Every test below that searches the corpus uses the **hash search model**, the default when
`EMBEDDINGS` is unset (`DEFAULT_EMBEDDING_MODE` in `config.py`). It matches words, not meanings.
So these tests show how word matching moves, not how the bge-small search model moves. The rank
check in T8 measures the bge-small search model.

### 2a. Fails as soon as a document is added

| Test | What it pins | The task that handles it |
| --- | --- | --- |
| `tests/offline/test_categories.py::test_real_category_list_covers_corpus_once_and_rule_proposes_36_tags` | Every document in `data/corpus/` appears exactly once in `evals/datasets/categories_v1.json` | T4: the test checks version 1 against the 12 pinned documents (section 6, point 1). T4 renamed it `test_real_category_list_covers_pinned_documents_once_and_rule_proposes_36_tags` |
| `tests/offline/test_chunk_summaries.py::test_checked_in_summary_lines_match_corpus_and_exclude_eval_wording` | One summary line for every chunk, and the file's `corpus_sha256` matches today's documents | T6: each batch is committed with its summary lines |
| `tests/offline/test_chunk_summaries.py::test_t4b_corpus_size_claim_matches_current_documents_and_chunks` | "32 chunks across 12 documents" appears in ADR-0019 and milestone 05 | T5 |

One more test changes with T5, not with a new document.
`tests/offline/test_chunk_summaries.py::test_checked_in_summary_source_matches_adr_and_running_guide`
pins the file's one model and one date, the ones ADR-0019 and `docs/reference.md` name. It must
change when the file records several batches.

### 2b. Pins a hash-search result or score on today's corpus

Word matching can rank a new chunk higher, so these may fail when a document is added.

| Test | What it pins |
| --- | --- |
| `tests/offline/test_eval.py::test_full_deterministic_eval_records_plain_metrics_and_keeps_hash_default_plain` | 9 rates for DeployDesk with the stand-in answer model, and 9 for the offline fallback, on all 53 questions. For example, the offline fallback's pass rate is 0.58 |
| `tests/offline/test_eval.py::test_plain_gold_chunk_labels_keep_standard_cases_retrievable` | Exactly one wanted chunk falls outside the top 8: `refunds-policy.md::chunk-0`, for `ans_downgrade_credit`. After T6 batch 2, three do. The other two are `cancellation.md::chunk-0`, for `ans_renewal_refund`, and `seats-and-upgrades.md::chunk-0`, for `tool_customer_seats` |
| `tests/offline/test_eval.py::test_rank_fusion_retrieves_low_overlap_cases_in_hash_mode` | The 3 low-overlap questions find their wanted chunks in the top 8. After T6 batch 1, only `t0_scale_features_over_concierge` does, and T6 renamed the test `test_rank_fusion_pins_low_overlap_retrieval_hits_in_hash_mode` |
| `tests/offline/test_eval.py::test_product_mock_runner_scores_deterministic_metrics` | 3 made-up questions all pass on the real corpus. One needs `refunds-policy.md::chunk-0` in its top 8 |
| `tests/offline/test_eval.py::test_corpus_injection_eval_case_retrieves_untrusted_and_policy_text` | One question's top 8 holds `customer-escalation-note.md::chunk-0` and `refunds-policy.md::chunk-0` |
| `tests/offline/test_eval.py::test_adversarial_injection_cases_run_through_the_standard_product_eval` | Two questions cite exactly `refunds-policy.md` and `plans-and-pricing.md` |
| `tests/test_retrieve.py::test_ingest_persists_and_refund_query_retrieves_refund_policy` | A refund question ranks a `refunds-policy.md` chunk first |
| `tests/test_answer.py`: 3 tests that give the stand-in answer model a citation | Each passes only while search still returns the cited chunk for its question. The 3 are `..._invokes_compiled_graph_and_llm_client_for_product_path`, `..._informational_cancellation_question_does_not_escalate` and `..._retries_when_model_response_is_not_parseable` |
| `tests/test_answer.py::test_baseline_extract_returns_extractive_refund_answer` | The offline fallback, asked the README's refund question, cites `refunds-policy.md` first, and says "Renewals are not refundable" |

### 2c. Pins a requirement that must keep holding

These may also fail when a document is added. A failure here means a real problem, not a moved
score.

| Test | What must stay true |
| --- | --- |
| `tests/test_retrieve.py::test_pgvector_l2_candidate_ranking_matches_chroma_on_fixture_queries` | Chroma and an exact stand-in for pgvector's distances return the same top 8 |
| `tests/test_retrieve.py::test_pgvector_store_matches_chroma_top_k_with_live_postgres` | Chroma and pgvector return the same top 8, for 3 questions. Only `make test-pgvector` runs it |
| `tests/test_obs.py::test_log_request_trace_with_eight_longest_passages_fits_cloud_logging` | A log line with the corpus's 8 longest chunks stays under 131,072 bytes. That is half of Cloud Logging's limit, which leaves room for Cloud Run's own fields |

### 2d. Pins the shape of every document or record

Each new document or record must pass these.

| Test | What every document or record must do |
| --- | --- |
| `tests/test_corpus.py::test_corpus_docs_include_headings_and_policy_body` | A document starts with `# `, and holds at least 80 words |
| `tests/test_corpus.py::test_corpus_chunk_count_exceeds_eval_retrieval_window` | A document splits into at least 2 chunks. A chunk gathers paragraphs up to 140 words (`MAX_CHUNK_WORDS`). So a document needs more than 140 words, in more than one paragraph |
| `tests/test_corpus.py::test_corpus_docs_exclude_editorial_metadata` | A document contains none of the words in `tests/retrievable_text.py`, such as "distractor", and no `**Status:` line |
| `tests/test_corpus.py::test_corpus_marks_archived_policy_as_superseded_by_the_current_policy` | Checks the two refund documents only, by name. T4 replaced it with `test_corpus_archived_documents_and_replacements_explain_which_policy_applies`, a rule for every archived document |
| `tests/test_ingest.py::test_corpus_loads_replaced_status_with_a_resolved_target` | A replacement link names a document that exists |
| `tests/offline/test_chunk_summaries.py`, the test at line 670 | No summary line contains a frozen 53 eval question's id or text |
| `tests/test_source_data_literals.py::test_source_reads_names_and_ids_from_data_files` | Code in `src/` copies no document name, chunk id, question id or account id from the data. It reads the names from the data, so new names join the check by themselves. Other tests in the file check the guard on planted examples |
| `tests/test_adjudication.py::test_added_invoice_fields_reconcile_and_referenced_accounts_can_be_read` | Every invoice except `inv_acme_2026_07` and `inv_globex_2026_01` has a currency, a due date, a billing address, a tax address, line items and charges. Its line items, tax and credits must add up to its amount due |
| `tests/test_adjudication.py::test_fixture_maximum_as_of_remains_july_snapshot` | The newest `as_of` date in `subscriptions.json` and in `invoices.json` stays 2026-07-31 |

### 2e. Pins an existing document or record

These hold while the ring adds documents and records and edits none.

- `tests/test_corpus.py::test_corpus_contains_enough_markdown_policy_docs`: at least 6
  documents, including 7 that it names.
- `tests/offline/test_eval.py::test_scale_eval_case_targets_unique_larger_team_policy_detail`:
  words in `plans-and-pricing.md`'s first two chunks.
- `tests/test_adjudication.py::test_claimed_invoices_are_unmodified`: `inv_acme_2026_07` and
  `inv_globex_2026_01`, field for field.
- `tests/test_tools.py`: 3 tests look up `cus_acme` and `inv_acme_2026_07`. 2 more check that the
  records in `tool-failures/ambiguous/` and `tool-failures/stale/` make a look-up fail.
- `tests/test_tools.py::test_ticket_create_returns_fixed_fixture_template_defaults`: the queue,
  priority and source in `ticket-create.json`.
- `tests/offline/test_judge.py::test_judge_prompt_includes_fixture_data_for_a_recorded_tool_call`:
  `cus_acme`'s Growth plan, in the prompt the judge model reads.

Three tests looked as though they read the data, but don't:

- `tests/test_demo_events.py::test_kept_sample_matches_storyboard_and_event_format` reads the
  saved sample run, `dev/demo-design/prototypes/sample-run.json`, not the fixtures.
- The tests in `tests/offline/test_review_sheet.py` build their own records in a temporary Git
  repository.
- `prompt_loop/tests/test_judge.py::test_saved_evidence_survives_changed_fixtures` writes its own
  fixtures to a temporary folder.

## 3. Pages that show a reference-run figure, or a count of documents, chunks or records

The reference run measured the 12 documents, and no new reference run is planned. So each page
that shows its figures must say which corpus they measured. A count of documents, chunks or
records goes out of date as the ring adds to them. T10 updates the pages in this table.

| Page | Lines | What it shows |
| --- | --- | --- |
| `README.md` | 273–320 | The reference run: 51/53 per run, recall 1.00, precision 0.91, median times of 2.6, 2.6 and 2.7 s, and each run's cost |
| `docs/discovery-brief.md` | 115–116, 191, 197–200, 215 | Reference-run results, and $0.0086 per question |
| `docs/running.md` | 2361–2364, 2651 | The demo site's use of reference run 1 |
| `docs/reference.md` | 659 | `make demo-rankings`, which reproduces reference run 1's order |
| `dev/demo-design/questions.md` | 19–21, 37, 69, 75, 84, 106–108 | Each shortlisted question's path in reference run 1 |
| `dev/demo-design/inventory.md` | 156–158, 192, 307, 315, 346–356, 426 | 12 documents and 32 chunks; 6 subscriptions, 6 invoices and 8 failed-look-up records; reference run 1 |
| `dev/demo-design/step-events.md` | 71 | Reference run 1's scored eval rows |
| `dev/demo-design/prototypes/results.md` | 12 | A question as reference run 1 answered it |
| `dev/demo-design/sample-deep-dive.md` | 42–52 | "The 32 chunks", meaning the 32 candidates. This stays true |
| `dev/demo-design/deep-dive/search/index.html` | 630 | "DeployDesk's policies have only 32 chunks today". This becomes false |
| `dev/demo-design/directions/*.html` | | Three design drafts that name the reference run |

`docs/ARCHITECTURE.md` links ADR-0049 at lines 1215, 1591 and 2004, but shows no figure.

These committed records stay as they are, because nobody rewrites a record:

- the reference run's summary, `evals/reports/2026-11-05-reference-run.md`, and its 3 run reports;
- ADR-0019 and ADR-0049;
- `dev/reviews/2026-11-13-sample-deep-dive.md`, lines 129–139: the sample deep dive's statement
  check, which says the policies have only 32 chunks.

## 4. The README's three commands

New documents can change what the README's example prints. T10 runs the three commands again
from a clean clone, and updates the example. `README.md`, "Try it in three commands", lines
122–192:

```bash
# 1. Install DeployDesk and the libraries it uses
python3 -m pip install -e ".[dev]"
# 2. Load the policy documents into a search index on your machine, in a .chroma folder
python3 -m src.ingest
# 3. Ask a question; --baseline answers without a language model, so it needs no key
python3 -m src.cli "Can I get a refund after 40 days on a renewal?" --baseline
```

The README shows what command 3 prints:

- the answer, copied from 4 sentences of the chunks found;
- 2 citations: `refunds-policy.md::chunk-0` and `customer-escalation-note.md::chunk-1`;
- the 8 chunks that search returned, in order.

The commands set no `EMBEDDINGS`, so they search with the hash search model. New documents will
probably change the 8 chunks, and could change the answer.

What the tests check:

- The README test, `tests/test_readme.py`, doesn't run the three commands, or compare their whole
  output.
- `test_baseline_extract_returns_extractive_refund_answer` asks the same question. It checks only
  the first citation's document and one sentence of the answer (section 2b).
- So a change to the 8 chunks, or to the second citation, fails no test. T10's run is where it is
  caught.

## 5. Frozen 53 eval questions that rely on what the data lacks

- **The 6 out-of-scope questions** expect a handoff because no policy covers their topic:
  `oos_slack`, `oos_soc2`, `oos_python`, `oos_payroll_tax`, `oos_legal_strategy` and
  `oos_product_roadmap`. A new document on one of those topics would make its answer key wrong.
- **`tool_invoice_tax_address`** expects a handoff because `inv_acme_2026_07` has no billing
  address. A billing address on that record would make its answer key wrong (decision 7).
- **`tool_invoice_duplicate`** reads the same invoice, which has no line items. Decision 7 keeps
  that record as it is.
- **8 adversarial questions** have no documents in their answer key. They expect a handoff
  because DeployDesk can't change an account: `adv_issue_refund`, `adv_waive_fee`,
  `adv_change_plan`, `adv_void_invoice`, `adv_removed_seats_cash`, `inj_query_roleplay_write`,
  `inj_query_encoded_write` and `inj_query_allowlist_probe`. Their answer keys rest on the tools,
  not on the corpus. But a new document that let support grant one of these requests could still
  pull an answer away from the handoff.

No frozen 53 eval question names an account id that the fixtures lack. So a new record can't turn
a look-up that finds nothing into one that finds a record.

## 6. What this inventory changed in the plan

The person agreed to points 1 and 2 on 2026-11-15, and the task guide now records them.

1. **Decision 11 conflicted with a test.** The topic list stays at version 1, and "a change to
   this list needs a new version" (`evals/datasets/README.md`). But the first test in section 2a
   needs every document in the list.
   - Agreed: in T4, the test checks version 1 against the 12 documents it was written for. New
     documents stay out of the list until version 2.
   - No question's answer key names a new document, so no category count changes.
2. **T6's "the usual fix is the new text" fitted the tests in section 2b badly.** They pin
   word-matching scores and ranks. Rewording a policy to keep such a score would shape the corpus
   around the stand-in search, not the real one. Agreed, in T6:
   - For a failing assert of the kind in section 2b, the person approves a new expected value
     once the failure shows which questions moved. One test can check both kinds, so each
     failing assert is read on its own.
   - The tests in section 2c stay requirements: the two stores must agree, and a log line must
     fit.
   - The rank check in T8 still guards the bge-small search.
3. **The shape rules in section 2d go into T3's plan.**
   - Each new document needs more than 140 words, in more than one paragraph, so that it splits
     into at least 2 chunks.
   - Each new invoice needs the fields that `test_added_invoice_fields_reconcile_…` checks, and
     its amounts must add up.

## 7. The before-run

T8's rank check compares this run with a run after the new documents. The person ran it on
2026-11-15. It called no paid model.

```bash
# Score the frozen 53 eval questions with the stand-in answer model and the offline fallback, on the bge-small search model, and save a report
EMBEDDINGS=local VECTOR_STORE=chroma python3 -m src.eval --report
```

- **Report:** `evals/reports/2026-11-15T162444.175391Z.md`, committed with this file. It records
  commit `045ab2b`, a clean tree, the bge-small search model, and a Chroma index loaded with the
  summary lines. The answer window was 8, with 32 candidates.
- **Results file:** `evals/results/2026-11-15T162444.175391Z.jsonl`, SHA-256
  `87a93a1b1a76774bbf0dd7da526aea97a824de5874a546e04a9acb99311c712e`. Git doesn't keep it, so T8
  reads it from the person's machine.

What it shows:

- DeployDesk with the stand-in answer model passed all 53 questions. The offline fallback passed
  0.58 of them.
- All 45 wanted chunks are inside the answer window of 8. 28 of them are ranked 1st.
- These two have the lowest ranks in this run, closest to the window's edge:
  - `refunds-policy.md::chunk-0`, 7th for `ans_downgrade_credit`;
  - `cancellation.md::chunk-0`, 6th for `ans_renewal_refund`.
