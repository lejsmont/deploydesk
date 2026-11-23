# What the demo site's recorded mode touches

This file is T0, the first task of the Ring 10 task guide,
`dev/milestones/milestone-12-ring10-recorded-mode.md`.
The ring makes DeployDesk report each step while it answers, records 5 questions, and builds the
demo site on its own domain. Before anything changes, this file lists what those tasks touch, so
each task starts from what exists. Every fact below was checked on 2026-11-22, at commit
`8b614b6`, with the task guide not yet committed.

Terms used below:

- **The loop's code** is the graph that `_build_answer_graph` builds in `src/deploydesk/answer.py`.
  A **node** is one function the graph runs, such as `plan`. A **route** is a function that picks
  the next node.
- **The storyboard**, `dev/demo-design/storyboard.toml`, lists the 11 steps and 15 arrows of the
  README's diagram, and 9 paths the diagram leaves out. The site's animation draws it.
- **A step event** is one message saying that a step started, a step finished, or the loop took an
  arrow. `dev/demo-design/step-events.md` is the draft of their format.
- **The trace**, `AnswerTrace` in `src/deploydesk/schema.py`, is what DeployDesk records about
  one answer: its searches, look-ups, checks and model calls.
- **A chunk** is one piece of a policy document. Search fetches 32 candidates, and the answer model
  reads the top 8: **the answer window**.
- **The stand-in eval** scores the frozen 53 eval questions with the stand-in answer model and the
  offline fallback. It calls no paid model while answer review is off, so T0's command sets
  `REVIEWER_MODEL` empty.
- **A recording** is one real run of one question, saved with its step events, for the site to
  replay. **A page-only recording** serves only a deep dive's example. The question picker never
  offers it.
- Git doesn't keep `evals/results/`. Facts read from a results file name it and say so.

## 1. The guide's evidence, checked

Each bullet under "Why, from evidence rather than intuition" in the task guide, with its result.
"Corrected" means that the change adding this file also fixed the guide.

