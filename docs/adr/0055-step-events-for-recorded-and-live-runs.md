# ADR-0055: DeployDesk sends step events, and one format serves recorded and live runs

- **Status:** Accepted
- **Date:** 2026-12-12
- **Builds on:** ADR-0052, which makes the demo site plain static files with two modes.

## Context

DeployDesk answers billing questions. Its demo site shows one question moving through the steps
that answer it. The site's **player** draws the steps, with an arrow to each step that can come next.
It lights each one in turn, and shows beside them what each step found. It has two modes:

- **recorded mode** replays a run that was saved earlier;
- **live mode**, which isn't built yet, will show a question while DeployDesk answers it.

A caller asks a question with the function `answer_with_trace`. The **answer graph**, the code
that runs the steps, then works through the question. The function returns the answer and its
**trace**: a record of what the run searched for, the **chunks** it found, its model calls and how
it ended. A chunk is a short piece of a policy document.

The obvious design is a page that reads the trace. Two things are against it:

- **The trace comes too late.** It is complete only when the question has ended, and live mode has
  to show each step as it happens.
- **The trace lacks what the player shows.** It holds no time for any step, and no order across all
  the steps. By default the search ranks up to 32 chunks, and the trace keeps only the first 8, which
  the **answer model** reads. The answer model is the language model that writes each draft.

DeployDesk has sent the events below since 2026-11-23. This record waited until the site that
replays them was open.

## Decision

While DeployDesk answers, it sends a **step event** each time a step starts, a step finishes, or
the question takes an arrow to another step. Recorded mode and live mode use the same events.

**Who receives them.** A caller may pass `answer_with_trace` a **listener**: the question's id, and
a function that DeployDesk calls with a copy of each event.

**What an event holds.**

- Every event: the question's id, its place in the run, and the milliseconds since the start.
- A step's events: the step, and which time it runs for this question.
- A finished step: what it found, and the **tokens** of each model call it made. Tokens are the pieces
  of text that a model reads and writes.
- An arrow: its name. Five arrows also carry a value, such as the draft.

**Names from the storyboard.** The **storyboard** is the design file that names the player's 11
steps and their arrows. An event uses those names, never the names of the graph's parts. One table,
in `step_events.py`, maps each part of the graph to a step or an arrow. So the code can change
shape, and the pages and old recordings still work.

**What a recording holds.** A **recording** is the file of one real run: its events, answer and
trace, and the account records it read. Its header names the commit, the versions of the prompts
and the policies, the models, their prices, the date and the machine.

- The first run that finishes is the recording, so the site doesn't show the best of several. A
  second run needs a reason, which a log keeps.
- Nobody edits a recording.

**What stays the same.** A listener gets only copies, so changing one doesn't change the answer. Only
the time that the listener takes can.

- On 53 test questions, with a stand-in for the answer model, the answer and the trace are equal with
  and without one:
  `tests/test_step_events.py::test_listener_preserves_answer_and_trace`.
- Without one, DeployDesk builds no event:
  `tests/test_step_events.py::test_no_listener_builds_no_event`.

**Edge cases:**

- A listener that raises an error: DeployDesk logs the error's type and goes on:
  `tests/test_step_events.py::test_listener_error_preserves_run_and_later_events`.
- A slow listener uses up the question's own time limit, so DeployDesk can decline for lack of time:
  `tests/test_step_events.py::test_listener_time_counts_toward_request_limit`.
- A part of the graph that the table leaves out fails a test:
  `tests/test_step_events.py::test_mapping_covers_the_compiled_graph_and_storyboard`.
- `make demo-record`, which saves a recording, first looks in it for API keys, paths from a machine and
  lines of DeployDesk's prompt files. A run with a match isn't saved:
  `tests/offline/test_demo_record.py::test_content_refusal_keeps_the_run_row_only`.

## Before and after

```mermaid
---
title: Before - what a page could show of a run
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: DeployDesk works through a question's steps. When the question has ended, it returns the answer and the trace. They are saved to a file. The page can show what the trace holds, with no step's time and no order across the steps.
  steps["DeployDesk works<br>through the steps"]
  out["Answer and trace,<br>once the question<br>has ended"]
  file["Saved file:<br>answer and trace"]
  page["Page: no step's time,<br>and no order<br>across the steps"]
  steps --> out
  out --> file
  file --> page
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class out,file,page focus
  class steps container
```

```mermaid
---
title: After - what a page can show of a run
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: DeployDesk works through a question's steps. It sends an event as each step starts and finishes and as the question takes each arrow, then returns the answer and the trace. The recording holds the events, the answer and the trace. The page shows each step in order, with the time it took and what it found.
  steps["DeployDesk works<br>through the steps"]
  out["An event at each step,<br>then the answer<br>and trace"]
  file["Recording: events,<br>answer and trace"]
  page["Page: each step in<br>order, with its time<br>and what it found"]
  steps --> out
  out --> file
  file --> page
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class out,file,page focus
  class steps container
```

DeployDesk now says what it is doing as it does it, so a page can show each step in order, with its
real time.

## Worked example

### A refund question, from DeployDesk's first event to the player

This is the flow the decision exists for. It also shows a fact that only an event holds. Search first
ranked a chunk of an **archived** policy, one that a newer policy had replaced, above every current one.

