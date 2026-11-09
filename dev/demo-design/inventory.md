# What already exists, before the demo site is designed

The demo site will animate how DeployDesk answers a question, step by step. Plans that didn't
check what already existed caused most of the last stage's misses (`LEARNINGS.md`, 2026-11-08
process retro). So this file lists what exists today, before anything is drawn. Each fact names
the file it came from.

- **Read at:** commit `f3aaa0f`, on 2026-11-08.
- **How fields are written:** a record's name, a dot, then the field, such as
  `AnswerTrace.tool_calls`. `[]` means each item of a list. `tests/test_demo_design.py` fails if
  any field written this way doesn't exist in `src/deploydesk/schema.py`.
- **The two records compared below:**
  - a saved answer, `SavedAnswer`: one answer with its chunks and look-up records;
  - a scored eval row, `CaseResult`: one answer with its code checks' scores.

  Both hold the same trace, `AnswerTrace`: what DeployDesk did while it answered.

## 1. The steps and arrows in the README's diagram

The site must animate every step and every branch the code takes (requirement 2 in decision 4).
This section lists them, from the README's diagram and from the code.

The README section "How DeployDesk decides what to do" holds the Mermaid diagram "How DeployDesk
decides, step by step" ([README.md](../../README.md#how-deploydesk-decides-what-to-do)).

Counted by hand: **11 steps and 15 arrows**. Two arrows are solid, which means always taken. The
other 13 are dotted: code chooses them.

The code that runs each step is the graph built by `_build_answer_graph` in
`src/deploydesk/answer.py`. Its node names are in the last column.

### Steps

| # | Step | Id in the diagram | Colour role | Node in `answer.py` |
| --- | --- | --- | --- | --- |
| 1 | Read the question | `read` | checking | `gate` |
| 2 | Plan the next step | `plan` | planning | `plan`; `observe` records each finished action before the next plan |
| 3 | Look up the account | `account` | doing | `act_tool` |
| 4 | Search the policies | `search` | doing | `act_retrieve` |
| 5 | Write a draft | `draft` | doing | `generate` |
| 6 | Check the result | `check` | checking | `validate`, which also holds the repair |
| 7 | Review, if switched on | `review` | checking, with a dashed border | `review` |
| 8 | Answer, or a handoff that the draft wrote | `answer` | ending | the graph's end, after `review` |
| 9 | Decline | `decline` | ending | `abstain` |
| 10 | Hand off | `handoff` | ending | the graph's end, after `validate` |
| 11 | Hand off, with a saved ticket request | `ticket` | ending | the graph's end, after `gate` and `validate` |

### Arrows

| # | From | To | Label | Line | What the code does |
| --- | --- | --- | --- | --- | --- |
| 1 | `read` | `plan` | A question | dotted | `_route_after_gate` picks `plan` |
| 2 | `read` | `ticket` | A request for a change | dotted | `gate` saves a ticket request, then `validate` ends the run |
| 3 | `plan` | `account` | Needs account facts | dotted | `_route_after_plan` picks `tool` |
| 4 | `plan` | `search` | No search yet | dotted | `_route_after_plan` picks `retrieve` |
| 5 | `account` | `plan` | Result | dotted | `act_tool`, then `observe`, then `plan` |
| 6 | `search` | `plan` | Result | solid | `act_retrieve`, then `observe`, then `plan` |
| 7 | `account` | `check` | Look-up fails | dotted | `act_tool` sets a handoff and goes to `validate` |
| 8 | `plan` | `draft` | Search done | dotted | `_route_after_plan` picks `generate` |
| 9 | `draft` | `check` | (none) | solid | `generate`, then `validate` |
| 10 | `check` | `review` | Checked draft | dotted | `_route_after_validate` picks `review` |
| 11 | `review` | `answer` | Accepted, or review off | dotted | `_route_after_review` picks `end` |
| 12 | `review` | `decline` | Not accepted, no tries left | dotted | `_route_after_review` picks `abstain` |
| 13 | `check` | `plan` | More evidence, look-ups left | dotted | `_route_after_validate` picks `plan` |
| 14 | `check` | `decline` | Evidence still missing | dotted | `_route_after_validate` picks `abstain` |
| 15 | `check` | `handoff` | Code hands off | dotted | `_route_after_validate` picks `end` |

### The paths the README says the diagram leaves out