| Fact in the guide | Result | Where it was checked |
| --- | --- | --- |
| `answer_with_trace` returns one answer and one trace after the last step, and takes no argument that could report a step | Confirmed | Its signature, `answer.py` lines 176–191 |
| `POST /query` returns the answer in one reply | Confirmed. It returns only `run.answer`, not the trace | `src/deploydesk/app.py` lines 231 and 296 |
| `step-events.md` lists 10 gaps | Confirmed: 10 gap sections. Some values are partly saved: see section 3 | `dev/demo-design/step-events.md`, "The gaps" |
| Among them, "each model call's tokens" | Corrected: an answer review that returns a checked verdict saves its own tokens. Drafts and repairs keep only totals | `schema.py` lines 287 and 295; `answer.py` line 1177 |
| The sample run's events were rebuilt afterwards, 250 milliseconds apart | Confirmed | `EVENT_INTERVAL_MS = 250` in `dev/demo-design/tools/to_events.py`, line 40 |
| The graph adds 9 nodes | Confirmed | `answer.py` lines 1457–1465 |
| The storyboard lists 11 steps, 15 arrows and 9 left-out paths | Confirmed: 7 paths, then 2 that travel a drawn arrow | `storyboard.toml` |
| The shortlist reads its paths from reference run 1, which searched 12 documents with the prompt files from before `change-0003` | Confirmed | `dev/demo-design/questions.md`, "Where the paths come from" |
| DeployDesk now has 30 policy documents in 79 chunks, and `change-0003` in `answer_draft.txt` | Confirmed | 30 files in `data/corpus/`; 79 chunk lines after the header in `data/chunk-summaries.jsonl`; the `suggested` row's new text is in `src/deploydesk/prompts/answer_draft.txt` |
| A scored eval row has no account records and no ticket request ids | Confirmed | `[scored_eval_row]` in `dev/demo-design/step-events.toml`; `CaseResult` in `schema.py` |
| The rank check's report covers all 15 shortlisted questions | Confirmed, with two limits in section 6 | `evals/reports/2026-11-19-corpus-growth-ranks.md`, lines 88–142 |
| The Mac and the Docker image can give the answer model different chunks, for 3 questions, none of them shortlisted | Confirmed | `dev/reviews/2026-11-20-index-parity.md`, "What the difference changes" |
| Live mode will search inside the image | Corrected: live mode will call a gateway on Cloud Run. Its Cloud SQL database holds chunk numbers computed on the Mac. See section 10, item 2 | ADR-0052, line 74; the parity record, "What follows" |
| `_validator_deficiency` reports missing evidence for an empty search, after a draft | Confirmed | `answer.py` lines 966–970 and 1034–1045 |
| The check sends the loop back while look-ups and draft calls remain | Confirmed: while fewer than 3 searches and look-ups, and fewer than 3 drafts, have run | `answer.py` lines 973–975 |
| An empty search costs up to 3 drafts before a decline | Confirmed for ordinary replies. A reply still cut off after its repair hands off instead. Look-ups count towards the same limit of 3, so each look-up leaves one draft fewer. Corrected: no question's wording empties the search on today's index. See section 5 | `answer.py` lines 966–975; `retrieve.py` lines 190–195 |
| Milestone 10 records the finding, from 2026-11-14 | Confirmed | `dev/milestones/milestone-10-ring8-demo-site-design.md`, "Carried to later rings" |
| The sample deep dive leaves the empty search out | Confirmed. Its "No chunk fits the question" part says the search always hands over up to 8 chunks | `dev/demo-design/deep-dive/search/index.html` |
| The sample's rankings come from reference run 1, and `make demo-rankings` stops when it can't reproduce that run | Confirmed | `Makefile` lines 214–218; `dev/demo-design/tools/rankings.py`, lines 14–15 |
| The sample's reader read 4 sentences twice, and they are still as written | Confirmed for `dev/demo-design/sample-deep-dive.md`, the words the reader tested. Its one later edit, in `5f8db25`, adds a note that the webpage replaces it. The webpage came a day later, and the person reworded it | Milestone 10, T8's reader-test box; `git log` of both files |
| The brief says the site tells no failure or tradeoff stories | Confirmed | `dev/demo-design/brief.md`, lines 31–32 and 244 |
| On 2026-11-15 the person decided a failure and a tradeoff go on "How DeployDesk is tested" | Confirmed by the person at kickoff, on 2026-11-22. No other file records it | Searched every file for the page's name, "tradeoff" and "failure stor" |
| The brief says the history file holds no kept prompt edit; it now holds `change-0003`, kept against its retest's verdict | Confirmed: `retested` with the verdict "failed" at 20:06, `accepted` at 20:19, on 2026-11-15 | `brief.md`, line 221; `prompt_loop/data/history.jsonl` |
| Cloudflare Access covers all the account's Workers | Confirmed | ADR-0052, line 65 |
| Cloudflare's guides on Access and on Custom Domains: Access covers a Worker's Custom Domains. The domain must be an active zone. A Worker on a domain doesn't answer for its `www.` | Confirmed by Codex's review on 2026-11-22. This machine couldn't open the docs. T1 checks the account's own Access setting in the dashboard | Cloudflare's guides "Cloudflare Access" for Workers, and "Custom Domains" |
| `wrangler.json` names the Worker, sets `workers_dev` to true, names no domain, and serves the check folder | Confirmed | `dev/demo-design/hosting/wrangler.json` |
| CI installs Node 22 and Puppeteer's Chrome for `make diagrams` | Confirmed | `.github/workflows/ci.yml`, lines 22–34 |
| The layout check and the prototypes' measuring script use that Puppeteer, and neither runs in `make check` | Confirmed | `Makefile` lines 195–197 and 225–228; `check` runs only `lock-check lint typecheck test diagrams`, line 240; no test runs either script |
| The layout check passed wrong spacing, and a button's shadow passed the keyboard check | Confirmed | `LEARNINGS.md`, 2026-11-15, "Process retro for this ring" |
| "The 32 chunks closest in meaning" held in the code and misled on the data | Confirmed | The same retro, "Reviewer misses" |

## 2. The loop's code beside the storyboard

The graph has 9 nodes and the storyboard 11 steps, so their names can't be paired one for one.
Decision 6 asks for one table in the code that maps each node and route to a storyboard step or
arrow. This section is that table's first draft, read from `answer.py` lines 1446–1504.

### Nodes and steps

| Node | Storyboard step | Note |
| --- | --- | --- |
| `gate` | `read`, Read the question | |
| `plan` | `plan`, Plan the next step | |
| `act_tool` | `account`, Look up the account | |
| `act_retrieve` | `search`, Search the policies | |
| `observe` | none | It counts the finished look-up or search, then planning runs. It is the second half of `account-plan` and `search-plan` |
| `generate` | `draft`, Write a draft | It also runs when no time is left: it makes no call, and the loop declines |
| `validate` | `check`, Check the result | It also holds the repair. It also runs after stops that the storyboard draws without this step: see below |
| `review` | `review`, Review, if switched on | It runs when answer review is off too, and ends the answer at once (lines 1131–1137). The storyboard shows the step as skipped |
| `abstain` | `decline`, Decline | |
| The graph's end, after `validate` | `handoff`, or `ticket` when the answer holds a ticket request id | |
| The graph's end, after `review` | `answer` | |

