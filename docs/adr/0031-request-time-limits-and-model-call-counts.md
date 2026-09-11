# ADR-0031: Request time checks and model-call accounting

- **Status:** Accepted
- **Date:** 2026-09-10
- **Builds on:** ADR-0011 and ADR-0022

## Context

The answer graph already limits how many searches and JSON repairs one question may use. The
provider clients had no such limit. Neither adapter chose a network timeout or a retry count,
so both took whatever the SDK defaulted to: ten minutes per attempt and two automatic retries.
Six model calls of that size run for hours.

The saved trace made this impossible to see. It recorded how many times the graph looped and
what the validator decided, but never how many times a model was called or how many tokens
that cost. When the deployed service was measured, nobody could say which calls produced the
latency. The offline improvement loop reads these same traces, including files saved before
any of this was counted.

## Decision

Every model client now sets its own network limits: 30 seconds of silence from the provider,
5 seconds to open a connection, and one retry. The answerer, the offline judge and the
summary writer all build their clients through the same registry, so all three inherit those
limits. A hook on the HTTP client counts how many times a request is actually sent, which is
not the same as how many times the application asked for an answer.

One request gets one recorder, created when the graph starts. Before it lets a model call
begin, the recorder asks whether the call could finish in the time the request has left. A
call may be retried once, so the time it could take is the timeout for the first attempt plus
the timeout for the retry - 60 seconds at the settings above. If the clock plus that reserve
runs past the 120-second budget, the recorder refuses and raises `RequestDeadlineExceeded`.
The graph turns that refusal into the abstention it already had for missing evidence, so no
new ending was added. A call that has already started is never interrupted.

The recorder also refuses settings that could never work. If one call's reserve is larger
than the whole budget, no call could ever start, and every request would abstain while
looking healthy. The recorder raises `ValueError` naming all three settings instead, and the
HTTP layer returns 503.

Each call is counted under one of three labels - draft, repair or review - and each label
keeps five numbers: model calls, HTTP sends, input tokens, output tokens, and calls whose
token usage could not be read. The review label exists and stays at zero; this change adds no
reviewer. Tokens are recorded only when the client reports them. A call that failed in
transport is counted as unknown rather than as zero, because a failed call can still be
billed. Traces saved before this change keep `model_calls=null`, which means "never counted"
and must not be read as "cost nothing".

## Worked examples

### A question answered after one fix

1. The request starts. The recorder notes the clock and the budget: 120 seconds.
2. Before the first call it sets aside 60 seconds - 30 for the attempt, 30 for the retry it
   is allowed. There is room, so the call may start.
3. The model replies with text that is not valid JSON. The recorder writes one draft call and
   the tokens the client reported for it.
4. The repair call returns an answer citing a chunk that was retrieved, so validation accepts it.
5. The saved trace reads: draft 1 call, repair 1 call, review 0 calls. The request log line
   carries the same three counts.

Test: `tests/test_request_calls.py::test_completed_answer_counts_repair_and_resets_shared_client_per_request`

### Why a retry has to be paid for in advance

1. The SDK is allowed one retry, so a single model call can send two HTTP requests.
2. A check that set aside only 30 seconds would let a call start at 89 seconds. With its retry
   that call can still be running at 149 seconds, well past the budget it was checked against.
3. The recorder sets aside every attempt instead. At 89 seconds it refuses the call; at
   60 seconds it allows it.
4. The two counts keep the difference visible: one model call with one retry is recorded as
   `application_calls: 1` and `transport_attempts: 2`.

Test: `tests/test_request_calls.py::test_deadline_reserves_all_attempts`

### A request that runs out of time

1. Searching for evidence is slow. The clock reaches 91 seconds before any model call.
2. The next call would need 60 seconds. 91 plus 60 is past 120, so the recorder refuses it.
3. No prompt reaches the model. The spy client recorded none.
4. The graph stops at the abstain step, and the customer reads "I could not finish within the
   request time budget. A human billing specialist can help."
