# The step events

The demo site's animation shows DeployDesk answering a question one step at a time. To do that,
the player needs to know which step ran, in what order, and what each step found. **Step events**
are the messages that carry this. One format serves both of the site's modes, so one player can show
both. Recorded mode replays the events of a run that already happened. Live mode receives them
while DeployDesk answers, through live mode's gateway.

DeployDesk sends the three events below while it answers, to a **listener**: a function the
caller passes to `answer_with_trace`, with the question's id. Without a listener, DeployDesk
builds no event. A listener gets copies, so only the time it takes can change an answer. The events name each step and arrow, in order,
with its time. A finished step also carries its model calls' tokens and anything the step found,
and some arrows carry what travels along them.

The format itself is data, in `dev/demo-design/step-events.toml`. This page explains it.

## The three events

- **A step started.** The player shows the step as running.
- **A step finished.** The player marks the step done, and shows what the step found or decided
  in the step panel beside the loop.
- **An arrow taken.** The player shows the arrow as current, with a tag that names what travels
  along it, such as the chunks a search found.

Every event says which question it belongs to, its place in the run, and when it happened, in
whole milliseconds after `answer_with_trace` started. A step's events also say which time the step
runs for this question. The steps and arrows are the ones in the storyboard,
`dev/demo-design/storyboard.toml`, and they keep its ids. A path that the README's diagram leaves
out has an arrow event of its own, named by its storyboard id.

### An example

The question on the direction pages asks which feature of customer `cus_acme`'s plan
provides service-level agreement tracking. Its first events are below, with what the player shows
for each. Some of it comes from the saved answer, not the event:

| Place | Event | Step or arrow | What the player shows |
| --- | --- | --- | --- |
| 1 | a step started | Read the question | |
| 2 | a step finished | Read the question | nothing stopped the question |
| 3 | an arrow taken | `read-plan` | the question |
| 4 | a step started | Plan the next step | |
| 5 | a step finished | Plan the next step | the account must be read first |
| 6 | an arrow taken | `plan-account` | the customer id `cus_acme` |
| 7 | a step started | Look up the account | |
| 8 | a step finished | Look up the account | the subscription record: plan Growth |

## What a finished step and an arrow carry

Every finished step carries `tokens`: the input and output tokens of each model call the step
made, in call order. Both are null when DeployDesk can't tell the call's usage. A step that
called no model sends an empty list.

It also carries `result`: what the step found, if anything. Each value comes from the question's
own run, never from a file read after the answer. The ticket step shows the request that Read
saved.

| Step | What `result` holds |
| --- | --- |
| Read the question; Hand off, with a ticket request | `ticket_request`: the action and details of the ticket request that the first step wrote |
| Look up the account | `look_up_record`: the record the look-up returned. After a failed look-up, `look_up_failure` says why instead |
| Search the policies | `search_rankings`: every candidate the search ranked, in final order |
| Write a draft | `draft`: the draft, or why there is no draft that can be read |
| Check the result | `checked_replies`: each reply the check read, in order, with its verdict |
| Review, if switched on | `review_on`: whether answer review was on for this question. The step also finishes, with `false`, when it was off |

**The search's candidates.** The search ranks four candidates for each chunk asked for: 32 for the
usual 8. Each one has its chunk id and document, and whether its document was replaced, and by
which one. It also has its place by meaning, its place by rare matching words, and its merged
place (`base_rank`). Its final place (`rank`) comes after replaced chunks move below their
replacements.
The first ones, as many as were asked for, are the chunks the answer model reads. A search
function other than `retrieve` sends null, because it returns only chunks.

**The draft.** A draft that can be read has its text, the chunks it cites, and `needs_handoff`:
whether it says a billing specialist must answer. It is `needs_escalation` in a saved answer.
Otherwise, the event says only why, and never sends the reply's own text:

- `unreadable`: the reply isn't a draft in the right format;
- `cut_off`: the reply ran out of room;
- `missing_citations`: the draft doesn't hand off, and cites no chunk;
- `no_time_left`: too little time was left for the call to the answer model;
- `model_call_failed`: the call to the answer model failed.

**The check's verdicts.** Each reply the check read has one of these:

- `repair`, with a `repair_reason`. Three reasons mean the same as above: `unreadable`, `cut_off` and
  `missing_citations`. Two are the check's own:
  - `unknown_citation`: a citation matches no chunk the search returned;
  - `account_fact_mismatch`: the draft states an account fact that no returned record holds. That
    draft can be read, so the event sends its text, as for any readable draft;
- `passed`;
- `rejected`: DeployDesk declines after this reply. Every decline also sets the handoff flag, so
  a `rejected` reply's `handoff_reason` names the decline's case:
  - `parse_budget_exhausted`: the reply still fails, and no repair is left. Its `repair_reason`
    says which check it failed;
  - `answer_truncated`: a reply was cut off, with no retry left to make it longer. Its
    `repair_reason` is `cut_off`;
  - `llm_client_error`: the repair call failed. Its `repair_reason` is the reason for that repair;
- `no_time_left`, with a `repair_reason`: too little time was left to start the repair call.

The check runs only on a reply from the answer model, so its list holds at least one. A question
declines before the check when every look-up failed, or the search found no chunks. It also
declines there when the draft call failed or didn't run.

**The arrows.** Five arrows carry a value:

- `account-plan`: `look_up_record`, the record the look-up returned, or `look_up_failure`, why it
  returned none;
- `draft-check`: `draft`, as the draft step sent it;
- `draft-decline`: `draft`, which says why there is no draft;
- `check-review`: `draft`, the draft that passed the check. After a repair, it's the repaired one;
- `check-repair`: `repair_reason`. The arrow goes out as the check tries to ask for the repair. If
  too little time is left for that call, the check's verdict on the reply is `no_time_left`.

## Where each value comes from

Each field says where its value comes from, in one or both of two ways.

- **Sent.** DeployDesk sends it with the event, as the question runs. In the format, a step's
  result or an arrow names it by its path through the event, such as
  `result.search_rankings.place_by_meaning`.
- **Saved.** A field of a saved answer holds it. The format names that field by its path through
  `SavedAnswer`, the model in `src/deploydesk/schema.py` that describes a saved answer. For
  example, `trace.retrieval_steps.hits.chunk_id` is the id of each chunk that a search handed to
  the answer model.

## Saved answers and scored eval rows

DeployDesk saves a question's run in two kinds of record, and the format maps against the first.

- A **saved answer** is the prompt loop's record. `make loop-answer` writes it, as `SavedAnswer`.
  It keeps the record that each account look-up returned, in `tool_evidence`, and the id of a
  ticket request, in `answer.proposal_id`.
- A **scored eval row** is what `make eval-live` writes, as `CaseResult`. It keeps the same trace
  of the run. It copies three of the answer's fields under other names, such as `answer_text` for
  `answer.text`. It has no `tool_evidence` and no `answer.proposal_id`.

Reference run 1, which the prototypes and the question shortlist read, holds scored eval rows. So it has neither
the account records nor the ticket request ids. In the format, `eval_row_lacks` marks each entry
whose saved paths need one of them. The inventory, `dev/demo-design/inventory.md` section 8, lists the ways
round this, and the prototype task and the question shortlist choose one.