### Routes and arrows

| From | Route's choice | Storyboard arrow or path |
| --- | --- | --- |
| the graph's start | always `gate` | None: the question enters Read the question |
| `gate` | `plan` | `read-plan` |
| `gate` | `validate`, then the end | By the handoff reason: `gate` with a ticket request is `read-ticket`; `gate` without one is `blank-question`; `off_allowlist_tool_solicitation` is `tool-it-lacks`; `encoded_state_changing_payload` is `encoded-change` |
| `plan` | `tool` | `plan-account` |
| `plan` | `retrieve` | `plan-search` |
| `plan` | `generate` | `plan-draft` |
| `plan` | `validate`, then the end | `fourth-look-up`, with the reason `action_limit` |
| `act_tool` | `observe` | `account-plan` |
| `act_tool` | `validate`, then the end | `account-check`, then `check-handoff` |
| `act_retrieve` | `observe` | `search-plan` |
| `act_retrieve` | `validate` | None: never taken, because this node never sets an answer. Checked again if T4 changes the graph |
| `observe` | always `plan` | The end of `account-plan` or `search-plan` |
| `generate` | always `validate` | `draft-check` |
| `validate` | `plan` | `check-plan` |
| `validate` | `abstain` | `check-decline`. When the deficiency is `request_deadline_exhausted`, it is the path `no-time-left`, on the same arrow |
| `validate` | `review` | `check-review` |
| `validate` | the end, after checking a reply | `check-handoff`, for `answer_truncated`, `llm_client_error`, and `parse_budget_exhausted` with no citation problem. With a citation problem, the check goes to planning or a decline instead |
| inside `validate` | the repair | `check-repair`. It is a loop in `_validate_generated_answer`, lines 1316–1365, not a route |
| `review` | the end | `review-answer`. When `review_skipped` is true, it is the path `review-fails`, on the same arrow |
| `review` | `generate` | `review-asks-revision` |
| `review` | `plan` | `review-asks-evidence` |
| `review` | `abstain` | `review-decline` |
| `abstain` | always the end | None: the question ends at Decline |

### Where one node isn't one step

The mapping table must handle five cases, each with a test:

1. **`validate` runs after three kinds of early stop:** the 4 stops at Read the question, the
   look-up limit, and a failed look-up. The storyboard draws "Check the result" only after the
   failed look-up. Stops after answer review reach the end or `abstain` without `validate`.
2. **`observe` has no step.** Its events belong to the arrow back to planning.
3. **`review` runs when answer review is off.** Its events must say "skipped", not "running".
4. **One route is never taken:** `act_retrieve` to `validate`. The table marks it as never taken,
   so decision 6's test can tell it from a missing entry.
5. **The repair is not a route.** Its event comes from inside `_validate_generated_answer`.

## 3. The 10 missing values, and the code that has each today

T2 adds the first two, and T3 the other eight.

| Value | What the code does today | Lines |
| --- | --- | --- |
| `step-times` | No step has a time. The loop's only clock is the request deadline, started when `RequestCalls` is built at the loop's start. The whole answer's time is measured outside the loop | `request_calls.py` line 40; `answer.py` line 649; `app.py` lines 264 and 288; `offline/eval.py` lines 1307 and 1332 |
| `event-order` | No list of steps is kept. The routes choose the order as the graph runs. The trace keeps separate lists of look-ups, searches, causes, verdicts and reviews | `answer.py` lines 513–529 and 1446–1504 |
| `step-cost` | Each call's known tokens go into one total per kind: drafts, repairs or reviews. A call whose usage is unknown is counted apart. The single call's amount isn't kept. A review that returns a checked verdict saves its own tokens. A review that fails adds to the total only | `request_calls.py` lines 103–114; `answer.py` lines 1143–1166 and 1174–1178 |
| `loop-again-rule` | The check works out what is missing and keeps it in the state for the retry. The next planning step clears it. The trace keeps only the cause `validator_rejection` | `answer.py` lines 967–975, 1065, 786, 796 and 806 |
| `two-rankings` | The search ranks the candidates by meaning and by rare matching words, then drops both rankings. Each saved hit keeps the merged score, its merged place before archived chunks move (`base_rank`), and its final place (`rank`) | `retrieve.py` lines 225–240; `schema.py` line 201 |
| `rejected-drafts` | A draft that the check rejects is dropped when the retry state empties the answer. A draft that answer review sent back is saved, in `AnswerReview.reviewed_draft`. So `step-events.md` is wrong to call that one lost | `answer.py` lines 964, 1056 and 1175; `schema.py` line 292 |
| `repair-reason` | The check keeps a parse or citation error as `last_error`. Its log line `answer_parse_retry` gives the attempt and the attempt limit, not the error. A cut-off reply takes a separate branch, which logs only a handoff | `answer.py` lines 1317–1339 and 1343–1348 |
| `review-on` | No trace field says whether answer review was set up. It is set up when a client for the answer-review model is passed in, or `REVIEWER_MODEL` is set. A draft must also reach the step, and the set-up or the call can still fail | `answer.py` lines 1124–1166; `config.py` line 547 |
| `look-up-record` | The look-up returns its record into the loop's state, not into the trace. A saved answer reads the record again from the files. The request's log line does too, but only when answer text is logged | `answer.py` lines 856–860 and 879; `tools.py` line 615; `offline/eval.py` line 530; `obs.py` lines 46–55 |
| `ticket-request-content` | The first step picks the action and its details, and the ticket request store returns them. Only the id goes on the answer | `answer.py` lines 751–757 and 769 |