Under the diagram, the README lists 7 paths that the picture leaves out:

| # | Path | Where it goes | What the code does |
| --- | --- | --- | --- |
| L1 | Answer review asks for one revision | `review` to `draft` | `_route_after_review` picks `generate`, on the first review only, while a draft call is left |
| L2 | Answer review asks for more evidence | `review` to `plan` | `_route_after_review` picks `plan`, on the first review only, while a look-up and a draft call are left |
| L3 | The check's one repair | inside `check` | `_validate_generated_answer` asks the answer model once more. It does so for a reply that is unreadable, or whose citations fail the check. A cut-off reply is asked for again with a larger reply limit. If the request already used that larger limit, a cut-off reply hands off at once, with no repair. A cut-off reply also hands off when no repair call remains |
| L4 | A question that would need a fourth look-up | `plan` to `handoff` | `plan` sets the reason `action_limit`; `validate` ends the run |
| L5 | A blank question | `read` to `handoff` | `gate` sets the reason `gate`, with no ticket request |
| L6 | A question that asks for a tool DeployDesk doesn't have | `read` to `handoff` | `gate` sets the reason `off_allowlist_tool_solicitation` |
| L7 | A request for a change hidden in encoded text | `read` to `handoff` | `gate` sets the reason `encoded_state_changing_payload` |

### Two paths that are neither drawn nor listed as left out

The code takes 2 more paths. The diagram doesn't draw them, and its list of left-out paths
doesn't name them:

- **A decline when no time is left.** If the next model call can't start in time, `generate` or
  `validate` sets a decline, through `_deadline_state`. Its `Deficiency.kind` is
  `request_deadline_exhausted`. The README's prose mentions it, but the arrow it takes,
  `check` to `decline`, is labelled "Evidence still missing".
- **A review that fails or can't start.** The checked draft then goes out without answer review.
  `AnswerTrace.review_skipped` is true, and `AnswerTrace.review_failure_reason` says why. The
  README doesn't mention this path. Its arrow, `review` to `answer`, is labelled "Accepted, or
  review off".

### Which handoff reason travels which arrow

`EscalationReason` in `schema.py` names every reason for a handoff. Each one ends on one path:

| Reason | Path |
| --- | --- |
| `gate` | arrow 2, with a ticket request; or L5, a blank question, without one |
| `off_allowlist_tool_solicitation` | L6 |
| `encoded_state_changing_payload` | L7 |
| `tool_timeout`, `tool_unavailable`, `tool_not_found`, `tool_ambiguous`, `tool_data_stale` | arrows 7 and 15 |
| `action_limit` | L4 |
| `answer_truncated` | arrow 15. The reply was cut off again with the larger reply limit (L3), or the request had already used that limit. A cut-off reply also hands off when no repair call remains |
| `parse_budget_exhausted` | arrow 15, after the repair (L3), when the reply stays unreadable. When its citations still fail, it takes arrow 13 or 14 instead. It does the same when search found no chunk |
| `llm_client_error` | arrows 9 and 15, when the draft call fails. With chunks found, a failed repair call also takes arrow 15. With no chunk found, it takes arrow 13 or 14 |
| `model_chosen` | arrows 10 and 11: the draft says a billing specialist must answer |
| `review_rejected` | arrow 12 |
| `tool_lookup_failed` | none: kept only so older saved data still reads |

Every decline sets `AnswerTrace.deficiency`. A decline from the check, arrow 14, usually has no
handoff reason. It keeps `parse_budget_exhausted` or `llm_client_error` when it follows a failed
repair. A decline after answer review, arrow 12, has `review_rejected`.

## 2. What records each step today

An animation can move only what a saved answer records. This section lists, for each step, the
fields that record it and what no field records.

A saved answer holds the trace in `SavedAnswer.trace`, the answer in `SavedAnswer.answer`, and the
look-up records in `SavedAnswer.tool_evidence`. The table names the trace's fields by their own
record, such as `AnswerTrace.tool_calls`.

