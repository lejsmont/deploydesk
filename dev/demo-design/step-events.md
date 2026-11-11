# The step events: a first draft

The demo site's animation shows DeployDesk answering a question one step at a time. To do that,
the player needs to know which step ran, in what order, and what each step found. **Step events**
are the messages that carry this. One format serves both of the site's modes: recorded mode
replays the events of a run that already happened, and live mode receives them while DeployDesk
answers. So one player can show both.

DeployDesk doesn't send these events yet; Ring 10 adds them. It does so without changing any
answer: the events only report what DeployDesk already does. This draft defines the events, and
maps each of their fields to what DeployDesk saves today. Where nothing saved holds a value, the
draft marks a **gap**, and the last section says what Ring 10 must add for each one.

The draft itself is data, in `dev/demo-design/step-events.toml`. This page explains it.

## The three events

- **A step started.** The player shows the step as running.
- **A step finished.** The player marks the step done, and shows what the step found or decided
  in the step panel beside the loop.
- **An arrow taken.** The player shows the arrow as current, with a tag that names what travels
  along it, such as the chunks a search found.

Every event says which question it belongs to, its place in the run, and when it happened. A
finished step also says how many tokens its model calls used. The steps and arrows are the ones in
the storyboard, `dev/demo-design/storyboard.toml`, and they keep its ids.

### An example

The question on the direction pages asks which feature of customer `cus_acme`'s plan
provides service-level agreement tracking. Its first events would be:

| Place | Event | Step or arrow | What it carries |
| --- | --- | --- | --- |
| 1 | a step started | Read the question | |
| 2 | a step finished | Read the question | nothing stopped the question |
| 3 | an arrow taken | `read-plan` | the question |
| 4 | a step started | Plan the next step | |
| 5 | a step finished | Plan the next step | the account must be read first |
| 6 | an arrow taken | `plan-account` | the customer id `cus_acme` |
| 7 | a step started | Look up the account | |
| 8 | a step finished | Look up the account | the subscription record: plan Growth |

## Where each value comes from

Each field in the draft says where its value comes from today, in one or more of three ways.

- **Saved.** A field of a saved answer holds it. The draft names that field by its path through
  `SavedAnswer`, the model in `src/deploydesk/schema.py` that describes a saved answer. For
  example, `trace.retrieval_steps.hits.chunk_id` is the id of each chunk that each search found.
- **Rebuilt.** No field holds it, but code can work it out from fields that are saved. The order
  of the steps is the main example: the saved answer keeps a list of look-ups and a list of
  searches, and today's routing rules say which came first.
- **A gap.** Nothing saved holds it. The draft names the gap, and a section below says what Ring
  10 must add.

A value can be rebuilt and a gap at once. A recording can rebuild the order of the steps after the
question has been answered. Live mode can't: it needs each event as it happens.

## Saved answers and scored eval rows

DeployDesk saves a question's run in two kinds of record, and the draft maps against the first.

- A **saved answer** is the prompt loop's record. `make loop-answer` writes it, as `SavedAnswer`.
  It keeps the record that each account look-up returned, in `tool_evidence`, and the id of a
  ticket request, in `answer.proposal_id`.
- A **scored eval row** is what `make eval-live` writes, as `CaseResult`. It keeps the same trace
  of the run. It copies four of the answer's fields under other names, such as `answer_text` for
  `answer.text`. It has no `tool_evidence` and no `answer.proposal_id`.

Reference run 1, which the prototypes and the question shortlist read, holds scored eval rows. So it has neither
the account records nor the ticket request ids. In the draft, `eval_row_lacks` marks each field
that needs one of them. The inventory, `dev/demo-design/inventory.md` section 8, lists the ways
round this, and the prototype task and the question shortlist choose one.

## The gaps, and what Ring 10 must add

The task named three possible gaps to confirm or rule out. All three are real:

- [`step-times`](#step-times): no step has a start or finish time;
- [`step-cost`](#step-cost): no step has its own cost;
- [`loop-again-rule`](#loop-again-rule): when the check sends the loop round again, nothing says
  which check failed.

Seven more come from the inventory's table of what each step records, in section 2. Ring 10 adds
each one parity first: it records the value, and every answer stays the same.

### `step-times`

Only the whole answer's time is saved, in `latency_ms`. No step, arrow or model call has a time of
its own. Without times, a recording can only space the steps evenly, so a 2-second draft looks no
longer than a search that takes milliseconds.

**Ring 10 adds:** the time of each event, in milliseconds after DeployDesk received the question.

### `step-cost`

Token counts are saved for each kind of model call in total: all drafts together, all repairs
together and all reviews together. Each answer review also keeps its own count. When a question
drafts twice, nothing says which draft used which tokens. Look-ups, searches and the code's checks
call no model, so they cost nothing.

**Ring 10 adds:** the input and output tokens of each model call, on the finished event of the
step that made it.

### `loop-again-rule`

When the check sends the loop back to planning, the saved answer records only that the check
rejected the draft. It doesn't say which check failed: an empty search, or a draft that cites no
chunk. The reason is saved while the loop runs, but cleared when planning runs again, so only a
decline keeps one.

**Ring 10 adds:** which check failed, on the check's finished event and on the arrow back to
planning.

### `event-order`

No list of the steps and arrows in the order they ran is saved. Today a recording can rebuild the
order from the saved lists and today's routing rules. That rebuild breaks if the rules change, and
live mode can't wait for the whole answer.

**Ring 10 adds:** each event sent as it happens, with its place in the run.

### `two-rankings`

A search ranks the chunks twice, once by meaning and once by rare exact words, and merges the two
rankings into one. Only the merged ranking is saved. The search's deep dive explains the merge, so
its example needs both rankings.

**Ring 10 adds:** each chunk's place in each of the two rankings, beside its merged place.

### `rejected-drafts`

Only the final answer is saved. A draft that the check rejected, or that answer review sent back
for a revision, is lost. Code may also have replaced the final draft with a decline or a handoff.

**Ring 10 adds:** each draft the check reads, with the check's verdict on it.

### `repair-reason`

The saved answer counts the repair calls, but doesn't say which reply needed repair, or why: it
was unreadable, cut off, or cited a chunk that DeployDesk didn't find.

**Ring 10 adds:** the reason for each repair, on the check's finished event.

### `review-on`

Nothing saved says whether answer review was switched on. An empty list of reviews means it was
off, or that a code handoff ended the question before answer review.

**Ring 10 adds:** whether answer review was on for this question, on the review step's finished
event.

### `look-up-record`

A saved answer's account record isn't the one the look-up returned. After the answer, code reads
the record again from the account files, `resolve_tool_evidence` in `src/deploydesk/tools.py`. In
live mode the record must come from the look-up itself.

**Ring 10 adds:** the record each look-up returned, on its finished event.

### `ticket-request-content`

A saved answer keeps only the ticket request's id. What the request asks for, its action and its
details, is kept in the database with the request, not with the answer.

**Ring 10 adds:** the ticket request's action and details, on the first step's finished event.