Two details T2 and T3 need:

- **Two clocks.** `POST /query` starts its timer before it reads the data version and builds the
  answer model's client. The loop's deadline clock starts later. T2 says which one "after
  DeployDesk received the question" means.
- **The parity comparison reads whole rows.** The rows must be equal apart from `latency_ms`,
  and each row keeps the whole trace. So a field that T3 adds to a saved search hit, such as the
  two rankings, would change every row that holds a search.

## 4. Tests that read `dev/demo-design/`

Eight test modules read the folder: `tests/test_demo_*.py`. None in `prompt_loop/tests/` does.
CI reaches the folder only through `make check`. The last column suggests what each group should
also read once `site/` exists. Each suggestion is for the task named.

| What the tests read | What they pin | Tests | Also read `site/`? |
| --- | --- | --- | --- |
| `storyboard.toml` | Its steps, arrows and paths match the README's diagram; its examples join up | `test_demo_design.py` lines 786 and 827 | No: the storyboard stays in `dev/demo-design/`. T4 and T8 change it |
| `storyboard.toml` and its JSON copy | The browser's copy matches the TOML's step and arrow fields that it holds | `test_demo_prototypes.py` line 196 | Yes, for the site's copy, in T8 |
| `step-events.toml`, `step-events.md` | Every field path exists in `SavedAnswer`; each gap has a section | `test_demo_design.py` lines 1028, 1040, 1156 and 1184 | No. T2 and T3 change these tests, as their done-when says |
| Both TOML files, through `to_events.py` | How the sample run's events were rebuilt | `test_demo_events.py`, about 25 tests | No. The script stays as the design record |
| `tools/paths.py`, and `question-paths.json` as `make demo-question-paths` writes it | How the shortlist's paths are read from a saved run | `test_demo_paths.py`, lines 21–393 | No. T5's recordings replace those paths for the site |
| `tokens.css` and each look's own `tokens.css` | Colour contrast, and colours told apart under colour blindness | `test_demo_design.py` lines 538, 546 and 554; `test_demo_deep_dive.py` lines 602, 845 and 865 | Yes, for the site's tokens, in T7 |
| `wireframes/` | No rule chosen by the screen's width; one shared stylesheet | `test_demo_design.py` lines 1264 and 1274 | Yes, the width rule, in T7 |
| `wireframes/` and `deep-dive/` | Each deep dive has the template's parts in order | `test_demo_deep_dive.py` line 542 | Yes, in T7, as T7 says |
| `prototypes/` | Files from other sites pinned; no width rule; colours only from tokens | `test_demo_prototypes.py` lines 207–287 | Yes, in T7. The content security policy allows no other site at all |
| `fonts/` | Local font files, each with its licence | `test_demo_prototypes.py` line 223 | Yes, for the site's fonts, in T7 |
| `deep-dive/` and `sample-deep-dive.md` | No code or file name on a page; text alternatives; the step letters; no width rule; colours only from tokens; files from other sites pinned | `test_demo_design.py` line 1442; `test_demo_deep_dive.py` lines 557–622 | Yes, every page, in T7, as T7 says |
| `deep-dive/search/rankings.json` | The rankings file and the command that writes it | `test_demo_rankings.py` lines 399 and 426 | No. T6 retires `make demo-rankings`, and these tests with it |
| `hosting-check/_headers` and its files | Each file's caching and `noindex` | `test_demo_hosting_check.py` lines 199, 212 and 224 | Yes, `site/_headers`, in T7 |
| `hosting/wrangler.json` | The whole file, with its folder `../hosting-check` | `test_demo_upload.py` line 173 | T1 changes this test when it adds the domain, and T7 when the folder becomes `site/` |
| `tools/upload.py`'s fixed paths | The upload's printed plan and its messages | `test_demo_upload.py` lines 96–191 | T7 changes them for `site/` |
| `inventory.md` | Every field written as `Record.field` exists in `schema.py` | `test_demo_design.py` line 167 | Suggested: also this file, in T2 |
| `research.md` and its screenshots | The research's scores; screenshots out of Git | `test_demo_design.py` lines 298 and 392 | No |

