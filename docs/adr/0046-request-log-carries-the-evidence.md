# ADR-0046: The request log carries the evidence when its text setting is on

- **Status:** Accepted
- **Date:** 2026-10-21
- **Ring:** 7
- **Supersedes:** In part, ADR-0029 (its list of what the log line holds when
  `LOG_ANSWER_TEXT=true`).

## Context

The prompt loop will grade answers that the deployed service gave, read back from its request
log. To grade one, the judge needs what the answer model was given: the passages and the account
records. The log line held the question and answer text when a setting allowed it, but only the
passages' ids and the look-up arguments' names. Rebuilding the passages and
records later can show the judge text the answer model never saw, if a file changed in between.
And no id linked a response to its log line, since two identical questions share a hash.

## Decision

When `LOG_ANSWER_TEXT=true`, DeployDesk's log line for a request also holds the evidence for the
answer. That is each passage the answer model was given, with its text. It is also each look-up
with its arguments, and the matching account record, which code reads again when the request ends.
It also holds the answer's citations and confidence. Every line, with
the setting on or off, also names the request, the prompt files' version and the answer model.
The response carries the same request id. Code never copies answer review's drafts or reasons,
the search queries, or the model's key or endpoint into the line. But text a person types into a
question goes in as typed, with the setting on.

With the setting on, this reverses two earlier choices. ADR-0029 kept look-up argument values out
of the line. A `LEARNINGS.md` entry of 2026-07-31 kept customer ids out of the logs. Both still
hold with the setting off.

Terms used here:
- **Log line:** the one JSON line, with `"event": "request_completed"`, that DeployDesk writes
  for each question it answers over HTTP. On Cloud Run, Cloud Logging keeps it.
- **`LOG_ANSWER_TEXT`:** the setting that adds text to the log line. It is off unless set to
  `true`. The prepared Cloud Run command in `docs/running.md` turns it on, for made-up traffic.
- **Look-up:** DeployDesk reads one made-up account record, a subscription or an invoice, from
  `data/fixtures/`. Code starts it when the question names a customer id or an invoice id.
- **Request id:** a random 32-character hex id that DeployDesk makes for each request. The
  response returns it in its `X-Request-Id` header.
- **Prompt version:** the first 12 characters of a SHA-256 hash of the four answer prompt files.
  A changed file gives a different version.
