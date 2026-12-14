# ADR-0067: DeployDesk streams a question's step events over HTTP, one line of JSON each

- **Status:** Accepted
- **Date:** 2026-12-14
- **Builds on:** ADR-0055, which made DeployDesk send step events, and left open how they reach a
  browser.

## Context

DeployDesk answers billing questions for the support desk of a made-up software company. Its demo
site shows one question moving through the steps that answer it. In **recorded mode**, the site's
**player** replays a **recording**: a file that holds one earlier run's step events, its answer, its
trace and the account records it read. Those are the made-up customers' invoices and subscriptions. In **live mode**, which this milestone builds, a visitor with
an access code will ask a question and watch DeployDesk answer it.

The **answer graph** is the code that runs the steps. While DeployDesk answers, it sends a **step
event** each time a step starts or finishes, or the question takes an arrow to another step. A caller
receives them by passing a **listener**: a function that DeployDesk calls with each event
([ADR-0055](0055-step-events-for-recorded-and-live-runs.md)). The **trace** is DeployDesk's record of
the run: its searches, look-ups, checks and how it ended.

Over HTTP, DeployDesk had one way to answer: `POST /query`. It replies once, after the last step,
with the answer only. Live mode can't wait that long. A small service, the **gateway**, will stand
between the visitor's browser and DeployDesk. It checks the access code and the spending, then calls
DeployDesk for the visitor. So DeployDesk needs a route that sends each event while the run goes on.
Four things made that awkward:

- **The graph blocks.** It waits on each call to the answer model, the language model that drafts
  the answer.
- **The listener runs inside the run.** Its time counts toward the question's time limit, so it must
  never wait for the reader.
- **A reader can stop reading, or leave.** The run must still finish, and still write its log line.
  The prompt loop, which improves DeployDesk's prompts, reads that line.
- **Cloud Run, where DeployDesk runs, gives a request CPU only while the request is open.**

## Decision

`POST /query/stream` sends each step event as one line of JSON as it happens, then one last line
with the run's result.

**The same entry as `POST /query`.** It takes the same question, needs the same API key, and counts
against the same rate limit. Both routes share the code that prepares a request and writes its log
line. A failure while preparing gets status 503, before any line.

**The lines.** Each line is one JSON object, then a newline:

- each event, exactly as a recording stores it, with the request id as its question id;
- then `run_finished`, with the request id, the prompt and data versions, the answer model, the
  answer, the trace and the account records. The player reads those last three from a recording, so
  it can read a live run the same way;
- or, instead, `run_failed`, with a fixed reason and the error's type, never its message.

A reader that sees neither last line knows the stream broke.

**The queue.** The run goes on a thread of its own. The listener hands each event to the server,
which puts it on a queue with no size limit. The listener returns at once. A run sends a few dozen
events, so a reader that stops reading can't make the run wait.

**When the reader leaves,** the run still finishes and writes its log line. The request stays open
until then, because of Cloud Run's CPU. DeployDesk logs `http_stream_reader_gone`.

**What stays the same.** `POST /query`, its reply and its log line. The streamed answer, trace and
log line equal those of `POST /query` for each of the frozen 53 eval questions, the fixed set that
DeployDesk is scored on. The test uses the stand-in answer model, whose replies are chosen in
advance. Only the request id and the time taken differ:
`tests/test_query_stream.py::test_query_stream_matches_buffered_query_and_listener`.

**Edge cases:**

- A reader that never reads holds nothing up:
  `test_query_stream_never_read_body_does_not_hold_up_the_run`.
- A reader that leaves after the first line: the request ends only after the log line:
  `test_query_stream_disconnect_after_first_line_waits_for_run`.
- When the store can't save a **ticket request**, the request for a change that a billing specialist
  decides on, the stream ends with `run_failed`:
  `test_query_stream_ticket_save_failure_sends_one_failed_line`.
- When DeployDesk can't join the account records to the look-ups, the answer still goes out:
  `test_query_stream_evidence_join_error_still_sends_answer`.
- No key gets 401, and too many requests get 429: `test_query_stream_requires_api_key` and
  `test_query_stream_shares_the_buffered_query_rate_limit`.

**What it records.** The same `request_completed` log line as `POST /query`. Its request id is also
in the reply's `X-Request-Id` header, in each event and in the last line.

## Before and after

```mermaid
---
title: Before - what a caller gets over HTTP while DeployDesk answers
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: A caller with the API key sends a question to POST /query. The answer graph runs every step. The caller gets one reply after the last step, holding only the answer.
  caller(["A caller with<br>the API key"])
  route["POST /query"]
  run["The answer graph<br>runs every step"]
  reply["One reply, after<br>the last step:<br>the answer only"]
  caller -- "A question" --> route
  route --> run
  run --> reply
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class caller container
  class route,run,reply focus
```