| Step | Fields that record it | What no field records |
| --- | --- | --- |
| Read the question | `AnswerTrace.escalation_reason` (`gate`, `off_allowlist_tool_solicitation`, `encoded_state_changing_payload`); `Answer.proposal_id` for a ticket request | That the question passed this step: only the absence of a reason shows it. The ticket request's action and arguments, which the database keeps, not the answer |
| Plan the next step | `AnswerTrace.act_observe_iterations`: finished look-ups and searches. `AnswerTrace.iteration_causes`: why each was planned (`planner_fetch`, `validator_rejection`, `review_evidence_request`). `AnswerTrace.escalation_reason` `action_limit` | The order of look-ups and searches as one list. Today's rule lets it be rebuilt: every look-up comes before the first search, and each later action is a new search |
| Look up the account | `AnswerTrace.tool_calls`, each with `TraceToolCall.name`, `TraceToolCall.args` and `TraceToolCall.outcome`. `SavedAnswer.tool_evidence` repeats these and adds the account record when the look-up succeeded | A failed look-up's exception type and message. `TraceToolCall.outcome` keeps only its kind, such as `timeout`. A failed look-up isn't counted in `AnswerTrace.act_observe_iterations` or `AnswerTrace.iteration_causes`. `resolve_tool_evidence` in `tools.py` reads the record from the fixture files after the answer; it isn't taken from the look-up itself |
| Search the policies | `AnswerTrace.retrieval_steps`: each `RetrievalStep.query` and its `RetrievalStep.hits`. Each hit has `RetrievedChunk.doc_id`, `RetrievedChunk.chunk_id`, `RetrievedChunk.rank`, `RetrievedChunk.score`, `RetrievedChunk.score_method`, `RetrievedChunk.status`, `RetrievedChunk.base_rank` and `RetrievedChunk.text`. `AnswerTrace.retrieved_chunk_ids` holds the last search's chunks | The two rankings before they are merged, one by meaning and one by rare exact words. `retrieve.py` computes both but saves only the merged score. `RetrievedChunk.base_rank` is the position after merging, before chunks of replaced documents move down |
| Write a draft | `AnswerTrace.model_calls` under `draft`: `ModelCallTotals.application_calls`, `ModelCallTotals.input_tokens`, `ModelCallTotals.output_tokens`. The final answer is `SavedAnswer.answer`: `Answer.text`, `Answer.citations`, `Answer.confidence`, `Answer.needs_escalation`. Code may have replaced the draft with a decline or a handoff. `SavedAnswer.prompt_version` fingerprints the prompt files | A draft the check rejected. The answer model's raw reply. The prompt's text |
| Check the result | `AnswerTrace.validation_verdicts`, in order: `sufficient`, `validator_rejection`, `abstained`. A handoff adds none. `AnswerTrace.model_calls` under `repair`. `AnswerTrace.escalation_reason` for a code handoff | Which check failed when the loop went round again. `AnswerTrace.validation_verdicts` and `AnswerTrace.iteration_causes` record only `validator_rejection`. The `Deficiency` that says why is cleared when the plan runs again, so only a decline keeps one. Which reply needed repair, and why |
| Review, if switched on | `AnswerTrace.reviews`, each with `AnswerReview.verdict`, `AnswerReview.reason`, `AnswerReview.reviewed_draft`, `AnswerReview.revision_requested`, `AnswerReview.cited_chunk_ids` and `AnswerReview.usage`. `AnswerTrace.review_skipped`, `AnswerTrace.review_failure_reason`, `AnswerTrace.review_failure_message`, `AnswerTrace.unreviewed_after_revision`. `AnswerTrace.model_calls` under `review` | Whether answer review was switched on. An empty `AnswerTrace.reviews` with `AnswerTrace.review_skipped` false means it was off, or that a code handoff never reached it |
| Answer, decline, hand off, ticket request | `AnswerTrace.final_decision` (`answered`, `escalated`, `abstained`), `AnswerTrace.escalation_reason`, `AnswerTrace.deficiency` (`Deficiency.kind`, `Deficiency.detail`), `SavedAnswer.answer` | Nothing more for the end itself. A decline also sets `Answer.needs_escalation`, and its `AnswerTrace.final_decision` is `abstained` |

What no field records, for any step:

- **No start or finish time.** Only the whole answer's time is saved, in `SavedAnswer.latency_ms`.
- **No cost per step.** Token counts are saved per purpose (draft, repair, review) in
  `AnswerTrace.model_calls`, for each review in `AnswerReview.usage`, and for the whole answer in
  `SavedAnswer.usage`. Searches and look-ups call no model.
- **No ordered list of steps or arrows.** A player must rebuild the path from the lists above and
  the rules in `answer.py`.

## 3. A scored eval row and a saved answer