- **Citations:** the passages that the answer names as its support.
- **Confidence:** a number from 0 to 1 that the answer model writes in its reply.
- **Saved answer:** one answer kept in a file with its evidence, so the judge can grade it later.
- Other terms, such as judge, passage and prompt loop, are in the
  [word list](README.md#words-the-records-use).
- **Log reader:** a planned prompt-loop command that will turn log lines into saved answers.

## Worked examples

### A policy question with the setting on

1. The service runs with `LOG_ANSWER_TEXT=true` and `RETRIEVE_K=8`, as the prepared Cloud Run
   command sets them.
2. A support agent asks "What is the refund window for an annual subscription renewal?"
3. The search returns up to 8 passages. The answer model gets each in its own marked-off block,
   and answers with citations.
4. The response returns the answer, and a request id in its `X-Request-Id` header.
5. The log line holds the same request id, the prompt version, and the provider and name of the
   answer model.
6. It also holds the question and answer text.
7. Its `passages` give each passage's document, id, rank, score and text, in the order the model
   saw them.
8. It holds the answer's `citations` and `confidence`, and `tool_evidence: []`, since no look-up
   ran.

Test: `tests/test_app.py::test_post_query_logs_prompt_evidence_and_request_identity`. It uses two
short made-up passages. One holds the prompt's own end marker, `CONTEXT_END`. The prompt shows it
as `CONTEXT END`, so a passage can't close its block early. The log keeps the passage's own text.

### An account question, whose record now reaches the log

1. With the setting on, a support agent asks "What plan is customer cus_acme on?"
2. DeployDesk finds the id `cus_acme` in the question, and looks up its subscription.
3. The look-up returns the record for Acme Support: the Growth plan, billed monthly, with 12
   seats.
4. When the request has finished, `obs.py` reads the same file again and finds that one record.
5. The log line's `tool_evidence` holds the look-up's name and its argument,
   `"customer_id": "cus_acme"`. It also holds the outcome, `ok`, and the whole record.
6. Before this decision, the line held only the argument's name, `customer_id`.
7. So with the setting on, the log holds a customer id and that customer's record. That is why
   the setting must stay off for real customer data.

Test: `tests/test_obs.py::test_log_request_trace_adds_only_opted_in_evidence`. It builds the
finished answer and trace for this look-up, then checks the log line. It doesn't run the look-up
itself.

### The setting off: only the ids and the model are added

1. The service runs with `LOG_ANSWER_TEXT` unset, so the setting is off.
2. A support agent asks the same account question.
3. The log line holds the request id, the prompt version, and the provider and name of the answer
   model.
4. Its look-up entry still holds only the name `get_subscription`, the argument name
   `customer_id`, and the outcome `ok`.
5. The line holds no question or answer text, no passage text, no customer id and no record. The
   question appears only as its length and a 16-character hash, as before.
6. The log reader will skip a line like this, because it can't rebuild the answer from it.

Test: `tests/test_obs.py::test_log_request_trace_adds_only_opted_in_evidence`, for the settings
that leave it off. It uses the same finished trace as the example above.

### A record the log can't find again

1. The setting is on, on a local server.
2. A look-up for a customer succeeds. Then, before the request finishes, someone edits
   `data/fixtures/subscriptions.json` and removes that customer.
3. `obs.py` reads the file again for the log line, and finds no record. The join raises an error.
4. `obs.py` catches it. The log line leaves out `tool_evidence`, and holds
   `"tool_evidence_error": "ValueError"`, the error's type only.
5. The support agent still gets the answer, with status 200. Without the catch, the request code
   would turn the error into a 503 response, after the answer was already made.
6. The log reader will skip this line, because it has no look-up record.

Test: `tests/test_app.py::test_post_query_fixture_join_failure_keeps_successful_answer`. Its
stand-in look-up returns a customer that the account record files don't hold.

## Alternatives considered

- **A second setting, for the evidence alone.** Without the passages, the judge can't grade
  the question and answer text. Both settings would also suit the same traffic: made-up questions
  only. One setting keeps one choice.
- **Rebuild the passages and records later, from their ids.** The documents and account records
  can change between the request and the grading. The judge would then grade the answer against
  text the answer model never saw.
- **Write the whole trace into the line.** That would also copy answer review's drafts and
  reasons, and every search query. The loop needs only the final passages and the look-ups.
- **Find a line by its question's hash.** Two identical questions share a hash, so nobody can
  match one response to one line. A request id can.

## Consequences

- The log reader can turn a log line into a saved answer, and the judge can grade it against the
  passages the model saw.
- With the setting on, code reads the account records again at the end of each request. If a
  record's id disappeared or appeared twice in the meantime, the line names the error. If only
  the record's values changed, the line holds the new values, which the answer model never saw.
- With the setting on, the log holds customer ids, invoice ids and whole account records. The
  [threat model](../threat-model.md) says so. The setting suits made-up data only.
- A line with the corpus's 8 longest passages measured about 10 KB on 2026-10-21. Cloud Logging's
  [quotas page](https://docs.cloud.google.com/logging/quotas), read the same day, gives about
  256 KiB as the limit for one entry. The page says Google measures it by internal sizes, so the
  limit is approximate. The test keeps the line under half of it, 131,072 bytes.
- A question has no length limit. So a very long question can still push a line past what Cloud
  Logging accepts.
- Revisit this when real customer data reaches the service, or when the loop needs answers from
  traffic that must keep the setting off.