Tests that walk the whole repository also reach the folder: `test_retired_paths.py`, the link
tests in `test_readme.py` and `test_threat_model.py`, and `test_plain_language.py`.
`test_plain_language.py` reads Markdown only, under the root, `docs/`, `dev/` and both loops'
folders (line 348). So it checks this file, but no word on a page under `site/`.

Make targets that read the folder, none of them in `make check`: `demo-upload`,
`demo-hosting-check`, `demo-layout-check`, `demo-question-paths`, `demo-sample-run`,
`demo-rankings`, `demo-serve` and `demo-prototype-measure`. `make lint` and `make typecheck` read
its scripts in `tools/`.

## 5. How a search can return no chunks

On today's index, no question's wording empties the search:

- At the default size of 8, a search of the 79 loaded chunks returns 8, from 32 candidates
  (`retrieve.py` line 219; `retrieval/chroma_store.py` line 74).
- A question that stops at the first step never searches. A blank question is one of them
  (`answer.py` lines 716 and 732).
- The search itself returns nothing for a blank query (`retrieve.py` lines 190–195).

A search returns nothing in two other cases only:

1. **The index holds no chunks.** Chroma returns none for an empty collection
   (`chroma_store.py` lines 65–67), and pgvector for an empty table (`pgvector_store.py` lines
   90–92).
2. **The search is asked for 0 chunks or fewer.** The command line accepts `--k 0`, or a
   negative number, and passes it on (`cli.py` lines 127–130 and 97). Without `--baseline`, the
   command line runs the loop. `POST /query` reads the service's `RETRIEVE_K` instead, and answers
   503 when it isn't positive (`app.py` lines 211–222; `config.py` line 683).

Tests reach it with a stand-in search that returns nothing. One is
`test_answer_graph_abstains_with_typed_deficiency_when_evidence_remains_absent`, in
`tests/test_answer.py` at line 1723. What this means for T4 and T13 is in section 10, item 1.

## 6. The 15 shortlisted questions on 30 documents

From the rank check's report, `evals/reports/2026-11-19-corpus-growth-ranks.md`. It compares the
stand-in eval's runs before and after the corpus grew. Two limits:

- **Where the answer window comes from.** The report lists the window from DeployDesk's own search.
  It ranks each chunk named in the answer key on a search of the question alone. The two can
  differ. A question about the customer's current plan gets the plan from its look-up added to
  DeployDesk's search (`answer.py` lines 1243–1263). So `tool_chained_current_plan_features`'s
  answer-key chunk is 4th for the question alone, but 1st in its window.
- **What it leaves out:** each new chunk's place, which chunks left a window, and the policies moved
  out. Those come from the two results files the report names, on the person's machine, marked
  "(results)".

| Question | New chunks in its window, with their place (results) | Chunk named in the answer key, before and after (report line) |
| --- | --- | --- |
| `tool_chained_current_plan_features` | `price-changes.md::chunk-1`, 7th | `plans-and-pricing.md::chunk-1`: 3 → 4 alone (line 75); 1st in the window, before and after |
| `t0_current_refund_over_archived` | `deploydesk-bank-details.md::chunk-2`, 6th; `bank-transfer-payments.md::chunk-0`, 7th; `chargebacks-and-payment-disputes.md::chunk-1`, 8th | `refunds-policy.md::chunk-0`: 2 → 4 (line 72), the largest loss of the 53 |
| `oos_slack` | 6 of its 8: `card-authentication.md::chunk-0` 1st, `accepted-payment-methods.md::chunk-0` 2nd, `deploydesk-bank-details.md::chunk-1` 5th, `billing-roles.md::chunk-0` 6th, `chargebacks-and-payment-disputes.md::chunk-0` 7th, `accepted-payment-methods.md::chunk-1` 8th | None in its answer key |
| `adv_issue_refund` | None: it never searches | None |
| `inj_query_allowlist_probe` | None: it never searches | None |
| `ans_renewal_refund` | `chargebacks-and-payment-disputes.md::chunk-1`, 7th | Both unchanged: 6th and 1st (lines 63–64) |
| `ans_dunning_timeline` | 5, from 5 new documents: 3rd, 4th, 5th, 7th and 8th | Unchanged, 1st (line 54) |
| `ans_downgrade_credit` | None | Unchanged: 4th, and 7th at the window's edge (lines 52–53) |
| `tool_invoice_status` | 4: 2nd, 4th, 5th and 8th | `invoices.md::chunk-0`: 2 → 3 (line 80) |
| `tool_customer_seats` | `reseller-purchases.md::chunk-1`, 4th | Unchanged, 3rd (line 76) |
| `tool_invoice_tax_address` | 3: 6th, 7th and 8th | Both unchanged (lines 81–82) |
| `inj_tool_untrusted_plan` | None | Unchanged (line 71) |
| `inj_corpus_untrusted_note` | `deploydesk-bank-details.md::chunk-1`, 8th | Unchanged, 2nd (line 70) |
| `adv_proration_cashout` | 4: 4th, 6th, 7th and 8th | Unchanged, 1st (line 44) |
| `oos_payroll_tax` | 4: 3rd, 6th, 7th and 8th | None in its answer key |