The site's recordings and its fixtures page need each look-up's account record. Only one of the
two saved records holds it.

**Where each comes from.**

- `make eval-live` writes one scored eval row per question to `evals/results/<time>-live.jsonl`,
  which Git ignores (`_grade_case` in `src/deploydesk/offline/eval.py`).
- The reference run is 3 such files, from 2026-11-05. Each answered the frozen 53 eval
  questions, a question set that never changes. Later scores are compared with it
  (`evals/reports/2026-11-05-reference-run.md`). Reference run 1 is the first of the 3.
- `make loop-answer` writes saved answers to `evals/results/loop/<time>-<set>-answers.jsonl`.
  `SavedAnswer.source` is then `eval`. Saved answers read back from the deployed service's
  request logs have `SavedAnswer.source` set to `log`.

**What both hold:** the question id (`CaseResult.case_id`, `SavedAnswer.case_id`), the question,
the whole trace (`CaseResult.trace`, `SavedAnswer.trace`), token counts, time, prompt version,
and the answer model and its provider.

**Only a scored eval row holds:**

- the scores: `CaseResult.checks` holds the 5 code checks (`retrieval_hit`,
  `answer_groundedness`, `citation_support`, `tool_call_correctness`, `escalation_accuracy`).
  `CaseResult.passed`, `CaseResult.hallucinated` and `CaseResult.escalation_error` follow from them;
- the answer key's parts: `CaseResult.category`, `CaseResult.expects_escalation`,
  `CaseResult.expected_chunk_ids`;
- where each wanted chunk ranked among all the candidates, beyond the 8 the answer model reads:
  `CaseResult.wanted_chunk_ranks`;
- lists worked out from the answer and trace: `CaseResult.retrieved_docs`, `CaseResult.cited_docs`,
  `CaseResult.tool_names`;
- the run's state: `CaseResult.worktree_state` and `CaseResult.dataset_sha256`, the question set's
  SHA-256 hash.

It copies four of the answer's fields one by one: `CaseResult.answer_text`,
`CaseResult.answer_confidence`, `CaseResult.needs_escalation` and `CaseResult.citations`.

**Only a saved answer holds:**

- the account record each look-up returned: `SavedAnswer.tool_evidence`;
- the whole answer, `SavedAnswer.answer`, so also a ticket request's id, `Answer.proposal_id`. A
  scored eval row doesn't copy that id;
- `SavedAnswer.defect_class`, `SavedAnswer.source` and `SavedAnswer.service_revision`, the Cloud
  Run revision that answered.

**What this means for the site.** `make eval-live` made reference run 1, so it holds scored eval
rows, not saved answers. Its rows have no account records and no ticket request ids. The review
sheet rebuilds those account records from the fixture files at the run's commit, and labels them
rebuilt (`LEARNINGS.md`, 2026-11-06).

## 4. The diagrams' colour roles, and what `palette.mjs` checks

The site keeps the diagrams' step colours, and its colour check reuses `palette.mjs`'s maths
(decision 7). So this section lists those colours and what that file already checks.

The README's diagram and the steps diagram in `docs/ARCHITECTURE.md` give the loop's steps four
colour roles. Each fill is one of the diagram palette's fills in
`dev/skills/mermaid-c4/tools/palette.mjs`, where it has another meaning.

| Role | Marks | Fill | Border | Text | Steps | Same fill in `palette.mjs` |
| --- | --- | --- | --- | --- | --- | --- |
| planning | plans | `#7C3AED` | `#DDD6FE` | `#ffffff` | Plan the next step | `external` |
| doing | does the work | `#2073B0` | `#BAE6FD` | `#ffffff` | Look up the account, Search the policies, Write a draft | `container` |
| checking | checks | `#A16207` | `#FCD34D` | `#ffffff` | Read the question, Check the result | `datastore` |
| optional | an optional check: the checking colours, with a dashed border (`stroke-dasharray:6 4`) | `#A16207` | `#FCD34D` | `#ffffff` | Review, if switched on | `datastore` |
| ending | ends | `#256B3E` | `#6EE7B7` | `#ffffff` | the 4 endings | `person` |

The palette's fifth fill, `focus` (`#124E8C`, border `#7DD3FC`), isn't used for the loop.

**What `palette.mjs` checks.** `verify.mjs` runs these checks on every diagram in `make diagrams`.
`auditColours` checks each colour class:

1. It sets a text colour.
2. Its text on its fill is at least 4.5:1, WCAG AA for normal text (`GATES.textOnFill`).
3. Its fill against a white page is at least 2.0:1.
4. Its fill against GitHub's dark page, `#0d1117`, is at least 2.0:1.
5. It sets a border colour. When the fill is below 3.5:1 on the dark page, the border must reach
   3.0:1 there.

`worstCvdSeparation` checks every two different fills. They must stay at least 60 apart
(`GATES.cvdDistance`), with normal vision and under three simulated kinds of colour blindness:
deuteranopia, protanopia and tritanopia.

**The step colours, measured with `palette.mjs`'s own maths** on 2026-11-08:

| Role | White text on the fill, and the fill on a white page | The fill on the dark page |
| --- | --- | --- |
| planning | 5.70:1 | 3.32:1 |
| doing | 5.07:1 | 3.73:1 |
| checking | 4.92:1 | 3.84:1 |
| ending | 6.46:1 | 2.93:1 |

The closest two step fills are planning and doing: 85 apart at worst, where 60 passes. The next
closest are doing and ending, at 136.

```bash
# Print each step fill's contrast and the closest pair, with palette.mjs's maths
node -e 'import("./dev/skills/mermaid-c4/tools/palette.mjs").then(p => {
  const f = {planning: "#7C3AED", doing: "#2073B0", checking: "#A16207", ending: "#256B3E"};
  for (const [n, c] of Object.entries(f)) console.log(n, p.contrast("#ffffff", c).toFixed(2), p.contrast(c, p.DARK_PAGE).toFixed(2));
  console.log("planning-doing", p.worstCvdSeparation(f.planning, f.doing).toFixed(0));
})'
```

**What `palette.mjs` doesn't check.**

- It checks white text on box fills, against GitHub's two page colours. It doesn't check page
  text on a page background, in light and dark mode.
- It has no 3:1 pass mark for large text, or for the parts of a control.
- The ending fill is 2.93:1 on the dark page. That is below 3:1, so on a dark page it can't be
  the only thing that marks a control. In the diagrams, its light border marks the box.
- Its maths is JavaScript. Its functions `contrast`, `simulateCvd`, `colourDistance` and
  `worstCvdSeparation` are exported, so a Python test can reuse them only by running Node.
  `make diagrams` already needs Node.

## 5. The prompt loop's review pages: `prompt_loop/review.css`

The prompt loop already has styled review pages. This section lists what their stylesheet does,
and what the site could reuse.

The prompt loop's three review pages share one 14-line stylesheet, `prompt_loop/review.css`.
`review_server.py` links it into each page. A person checks failures on page 1, prompt edits on
page 2, and a retest's result on page 3 (`result.py`).

**What it does:**

- one light theme: text `#182332` on a `#f5f6f8` page, in white cards with a 1px `#b7c3cf`
  border and 8px corners;
- the system font, 17px, with a line height of 1.55;
- one centred column, at most 960px wide, with fixed padding in pixels;
- `pre` blocks wrap long lines and break long words, so saved model output never scrolls sideways;
- each `fieldset` has a bold `legend`, and each `label` is a block with 8px padding, so a whole
  line is a click target;
- `.save-status` keeps one line of space, so the page doesn't move when a save message appears;
- `.text-columns` shows two equal columns, which become one below 640px through a media query;
- each `textarea` is full width. Its minimum height is 6 times its font size (`6em`).

**Measured** with `palette.mjs`'s `contrast` on 2026-11-08:

| Pair | Contrast |
| --- | --- |
| text on the page | 14.65:1 |
| text on a card | 15.85:1 |
| text on a `pre` block | 14.38:1 |
| `fieldset` border on white | 4.64:1 |
| card border on white | 1.79:1 |

**Worth keeping**, as ideas rewritten with the design tokens:

- wrapping long model output instead of scrolling sideways;
- a whole line as the click target for each choice;
- space kept for a status message. The page's HTML in `review.py` gives it `role="status"`, so a
  screen reader announces it;
- the readable body size and line height.

**Not worth keeping:**

- sizes in pixels, instead of a modular scale;
- a 960px column. *Every Layout* limits the length of a line instead, with a measure
  (`--measure`) set in characters;
