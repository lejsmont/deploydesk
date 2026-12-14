# ADR-0069: A gateway checks each live access code and reserves the run's cost first

- **Status:** Accepted
- **Date:** 2026-12-14
- **Supersedes:** In part, ADR-0052. Live mode's page no longer calls Cloud Run directly: it calls
  `/live/` on its own origin, and a gateway calls Cloud Run. The rest still holds.
- **Builds on:** ADR-0067, which added the streaming route, and ADR-0068, which added the live
  service.

## Context

DeployDesk answers billing questions for the support desk of a made-up software company. In **live
mode**, a visitor asks the demo site a question and watches DeployDesk answer it step by step. Each
question costs money, because the answer model and the answer-review model charge for every token.

The live service, `deploydesk-live` ([ADR-0068](0068-the-live-service-searches-its-own-index-and-keeps-no-ticket-requests.md)),
answers only a caller with its API key. It has no idea who a visitor is, or what they have spent.
[ADR-0052](0052-demo-site-static-pages-on-cloudflare-workers.md) said live mode's page would call
Cloud Run directly. That left three problems:

- **A page can't keep a secret.** Anyone can read an API key that a page holds, and use it.
- **Nothing limits spending.** A script could ask questions until the bill grows.
- **Nothing stops live mode quickly.** Turning it off would need a deploy.

## Decision

A small service, the **gateway**, stands between the page and the live service. It lets a question
through only with a valid **access code**, and only when the most the run can cost still fits. Only
the gateway holds the live service's API key. Its Cloud Run service is `deploydesk-gateway`, and its
code is the package `deploydesk_gateway`.

**The route.** The page calls `https://deploydesk.dev/live/` on its own origin. Cloudflare's
rate-limit rule comes first. Then the site's Worker passes the request to the gateway, with a secret
header and the visitor's address. The gateway refuses a request without that header first, so going
around Cloudflare gets nowhere. It calls the live service with its own Google identity and the API
key.

**Access codes.** The operator hands out the codes. A code holds 128 random bits, which the operator
sees once. Firestore keeps only its SHA-256. Each has a dollar **allowance**. A code travels only in
a request's body, because Cloud Run's request log records addresses. An unknown code and a revoked
one get the same refusal, `code_not_accepted`.

**The reservation.** Before a run starts, one Firestore transaction takes the most it can cost from
both the code's allowance and the month's total. At the suggested settings, that is $0.1020 with
answer review off, and $0.3640 with it on. The month's total may not pass the **monthly ceiling**,
$8 suggested. When the run ends, the gateway **settles**: it replaces the reservation with the cost
of the tokens in DeployDesk's lines, at its own prices. If a count is unknown, or the stream breaks,
the whole reservation stays spent.

**The switch.** One Firestore document turns live mode on or off, with no deploy. A missing document
means off.

**Guessing.** Five failed attempts from one address in 15 minutes block it for an hour. Firestore
keeps each block under a keyed hash of the address, so it outlasts a restart. Fifty failed attempts
across all addresses write a warning, and block no one.

**Settings.** Every limit and price is a setting with no default in the code, unlike the limits on
one question ([ADR-0060](0060-limits-on-one-question-are-settings.md)). A missing or invalid one
stops the gateway at start. `.env.example` holds the suggested values.

**What stays the same.** The gateway passes DeployDesk's lines on unchanged, then adds one last
line, `gateway_finished`, with the run's cost and the allowance left. Neither package imports the
other.

**Edge cases:**

- 20 runs at once, with room for 3: exactly 3 run, in
  `test_twenty_overlapping_runs_admit_three`.
- The live service answers with an error: the run costs nothing, in
  `test_upstream_non_200_refunds_and_returns_fixed_502`.

**What it records.** One log line for each request, with its outcome, the code id, the address's
keyed hash, the reservation and the cost. No line holds a code, a question, an answer or an address.

## Before and after

```mermaid
---
title: Before - a visitor's question in live mode
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart TD
  accDescr: A visitor's browser loads the page, which holds the live service's API key. The page sends the question and the key straight to the live service, which calls the answer model with no limit on spending.
  visitor(["A visitor's<br>browser"])
  page["The page holds the<br>live service's API key"]
  live["The live service,<br>deploydesk-live"]
  model[["The answer model"]]
  visitor -- "A question" --> page
  page -- "The question<br>and the API key" --> live
  live -- "Model calls,<br>with no limit" --> model
  classDef person    fill:#256B3E,stroke:#6EE7B7,stroke-width:2px,color:#ffffff
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  classDef external  fill:#7C3AED,stroke:#DDD6FE,stroke-width:2px,color:#ffffff
  class visitor person
  class page focus
  class live container
  class model external
```

```mermaid
---
title: After - a visitor's question in live mode
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart TD
  accDescr: A visitor's browser loads the page, which holds only the visitor's access code. The page sends the question and the code to /live/ on its own origin. The site's Worker adds the secret header and the visitor's address. The gateway checks the code and the limits, and reserves the run's cost in Firestore. Then it calls the live service with its own identity and the API key, and the live service calls the answer model.
  visitor(["A visitor's<br>browser"])
  page["The page holds only<br>the access code"]
  worker["The site's Worker adds<br>the secret header"]
  gateway["The gateway checks the<br>code and the limits"]
  firestore[("Firestore: codes,<br>spending, the switch")]
  live["The live service,<br>deploydesk-live"]
  model[["The answer model"]]
  visitor -- "A question" --> page
  page -- "The question<br>and the code" --> worker
  worker --> gateway
  gateway -- "Reserves<br>the cost" --> firestore
  gateway -- "The question<br>and the API key" --> live
  live -- "Model calls, paid<br>from the reservation" --> model
  classDef person    fill:#256B3E,stroke:#6EE7B7,stroke-width:2px,color:#ffffff
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  classDef external  fill:#7C3AED,stroke:#DDD6FE,stroke-width:2px,color:#ffffff
  class visitor person
  class page,worker,gateway,firestore focus
  class live container
  class model external
```