```mermaid
---
title: After - what a caller gets over HTTP while DeployDesk answers
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: A caller with the API key sends a question to POST /query/stream. The answer graph runs on its own thread and puts each event on a queue. The caller gets a line for each event as it happens, then a last line with the answer, the trace and the account records.
  caller(["A caller with<br>the API key"])
  route["POST /query/stream"]
  run["The answer graph,<br>on its own thread,<br>queues each event"]
  reply["A line per event<br>as it happens, then<br>answer, trace, records"]
  caller -- "A question" --> route
  route --> run
  run --> reply
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class caller container
  class route,run,reply focus
```

A caller now sees each step as DeployDesk takes it, and gets the trace with the answer.

## Worked example

### A dunning question, read line by line while the answer model writes

This is the flow the decision exists for: the caller holds the first steps before the answer model
has replied.

```mermaid
sequenceDiagram
  accDescr: A caller with the API key sends the dunning question to POST /query/stream. DeployDesk checks the key, prepares the request, and starts the reply with status 200 and the request id. The run starts on its own thread. Events 1 to 13 go out as lines, up to the start of Draft. DeployDesk asks the answer model for a draft. Events 14 to 23 follow, up to Answer. DeployDesk writes the log line, then sends line 24, run_finished, with the answer, the trace and the account records.
  actor Caller as A caller with the API key
  participant Route as POST /query/stream
  participant Graph as The answer graph, on its own thread
  participant Model as Answer model
  participant Log as The service's log
  Caller->>Route: The question, with the API key
  Route-->>Caller: Status 200, with the request id
  Route->>Graph: Start the run
  Graph-->>Caller: Lines 1 to 13, from Read to the start of Draft
  Graph->>Model: The question and the policy text found
  Model-->>Graph: A draft
  Graph-->>Caller: Lines 14 to 23, from Draft finished to Answer
  Graph->>Log: request_completed, with the request id
  Graph-->>Caller: Line 24: run_finished
```

1. A caller with the API key sends `POST /query/stream` with the question "What is the failed
   payment retry schedule during dunning?". DeployDesk checks the key and counts the request. It
   makes the request id, reads the prompt and data versions, and builds the answer model's client.
2. It starts the reply, with status 200 and the request id in the `X-Request-Id` header. The run
   starts on its own thread.
3. Line 1 says that "Read the question" has started. Its question id is the request id. Lines 2 to
   12 follow: one search of the policies, then a second pass of "Plan the next step".
4. Line 13 says that "Draft" has started. DeployDesk has now sent 13 lines, and the answer model is
   still writing.
5. Line 14 says that "Draft" has finished, with the tokens of its one call. Lines 15 to 23 cover
   the check, answer review, and "Answer". Answer review is off by default, and its event says so.
6. DeployDesk writes the `request_completed` log line. Then line 24, `run_finished`, carries the
   answer, which cites `dunning-and-failed-payments.md::chunk-0`. It also carries the trace, and an
   empty list of account records, since the question needed no look-up. The reply ends.

Test: `tests/test_query_stream.py::test_query_stream_sends_first_event_while_answer_model_is_waiting`
checks that line 1 arrives while a stand-in answer model waits.
`tests/test_query_stream.py::test_query_stream_lines_match_recording_format_and_request_log` checks
that the lines read as a recording's events, and that the request id matches in the header, the lines
and the log line. The 24 lines come from a run of this question with the stand-in answer model, on
2026-12-14.

## Alternatives considered

- **Server-sent events.** A browser's `EventSource` reads them, but it sends only requests with no
  body. So it can't carry a question, or the gateway's access code. And the gateway reads with
  `fetch`, which reads lines of JSON as easily.
- **WebSockets.** Once the caller has asked a question, it has nothing more to send. A connection
  that carries both ways would be one more thing for Cloud Run, Cloudflare and the gateway to
  handle.
- **Add the events to `POST /query`'s reply.** Live mode would still wait for the last step.
- **Let the listener write each line itself.** A slow reader would then hold up the run, and use up
  the question's time limit.
- **A queue with a size limit.** When the reader stopped, the run would have to wait or drop events.
  A run sends a few dozen events, so the memory it would save is small.
- **Stop the run when the reader leaves.** Python can't stop a thread during a model call. The run
  would also miss its log line.

## Consequences

- Live mode can show each step as DeployDesk takes it, with the player that recorded mode uses.
- The gateway can pass the lines on unchanged, and work out a run's cost from its events' tokens.
- The last line sends the whole trace, with answer review's drafts and reasons, to the caller. A
  recording already publishes the same for its question. A visitor's own question goes only to that
  visitor.
- Each stream holds a thread for its run. After a reader leaves, a second thread waits for the run.
  DeployDesk's rate limit of 30 requests a minute keeps the count small.
- Nobody has yet checked whether Cloud Run keeps giving the request CPU after the reader leaves. The
  first deployment of live mode checks it.
- Revisit this if a page must show a draft word by word. An event holds the whole draft, and comes
  only once the answer model has finished it.