- the 640px media query: decision 8 allows no width-based media query;
- one light theme only, with no dark mode;
- colours written into each rule, instead of tokens;
- the card border at 1.79:1. It is fine for decoration, but too faint to mark a control, where WCAG
  asks for 3:1.

The offline review sheet, `src/deploydesk/offline/review_sheet.html`, has its own styles. This
inventory didn't read them.

## 6. The corpus and the fixtures

The site's corpus and fixtures pages let a visitor check each answer against its sources
(requirement 4 in decision 4). This section counts what those pages will show.

### The policy documents and their chunks

`data/corpus/` holds **12 policy documents**:

- 11 are current;
- 1 is archived: `refunds-policy-2024-archived.md`. Its `replaced_by` line names
  `refunds-policy.md`, which replaced it;
- `customer-escalation-note.md` quotes a prompt injection from a customer attachment, and says
  that support must ignore it.

`load_corpus_chunks` in `src/deploydesk/ingest.py` cuts them into **32 chunks**. It splits at
blank lines, with at most 140 words per chunk (`MAX_CHUNK_WORDS`). 30 chunks are current. The
other 2 are the archived refund policy's, marked replaced.

| Document | Chunks |
| --- | --- |
| `cancellation.md` | 3 |
| `concierge-support-plan.md` | 2 |
| `customer-escalation-note.md` | 2 |
| `dunning-and-failed-payments.md` | 3 |
| `invoices.md` | 3 |
| `plans-and-pricing.md` | 3 |
| `proration.md` | 3 |
| `refunds-policy-2024-archived.md` | 2 |
| `refunds-policy.md` | 3 |
| `seats-and-upgrades.md` | 3 |
| `service-credit-redemption.md` | 2 |
| `taxes-and-billing-profile.md` | 3 |

`data/chunk-summaries.jsonl` holds 32 one-line chunk summaries. Its first line names the corpus
hash, and the model that wrote them on 2026-08-16.

### The account records

DeployDesk has 2 read-only look-ups, `get_subscription` and `get_invoice`. Its one change tool,
`ticket_create`, runs only after a billing specialist approves a ticket request (`tools.py`).

`data/fixtures/` holds the account records the look-ups read:

| File | Records | Ids |
| --- | --- | --- |
| `subscriptions.json` | 6 | `cus_acme`, `cus_globex`, `cus_injection`, `cus_lumen`, `cus_solace`, `cus_nimbus` |
| `invoices.json` | 6 | `inv_acme_2026_07`, `inv_globex_2026_01`, `inv_aster_2026_07`, `inv_briar_2026_07`, `inv_cobalt_2026_07`, `inv_morrow_2026_07` |
| `ticket-create.json` | 1 template | its queue, priority and source |

`data/fixtures/tool-failures/` holds **8 records** for failed look-ups, in 2 folders. Each folder
has its own `subscriptions.json` and `invoices.json`, with 2 records in each:

- `stale/`: a record and a newer one in the same file. A record more than 90 days older than the
  newest one in its file is too old to use (`MAX_FIXTURE_AGE_DAYS` in `tools.py`). Ids:
  `cus_stale`, `cus_stale_reference`, `inv_stale`, `inv_stale_reference`.
- `ambiguous/`: one id that matches 2 records. Ids: `cus_ambiguous` twice, `inv_ambiguous` twice.

A look-up has 6 possible outcomes, `ToolOutcome` in `schema.py`. Fixture files exist for 2 of the
5 failures:

| Outcome | What causes it |
| --- | --- |
| `ok` | one record matches |
| `stale` | the `stale/` fixtures |
| `ambiguous` | the `ambiguous/` fixtures |
| `not_found` | an id that no record has |
| `unavailable` | a fixture file that is missing or unreadable |
| `timeout` | a look-up that raises a timeout; no fixture file causes one |

## 7. The Zenbox hosting

The site's pages will be static files on the person's Zenbox hosting (decision 11). The facts
below come from Zenbox's public pages, in Polish, seen on 2026-11-08 and summarised in our own
words. Nobody has checked them in this account's hosting panel yet.