```mermaid
sequenceDiagram
  accDescr: The person runs make demo-record for a refund question. The command asks DeployDesk the question, with a listener. DeployDesk sends the events of Read the question and Plan the next step, then a finished search with 32 ranked chunks. It asks the answer model for a draft, and sends the finished draft step with its tokens. After the check it sends the last event, then returns the answer and the trace. The command checks the run and saves the recording. Later, a visitor chooses the question on the home page, and the player reads the recording. The visitor presses Play, and the player shows 8 steps in turn.
  actor Person as The person
  participant Command as make demo-record
  participant Desk as DeployDesk
  participant Model as Answer model
  participant File as The recording
  participant Player as The player
  actor Visitor as A visitor
  Person->>Command: The question's id, CONFIRM=1 and AGAIN
  Command->>Desk: The question, with a listener
  Desk-->>Command: Events 1 to 7, from Read to the start of Search
  Desk-->>Command: Event 8: Search finished, with 32 ranked chunks
  Desk->>Model: The question and 8 chunks
  Model-->>Desk: A draft
  Desk-->>Command: Event 14: Draft finished, with its tokens
  Desk-->>Command: Events 15 to 23, then the answer and the trace
  Command->>File: The run, once it passes the content check
  Visitor->>Player: Chooses the question
  Player->>File: Reads the events, the answer and the trace
  Visitor->>Player: Presses Play
  Player-->>Visitor: 8 steps in turn, each with what it found
```

1. On 2026-11-24 the person runs `make demo-record`, the command that records one question.
   `CONFIRM=1` agrees to the paid call, and `AGAIN` gives the reason for a second run. The question,
   `t0_current_refund_over_archived`, asks whether a tenant who first paid 11 days ago can still get a
   refund. The command asks DeployDesk, with a listener that keeps each event in a list.
2. After 2 ms, event 1 says that "Read the question" has started. Nothing in the question stops it
   there, and "Plan the next step" chooses the search.
3. After 1,149 ms, event 8 says that "Search the policies" has finished. It holds the places of 32
   chunks. A chunk of the archived refund policy ranked 1st, and DeployDesk moved it to 30th,
   below the current ones. The trace holds only the first 8.
4. "Plan the next step" runs a second time, so its events say `pass` 2. The answer model writes the
   draft. After 4,113 ms, event 14 says so, with 3,221 tokens in and 422 out.
5. The draft passes the check: code can read it, and the search found every chunk it cites. **Answer
   review**, where a second model reads the draft, is off by default, and that step's event says so.
   After 4,115 ms, event 23 says that "Answer" has finished.
6. The command's content check finds no key, no machine path and no prompt line in the run. It saves
   `site/data/recordings/t0_current_refund_over_archived.json`.
7. A visitor chooses the question on the home page. The player reads the recording, and turns the 23
   events into 8 steps, with "Plan the next step" twice. The visitor presses Play. Each step before the
   last stays for 1.5 seconds plus the time it really took, so the search stays for about 2.6 seconds.
8. Beside the search, the visitor reads: "Search ranked it 1st. DeployDesk moved it to 30th." The run's
   facts give its cost, $0.010662, worked out from the events' tokens and the header's prices.

This was the question's second run. The first came earlier that day, before recordings held the
trace, and the log keeps that reason.

Test: `tests/offline/test_demo_record.py::test_recording_round_trips_and_docker_receives_only_setting_names`
checks steps 1 and 6 with a stand-in run.
`tests/test_step_events.py::test_default_search_event_has_the_full_ranked_pool_from_one_query` checks
step 3 with made-up chunks, where an archived one moves from 1st to last. `make demo-site-check`
plays this recording in a browser. It compares the arrows, the time and the cost on the page with the
file.

## Alternatives considered

- **Let the page read the trace.** The trace comes after the question has ended, and lacks the times,
  the order and the other 24 chunks.
- **Add those values to the trace.** Every saved answer and every scoring run would carry values that
  only the site needs. Live mode would still wait for the end.
- **Use the events that LangGraph can send.** LangGraph is the library that runs the answer graph.
  Its events name the graph's own parts, so a renamed part would no longer match the pages or the
  old recordings. They carry changes to the graph's working data, which include the full prompt.
  When the check asks the answer model to fix a reply, no event would say so, because that happens
  inside one part.
- **Give each step an invented time in the player.** A visitor couldn't tell an invented time from a
  real one.

## Consequences

- One player can serve both modes. Live mode starts with a player that visitors already use.
- Live mode still needs a way to carry each event from DeployDesk to a visitor's browser. This record
  doesn't choose one. Whatever it is, the listener must return at once.
- A new step in the answer graph needs a line in the table, and a step or an arrow in the storyboard.
- A recording shows DeployDesk as it was on its date, with that day's prompts.
- When a policy changes, every question must be recorded again, which costs model calls. Until then,
  `make demo-data` refuses to export the site's other data.
- An event's fields can change. A recording from before a field was removed still loads:
  `tests/offline/test_demo_data.py::test_old_recording_with_loop_again_rule_loads`.
- Revisit this if live mode has to show a draft word by word. An event holds the whole draft, and comes
  only once the draft is finished.