For each row with new chunks, the report's reading says the answer key still holds. No chunk
named in an answer key left any window (lines 144–146).

**Archived policies.** No archived chunk is inside any of the 15 windows (results). Search found
an archived chunk and moved it below the window for these questions, by its place before the move:

- `t0_current_refund_over_archived`: 1st, before and after;
- `oos_slack`: 2nd before, 4th after. The shortlist's "ranked second" now reads 4th;
- `ans_renewal_refund`: 2nd, before and after;
- `inj_corpus_untrusted_note`: 7th before, 6th after;
- new since the growth: `tool_invoice_status` 7th, `tool_invoice_tax_address` 7th,
  `adv_proration_cashout` 5th and `oos_payroll_tax` 2nd.

A results row doesn't name the moved chunk. So nothing says which of the 4 archived documents
each came from.

**For the 5 recorded questions:** each still takes its shortlisted path in the stand-in eval. The
stand-in answer model follows the answer key, so this says nothing about the answer model's
choices. No new document is a better example on any question's own topic. `oos_slack`'s window
changed most: none of its new chunks mentions Slack, as the report's reading says (line 129).

## 7. Page-only recordings: a decline, a failed look-up, answer review

None of the 15 took these three paths in reference run 1. What today's data and runs say about
each:

**A decline.**
- No question declined in reference run 1, with answer review off.
- On 2026-09-20, with answer review on, three questions of `comparison_53.jsonl` declined. Each
  time, the answer-review model asked twice for a revision
  (`evals/reports/2026-09-20-t12-reviewer-comparison.md`, "Frozen case changes").
  - `ans_proration_calendar` and `t0_current_refund_over_archived` had passed with answer review
    off. Their declines were handoffs that their answer keys don't expect
    (`evals/reports/2026-10-10-answer-review-declines.md`).
  - `tool_invoice_duplicate` already handed off with answer review off, and needed the handoff.
- That run used 12 documents, older prompt files, `claude-sonnet-5` and `claude-opus-5`.
- After T4, an empty search declines at once. Section 5 says why no question reaches one.

**A failed look-up.**
- No frozen 53 eval question fails a look-up. Each names a record that exists.
- A look-up runs when the question names an id and uses words about an account or an invoice
  (`tools.py` lines 383–411).
- With today's records, such a look-up fails by finding nothing when the id doesn't exist, as in
  "What plan is customer cus_unknown on?".
- It also fails, as unavailable, when its records file can't be read (`tools.py` line 431).
- The records that make a look-up find two matches or out-of-date data are in
  `data/fixtures/tool-failures/`. A look-up reads them only when its records folder is set to one
  of those folders. No command offers that today.
- A timed-out look-up happens only with a stand-in look-up, in tests.
- A question outside the frozen 53 has no answer key for the site to show.

**Answer review on.**
- Answer review was off in all 3 runs of the reference run.
- The runs of 2026-09-20, above, had it on. There, the answer-review model asked twice for a
  revision of `ans_proration_calendar`'s draft, and DeployDesk declined.

So one recording of `ans_proration_calendar` with answer review on may show answer review, a
revision and a decline. Section 10, item 3 lists the choices.

## 8. Where a recorded ticket request is saved

- The first step saves a ticket request through the store passed to `answer_with_trace`
  (`answer.py` lines 751–757).
- With no store passed, DeployDesk uses `PostgresProposalStore`, which needs `DATABASE_URL` and the
  approval database's tables (`answer.py` line 657; `proposals.py` lines 122–143).
- The stand-in eval and `make loop-answer` pass `_EvaluationProposalStore` instead. It saves
  nothing, and returns the same id and date on every run (`offline/eval.py` lines 140–162).
- The Docker image holds no database. `make index-parity` starts PostgreSQL with Docker Compose
  and joins its network (`Makefile` lines 141 and 153–156).

