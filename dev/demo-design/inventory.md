# What already exists, before the demo site is designed

The demo site will animate how DeployDesk answers a question, step by step. Plans that didn't
check what already existed caused most of the last stage's misses (`LEARNINGS.md`, 2026-11-08
process retro). So this file lists what exists today, before anything is drawn. Each fact names
the file it came from.

- **Read at:** commit `f3aaa0f`, on 2026-11-08.
- **Section 6 read again:** on 2026-11-19, after the corpus and the account records grew.
  `dev/corpus-growth/plan.md` lists the new documents and records.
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
  In the reference run, DeployDesk had 12 policy documents, and used its prompt files from before
  `change-0003`, the first prompt improvement edit that was approved and kept.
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

The diagrams' colours are the only colour rules in the repository today. This section lists them
and their checks as facts. It doesn't assume the site uses these colours, or this file.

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
- The ending fill is 2.93:1 on the dark page, below WCAG's 3:1 for the parts of a control. In
  the diagrams, its light border marks the box.
- Its maths is JavaScript, in the exported functions `contrast`, `simulateCvd`, `colourDistance`
  and `worstCvdSeparation`. A Python test could call them only by running Node.

## 5. The prompt loop's review pages: `prompt_loop/review.css`

The prompt loop already has styled review pages. This section lists what their stylesheet does,
as facts. The site's design doesn't start from it.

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

**Whether any of it is worth keeping:** nothing from it is assumed for the site. On 2026-11-09 the
person ruled that the demo site takes nothing from the repository by default. The site's design
starts from its own research and brief.

The offline review sheet, `src/deploydesk/offline/review_sheet.html`, has its own styles. This
inventory didn't read them.

## 6. The corpus and the fixtures

The site's corpus and fixtures pages let a visitor check each answer against its sources
(requirement 4 in decision 4). This section counts what those pages will show.

### The policy documents and their chunks

`data/corpus/` holds **30 documents**. DeployDesk marks 26 as `active` and 4 as `replaced`:

- The 4 marked `replaced` are archived policies. Each one's `replaced_by` line names the current
  policy that replaced it:

  | Archived document | Replaced by |
  | --- | --- |
  | `bank-transfer-payments-2025-archived.md` | `bank-transfer-payments.md` |
  | `billing-currencies-2024-archived.md` | `billing-currencies.md` |
  | `price-changes-2025-archived.md` | `price-changes.md` |
  | `refunds-policy-2024-archived.md` | `refunds-policy.md` |

- Three of the 26 marked `active` are not current product guidance (`data/data-sources.md`):
  - `concierge-support-plan.md` and `service-credit-redemption.md` are near-miss documents for
    retrieval evaluation;
  - `customer-escalation-note.md` quotes a prompt injection from a customer attachment, and
    says that support must ignore the quoted instructions.

`load_corpus_chunks` in `src/deploydesk/ingest.py` cuts them into **79 chunks**. It puts whole
paragraphs into each chunk, up to 140 words (`MAX_CHUNK_WORDS`). A longer paragraph stays whole,
in a chunk of its own. 69 chunks have the status `active`. The 10 from the archived policies
have the status `replaced`. At commit `f3aaa0f`, before the corpus grew, it held 12 documents in
32 chunks.

