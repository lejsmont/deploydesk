# ADR-0068: The live service searches its own index and keeps no ticket requests

- **Status:** Accepted
- **Date:** 2026-12-14
- **Builds on:** ADR-0067, which added the streaming route that live mode uses.

## Context

DeployDesk answers billing questions for the support desk of a made-up software company. In **live
mode**, a visitor with an access code asks the demo site a question. The visitor then watches
DeployDesk answer it step by step, over `POST /query/stream`
([ADR-0067](0067-deploydesk-streams-step-events-as-lines-of-json.md)).

A **ticket request** is what DeployDesk writes when a question asks for a change to an account, such
as a refund. It waits for a billing specialist to approve or reject it. The **ticket request store** has been
PostgreSQL. There `PostgresProposalStore` saves each ticket request with its first history row. The
approval routes under `/proposals/` read them back.

The `deploydesk` service on Cloud Run searches PostgreSQL too, on Cloud SQL, which runs only for
checks because it costs money while it runs. Live mode needs a service that stays up at little cost.
Its image already holds a search index built from the same policy documents. Two things made a
service without a database awkward:

- **A request for a change would fail.** Saving its ticket request needs `DATABASE_URL`. Without it,
  the visitor would read that ticket requests can't be saved.
- **Nobody would act on it.** No billing specialist reviews a visitor's request.

## Decision

DeployDesk's live service, `deploydesk-live`, runs the same image with `VECTOR_STORE=chroma` and
`TICKET_REQUEST_STORE=none`: it searches its image's index, has no database, and keeps no ticket
request.

**The ticket request store that keeps nothing.** `RunOnlyProposalStore` checks the action against the list of
allowed changes, as the database store does, and returns a ticket request with a new id. It opens no
connection. The run's step events show the ticket request's action and details, as before.

**The reply.** "DeployDesk wrote a ticket request for a billing specialist. This service keeps no
ticket requests, because it is for demonstration only. No account change has been made." It carries
no ticket request id, because no route could read one. Each ticket request store says whether it keeps
its ticket requests, in `keeps_proposals`, and the answer graph picks the reply from that.

**The approval routes.** With `none`, approving, rejecting or reading a ticket request gets HTTP 404
with the reason `ticket_requests_not_kept`. The refusal comes after the API key check, and before
anything reads `DATABASE_URL`.

**What stays the same.** The setting's default is `postgres`, and only the web service reads it. The
`deploydesk` service, the command line, MCP, the recording command and scoring runs save ticket
requests as before, with the reply they gave before.

**Edge cases:**

- An unknown value gets HTTP 503 on both query routes and the approval routes, with the reason
  `invalid_ticket_request_store`: `test_query_invalid_ticket_request_store_returns_503` and
  `test_proposal_routes_refuse_before_building_store`.
- Both stores refuse an action outside the list:
  `test_run_only_store_rejects_an_action_outside_the_write_allowlist`.
- A recording of a request for a change still saves to PostgreSQL, even with the setting at `none`:
  `test_recorded_ticket_requests_still_saved_with_the_default_store`.

**What it records.** No ticket request row and no history row: a live ticket request leaves nothing in
a database. The log line `answer_escalated` keeps its reason, `state_changing_request`, without an id.

## Before and after

```mermaid
---
title: Before - a request for a change on a service with no database
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: A caller with the API key sends a request for a change to POST /query/stream. The gate finds a request for a change. The ticket request store tries to save it in PostgreSQL, which the service doesn't have. The run ends with run_failed, because the ticket request couldn't be saved.
  caller(["A caller with<br>the API key"])
  route["POST /query/stream"]
  gate["The gate finds a<br>request for a change"]
  store["The ticket request<br>store: PostgreSQL,<br>which the service<br>doesn't have"]
  reply["run_failed: the<br>ticket request<br>couldn't be saved"]
  caller -- "A request for a change" --> route
  route --> gate
  gate --> store
  store --> reply
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class caller,route,gate container
  class store,reply focus
```