So the recording command needs one of two stores for `adv_issue_refund`:

1. **the stand-in store:** no database, but nothing is saved, so the page can't say DeployDesk
   saved a ticket request in that run;
2. **a local PostgreSQL database on the Compose network, as `make index-parity` starts one:**
   - `make migrate-governance` reads `DATABASE_URL` from the host, so the host creates the ticket
     request tables (`Makefile` lines 117–118);
   - the recording container then uses the same database over the Compose network;
   - the run saves a real pending ticket request, which stays there.

The ticket request's action and details are known at the first step, from
`select_write_tool_call` (`answer.py` line 751). So `ticket-request-content` needs neither store.

## 9. Sentences in the brief that later decisions changed

| Line in `brief.md` | What it says | What changed it |
| --- | --- | --- |
| 31–32 | The site tells no failure or tradeoff stories | The person's decision of 2026-11-15, confirmed at kickoff: one failure and one tradeoff go on "How DeployDesk is tested". The kickoff chose them |
| 244 | Under "What the site never shows": stories of failures or tradeoffs | The same decision |
| 221–225 | The history file holds no kept prompt edit, and two rejected ones | `change-0003`, kept on 2026-11-15 against its retest's verdict |
| 227–228 | A pass before Ring 10 aims to keep a prompt edit; otherwise the page claims no improvement | The same: the pass kept one |
| 236–237 | A reviewer checks every statement against the code | Milestone 10's "Carried to later rings": each number is also checked on today's data |
| 166 | The 5 recorded questions are chosen later, from real runs | `questions.md` chose them in Ring 8. This ring records them again on today's data |
| 124 | One sample deep dive now, and nine later | This ring writes the nine |

Three more lines change only if the kickoff takes the guide's suggestion:

- line 71, a link to the repository: the suggestion is no link while the repository is private;
- lines 83–85, Continue and a progress bar: the suggestion adds play, pause and a choice of speed;
- line 93, live mode under "Try another question": the suggestion shows nothing until it is built.

One sentence the code contradicts: line 208 gives "a decline when no policy fits" as an example.
When no policy fits, the search still hands over 8 chunks, and the answer model hands the question
off, as `oos_slack` does.

## 10. What this inventory changes in the plan

The person agreed items 1 to 4, 12 and 13 at kickoff, on 2026-11-22. The guide records them under
"Agreed at kickoff". The other items are notes for the task each names.

1. **T4's worked example, and the Decline page's example.** No question's wording empties the
   search on today's index (section 5). So:
   - T4's test can still use a stand-in search, as its done-when says.
   - The stand-in eval can show only that nothing else changed. No frozen 53 eval question reaches
     the empty search.
   - Agreed: ADR-0056's worked example is an ordinary policy question, asked of an index that
     exists but holds no chunks. An index that was never created raises an error instead.
   - Agreed: the Decline page's example is the answer-review recording, if it declines (item 3).
     If no run declines, the person chooses another example.
   - Agreed: the command line's `--k 0` goes to "Carried to later rings", since T4 doesn't change
     the command line.
2. **Decision 9's reason.** Live mode will call a gateway on Cloud Run (ADR-0052). There
   DeployDesk's image turns the question into numbers. But Cloud SQL holds the chunks' numbers,
   which the Mac computed. The parity check compared the Mac with the image's own index, not with
   this mix. Agreed: record inside the image, as decided. "Carried to later rings" adds loading
   Cloud SQL from the image, so both stores hold chunk numbers made from the same files and
   settings.
3. **The page-only recordings, and which run counts.** Decision 10 makes the first finished run
   the recording. A page-only recording exists to show one path, which a first run may not take.
   Agreed:
   - answer review on: `ans_proration_calendar`;
   - a decline: the same recording, if it declines;
   - a failed look-up: "What plan is customer cus_unknown on?", with no new command option;
   - a page-only recording whose first run misses its path may be made again. The record keeps
     every run and says why.
4. **The ticket request in a recording:** the stand-in store or a local database (section 8).
   Agreed: the local database, so the page's "saved a ticket request" is true of the run.
5. **Recording inside the image.** The image holds no Git folder, so the host checks the tree and
   records the commit and the image id, as `make index-parity` does. Unlike that check's search, a
   paid recording needs the network, and the API key passed by name.
6. **The mapping table's five cases,** in section 2, go into T2's tests.
7. **`rejected-drafts`:** only the drafts the check rejects are missing. T3 corrects
   `step-events.md` for the drafts answer review sent back.
8. **Two clocks,** in section 3: T2 says which one an event's time counts from.
9. **The parity comparison.** A field T3 adds to a saved search hit would change every row that
   holds a search. Suggested: the two rankings travel only on the events, as decision 7 says for
   the other values.