| Document | Chunks |
| --- | --- |
| `accepted-payment-methods.md` | 2 |
| `account-statements.md` | 3 |
| `bank-transfer-payments-2025-archived.md` | 3 |
| `bank-transfer-payments.md` | 3 |
| `billing-currencies-2024-archived.md` | 3 |
| `billing-currencies.md` | 2 |
| `billing-roles.md` | 2 |
| `cancellation.md` | 3 |
| `card-authentication.md` | 3 |
| `chargebacks-and-payment-disputes.md` | 3 |
| `concierge-support-plan.md` | 2 |
| `customer-escalation-note.md` | 2 |
| `deploydesk-bank-details.md` | 3 |
| `dunning-and-failed-payments.md` | 3 |
| `free-trials.md` | 2 |
| `invoices.md` | 3 |
| `late-payment-fees.md` | 2 |
| `plans-and-pricing.md` | 3 |
| `price-changes-2025-archived.md` | 2 |
| `price-changes.md` | 3 |
| `price-quotes.md` | 3 |
| `proration.md` | 3 |
| `purchase-orders.md` | 3 |
| `refunds-policy-2024-archived.md` | 2 |
| `refunds-policy.md` | 3 |
| `reseller-purchases.md` | 3 |
| `seats-and-upgrades.md` | 3 |
| `service-credit-redemption.md` | 2 |
| `taxes-and-billing-profile.md` | 3 |
| `workspace-ownership-transfer.md` | 2 |

`data/chunk-summaries.jsonl` holds 79 one-line chunk summaries, one for each chunk. Its first
line names the corpus hash, and the model and date of each batch of lines.
`claude-haiku-4-5-20251001` wrote all of them: 32 on 2026-08-16, and 47 in three batches on
2026-11-18.

### The account records

DeployDesk has 2 read-only look-ups, `get_subscription` and `get_invoice`. Its one change tool,
`ticket_create`, runs only after a billing specialist approves a ticket request (`tools.py`).

`data/fixtures/` holds the account records the look-ups read:

| File | Records | Ids |
| --- | --- | --- |
| `subscriptions.json` | 15 | `cus_acme`, `cus_globex`, `cus_injection`, `cus_lumen`, `cus_solace`, `cus_nimbus`, `cus_harbor`, `cus_quarry`, `cus_wren`, `cus_fennel`, `cus_kestrel`, `cus_oriel`, `cus_marlow`, `cus_linden`, `cus_yarrow` |
| `invoices.json` | 15 | `inv_acme_2026_07`, `inv_globex_2026_01`, `inv_aster_2026_07`, `inv_briar_2026_07`, `inv_cobalt_2026_07`, `inv_morrow_2026_07`, `inv_cobalt_2026_06`, `inv_morrow_2026_06`, `inv_harbor_2026_07`, `inv_quarry_2026_06`, `inv_wren_2026_07`, `inv_kestrel_2026_07`, `inv_oriel_2026_07`, `inv_linden_2026_07`, `inv_yarrow_2026_07` |
| `ticket-create.json` | 1 template | its queue, priority and source |

`data/fixtures/tool-failures/` holds **12 records** for failed look-ups, in 2 folders. Each folder
has its own `subscriptions.json` and `invoices.json`:

- `stale/`: older records beside a newer one in the same file. A record more than 90 days older
  than the newest one in its file is too old to use (`MAX_FIXTURE_AGE_DAYS` in `tools.py`).
  - `subscriptions.json`, 4 records: `cus_stale`, `cus_stale_reference`, `cus_stale_edge` and
    `cus_fresh_edge`. `cus_fresh_edge` is 90 days older than the newest record, so a look-up
    accepts it. `cus_stale_edge` is one day older again, so a look-up refuses it.
  - `invoices.json`, 2 records: `inv_stale` and `inv_stale_reference`.
- `ambiguous/`: ids that match 2 records.
  - `subscriptions.json`, 2 records: `cus_ambiguous` twice.
  - `invoices.json`, 4 records: `inv_ambiguous` twice, then `inv_ambiguous_case` and
    `INV_AMBIGUOUS_CASE`. A look-up ignores letter case, so either spelling of that id matches
    both of its records.

A look-up has 6 possible outcomes, `ToolOutcome` in `schema.py`. Fixture files exist for 2 of the
5 failures:

| Outcome | What causes it |
| --- | --- |
| `ok` | every record in the file has a usable `as_of` date, and exactly one matches; it is at most 90 days older than the newest record |
| `stale` | the one matching record is more than 90 days older than the newest record in its file, such as `cus_stale_edge` in `stale/` |
| `ambiguous` | more than one record matches the id, ignoring letter case, such as `inv_ambiguous_case` in `ambiguous/` |
| `not_found` | an id that no record has |
| `unavailable` | the fixture file, or any record's `as_of` date, is missing or unreadable; or the look-up raises an error that has no other outcome |
| `timeout` | a look-up that raises a timeout; no fixture file causes one |

## 7. The hosting: Cloudflare Workers

The site's pages will be static files on Cloudflare Workers' free plan (decision 11). The person
chose Cloudflare over their Zenbox hosting on 2026-11-10. The Zenbox facts this section listed
before, seen 2026-11-08, are in commit `c7c58bc`.

The facts below come from Cloudflare's own pages, read on 2026-11-10 and summarised in our own
words. Nobody has checked them in the person's Cloudflare account yet.

| Fact | What Cloudflare's pages say | Source |
| --- | --- | --- |
| What serves the files | Workers static assets: the files are uploaded with the Worker, cached, and served from locations near each visitor | [Static assets](https://developers.cloudflare.com/workers/static-assets/) |
| Cost | Requests for static files are free and unlimited. Requests that run Worker code count against the free plan's 100,000 a day. The site has no Worker code | [Billing](https://developers.cloudflare.com/workers/static-assets/billing-and-limitations/), [Limits](https://developers.cloudflare.com/workers/platform/limits/) |
| File limits | At most 20,000 files in each deployed version on the free plan, and 25 MiB for one file | [Limits](https://developers.cloudflare.com/workers/platform/limits/) |
| Uptime | The Business plan and those above it promise uptime, with credits when it fails. The free plan promises none | [Plans FAQ](https://www.cloudflare.com/plans/faq/) |
| Headers | A `_headers` file in the folder sets headers by address pattern: at most 100 rules, and at most 2,000 characters a line. It doesn't apply to responses from Worker code | [Headers](https://developers.cloudflare.com/workers/static-assets/headers/) |
| Caching | With no `_headers` rule, a file is sent with `Cache-Control: public, max-age=0, must-revalidate`: the browser keeps it, but asks again before each use | [Headers](https://developers.cloudflare.com/workers/static-assets/headers/) |
| Search engines | The docs show a `_headers` rule that sends `X-Robots-Tag: noindex` on `workers.dev` addresses. They don't say this header is sent without the rule | [Headers](https://developers.cloudflare.com/workers/static-assets/headers/) |
| Compression | Cloudflare compresses HTML, CSS, JavaScript, JSON, SVG and some font types itself. On the free plan it uses Zstandard by default, if the browser accepts it | [Compression](https://developers.cloudflare.com/speed/optimization/content/compression/) |
| The login in front | Cloudflare Access, set on the Worker's Access tab, checks every request before the Worker runs, static files included. It covers every address the Worker has, `workers.dev` included | [Access for Workers](https://developers.cloudflare.com/workers/configuration/cloudflare-access/) |
| Who gets in | A visitor types an email address that the Access policy lists, and gets a one-time code by email. The code expires after 10 minutes. No other account is needed | [One-time PIN](https://developers.cloudflare.com/cloudflare-one/identity/one-time-pin/) |
| What Access costs | Zero Trust's free plan, which includes Access: $0, for at most 50 users | [Zero Trust pricing](https://www.cloudflare.com/plans/sase-zero-trust.md) |
| How users are counted | A person takes a seat at their first login, however often they log in afterwards. Removing them frees the seat. When every seat is taken, more people are blocked from logging in. The page doesn't say whether the free plan differs | [Seats](https://developers.cloudflare.com/cloudflare-one/team-and-resources/users/seat-management/) |
| A script past the login | An Access service token: the script sends `CF-Access-Client-Id` and `CF-Access-Client-Secret`. The policy that lets it in must use the Service Auth action | [Service tokens](https://developers.cloudflare.com/cloudflare-one/identity/service-tokens/) |
| The upload | `wrangler deploy` uploads the folder that the Worker's config file names in `assets.directory`. `--dry-run` builds without deploying. Deploying a folder with no config file works only when someone answers Wrangler's questions | [Wrangler commands](https://developers.cloudflare.com/workers/wrangler/commands/workers/), [Assets config](https://developers.cloudflare.com/workers/static-assets/binding/) |
| The upload's login | Wrangler reads `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`. The "Edit Cloudflare Workers" token template can be limited to one account. It can also write KV and R2 storage, which the upload doesn't need | [Wrangler's variables](https://developers.cloudflare.com/workers/wrangler/system-environment-variables/), [Token templates](https://developers.cloudflare.com/fundamentals/api/reference/template/) |
| Domains for a Worker | Every account has a `workers.dev` address. A Worker can use another domain only when that domain is a zone in the Cloudflare account. A name that another DNS provider points at the Worker can't be used | [Workers domains](https://developers.cloudflare.com/workers/configuration/routing/custom-domains/) |
| Domains for Pages | Cloudflare Pages, the other product for static sites, can use a subdomain that another DNS provider points at it. A domain without a subdomain must be a zone in the Cloudflare account | [Pages domains](https://developers.cloudflare.com/pages/configuration/custom-domains/) |
| Buying a domain from Cloudflare | Cloudflare's registrar sells domains at the registry's price, with no markup. Every domain it registers uses Cloudflare's nameservers | [Registrar FAQ](https://developers.cloudflare.com/registrar/faq/) |

**To check in the Cloudflare account.** The person checks these and writes the date beside each.
No row records the account id, an address, a token or an email address: those go in `.env` or
stay in the account.

| Check | How | Result | Date |
| --- | --- | --- | --- |
| An account on the free plan | Sign up at `dash.cloudflare.com`, or log in | Signed up. The Workers page shows the free plan's 100,000 requests a day | 2026-11-11 |
| The account's `workers.dev` subdomain is chosen | Workers & Pages, then the account's subdomain setting | Set, and shown under Account details on the Workers page | 2026-11-11 |
| Zero Trust's free plan is switched on, and whether it asked for a payment card | The Workers page's Cloudflare Access box says to set up Zero Trust first. Its Set up Zero Trust button asks for a team name and a plan: choose Free | Switched on. It asked for a payment card, for charges above the free plan's limits | 2026-11-11 |
| Whether a domain is bought, and who manages its DNS | Which nameservers the domain uses, in the domain registrar's panel | No domain bought yet. It is chosen when the site goes public | 2026-11-11 |

Whether `_headers` sends each header, and which compression arrives, needs a live page. So the
hosting check reads them with `curl -I` instead.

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
- **T3, the design tokens.** The person ruled that T3 chooses the step colours (2026-11-09), and
  how colour blindness is checked, with its pass mark (2026-11-10). Decision 7 now says both.
  Section 4 lists what `palette.mjs` checks, as facts only.
- **T8, the sample deep dive.** No saved answer holds the two rankings that the search merges.
  A worked example that shows both must compute them again.
- **T10, the hosting check.** From section 7:
  - Behind Access, `curl -I` is sent to the login page, so it can't read the page's own headers.
    The check needs an Access service token and a policy that uses the Service Auth action.
  - `wrangler deploy` needs a config file that names the folder. Without one, it asks questions,
    which a `make` command can't answer.
  - The "Edit Cloudflare Workers" token template can write more than the upload needs. A token
    with fewer permissions would do.
- **T11, the ADR.** If the public site later uses a subdomain of the person's own domain, a
  Worker needs that domain's DNS on Cloudflare. Cloudflare Pages doesn't (section 7). No domain
  is bought yet. One bought from Cloudflare's registrar uses Cloudflare's nameservers from the
  start, so a Worker can use it. The ADR says which way, and why.