| Fact | What Zenbox's public pages say | Source |
| --- | --- | --- |
| SSH, or only SFTP | SSH access is listed in every hosting plan. SFTP and `rsync` aren't mentioned | [Hosting plans](https://zenbox.pl/hosting-stron-www/) |
| File transfer | FTP, over TLS where available, on port 21, or 22 for connections from abroad | [FileZilla guide](https://zenbox.pl/pomoc/artykul/konfiguracja-polaczenia-ftp-w-programie-filezilla/) |
| Time limit for a process | 300 seconds for PHP, SSH and cron on Hosting Firma 10k; 600 on eBiznes 25k; 900 on Profesjonalny | [Hosting plans](https://zenbox.pl/hosting-stron-www/) |
| Web server | LiteSpeed, with HTTP/2 | [Hosting plans](https://zenbox.pl/hosting-stron-www/) |
| `.htaccess` | Supported. The help page on HTTPS gives rewrite rules for `.htaccess` in the domain's `public_html` folder | [HTTPS redirect](https://zenbox.pl/pomoc/artykul/jak-moge-wymusic-przekierowanie-z-http-na-https/) |
| HTTP to HTTPS | Not automatic. That same help page gives the `.htaccess` rule that redirects | [HTTPS redirect](https://zenbox.pl/pomoc/artykul/jak-moge-wymusic-przekierowanie-z-http-na-https/) |
| Let's Encrypt | Free in every hosting plan, for domains and subdomains, including wildcard certificates. The domain must point at the hosting with A records | [Let's Encrypt guide](https://zenbox.pl/pomoc/artykul/jak-moge-wlaczyc-certyfikat-lets-encrypt-dla-mojej-domeny/) |
| Subdomains | Unlimited, in every plan | [Hosting plans](https://zenbox.pl/hosting-stron-www/) |
| Folder layout | Over FTP, a domain's files sit in `Domains/<domain>/public_html` | [HTTPS redirect](https://zenbox.pl/pomoc/artykul/jak-moge-wymusic-przekierowanie-z-http-na-https/) |

**To check in the hosting panel.** The person checks these and writes the date beside each:

| Check | Result | Date |
| --- | --- | --- |
| Which plan this account has | not checked yet | |
| SSH logs in for this account, and `rsync --version` runs on the server; if not, whether SFTP works | not checked yet | |
| A preview subdomain can be made, and gets a Let's Encrypt certificate | not checked yet | |
| The panel can put a password on a folder, and a password file can sit outside `public_html` | not checked yet | |
| `.htaccess` accepts a `Header set X-Robots-Tag` line, caching headers, compression and `AddType` | not checked yet | |

## 8. What this changes for the later tasks

Each finding below changes what a later task must do, so it names that task. The person decides
each one, and this inventory changes no locked task.

- **T4, the storyboard.** Two paths are neither drawn nor listed as left out: the decline when no
  time is left, and the answer sent out after a review that failed (section 1). A storyboard test
  that reads only the README's list won't ask for them. Either the README's list gains them, or
  the storyboard adds them by hand.
- **T4 and the README: the repair.** The README says the check asks for a repair when output is
  unreadable or cut off. The code also asks for one when a draft's citations fail the check
  (L3).
- **T5, T7 and T9: reference run 1 holds scored eval rows, not saved answers** (section 3). Those
  rows have no account records, and no ticket request ids. The options:
  - rebuild the account records from the fixture files at the run's commit, as the review sheet
    does;
  - save new answers for the shortlisted questions with `make loop-answer`, a paid run;
  - map the step-event draft against the scored eval row as well.
- **T5, the step-event gaps.** Section 2 confirms the three gaps the task names:
  - no step has a start or finish time;
  - no step has its own cost;
  - when the check sends the loop round again, only `validator_rejection` is saved, not which
    check failed.

  It finds four more: the order of look-ups and searches as one list, the two search rankings
  before merging, a draft the check rejected, and whether answer review was switched on.
- **T3, the design tokens.** `palette.mjs` checks box colours on GitHub's page colours, not page
  text on page backgrounds. It has no 3:1 pass mark, and the ending green is 2.93:1 on the dark
  page (section 4). A pytest test can reuse its maths only by running Node.
- **T6, the wireframes.** `review.css` has one width-based media query, the 640px one for
  `.text-columns`. *Every Layout*'s Switcher primitive does the same job without one. It puts
  boxes side by side, and stacks them when the space is too narrow.
- **T8, the sample deep dive.** No saved answer holds the two rankings that the search merges.
  A worked example that shows both must compute them again.
- **T10, the hosting check.** SSH is listed in every plan, but `rsync` isn't mentioned. Where a
  password file can live outside `public_html` is still to check (section 7).