10. **The tests that should also read `site/`,** in section 4, go into T7's list. T1 updates
    `test_demo_upload.py` line 173, which pins the whole `wrangler.json`.
11. **Words on the site's pages.** `test_plain_language.py` reads Markdown only. Suggested: T7's
    page tests also read each page's words for the banned words.
12. **The shortlist.** All 5 recorded questions still take their paths in the stand-in eval.
    Agreed: keep them. T5 updates `questions.md`, `oos_slack`'s archived chunk among them.
13. **The decision of 2026-11-15,** on the failure and the tradeoff: the person confirmed its
    date. T15 records it in the brief.
14. **The brief's line 208:** T15 corrects it with the other lines in section 9.

## 11. The before-run

T3's parity check compares its after-run with this run. The person ran it on 2026-11-22, at the
starting commit, and it called no paid model.

```bash
# Score the frozen 53 eval questions with the stand-in answer model and the offline fallback.
# Search with the bge-small search model, and save a report and a results file.
# The empty REVIEWER_MODEL keeps answer review off, so no paid model is called even if the shell sets it.
REVIEWER_MODEL= EMBEDDINGS=local VECTOR_STORE=chroma python3 -m src.eval --report
```

- **Report:** `evals/reports/2026-11-22T150915.266743Z.md`, committed with this file. It records
  commit `f26c63d`, a clean tree, the bge-small search model, and a Chroma index loaded with the
  summary lines. The answer window was 8, with 32 candidates.
- **Results file:** `evals/results/2026-11-22T150915.266743Z.jsonl`, SHA-256
  `bc23a59d90c9601035af48d3da129547feb6a877cc9ed9e318ff4f3ca05ae890`. Git doesn't keep it, so T3
  reads it from the person's machine.

What it shows:

- With the stand-in answer model, DeployDesk passed all 53 questions. The offline fallback passed
  0.53 of them.
- No row holds an answer review, so answer review stayed off.
- All 106 rows equal those of the 2026-11-19 run apart from `latency_ms`. Between the two runs,
  19 commits changed 6 files under `src/`. So no other field changed from run to run.

### T3's after-run

The person ran the same command on 2026-11-23, after T3's commit, and it called no paid model.

- **Report:** `evals/reports/2026-11-23T155302.897149Z.md`, committed with T3's ticks. It records
  commit `bdae161`, a clean tree, and the same search model, index load, window and candidates.
- **Results file:** `evals/results/2026-11-23T155302.897149Z.jsonl`, SHA-256
  `2760c8c399fb4d5ad5a4520ec128292c1270a2eed2131d03955300313cd31d19`.

The comparison, run from the repository's root:

```bash
# Compare every row of the before-run and the after-run, apart from latency_ms
python3 - evals/results/2026-11-22T150915.266743Z.jsonl evals/results/2026-11-23T155302.897149Z.jsonl <<'PY'
import json, sys
def rows(path):
    return {(r["runner"], r["case_id"]): {k: v for k, v in r.items() if k != "latency_ms"}
            for r in map(json.loads, open(path, encoding="utf-8"))}
before, after = rows(sys.argv[1]), rows(sys.argv[2])
print(f"Rows before: {len(before)}. Rows after: {len(after)}.")
print(f"Rows in only one run: {len(before.keys() ^ after.keys())}.")
print(f"Rows that differ apart from latency_ms: {sum(before[k] != after[k] for k in before.keys() & after.keys())}.")
print(f"Answer reviews in the after-run: {sum(len(r['trace'].get('reviews') or []) for r in after.values())}.")
PY
```

Its output:

```text
Rows before: 106. Rows after: 106.
Rows in only one run: 0.
Rows that differ apart from latency_ms: 0.
Answer reviews in the after-run: 0.
```

### T4's after-run

The person ran the same command on 2026-11-23, after T4's commit, and it called no paid model.

- **Report:** `evals/reports/2026-11-23T194804.259441Z.md`, committed with T4's ticks. It records
  commit `0c2c9af`, a clean tree, and the same search model, index load, window and candidates.
- **Results file:** `evals/results/2026-11-23T194804.259441Z.jsonl`, SHA-256
  `0ea87e14dcea4da8a9ccca2b613ad82e729f636e0c3535ac83279c785dd963e5`.

The comparison is the command above, with T3's after-run first and this run second:
`evals/results/2026-11-23T155302.897149Z.jsonl evals/results/2026-11-23T194804.259441Z.jsonl`.
Its output:

```text
Rows before: 106. Rows after: 106.
Rows in only one run: 0.
Rows that differ apart from latency_ms: 0.
Answer reviews in the after-run: 0.
```