5. The trace names the reason, `request_deadline_exhausted`, beside the counts as they stood -
   here, no calls at all.

Test: `tests/test_request_calls.py::test_graph_deadline_stops_before_call_through_terminal_abstain`

### Settings that could never answer anything

1. Someone raises `LLM_TIMEOUT_SECONDS` to 61 and leaves the one retry in place.
2. One call would now need 122 seconds, more than the whole 120-second budget, so no call
   could ever start.
3. The recorder refuses when the request begins - before the search runs, before a client is
   asked for anything.
4. The caller gets HTTP 503 naming `LLM_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES` and
   `REQUEST_DEADLINE_SECONDS`, and the service logs `http_query_unavailable`.
5. No completed request is written, so a broken setup cannot be mistaken for a run of
   ordinary abstentions.

Test: `tests/test_app.py::test_post_query_rejects_impossible_request_budget_as_unavailable`

## What the deadline does not promise

The milestone asked for a check between calls and forbade interrupting a call in progress.
That is what this does, and it cannot also promise that every request ends within 120 seconds.
Three things escape it. The SDK timeout measures silence, not total time, so a provider that
sends a byte every few seconds can hold a call open far longer than 30 seconds. A retry waits
before it fires, and that wait is not in the reserve. Searching and account look-ups run on
their own time, outside the recorder entirely.

The tests match those limits rather than overstating them. A local server that accepts a
request and then says nothing proves the silence timeout fires and the retry count is exactly
what the setting says. A run with a moved clock proves the graph abstains at 75 seconds after
an evidence retry, a repair and an injected review. Neither one proves a hard wall-clock
deadline, and no test here could.

The prepared Cloud Run command sets `--timeout 120s`. That caps how long the HTTP caller
waits. It does not cancel work already running and does not guarantee the caller receives an
abstention rather than a timeout. The implementer prepares that command and does not run it.
Promising a strict completion time would mean agreeing to interrupt calls in progress and
covering the non-model work too, which is a separate decision.

References: [HTTPX timeout definitions](https://www.python-httpx.org/advanced/timeouts/)
and the [provider SDK retry rules](https://github.com/openai/openai-python/tree/v1.109.1#retries).

## The most calls one question can cost

The graph allows three evidence actions. Each new draft needs one of them, and each draft may
be followed by one repair. Three drafts plus three repairs is six model calls. With one retry
each, that is at most twelve HTTP sends, not counting redirects. The deadline often stops a
request sooner. A core Python caller that sets `max_parse_attempts` to P gets at most
`max_steps * max(1, P)` model calls, and `max_steps` can never exceed three.

`tests/test_request_calls.py::test_graph_counts_drafts_repairs_and_http_attempts_at_six_call_limit`
drives all six by returning an unusable reply and then an answer citing a chunk that was never
retrieved, once per iteration. It reaches the real abstain step after the third iteration and
checks the per-label totals against the list of prompts the spy client saw.

## Alternatives considered

- **Reserve only one attempt.** Admits calls that can outlive the remaining time using nothing
  but their configured retry. Reserving every attempt closes that gap; retry backoff and the
  silence timeout still keep it short of a hard guarantee.
- **Count graph iterations instead of calls.** Misses repairs and misses SDK retries entirely.
- **Report the client's running total as the request's usage.** A client shared between
  requests would charge this request for earlier ones.
- **Cancel the work when the deadline passes.** Conflicts with the rule against interrupting a
  call, and needs a separate decision about provider work that keeps running after the local
  cancellation.
- **Treat missing usage as zero tokens.** Understates failed calls and every older saved run.

## Consequences

Every completed run carries counts for all three labels, including zero for requests that stop
before any model call. The request log and the per-case evaluation trace both expose those
counts without exposing a prompt or a tool value. Token totals cover the replies that reported
usage; the unknown count sits beside them so nobody reads a partial total as a full one. The
loop's conversion test proves the new fields survive being saved and reloaded. No answer
prompt, corpus file, fixture, or frozen comparison score changed.