The page now holds only a visitor's access code. The gateway holds the API key, and reserves each
run's cost before the live service calls a model.

## Worked example

### A visitor's question with a valid access code

This is the flow the decision exists for: a visitor's question reaches the live service only
after the gateway has reserved its cost.

```mermaid
sequenceDiagram
  accDescr: The visitor's page sends the access code and the question to /live/run. The site's Worker passes the request to the gateway with the secret header and the visitor's address. The gateway checks it, then reserves 0.1020 dollars in Firestore. It calls the live service, and passes each line on as it arrives. When the run ends, it settles the reservation in Firestore, and sends its own last line.
  actor Page as The visitor's page
  participant Worker as The site's Worker
  participant Gateway as The gateway
  participant Store as Firestore
  participant Live as The live service
  Page->>Worker: POST /live/run, with the code and the question
  Worker->>Gateway: The request, the secret header and the address
  Gateway->>Store: Reserve 0.1020 dollars from the code and the month
  Store-->>Gateway: Reserved, with 0.8980 dollars left
  Gateway->>Live: POST /query/stream, with the API key
  Live-->>Gateway: 200, then one line for each step event
  Gateway-->>Page: Each line, unchanged, as it arrives
  Gateway->>Store: Replace the reservation with the priced tokens
  Gateway-->>Page: The last line, gateway_finished
```

1. A visitor on `https://deploydesk.dev` types an access code and picks a question, with answer
   review off. The page sends `POST /live/run` to its own origin, with the code and the question
   in the body. Cloudflare's rate-limit rule lets it through. The site's Worker passes it to the
   gateway with the secret header and the visitor's address.
2. The gateway checks the secret header, the switch, the origin and the address, which has no
   block. It finds the code's SHA-256 among the codes it read from Firestore in the last 5 seconds.
   The question has fewer than 500 characters, and it is the code's first run in 10 minutes.
3. One Firestore transaction reads the code and the month `2026-12` again, and adds $0.1020 to
   the spending of each. The code's allowance left drops from $1.00 to $0.8980.
4. The gateway sends the question to the live service's `POST /query/stream`, with its Google
   identity token and the API key. The live service answers 200, and the gateway passes each line
   to the page as it arrives, unchanged.
5. Each `step_finished` line lists its model calls' tokens. The gateway prices them at the answer
   model's $2 and $10 per million input and output tokens. After `run_finished`, a second
   transaction replaces the $0.1020 in both totals with that cost.
6. The page receives one last line, `gateway_finished`, with `cost_usd`, `"cost_measured": true`,
   the allowance left and the prices' date, `2026-12-12`. The gateway's log line holds the code id,
   the reservation and the cost.

Test: `tests/gateway/test_relay.py::test_gateway_waits_for_upstream_200_and_streams_each_line_as_it_arrives`
sends the request as the Worker will, with the secret header and the address, and no identity
token. It checks that the first line arrives while the run goes on, that the month holds $0.1020
meanwhile, and the last line after settling. Its stand-in for the live service reports one model
call of 1 input and 2 output tokens, so the cost is $0.000022.

## Alternatives considered

- **The page calls the live service directly,** as ADR-0052 planned. The API key would sit in the
  page for anyone to copy, and nothing would limit spending.
- **The live service checks codes itself.** DeployDesk would then need Firestore, prices and
  visitors, which answering a billing question never needs.
- **Count the cost after each run, with no reservation.** Runs that start together would each see
  room under the ceiling, and all start.
- **The site's Worker checks codes.** Cloudflare's key-value store can take up to a minute to show
  a change everywhere, so two runs could both spend the same dollars.
- **A slow hash, such as bcrypt, for codes.** It protects a password a person chose. Nobody can
  guess 128 random bits, so it would only slow every request.
- **Block every address after many failures.** Anyone could then switch live mode off for every
  code holder.

## Consequences

- A visitor can ask real questions, and runs that start together can't spend past the ceiling.
  The month's total can pass it only when a run costs more than its reservation. The gateway logs
  a warning when that happens.
- Each run holds $0.1020 or $0.3640 until it ends. A $1.00 allowance holds 9 runs' reservations
  with answer review off, and 2 with it on. A run that breaks keeps its whole reservation, so a
  visitor can lose up to $0.3640 for a run with no answer.
- The reservation counts DeployDesk's limits as they are today. A test fails when DeployDesk's
  defaults change, and the live service must keep those defaults.
- The gateway counts each code's runs in its own memory, so it runs as one instance. A second
  instance would let a code run twice as often.
- The prices are settings that nothing checks against the models in use. If the models change
  and the prices don't, the cost is wrong. `GATEWAY_PRICES_DATE` shows when the operator typed them.
- A revoked code keeps working for up to 5 seconds. Reading the codes, the switch and the blocks
  again every 5 seconds costs Firestore reads while requests arrive.
- Revisit this if a run ever costs more than its reservation, or if live mode needs a second
  instance.