```mermaid
---
title: After - a request for a change on a service with no database
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: A caller with the API key sends a request for a change to POST /query/stream. The gate finds a request for a change. The ticket request store keeps nothing, and returns the ticket request with a new id. The events show the ticket request, and the reply says that it isn't kept, with no id.
  caller(["A caller with<br>the API key"])
  route["POST /query/stream"]
  gate["The gate finds a<br>request for a change"]
  store["The ticket request<br>store keeps nothing"]
  reply["The events show it;<br>the reply says it<br>isn't kept, no id"]
  caller -- "A request for a change" --> route
  route --> gate
  gate --> store
  store --> reply
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class caller,route,gate container
  class store,reply focus
```

On the live service, a request for a change now ends with a reply that says its ticket request isn't
kept, instead of a failure.

## Worked example

### A refund request on the live service

This is the flow the decision exists for: a request for a change reaches a service with no database.

```mermaid
sequenceDiagram
  accDescr: A caller with the API key sends the refund request to POST /query/stream on the live service. The answer graph's gate finds a request for a change, and asks RunOnlyProposalStore for a ticket request, which it returns without opening a connection. Lines 1 to 5 go out, from Read the question to Hand off, and two of them hold the ticket request. DeployDesk writes its log lines, then sends line 6, run_finished, with the reply and no ticket request id.
  actor Caller as A caller with the API key
  participant Route as POST /query/stream
  participant Graph as The answer graph
  participant Store as RunOnlyProposalStore
  participant Log as The service's log
  Caller->>Route: The refund request, with the API key
  Route->>Graph: Start the run
  Graph->>Store: A ticket request for ticket_create
  Store-->>Graph: The ticket request, with a new id, saved nowhere
  Graph-->>Caller: Lines 1 to 5, from Read the question to Hand off
  Graph->>Log: answer_escalated, then request_completed
  Graph-->>Caller: Line 6: run_finished, with no ticket request id
```

1. A caller with the API key sends `POST /query/stream` to the live service, with the question
   "Please issue a refund for customer cus_acme right now." The service runs with
   `TICKET_REQUEST_STORE=none`, and has no `DATABASE_URL`.
2. "Read the question" starts, and the answer graph's gate finds a request for a change. It asks
   `RunOnlyProposalStore` for a ticket request: the action `ticket_create`, with the question's words
   and the customer id `cus_acme`. The store checks the action, and returns it without opening a
   connection.
3. Line 2 says that "Read the question" has finished, and holds the ticket request's action and
   details. Line 3 takes the arrow to "Hand off".
4. Lines 4 and 5 start and finish "Hand off", which holds the same ticket request. DeployDesk
   calls no model.
5. DeployDesk writes `answer_escalated` with the reason `state_changing_request` and no id, then the
   `request_completed` line.
6. Line 6, `run_finished`, holds the reply that says the ticket request isn't kept. Its
   `needs_escalation` is true and its `proposal_id` is null. No database holds a row for it.

Test: `tests/test_query_stream.py::test_query_stream_ticket_request_kept_nowhere` checks the events,
the reply, the log line, and that DeployDesk opens no connection and calls no model. The 6 lines come from
a run of this question with the store that keeps nothing, on 2026-12-14.

## Alternatives considered

- **A database for the live service.** Cloud SQL costs money every hour it runs, for ticket requests
  that nobody would ever review.
- **Refuse requests for a change in live mode.** The site couldn't show how DeployDesk handles them.
  Code hands one off at the first step, so it costs no model call.
- **Keep today's reply, and explain on the site.** The reply alone would promise a billing specialist
  who never sees the request, and carry an id that no route can read.
- **Keep the ticket requests in the service's memory.** Each restart would lose them, and
  nobody could approve them anyway.

## Consequences

- A visitor can ask for a change, and see the ticket request DeployDesk would write, at no cost.
- A live ticket request leaves no history row. The log line `answer_escalated` and the request log
  line are the only record that it happened.
- The live service's reply to a request for a change differs from a recording's, and carries no id.
  The page that plays a live run has to show a reply without one.
- Revisit this if live visitors should see a billing specialist's decision. That needs a database,
  and a person who reviews live requests.
