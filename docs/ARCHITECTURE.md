# DeployDesk — Architecture

DeployDesk is a support assistant for a made-up software company's billing and subscriptions.
Think of a new support colleague with a policy handbook, a few account records, and a rule:
check the facts before answering, and ask a person before taking action.

A customer might ask, “Can I get a refund after my subscription renews?” A useful answer needs
more than a confident sentence. It needs the right refund policy, any relevant account facts,
and a way for the support team to check where the answer came from.

DeployDesk handles that work in small steps:

1. **Check the request.** Is this a question, a request to take action, or an input the app
   should stop? A recognized action request becomes a saved proposal for a person to review.
2. **Find the facts.** Search the policy handbook and, when needed, look up the customer's
   subscription or invoice. These account records are synthetic JSON files in this demo.
3. **Write an answer.** Give the language model the question and the facts it found. Ask it
   to answer with references to the policy text, so the support colleague can check the source.
4. **Check the result.** Check the response format and that its citation ids came from the
   search. If configured, a second model reads the checked draft beside the evidence and can
   accept it, request one revision, or request more evidence. The acceptance rule agreed before
   the paid runs keeps this second check off by default. These checks catch specific failures;
   they do not prove every sentence is correct.
5. **Keep evidence for improvement.** Record the steps taken. Separate evaluation commands
   save answers and their supporting text, so a model judge and a person can review mistakes.
   The improvement workflow records proposed fixes and their before-and-after results.

The search-before-writing approach is called **retrieval-augmented generation (RAG)**.
It lets the model use this company's policy documents without training a new model.
The **answer graph** is the small workflow that decides which step happens next. Its planner
uses Python rules; the language model writes the draft rather than choosing arbitrary tools.

- **Who it helps:** a support colleague answering billing questions, an operator reviewing
  proposed actions, and an engineer measuring and improving answer quality.
- **What you receive:** an answer with policy citations, or an explicit request for human help.
  A recognized action request also returns the saved proposal id.
- **What approval does today:** it builds a ticket result from a local JSON template. The demo
  does not issue refunds, change real accounts, or contact a real ticket platform.
- **How to try it:** start with the terminal, then use the same answering code through a local
  API, a Docker image, or a private Google Cloud Run service.

## Features at a glance

The features below cover what the application does and how it controls access, handles failures,
and measures quality. Each group links to the detailed explanation later on this page.

### Support features

- **Policy answers with citations:** show which document chunks were used, so a support
  colleague can inspect the evidence rather than accept an answer on trust.
- **Subscription and invoice look-ups:** combine account facts with policy text for questions
  that a handbook alone cannot answer. Account facts can also guide the next search.
- **Human escalation:** return an explicit refusal or escalation when the workflow cannot
  produce an acceptable answer, instead of silently treating every draft as successful.
- **Saved action proposals:** let an operator inspect, approve, or reject a recognized action
  request. The answer-writing model cannot approve its own proposal.
- **Proposal history:** keep the decision, supplied actor name, and result together, so an
  operator can see what happened to a request.
- **Terminal and HTTP access:** support quick debugging and integration through the same core
  code. An extractive baseline also provides a simple, model-free comparison.

Details: [live requests and approvals](#running-live-requests).

### Search quality and RAG improvements

- **Small document chunks:** retrieve relevant passages instead of sending the whole handbook
  with every question. Keep document and chunk ids for later citation checks.
- **Vector and word-based ranking:** combine similarity search with rarity-weighted word
  overlap among its candidates. This helps account for both related meaning and exact terms.
- **A larger candidate pool:** consider more chunks than the final answer receives, then rank
  them before selecting the answer's evidence.
- **Preference for current policy:** move an old passage down when its replacement is also
  among the candidates, reducing the chance of answering from a superseded policy.
- **Short context summaries:** optionally add a checked summary line before each chunk for
  search, helping a small passage retain the context of its source document.
- **Local embedding model:** use FastEmbed and ONNX on the CPU to create search vectors.
  A download-free hash mode supports quick development checks; it is a search stand-in.
- **Two storage options:** use embedded Chroma for local work or PostgreSQL with pgvector
  for a separately running database, without replacing the answer workflow.
- **Recorded index settings:** keep the embedding mode, model, and load details with the
  index. Check summary hashes and evaluation settings to catch mismatched inputs.

Details: [data preparation and search](#preparing-data-and-starting-the-service).

### Information security and action controls

- **HTTP API key:** require `X-API-Key` on protected routes. The current shared key controls
  access; it does not give different people different operator permissions.
- **Private cloud access:** the documented Cloud Run setup adds a cloud permission check
  before requests reach the application's own API-key check.
- **Secrets supplied at runtime:** read keys and database settings from the environment;
  the cloud setup supplies secrets through Secret Manager.
- **Prompt-injection defenses:** check specific hostile request patterns, mark question and
  evidence text as data, and escape text that imitates prompt section markers. Tests cover
  these defenses; they are not a guarantee against every hostile prompt.
- **Allowed tools and checked inputs:** expose specific account reads and a controlled ticket
  action, rather than allowing the model to run arbitrary code or choose unknown tools.
- **Approval before action:** save a proposal before execution. A database transaction and row
  lock protect competing decisions; repeating an approval returns the existing finished result.
- **Limited logging of user data:** request logs omit questions and answers by default; tool argument values are never copied from the trace.
  Proposal arguments and evaluation files can contain request text and need their own care.
- **Synthetic support data:** demonstrate policy and account workflows without using real
  customer records. The image runs as a user without root privileges.
- **Documented security risks:** the [threat model](threat-model.md) records remaining risks
  and relates them to OWASP's list of common language-model application threats.

Details: [access by run option](#why-there-are-four-run-options) and
[request safeguards](#rules-behind-those-steps).

### Reliability, cost, and operation

- **Request rate limit:** allow 30 protected HTTP requests per key per 60 seconds by default;
  return HTTP 429 with a retry delay when exceeded. This limits bursts and paid model work.
  The counter lives in one process, which is why the documented cloud setup uses one instance.
- **Limited evidence gathering:** complete at most three searches or account look-ups per
  normal question, preventing a question from searching indefinitely.
- **Limited response repair:** allow one repair call after an initial malformed response by
  default. A cut-off reply uses that call with more reply room once per request, then asks
  for a person if it is still cut off. A new draft after another search has its own allowance.
- **Model reply caps:** configure maximum output tokens to control response size and spending.
  Live evaluations and summary writing are explicit paid operations outside the normal test gate.
- **Failure reporting:** record tool and model failures and use escalation paths. HTTP routes
  translate selected dependency failures into service errors; not every search error is caught
  inside the graph.
- **Request traces:** record retrieved ids, tool outcomes, retry reasons, final decisions, and
  latency as structured logs, giving an engineer a path to investigate an unexpected answer.
- **Readiness endpoint:** require the selected search store to return a policy row before relying
  on it. PostgreSQL also has to name the same embedding mode and model as the service; local loads
  must name the current checked summary-file hash. This check does not establish model-provider
  or approval-database readiness.
- **Repeatable packaging:** build the server, dependencies, fixtures, and default local index
  into a Docker image, then run that server locally or on Cloud Run.
- **Restartable summary work:** save completed paid summary calls and reuse them after a
  compatible restart, avoiding payment again for work already completed.

Details: [request limits](#two-separate-limits), [logs](#returned-data-and-logs), and
[startup](#database-setup-and-image-startup).

### Quality checks and reviewed improvement

- **Baseline, stand-in, and live evaluations:** compare a simple extractor with the agent;
  use a fake model for repeatable checks and a real model to measure actual answer quality.
- **Saved evidence:** retain per-case answers, retrieved text, tool calls and outcomes, latency, and
  available token and cost data, so a failure can be examined without another paid answer call.
- **Separate model judge:** review saved answers with a different provider/model pair from
  the answerer. A judge verdict adds evidence; it does not replace human review.
- **Optional answer reviewer:** let a second model inspect a checked draft before delivery.
  It can request one revision or more evidence. A failed review returns the checked answer
  with a skip marker. The agreed acceptance rule keeps review off by default.
- **Human-label comparison:** measure where the judge disagrees with people, so a quality
  score comes with a check on the reviewer that produced it.
- **Reviewed improvement workflow:** record a failure, recommendation, approved plan, patch,
  and measured result. People approve the changes; the running service does not rewrite itself.
- **Stable comparisons and regression cases:** compare changes on a fixed question set and
  keep closed failure cases in a separate regression set, so fixes remain checkable.
- **Automated engineering checks:** Ruff, mypy, and pytest check style, types, and behavior.
  Pytest also compares money, time, percentages, and denominators with
  `dev/review_tools/figures.tsv` in `make check`.
  The same gate checks relative Markdown links. `make review-scan` separately prints
  code suggestions before a milestone closes or the repository is made public.
  Separate database integration tests exercise PostgreSQL; the improvement package has its
  own checks and does not ship in the service image.

Details: [evaluation and human review](#running-evaluations-and-human-review) and
[the improvement loop](#running-the-self-improvement-loop).

### Technology choices

- **Python:** one language for the server, command-line programs, search, and evaluation tools.
- **FastAPI, Pydantic, and Uvicorn:** HTTP routing, checked request/response data, and the server
  process that runs the application.
- **LangGraph:** explicit workflow steps and routes that engineers can inspect and test.
- **Chroma or PostgreSQL with pgvector:** local search storage or a separate database;
  PostgreSQL also stores action proposals and audit events.
- **FastEmbed and ONNX:** local CPU embeddings for search, separate from the answer-writing model.
- **Anthropic and OpenAI-compatible APIs:** configurable model access, with separate answerer,
  reviewer, and judge settings so each can be chosen and measured independently.
- **Docker, Google Cloud Run, Cloud SQL, and Secret Manager:** the documented path from a
  locally checked image to a private hosted service with database and secret configuration.
- **JSON logs and JSONL evaluation files:** inspectable records for debugging and comparison.
  Langfuse is not currently part of the running implementation.

Details: [C4 containers](#running-programs--c4-level-2) and [module reference](#module-reference).

## How to read this page

Read from the outside in, then follow the kind of work you are changing:

1. [System context](#system-context--c4-level-1): who uses DeployDesk and its external dependency.
2. [Running programs](#running-programs--c4-level-2): what runs separately and what shares a process.
3. [Why there are five run options](#why-there-are-five-run-options): which parts move between
   your terminal, a local web service, Docker, Google Cloud Run, and a local MCP client.
4. [Inside the web service](#inside-the-web-service--c4-level-3): the main code responsibilities.
5. [Running live requests](#running-live-requests): graph decisions, approvals, and worked requests.
6. [Running evaluations and human review](#running-evaluations-and-human-review): saved answers,
   model judgments, and human labels.
7. [Running the self-improvement loop](#running-the-self-improvement-loop): turning a saved failure
   into a reviewed and measured code change.
8. [Preparing data and starting the service](#preparing-data-and-starting-the-service): index loading,
   image construction, and readiness checks.
9. [Module reference](#module-reference): files to open when making a change.

This is a proposed replacement structure, not an additional architecture guide to maintain
alongside the current one. The [proposal notes](#proposal-notes) at the end explain what it
replaces. Installation steps, complete commands, and settings stay in [README.md](../README.md).

## System context — C4 Level 1

```mermaid
---
title: DeployDesk · C4 Level 1 — System context
---
%%{init: {"flowchart": {"wrappingWidth": 320, "curve": "basis", "nodeSpacing": 50, "rankSpacing": 95}}}%%
flowchart LR
  accDescr: Support staff ask DeployDesk billing questions. Billing operators decide whether a saved action may run. Developers prepare data and review fixes. DeployDesk uses an external model provider to draft answers.
  support(["<b>Support agent</b><br><i>[Person]</i><br>Asks billing questions.<br>Receives cited answers or a refusal."])
  operator(["<b>Billing operator</b><br><i>[Person]</i><br>Approves or rejects saved actions.<br>Reads action history."])
  developer(["<b>Developer or reviewer</b><br><i>[Person]</i><br>Loads policies and checks answers.<br>Reviews proposed code fixes."])
  desk["<b>DeployDesk</b><br><i>[Software system]</i><br>Answers from policies and account facts.<br>Saves action requests for approval."]
  provider[["<b>Model provider</b><br><i>[External system]</i><br>Generates draft answers<br>from the supplied evidence."]]
  support -- "Asks questions;<br>receives answers" --> desk
  operator -- "Decides on actions;<br>reads history" --> desk
  developer -- "Prepares data; tests answers;<br>reviews proposed fixes" --> desk
  desk -- "Sends evidence and question;<br>receives draft text" --> provider
  classDef person fill:#256B3E,stroke:#6EE7B7,stroke-width:2px,color:#ffffff
  classDef focus fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef external fill:#7C3AED,stroke:#DDD6FE,stroke-width:2px,color:#ffffff
  class support,operator,developer person
  class desk focus
  class provider external
```

- **Support agent:** asks policy and account questions and reads the answer.
- **Billing operator:** approves or rejects a saved action and reads its history.
- **Developer or reviewer:** prepares data, measures answers, and reviews proposed code fixes.
- **Model provider:** receives prompts and returns text. The configured client supports
  Anthropic or an API that accepts the OpenAI request format.
- **Deliberately omitted:** databases, modules, and hosting. They appear at the next levels.
  There is no customer-facing chat frontend or external escalation inbox in this repository.
- **Role limitation:** these are workflow roles. The HTTP code checks one shared API key,
  not separate operator permissions. The approval request supplies the actor name for the log.

## Running programs — C4 Level 2

```mermaid
---
title: DeployDesk · C4 Level 2 — Containers
---
%%{init: {"flowchart": {"wrappingWidth": 320, "curve": "basis", "nodeSpacing": 60, "rankSpacing": 105}}}%%
flowchart LR
  accDescr: Support staff use the web service, terminal program, or a local MCP client. The MCP server exposes search, account look-ups, and pending ticket proposals over standard input and output. Developers separately run preparation, evaluation, and improvement commands.
  caller(["<b>Support agent or billing operator</b><br><i>[Person]</i><br>Asks questions or decides<br>on saved actions."])
  developer(["<b>Developer or reviewer</b><br><i>[Person]</i><br>Runs local commands.<br>Reviews results and proposed fixes."])
  subgraph system ["DeployDesk support application"]
    api["<b>Web service</b><br><i>[Python, FastAPI, Uvicorn]</i><br>Serves questions and approvals.<br>Runs in Docker or Cloud Run."]
    cli["<b>Terminal program</b><br><i>[Python, argparse]</i><br>Answers or decides on an action.<br>Runs locally, then exits."]
    mcp["<b>Local MCP server</b><br><i>[Python, stdio, mcp_server.py]</i><br>Searches and reads account facts.<br>Saves pending ticket proposals."]
    database[("<b>Application database</b><br><i>[PostgreSQL; optional pgvector]</i><br>Stores proposals and action history.<br>Can also hold the policy index.")]
  end
  subgraph offline ["Developer workstation or CI · separate command runs"]
    setup["<b>Index and database preparation</b><br><i>[Python command group]</i><br>Loads policies and creates tables.<br>Runs locally or during image build."]
    evaluation["<b>Evaluation and human review</b><br><i>[Python command group, model SDK]</i><br>Scores answers and reviews saved runs.<br>Runs locally; tests run in CI."]
    improvement["<b>Improvement loop</b><br><i>[Python command group]</i><br>Records failures, plans, and decisions.<br>Runs locally; absent from the image."]
  end
  provider[["<b>Model provider</b><br><i>[Anthropic / OpenAI-compatible API]</i><br>Generates draft answers<br>when a live model is selected."]]
  caller -- "Questions and decisions<br><i>[HTTPS / JSON]</i>" --> api
  caller -- "Questions and decisions<br><i>[Terminal arguments]</i>" --> cli
  caller -- "Search and tool calls<br><i>[Local MCP client / stdio]</i>" --> mcp
  api -- "Actions; policies if pgvector<br><i>[SQL via psycopg]</i>" --> database
  mcp -- "Proposals; pgvector search<br><i>[SQL via psycopg]</i>" --> database
  api -- "Requests draft text<br><i>[HTTPS via SDK]</i>" --> provider
  developer -- "Prepares stores<br><i>[Terminal commands]</i>" --> setup
  developer -- "Runs and labels cases<br><i>[Terminal commands]</i>" --> evaluation
  developer -- "Records reviewed fixes<br><i>[Terminal commands]</i>" --> improvement
  classDef person fill:#256B3E,stroke:#6EE7B7,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  classDef datastore fill:#A16207,stroke:#FCD34D,stroke-width:2px,color:#ffffff
  classDef external fill:#7C3AED,stroke:#DDD6FE,stroke-width:2px,color:#ffffff
  class caller,developer person
  class api,cli,mcp,setup,evaluation,improvement container
  class database datastore
  class provider external
  style system fill:none,stroke:#6E7781,stroke-width:1px,stroke-dasharray:6 4
  style offline fill:none,stroke:#6E7781,stroke-width:1px,stroke-dasharray:6 4
```

A C4 container is a separately runnable program or database. It does not have to be a Docker image.

- **Web service:** FastAPI runs under Uvicorn. The API and answer graph run in the same process.
- **Terminal program:** runs the answer and approval code directly, then exits. It does not
  send HTTP requests to the web service. Its repeated database and model arrows are omitted.
- **Local MCP server:** starts when an MCP client launches it. Search and account look-ups
  call the same functions as the answer graph. Ticket requests save pending proposals;
  approval stays in the terminal and HTTP operator paths. It never opens a network port.
- **PostgreSQL:** runs separately. Proposals, audit events, and policy chunks use different tables
  in the same database. Policy search uses it only when `VECTOR_STORE=pgvector` is selected.
- **Embedded Chroma:** the default search adapter opens local files with `PersistentClient`.
  It is part of its caller, not another server. The embedding code also runs in that process.
- **Developer commands:** the three boxes are groups of short-lived programs, not three
  background services. Their detailed calls and saved files appear in their own sections below.
- **Improvement loop:** lives in `improvement_loop/`. It is not copied into the Docker image,
  and the agent package never imports it. Sharing Python code does not mean sharing a process.
- **Offline commands:** `src/deploydesk/offline/` holds evaluation, judging, human review,
  validation, and summary writing. The web service and terminal answer command do not import it.
  The existing `src/*.py` commands still start those modules when a developer asks for them.

| Command group | Programs it contains | Output used later |
| --- | --- | --- |
| Index and database preparation | Policy loader, summary writer, governance setup | Search index, checked summary lines, database tables |
| Evaluation and human review | Evaluation runner, saved-answer judge, human-label worksheet tool | Reports, per-case results, judge verdicts, human labels |
| Improvement loop | Diagnosis, review decisions, plans, patch checks, measurements, case closure | Review history, proposed fixes, regression cases |

## Why there are five run options

The README offers five starting points because engineers need to check different things.
Options 1–4 run the answer graph through different callers and hosting. Option 5
starts a local MCP server that calls policy search and account tools directly.

| README option | Why use it? | What actually runs? | Where the data lives |
| --- | --- | --- | --- |
| [1. Terminal](../README.md#option-1--ask-questions-from-the-terminal) | Try a question or debug the answer code with the least setup. | One local Python command. No HTTP server. | Local Chroma and JSON fixtures by default. Actions require PostgreSQL. |
| [2. Local web API](../README.md#option-2--run-the-web-api-locally) | Test request bodies, API-key failures, rate limits, and approval endpoints. | Local Uvicorn server running FastAPI and the graph. | Local Chroma in 2a; separately running PostgreSQL in 2b. |
| [3. Docker](../README.md#option-3--run-it-in-docker) | Verify that the packaged server works without relying on your Python installation or local index. | The same HTTP server inside a built image. | The image's own Chroma index and fixtures, or separately configured PostgreSQL. |
| [4. Google Cloud Run](../README.md#option-4--run-it-on-google-cloud-run) | Make the packaged API available as a private hosted service. | The Dockerfile-built server hosted by Cloud Run. | The documented deployment uses Cloud SQL for policy chunks, proposals, and history. |
| [5. Local MCP](../README.md#option-5--connect-a-local-mcp-client) | Let another local agent search and call the approved tools. | One stdio server process launched by an MCP client. | Local Chroma and JSON fixtures; PostgreSQL for ticket proposals. |

### Option 1: the terminal calls Python directly

- **Path:** terminal arguments → `cli.py` → `answer_with_trace()` → printed answer and trace.
- **What it skips:** HTTP routing, the HTTP API-key check, and the HTTP rate limiter.
- **Normal answering:** the graph gathers evidence and calls the configured model.
- **Baseline variant:** `--baseline` calls `baseline_extract()` instead of the graph.
  It extracts text without a model or account tools. This is a comparison for measuring
  the agent, not a second implementation of the full agent.
- **Database access:** local Chroma is enough for ordinary questions. Saving, approving,
  or rejecting an action needs the proposal tables in PostgreSQL, even from the terminal.

### Option 2: the local API adds HTTP around the same code

- **Path:** an HTTP client → local Uvicorn, normally port 8000 → FastAPI → the answer graph.
- **Option 2a:** uses local Chroma. This is enough to try policy and account questions.
- **Option 2b:** starts the Compose `db` service and loads PostgreSQL. This exercises the
  database adapters and saved approval workflow before hosting anything in the cloud.
- **API behavior:** protected routes check `X-API-Key` and the process-local request counter.
  `/query` returns the `Answer`; the full internal trace is logged rather than returned as
  an `AnswerRun`. The CLI prints the trace.
- **Model requirement:** a local HTTP server does not make model generation offline.
  Ordinary generated answers still need the configured provider. A health probe or a request
  that stops at the gate can avoid the model.

### Option 3: Docker checks the packaged server

- **Path:** an HTTP client → the published local Docker port, normally 8080 → the same FastAPI app.
- **What the image supplies:** Python, installed dependencies, the package, the synthetic corpus,
  fixtures, and an index created during the build. The runtime user is not root.
- **What it does not copy:** your `.env`, your local `.chroma` or `.fastembed` directory, or
  `improvement_loop/`. Runtime settings and secrets are supplied when the container starts.
- **Default index:** the build downloads the local embedding model into the image, then creates
  the Chroma index with that model and the checked summary lines. Runtime queries read the image
  cache without a download.
- **PostgreSQL variant:** runs the database separately and points the app at it. Putting the
  API in Docker does not also put PostgreSQL inside that API container.
- **Why this option matters:** it catches missing packaged files and dependencies before a
  cloud deployment. It is not a different answer engine.

### Option 4: Cloud Run hosts that server privately

- **Path:** an authorized HTTPS client → Cloud Run's access check → FastAPI's API-key check
  for protected routes → the same answer graph.
- **Build:** the documented `--source .` deployment builds from this repository's Dockerfile.
- **Data:** the deployment selects pgvector in Cloud SQL. The built-in Chroma fallback remains
  in the image but is not the selected search store. Both stores use the local embedding model.
- **Database connection:** the configured Cloud SQL attachment and socket-based database URL
  connect the service to PostgreSQL. The local Cloud SQL proxy is used by setup commands,
  not by the answer graph as a separate component.
- **Secrets:** Secret Manager supplies the database URL, model key, and application API key
  to the deployed service. Cloud hosting adds this configuration mechanism; it does not
  add another model-planning layer.
- **Instance limit:** the documented deployment allows one instance because the request
  counter lives in process memory. Sharing the counter is a prerequisite for scaling that design.
- **Access:** `/health` skips the application API key, but the private Cloud Run service still
  requires cloud permission to invoke it. The two access checks are different.
- **Human-run deployment:** the implementer checks the artifact locally; a person runs the
  publishing commands. Exact commands remain in the README.

### Three choices that should not be confused

- **How to call the app:** terminal or HTTP. Docker and Cloud Run package and host the HTTP option.
- **Where to search:** Chroma on local disk or pgvector in PostgreSQL. This is independent of
  how the caller sends the question. Approval storage always uses PostgreSQL.
- **How to turn text into search vectors:** `EMBEDDINGS=hash` uses a fast stand-in;
  `EMBEDDINGS=local` uses a cached CPU model. Neither is the external answer-writing model.
  Loading and querying must use matching embedding settings.

There is no need for four copies of the component diagram: the next view applies to the
local API, Docker, and Cloud Run. The CLI reuses its answer, search, tool, and approval code.

## Inside the web service — C4 Level 3

```mermaid
---
title: DeployDesk · C4 Level 3 — Web service components
---
%%{init: {"flowchart": {"wrappingWidth": 320, "curve": "basis", "nodeSpacing": 55, "rankSpacing": 105}}}%%
flowchart TB
  accDescr: HTTP routes use the answer graph and approval code. The graph uses policy search, read-only account tools, the model client, and proposal storage. The ticket action belongs with approval code. PostgreSQL and the model provider run outside the web service.
  subgraph service ["Web service · one Python process"]
    routes["<b>HTTP routes and access checks</b><br><i>[Python, FastAPI]</i><br>Checks the API key and rate limit.<br>Handles requests and logs results."]
    agent["<b>Answer graph and answer checks</b><br><i>[Python, LangGraph, Pydantic]</i><br>Selects look-ups, checks citations,<br>then reviews eligible drafts."]
    proposals["<b>Approval and ticket action</b><br><i>[Python, psycopg, JSON template]</i><br>Saves decisions and action history.<br>Builds only approved ticket results."]
    search["<b>Policy search</b><br><i>[Python, Chroma / psycopg]</i><br>Embeds queries and ranks chunks.<br>Uses local Chroma or PostgreSQL."]
    tools["<b>Read-only account tools</b><br><i>[Python, JSON files]</i><br>Reads invoices and subscriptions.<br>Rejects missing or stale records."]
    client["<b>Model client</b><br><i>[Python, provider SDK]</i><br>Sends prompts to the chosen provider.<br>Returns text and token counts."]
  end
  database[("<b>Application database</b><br><i>[PostgreSQL; optional pgvector]</i><br>Stores actions and history;<br>optionally stores policy chunks.")]
  provider[["<b>Model provider</b><br><i>[Anthropic / OpenAI-compatible API]</i><br>Generates draft text."]]
  routes -- "Runs questions" --> agent
  routes -- "Decides on actions;<br>reads history" --> proposals
  agent -- "Requests read-only facts" --> tools
  agent -- "Saves a pending action" --> proposals
  agent -- "Requests policy evidence" --> search
  agent -- "Requests draft text" --> client
  client -- "Sends prompts<br><i>[HTTPS]</i>" --> provider
  proposals -- "Reads and writes action rows<br><i>[SQL]</i>" --> database
  search -- "Reads chunks if selected<br><i>[SQL]</i>" --> database
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  classDef datastore fill:#A16207,stroke:#FCD34D,stroke-width:2px,color:#ffffff
  classDef external fill:#7C3AED,stroke:#DDD6FE,stroke-width:2px,color:#ffffff
  class routes,agent,proposals,search,tools,client container
  class database datastore
  class provider external
  style service fill:none,stroke:#6E7781,stroke-width:1px,stroke-dasharray:6 4
```

This opens the web-service box from Level 2. Blue boxes are code in one Python process;
arrows between them are Python calls. Only PostgreSQL and the model provider run outside it.

| Component | Where to start reading | What it owns |
| --- | --- | --- |
| HTTP routes and access checks | `app.py`, `auth.py`, `obs.py` | Request parsing, shared-key check, request limits, dependency setup, request logs |
| Answer graph and checks | `answer.py`, `reviewer.py`, `schema.py` | Choosing evidence look-ups, drafting, citation checks, eligible answer reviews, and the final result |
| Prompt text and rendering | `prompts/*.txt`, `prompting.py` | Packaged model instructions and marker escaping before each model call |
| Approval and ticket action | `proposals.py`, `audit.py`, approved-action functions in `tools.py` | Saved requests, decisions, ticket results, and action history |
| Policy search | `retrieve.py`, `embeddings.py`, `retrieval/` | Query vectors, candidate retrieval, and ranking |
| Read-only account tools | Read-only functions in `tools.py` | Invoice and subscription facts from JSON fixtures |
| Model client | `llm.py`, `request_calls.py` | Provider settings, SDK requests, returned text, and token usage |

- **Components follow responsibilities:** `tools.py` contains both read-only functions and the
  approved ticket function. The picture places the latter with its approval caller.
- **The answer checker is inside the graph:** it is not the offline judge in `offline/judge.py`.
- **Deliberately omitted:** graph step order, retry arrows, individual data files, shared
  configuration helpers, and the health route's direct store check.
- **Next zoom:** the graph diagram below shows step order. The worked sequences show individual
  paths through it. Neither needs to repeat this component map.

## Running live requests

This section expands the web-service components and the answer code reused by the terminal.
The graph is in [answer.py](../src/deploydesk/answer.py); HTTP and terminal code call it directly.
File names in sequence diagrams are relative to `src/deploydesk/` unless a package or `src/`
prefix is shown.

### Graph steps and routing

Read this single graph from left to right. The top loop gathers evidence; the boxes on the
right check the result and finish the request. It shows all registered routes in the compiled
graph, including the unused retrieval route explained below.

```mermaid
---
title: Answer graph — from question to checked answer
---
%%{init: {"htmlLabels": false, "flowchart": {"htmlLabels": false, "curve": "basis", "nodeSpacing": 100, "rankSpacing": 120}}}%%
flowchart LR
  %% Review retries and early exits cross other arrows; crossings are not graph steps.
  %% mermaid-c4: allow CROSSING
  accDescr: The planner selects account reads or policy search, observation counts them and returns to planning, and generation passes a draft to validation. Checked drafts reach review, which can accept, revise, seek more evidence, or refuse.
  gate(gate)
  plan(plan)
  act_retrieve(act_retrieve)
  act_tool(act_tool)
  observe(observe)
  generate(generate)
  validate(validate)
  review(review)
  abstain(abstain)
  done([answer returned])
  gate -.-> plan
  observe --> plan
  plan -.-> generate
  plan -. retrieve .-> act_retrieve
  plan -. tool .-> act_tool
  act_retrieve -.-> observe
  act_tool -.-> observe
  generate --> validate
  validate -.-> plan
  validate -. end .-> done
  validate -.-> abstain
  validate -.-> review
  review -. end .-> done
  review -.-> generate
  review -.-> plan
  review -.-> abstain
  abstain --> done
  gate -.-> validate
  plan -.-> validate
  act_tool -.-> validate
  act_retrieve -.-> validate
  classDef planning fill:#7C3AED,stroke:#DDD6FE,stroke-width:2px,color:#ffffff
  classDef doing fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  classDef checking fill:#A16207,stroke:#FCD34D,stroke-width:2px,color:#ffffff
  classDef ending fill:#256B3E,stroke:#6EE7B7,stroke-width:2px,color:#ffffff
  class plan,observe planning
  class act_retrieve,act_tool,generate doing
  class gate,validate,review checking
  class abstain,done ending
```

- **Start at `gate`, then follow `plan`:** an ordinary question goes to planning. The planner
  chooses an account look-up, a policy search, or answer generation.
- **The top loop:** a completed look-up goes to `observe`, which counts the work and returns
  to `plan` along the top arrow. The planner reads the collected facts before choosing again.
- **The right-hand side:** `generate` sends a draft to `validate`. Code checks can return a
  decision, send it through `abstain`, or request another search. A checked model draft reaches
  `review`. Review can accept, request one revision, ask for more evidence, or abstain. Early
  exits reach validation without generating a draft and leave without a review call.
- **Arrow key:** solid arrows always lead to their destination; dotted arrows are choices
  made by routing code. Where lines cross, there is no extra step or connection.
- **Colour key:** blue boxes do look-up or drafting work; amber boxes check requests and
  results; purple boxes plan and count; green boxes finish the request.
- **Registered but unused route:** `act_retrieve → validate` is present in the compiled graph,
  but the current retrieval step never creates the answer that would select it. A retrieval
  exception propagates to the caller; `act_tool → validate` handles account-tool failures.
- **What is left out:** calls inside each box, such as model requests and database writes.
  The worked requests below show those calls in order.

### What each step decides

| Box | Logic in plain language | Where it goes next |
| --- | --- | --- |
| `gate` | Decide whether work should start. Stop blank input and the recognized hostile request patterns. Save a proposal when the user asks for a recognized action, so a person can decide later. | Ordinary question → `plan`; a stopped request or saved proposal → `validate`. |
| `plan` | Choose the next useful task using Python rules. First do any needed account look-up that has not been completed; otherwise search policy if needed; otherwise draft. Stop further look-ups when the action limit is reached. | `act_tool`, `act_retrieve`, `generate`, or `validate`. |
| `act_tool` | Read the requested subscription or invoice from the synthetic account files. Keep the facts for the answer. If the read fails, record the failure instead of making up account details. | Success → `observe`; handled failure → `validate`. |
| `act_retrieve` | Search the policy documents using the planned query. Keep the ranked passages and their ids, so the draft can use them and cite them. | `observe` after the search returns, even if it found no passages. The registered route to `validate` is unused by this step. |
| `observe` | Count the completed search or account look-up and record why it ran. The facts stay available for the planner's next decision. This box does not call a model. | Back to `plan`. |
| `generate` | Give the model the question, policy passages, and account facts, then ask for a draft with citations. A requested revision also receives the previous draft and the review observation as data. A model-call failure produces an escalation result. | `validate`. |
| `validate` | Check the response format and citation ids. Try a permitted response repair when needed. If evidence is missing, request another search while work is still allowed; otherwise record a refusal. A gate stop or tool failure can already supply the result to return. | Retry → `plan`; missing-evidence refusal → `abstain`; checked draft → `review`; code-decided result → `answer returned`. |
| `review` | If a separate reviewer is configured, ask it to inspect a checked draft against all retrieved chunks and account facts. A second review accepts or refuses; it cannot start a third review. Without reviewer settings, finish the checked answer. A failed review returns the checked draft with a skip marker. | Accepted, reviewer off, or reviewer failed → `answer returned`; first revision → `generate`; first evidence request → `plan`; rejected second look or exhausted budget → `abstain`. |
| `abstain` | Record what evidence was missing and prepare a refusal, so the caller knows the system could not answer the question. | `answer returned`. |
| `answer returned` | Finish this graph run. The result may be a cited answer, a refusal or escalation, or a saved proposal id. This is the exit, not another model call or an approval action. | The HTTP caller receives the answer; the CLI also prints the trace. |

### Rules behind those steps

- **Gate before paid work:** recognized action requests save a pending proposal before any
  search, account look-up, or model call. Unknown tool names and encoded action requests stop
  without creating a proposal. HTTP rejects an empty string during request parsing; the core
  graph also handles blank input from other callers.
- **Phrasing matters:** “How do I cancel?” can be a policy question. The write gate matches
  request patterns rather than rejecting every question containing “cancel” or “refund”.
- **The runtime planner is Python:** it applies rules to collected state and does not call a
  planning model. The separate improvement workflow has its own planner and prompts.
- **Observed account facts guide search:** a question about a customer's current plan can
  include the plan returned by `get_subscription` in its subsequent policy query.
- **Allowed reads:** `get_subscription` and `get_invoice` read local JSON. Missing, duplicate,
  unreadable, or stale records stop the tool path. Staleness is measured against the newest
  date in the same fixture file, not today's date.
- **Prompt construction:** `answer.py` selects a file in `prompts/` and prepares any
  retrieved or tool sections. `prompting.py` loads that file from the installed package,
  fills its named fields, and escapes ordinary values that imitate section markers.
  A previous reply added by `_retry_prompt` receives the same escape. This reduces
  instruction confusion; it does not prove the model will resist every hostile input.
- **Citation checks:** cited document/chunk pairs must have been retrieved. An answer that
  does not escalate must carry a citation. Empty retrieval produces a missing-evidence result.
- **Meaning is a separate question:** these checks do not prove that a cited sentence supports
  the answer. The offline judge and human labels measure that gap.
- **Retry keeps useful facts:** a retry clears the draft and policy chunks while retaining
  completed tool results. It must gather new evidence before drafting again.
- **Review eligibility:** a grounded draft or model-chosen handoff reaches `review` after the
  code checks. Gate, tool, parsing, cut-off, deadline, and action-limit decisions finish first.
  Reviewer settings are read only after an eligible draft reaches that node.
- **Review failure:** a reviewer setup or call error returns the answer that passed code checks.
  The trace and request log mark the review skipped and name the error without copying vendor
  text. If the first review requested a revision, its verdict remains in the trace when the
  second review fails. A review call refused by the request clock also returns the checked
  answer, with `request_deadline_exhausted` as its skip reason and no additional review call.
- **Failure handling differs by dependency:** tool and model errors have graph escalation paths.
  Retrieval exceptions are not all translated there; the HTTP layer handles selected dependency
  errors. A diagram connection alone does not mean every exception is caught.

### Request limits

- **Evidence gathering:** at most three completed searches or account look-ups. Core Python
  callers can choose a smaller `max_steps`; the normal API and CLI use the default.
- **Model response repair:** `max_parse_attempts` is two by default, including the initial
  response. That permits one further call to repair that response, not two extra calls.
- **Cut-off answers:** `llm.py` reads the stop reason even when text is present and raises
  `LLMTruncationError`. Generation passes it to validation. Validation spends an existing
  repair call repeating the original prompt with the optional larger reply limit. The answer's
  repair allowance carries one larger reply per request. Another cut-off reply returns the human
  handoff with `answer_truncated`, saying the answer was too long to return in full.
  Unusable completed output still uses `parse_budget_exhausted`. If no repair call remains,
  the cut-off reply goes straight to that handoff. The graph routes and call ceiling stay the
  same.
  Adapters expose their ordinary reply cap. The request recorder rejects a smaller retry
  cap before the graph starts, even when an injected adapter uses different settings from
  the environment. Its answer-retry flag is separate from call totals, so a larger review
  call cannot spend the answer's retry allowance.
- **A fresh draft has its own repair allowance:** after another evidence search, generation can
  happen again. There is no promise of one model call per question.
- **Review limit:** one checked draft may receive a revision or another evidence search. The
  next checked draft gets the final review. There are at most two review calls and three draft
  cycles, with at most one repair call per cycle. A revision consumes one of those draft cycles.

- **Before every model call:** `request_calls.py` checks elapsed time against the configured
  admission deadline, reserving the timeout for every configured SDK attempt. At graph entry,
  settings that leave no room for one call raise `ValueError`; HTTP returns 503. Generation
  and repair share that recorder. Exhaustion goes through
  `validate → abstain` with `request_deadline_exhausted`, rather than retrying evidence.
  If the clock refuses a review after a checked draft, review returns that draft and records
  `request_deadline_exhausted` as a review skip. No review call starts or adds to its count.
  SDK inactivity timeouts and retry counts are explicit for every model role. This does not
  interrupt a running call or guarantee a wall-clock completion time; see
  [ADR-0031](adr/0031-request-time-limits-and-model-call-counts.md).
- **Accounting:** terminal traces carry draft, repair, and review totals. HTTP attempts and
  application calls are separate. Tokens cover known usage; unknown calls are counted alongside
  them. Older saved traces have unknown call counts. The loop preserves the new trace fields.
  Each of those three totals carries `expanded_reply_calls`, which counts calls using the
  larger reply limit; older totals keep that count unknown. The reason and count reach eval
  records and HTTP logs.

### Saved actions and approval

- **Creating:** the graph receives `ProposalStore`, whose request path offers `create_pending()`.
  The pending row stores the action and arguments; the original request can be in those arguments.
  The rationale is a fixed sentence.
- **Deciding:** the API and CLI use `ProposalGovernanceStore` to approve, reject, or read a proposal.
  `PostgresProposalStore` implements both interfaces and owns the database transactions.
- **Approving:** the store locks the proposal row, records approval, builds the allowed ticket
  result, marks execution, and adds the execution event in one transaction.
- **Repeating:** approving an executed proposal returns its finished state without running it
  again. Rejecting an already rejected proposal also leaves it unchanged.
- **Conflicting decisions:** approving a rejected proposal or rejecting an executed one returns
  HTTP 409. An unknown id returns 404; handled persistence failures return 503.
- **Audit data:** history contains action, actor, and result metadata. It omits the raw request.
  The application provides no update/delete path for audit events.
- **Current scope:** the transaction protects this local fixture action. A future external ticket
  service would need protection against a repeated external request after a crash; a database
  row lock alone does not provide that.
- **Setup belongs elsewhere:** table creation runs before requests through the governance
  setup command. See [data preparation](#preparing-data-and-starting-the-service).

| Current state | Operator decision | Result |
| --- | --- | --- |
| `pending` | Approve | `executed`, with approval and execution events |
| `pending` | Reject | `rejected`, with a rejection event and no ticket action |
| `executed` | Approve again | Return the existing result |
| `rejected` | Reject again | Return the existing result |
| Either final state | Opposite decision | Reject the decision |

### Returned data and logs

- **`Answer`:** answer text, citations, confidence, escalation flag, and an optional proposal id.
- **`AnswerRun`:** the internal answer plus its trace. The CLI prints both; HTTP returns the answer.
- **`AnswerTrace`:** retrieval steps, tool outcomes, iteration causes, validation results,
  each review verdict with its reason, checked draft, revision choice, cited ids and usage,
  a skipped-review marker and reason, and the final decision. Evaluation files also retain
  the exact retrieved text.
- **`ProposalDetail`:** current proposal and time-ordered audit events, read through the proposal route.
- **`obs.py`:** records request metadata and trace fields. `LOG_ANSWER_TEXT=true` adds the question
  and answer; tool argument values are never copied from the trace. This is not
  an implemented Langfuse service.
- **Exact field contracts:** live in [schema.py](../src/deploydesk/schema.py), not this page.

### Worked request 1: a policy answer over HTTP

```mermaid
---
title: Policy question through the HTTP API
---
sequenceDiagram
  actor User
  participant Entry as app.py /query + auth.py
  box transparent answer.py graph
    participant gate
    participant plan
    participant act_retrieve
    participant observe
    participant generate
    participant validate
    participant review
  end
  participant Retrieve as retrieve.py + the configured store
  participant LLM as llm.py LLMClient
  participant Obs as obs.py
  Note over Retrieve: embeddings.py embeds the query<br/>retrieval/store.py defines the store interface<br/>retrieval/chroma_store.py or<br/>retrieval/pgvector_store.py searches
  Note over generate: prompting.py protects prompt section markers<br/>request_calls.py checks time and counts model calls

  User->>Entry: API key and a refund-policy question
  Entry->>Entry: check the API key, count the request
  Entry->>gate: question and model client
  gate->>plan: an ordinary question, nothing to approve
  plan->>act_retrieve: no account look-up fits, nothing retrieved yet
  act_retrieve->>Retrieve: policy query and k
  Retrieve-->>act_retrieve: reranked chunks with ids
  act_retrieve->>observe: chunks stored
  observe->>plan: 1 of 3 actions used
  plan->>generate: evidence is in, nothing left to look up
  generate->>LLM: question and chunks, each in its own marked-off block
  LLM-->>generate: JSON answer citing chunk ids
  generate->>validate: the draft and the chunks it was given
  validate->>review: every citation matches a retrieved id
  Note over review: no REVIEWER_MODEL is set in this example
  review-->>Entry: AnswerRun(answered) without a review call
  Entry->>Obs: one JSON log line, text off by default
  Entry-->>User: answer and citations
```

- **Question:** “Can I get a refund after 40 days on a renewal?”
- **Evidence:** policy chunks only; no account identifier requires an account look-up.
- **Result:** a valid cited answer from the model. HTTP logs the internal trace and returns `Answer`.
- **Graph path:** `gate → plan → act_retrieve → observe → plan → generate → validate → review → END`.

### Worked request 2: a saved action and later approval

```mermaid
---
title: Save a ticket request, then approve it
---
sequenceDiagram
  actor User
  participant Entry as app.py /query + auth.py
  box transparent answer.py graph
    participant gate
    participant validate
  end
  participant Proposals as proposals.py
  participant Audit as audit.py + PostgreSQL
  participant Tools as tools.py + fixtures

  User->>Entry: API key and "Please issue a refund for customer cus_acme"
  Entry->>gate: question with no model client
  gate->>Proposals: save a pending ticket_create request
  Proposals->>Audit: add a proposal_created line
  Audit-->>Proposals: saved history row
  Proposals-->>gate: proposal id
  gate->>validate: nothing to check, an answer already exists
  validate-->>Entry: AnswerRun with needs_escalation carrying the proposal id
  Entry-->>User: escalation and the pending proposal id
  User->>Entry: API key, the proposal id, and who is approving
  Entry->>Proposals: lock the pending row, then approve it
  Proposals->>Audit: add proposal_approved inside the transaction
  Proposals->>Tools: ticket_create(the saved arguments)
  Tools-->>Proposals: fixture result
  Proposals->>Audit: mark it executed and add a proposal_executed line
  Proposals-->>Entry: the executed proposal
  Entry-->>User: executed proposal
```

- **Question:** “Please issue a refund for customer cus_acme.”
- **First response:** the id of a pending `ticket_create` request, with escalation. No model call.
- **Later request:** an operator approves the id. The store records the decision and fixture result.
- **What actually changes:** proposal status and audit rows. No real refund is issued.
- **Other outcome:** rejection records the decision without running the ticket function.
- **Graph path for the initial request:** `gate → validate → END`.

### A local MCP client saves a ticket request

The MCP client calls `ticket_create`. `mcp_server.py` asks `proposals.py` to save a
pending row and a `proposal_created` audit event, then returns the id. The MCP process
cannot approve that id. An operator uses the terminal or HTTP approval path shown above.
Policy search and account reads call the same search and tool functions as the graph;
their returned text can still influence the client's model.

### Worked request 3: account facts followed by policy search

```mermaid
---
title: Account look-up before a policy answer
---
sequenceDiagram
  actor User
  participant CLI as deploydesk/cli.py
  box transparent answer.py graph
    participant gate
    participant plan
    participant act_tool
    participant observe
    participant act_retrieve
    participant generate
    participant validate
    participant review
  end
  participant Tools as tools.py and fixtures
  participant Retrieve as retrieve.py
  participant LLM as llm.py LLMClient

  User->>CLI: question naming a customer id
  CLI->>gate: question and model client
  gate->>plan: an ordinary question, nothing to approve
  plan->>act_tool: get_subscription fits and has not run
  act_tool->>Tools: get_subscription(cus_acme)
  Tools-->>act_tool: fixture facts, plan is Growth
  act_tool->>observe: tool result stored
  observe->>plan: 1 of 3 actions used
  plan->>act_retrieve: nothing retrieved yet, search using the plan name
  act_retrieve->>Retrieve: Growth-specific policy query
  Retrieve-->>act_retrieve: policy chunks with ids
  act_retrieve->>observe: chunks stored
  observe->>plan: 2 of 3 actions used
  plan->>generate: an account fact and policy text are both in
  generate->>LLM: prompt carrying chunks and tool results
  LLM-->>generate: JSON answer citing chunk ids
  generate->>validate: the draft and the chunks it was given
  validate->>review: checked draft and both kinds of evidence
  Note over review: no REVIEWER_MODEL is set in this example
  review-->>CLI: AnswerRun(answered) with both look-ups in the trace
  CLI-->>User: answer, citations, and trace
```

- **Question:** “Which feature of the current plan for cus_acme provides service-level agreement tracking?”
- **First look-up:** the subscription fixture says the plan is Growth.
- **Second look-up:** search includes that observed plan name.
- **Result:** the model receives both policy text and account facts; the CLI prints the answer and trace.
- **Graph path:** `gate → plan → act_tool → observe → plan → act_retrieve → observe → plan → generate → validate → review → END`.
- **Tool-error variant:** a timeout records the failed attempt and skips search and generation.
  Its path is `gate → plan → act_tool → validate → END`.

### Worked request 4: a retry still finds no evidence

This is the smaller, two-search case from the Python regression test in
[tests/test_answer.py](../tests/test_answer.py). The caller supplies `max_steps=2`,
`max_parse_attempts=1`, an empty retriever, and a stand-in model. It is not a CLI flag.

```mermaid
---
title: Two-search test that finishes with a refusal
---
sequenceDiagram
  actor User
  participant Caller as Python test caller
  box transparent answer.py graph
    participant gate
    participant plan
    participant act_retrieve
    participant observe
    participant generate
    participant validate
    participant abstain
  end
  participant Retrieve as retrieve.py
  participant LLM as llm.py LLMClient

  User->>Caller: a question the corpus does not cover
  Caller->>gate: question and model client
  gate->>plan: an ordinary question, nothing to approve
  plan->>act_retrieve: nothing retrieved yet
  act_retrieve->>Retrieve: policy query and k
  Retrieve-->>act_retrieve: an empty chunk list
  act_retrieve->>observe: 1 of 2 actions used
  observe->>plan: still no usable evidence
  plan->>generate: draft from what little there is
  generate->>LLM: prompt carrying the available chunks
  LLM-->>generate: an escalation draft with no citations
  generate->>validate: the draft and the chunks it was given
  validate->>plan: retrieval is empty, one action left, try again
  plan->>act_retrieve: a retry must fetch something new
  act_retrieve->>Retrieve: second policy query
  Retrieve-->>act_retrieve: still an empty chunk list
  act_retrieve->>observe: 2 of 2 actions used
  observe->>plan: still no usable evidence
  plan->>generate: draft again from what little there is
  generate->>LLM: prompt carrying the available chunks
  LLM-->>generate: another escalation draft with no citations
  generate->>validate: the draft and the chunks it was given
  validate->>abstain: still unsupported, record what was missing
  abstain-->>Caller: AnswerRun with abstained and missing evidence
  Caller-->>User: a refusal, plus a trace you can read
```

- **Question:** “Does DeployDesk sign HIPAA business associate agreements?”
- **First attempt:** the stand-in produces an answer despite an empty evidence list. Validation
  records missing evidence and sends the graph back for a search.
- **Second attempt:** the list is still empty and both allowed searches are used. The graph
  returns its own refusal instead of the stand-in's text.
- **Why the test matters:** it asserts a real failure outcome without paying a model or depending
  on how a particular corpus happens to rank that question.
- **Graph path:** `gate → plan → act_retrieve → observe → plan → generate → validate → plan → act_retrieve → observe → plan → generate → validate → abstain → END`.

### Worked request 5: a rejecting reviewer stops the answer

This is the two-review case from [tests/test_answer_review.py](../tests/test_answer_review.py).
The Python caller supplies one answer client, a separate rejecting reviewer client, and a fixed
policy passage. The reviewer setting is normally optional; this example injects the client.

```mermaid
---
title: Two rejected drafts end with a refusal
---
sequenceDiagram
  actor User
  participant Caller as Python test caller
  box transparent answer.py graph
    participant gate
    participant plan
    participant act_retrieve
    participant observe
    participant generate
    participant validate
    participant review
    participant abstain
  end
  participant Retrieve as fixed policy retriever
  participant LLM as answer model client
  participant Reviewer as reviewer model client
  Note over review: reviewer.py checks verdict fields and cited ids

  User->>Caller: a payment-deadline question
  Caller->>gate: question and two model clients
  gate->>plan: ordinary question
  plan->>act_retrieve: seek policy evidence
  act_retrieve->>Retrieve: policy query
  Retrieve-->>act_retrieve: one policy chunk
  act_retrieve->>observe: store the chunk
  observe->>plan: one action used
  plan->>generate: draft from the chunk
  generate->>LLM: answer prompt
  LLM-->>generate: first cited draft
  generate->>validate: check format and citation ids
  validate->>review: checked draft
  review->>Reviewer: draft and all available evidence
  Reviewer-->>review: revise with a reason
  review->>generate: one revision is allowed
  generate->>LLM: evidence, first draft, and critique as data
  LLM-->>generate: second cited draft
  generate->>validate: check the revised draft
  validate->>review: checked revision
  review->>Reviewer: revised draft and evidence
  Reviewer-->>review: revise again
  review->>abstain: the second rejection's reason
  abstain-->>Caller: refusal with both verdicts in the trace
  Caller-->>User: ask a billing specialist
```

- **Question:** “When is payment due?”
- **Evidence:** one fixed chunk says payment is due in ten days.
- **Result:** the second rejecting verdict sends the checked revision to `abstain`. The caller
  receives a refusal and a trace with two reviews, two drafts, and the reviewer's reason.
- **Graph path:** `gate → plan → act_retrieve → observe → plan → generate → validate → review → generate → validate → review → abstain → END`.

### Answer reviewer in the graph

[`reviewer.py`](../src/deploydesk/reviewer.py) is called by `answer.py` after code validation.
The call sends the question, all retrieved chunks, tool results with their arguments,
and the structured draft through the shared prompt-marker escape to a reviewer-only client.
The client comes from `configured_reviewer_llm_settings()` and `build_llm_client()`.
`RequestCalls` applies its existing time check and records billed tokens on the separate
`review` line, including a usable provider reply whose review JSON is rejected afterwards.

The returned `ReviewResult` can be saved as JSON. It carries the verdict, capped critique,
checked chunk ids, per-call usage, and whether the critique was shortened with its original
character count. Completion logs contain counts and the verdict, without the evidence or
critique text. Invalid replies raise `ReviewResponseError` inside the module. Provider and
deadline errors also leave the module. The answer graph returns the checked draft and marks
review skipped. If the second look fails, the graph returns the checked revision and keeps
the first rejection. The trace, saved case, and request log set
`unreviewed_after_revision` so the delivered revision cannot read as reviewer-approved.
`review_failure_reason` keeps one cause for counting skips, while
`review_failure_message` keeps the full adapter-written error when available. Other errors
retain only their type name. Invalid JSON and an invented verdict have separate causes.
A request-clock refusal uses `request_deadline_exhausted` so request logs can count it
separately from reviewer faults. A cut-off provider reply raises
`LLMTruncationError`, retaining available usage without returning a partial verdict or making
a larger retry.
The module checks and returns the verdict; `answer.py` chooses the graph route and limits
the request to two review calls.
Checking chunk ids proves that they were retrieved, not that the critique follows from them.
Prompt escaping keeps section markers inside data, not general instruction detection.
The [response and critique choices](adr/0033-standalone-reviewer-and-critique-cap.md)
explain what this callable can return. [The reviewer-failure decision](adr/0035-deliver-checked-drafts-when-review-fails.md)
explains why a checked revision still reaches the caller after a failed second look.

## Running evaluations and human review

This expands the evaluation command group in Level 2. It runs when no support caller is waiting.

### Three runners, three different kinds of evidence

| Runner | How it gets an answer | What the result tells us |
| --- | --- | --- |
| `product_mock` | Same graph with a stand-in model | Whether search, tools, traces, and code checks still work |
| `baseline_extract` | Extracts text directly from retrieved chunks | What the simpler approach achieves without the graph or model |
| `product_live` | Same graph with the configured paid model | How that model performed on this saved run |

- **Shared code:** `offline/eval.py` imports the answer functions; it does not call the deployed HTTP API.
- **Default setup:** evaluation refreshes the selected index. `--use-loaded-index` instead checks
  the stored load record and scores the existing index without replacing it.
- **Paid runs:** a person selects live mode and supplies prices. The Makefile's `eval-live`
  target selects local embeddings and Chroma; it is outside `make check`.
- **Saved evidence first:** per-case JSONL is written before the Markdown report so report-writing
  failure cannot discard the paid answer records.
- **Scope of proof:** a passing mock run is not evidence that a real model writes correct answers,
  and a Python evaluation does not test cloud access controls or network latency.
- **Questions for human adjudication:** `--adjudicate` explicitly selects question-only rows
  tagged with `defect_class`, and requires the paid answerer and `--report`. Tags in a labeled
  dataset do not select a different mode. This mode skips label-based grading and wanted-chunk
  searches. The saved records contain the answer, full trace, usage, and tool values joined
  through `offline/evidence.py` from the unchanged fixture snapshot during the run. Their separate
  report names keep them out of scored regression comparisons. These records await human
  decisions; the existing offline judge and improvement scanner accept labeled results only.
- **Interrupted paid runs:** both collection loops carry completed records to the CLI when
  a later case raises. With `--report`, it saves those records to the chosen JSONL or an
  `incomplete` filename, logs only the error type, and returns failure. It writes no normal
  report from an incomplete run. Python callers of `run_evaluations` can catch the public
  `IncompleteEvalError` to read completed records. This does not recover the failed case
  or its unknown usage.

### One saved run feeds the later reviews

| Step | Reads | Writes | Main modules |
| --- | --- | --- | --- |
| Evaluate | Dataset, selected index, fixtures, configured model or stand-in | Per-case JSONL and optional Markdown report | `offline/eval.py`, `answer.py`, `retrieve.py`, `schema.py` |
| Collect adjudication answers | Tagged questions, selected index, fixtures, paid answerer | Unscored answer records and runtime report | `offline/eval.py`, `answer.py`, `offline/evidence.py` |
| Judge saved answers | Exact saved retrieved text and matched fixture records | Model verdicts and a separately priced report | `offline/judge.py`, `offline/cited_chunks.py`, `offline/evidence.py`, `llm.py` |
| Prepare human review | The saved run and optional judge case ids | Worksheet, blank/carried labels, input hashes, sample ids | `offline/validation.py` |
| Compare labels | Completed human labels and the matching judge dump | Disagreement counts and rates in the judge report | `offline/validation.py` |
| Review answers offline | One labeled or question-only run, optional judge records and human decisions | Self-contained HTML; the browser exports separate human decisions | `offline/review_sheet.py`, `review_sheet.html` |

The offline sheet is a separate human reading step, outside the scoring and improvement
flows. `offline/review_sheet.py` reads the source file once, hashes those bytes, and embeds its
questions, saved policy text, and saved tool values in `review_sheet.html`. Older missing
policy or tool text stays missing; the sheet does not join today's fixtures.
The browser displays one case across three scrolling panes and exports claim support,
escalation necessity, and a note to a separate JSONL under `evals/adjudications/`.
Python and browser imports check the source SHA-256 and case ids before accepting decisions.
No scorer imports this reader or consumes its decision file. Current tool allowlists supply
the permitted-action text; they do not establish which version produced a historical run.
See [offline review steps](../README.md#test-option-6--review-saved-answers-offline).

The offline judge treats a cut-off verdict as a parse failure and spends its existing repair
call. Two cut-off replies record `parse_budget_exhausted` with their billed usage, rather
than `judge_client_error`. The repair instructions name the reply-limit failure. The previous
response section stays empty because the adapter retained no partial reply. The judge keeps
its own ordinary reply limit.

### Saved answers become a proposed fix

```mermaid
---
title: Saved evidence to a reviewed proposal
---
flowchart LR
  accDescr: Saved answers pass through judging, diagnosis and human review before a planner proposes a fix.
  Results["Per-case results dump"]
  Judge["Offline judge"]
  Diagnose["Diagnose saved failures"]
  Person["Person reviews recommendation"]
  Planner["Planner proposes fix"]
  Proposal["JSON and Markdown proposal"]
  Results --> Judge
  Results --> Diagnose
  Judge --> Diagnose
  Diagnose --> Person
  Person --> Planner
  Planner --> Proposal
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  classDef datastore fill:#A16207,stroke:#FCD34D,stroke-width:2px,color:#ffffff
  classDef person fill:#256B3E,stroke:#6EE7B7,stroke-width:2px,color:#ffffff
  class Judge,Diagnose,Planner container
  class Results,Proposal datastore
  class Person person
```

The offline judge and diagnosis both read the saved answer evidence; the arrows show review order.
The proposal stops for a person's plan approval before an implementer writes code.
The separate improvement section below covers implementation, measurement, and closure.

### What an evaluation record keeps

- **Answer evidence:** original question, answer, citations, exact retrieved text, tool trace,
  validation outcome, and escalation reason.
- **Search measurement:** candidate-pool ranks and wanted-chunk positions, including chunks
  outside the final answer window.
- **Run identity:** dataset, embedding mode/model, answer window, candidate count, load details,
  Git commit, working-tree state, and timestamp.
- **Cost:** provider token totals and the supplied prices for live runs. Judge cost stays separate.
- **Comparison:** a later report uses the earlier paired results to count rank movement and
  changed cases. Saved scores remain in `evals/reports/`, not copied into this guide.

### What the judge and human reviewer do

- **The judge does not rerun the graph or tools.** `offline/cited_chunks.py` prefers saved policy text;
  older records fall back to the corpus. `offline/evidence.py` resolves successful tool arguments
  against the supplied fixture snapshot without executing a tool.
- **Three model questions:** should the answer escalate, does retrieved policy text support it,
  and do the account facts support it? Citation membership alone does not answer these questions.
- **Failures remain visible:** judge output records incomplete verdicts and sample coverage.
  Repeated early provider failures can stop the run instead of spending the remaining budget.
- **Human sample:** failed cases and cases with tool calls are included, then seeded selection
  fills the 25-case sample. Extra code-versus-judge disagreements can be reviewed separately.
- **Unbiased worksheet:** it shows the question, answer, policy text, and tool facts while hiding
  dataset decisions, judge verdicts, prior pass/fail results, and selection reasons.
- **Label handling:** sampling can carry earlier escalation labels within the matching dated
  label file; it refuses to overwrite completed evidence decisions. It does not invent a
  cross-date label history.
- **Published rates:** completed human labels supply the three disagreement rates. Additional
  audit cases are listed separately. Saved input hashes tie the comparison to its actual files.
- **Re-running a judge:** refreshing the recorded judge hash checks labelled ids and preserves
  the human decisions; it does not relabel answers.

### Worked evaluation: score the already loaded index

```mermaid
---
title: Score an index and preserve the evidence
---
sequenceDiagram
  actor Developer
  participant Eval as offline/eval.py
  participant Store as selected index and load record
  participant Agent as answer.py in the eval process
  participant Model as configured live provider
  participant Files as results and reports
  Note over Eval,Files: schema.py defines saved records<br/>offline/judge.py and offline/validation.py later read these files<br/>offline/cited_chunks.py and offline/evidence.py supply their saved facts<br/>offline/review_sheet.py embeds evidence for offline human reading
  Developer->>Eval: select product_live and use-loaded-index
  Eval->>Store: check embedding settings against the saved load
  Store-->>Eval: matching load details
  Eval->>Agent: run one dataset question
  Agent->>Store: retrieve policy evidence
  Agent->>Model: draft from gathered evidence
  Model-->>Agent: response and token counts
  Agent-->>Eval: AnswerRun with the trace
  Eval->>Files: write per-case JSONL
  Eval->>Files: write the Markdown summary
```

- **Starting point:** an engineer has loaded the index whose ranking they want to measure.
- **Chosen path:** live evaluation with `--use-loaded-index`; this is deliberately different
  from the default reload path.
- **One case shown:** a policy question that needs one model draft. The runner repeats the
  process across its dataset; graph retries can add calls within a case.
- **Next reader:** the saved-answer judge reads that JSONL rather than buying the same answers again.
- **Offline reading:** the human sheet can read the same run and optional stored judge
  reasoning. Its browser export names the source hash and case id; replay against a
  changed run stops before applying any decisions.
- **How to run it:** [README evaluation options](../README.md#test-option-4--quality-scores-with-a-real-model)
  and [loaded-index comparisons](../README.md#using-one-line-chunk-summaries).

## Running the self-improvement loop

This expands the improvement command group in Level 2. It consumes the saved evaluation
and judge files described above; it does not run inside a support request.

- **Package:** `improvement_loop/` imports `deploydesk`; imports never go the other way.
- **Execution:** a sequence of commands with human review between stages. There is no worker
  polling a queue or automatic model-driven code deployment.
- **Two meanings of proposal:** a billing action lives in PostgreSQL; a proposed code fix lives
  in the improvement files. They have different callers, records, and approval steps.
- **Two meanings of planner:** `answer.py` plans evidence look-ups with Python rules. The
  offline planner prepares a code-change plan and implementer instructions for human review.
- **Own checks:** `make improvement-check` runs this package's lint, types, tests, and closed-case
  regression. The repository CI runs it alongside the agent's separate `make check`.

### From a failure to a measured fix

| Stage | Work and human decision | Saved result |
| --- | --- | --- |
| Diagnose and scan | Read the saved checks and judge verdicts; classify the failure. | Diagnosis and a review worksheet |
| Decide | A person approves or rejects the recommendation. | A dated decision event |
| Plan | A planner supplies the change kind, exact implementer prompt, and expected metric movement. | JSON and Markdown plan files |
| Approve plan | A person accepts the plan or sends it back. | Approval or rejection event |
| Brief and implement | Create a clean fix branch and approved brief; implementer changes code and runs checks. | Uncommitted patch on the fix branch |
| Check returned work | Reject protected-file edits and invalid branch state; record the patch and `make check` result. | Implemented event and patch details |
| Measure | Compare two full saved runs of the fixed comparison set and run free regression. | Six rates, changed cases, and predicted-versus-observed movement |
| Close or replan | Require the corrected case to pass; answer-meaning cases also need the paid loop judge. | Closed regression label or another plan |

### Records and the commands that own them

- **`diagnose.py`:** assigns failure classes from saved data without a model or tool call.
- **`improve scan` / `decide`:** write and read review worksheets. Only the decision fields are
  accepted back; displayed evidence is not treated as editable source data.
- **`improve plan` / `approve-plan`:** save the planner's exact instruction and the person's
  decision before implementation starts. Rejected plans stay in the history.
- **`improve brief` / `ingest`:** create the fix branch and check its returned patch. Protected
  paths include evaluation inputs, saved results, human labels, and improvement history.
  The commands do not commit or merge.
- **`improve measure`:** compares complete before-and-after runs on the unchanged 53-case
  `evals/datasets/comparison_53.jsonl`. Agent evaluations use the growing
  `evals/datasets/ring1_cases.jsonl`; the regression dataset is kept separate.
- **`improve close`:** records a corrected case in `improvement_loop/data/regression_cases.jsonl`.
  An answer-meaning case first writes a pending input for a human-run live evaluation and
  `improvement_loop.judge`; the latter adds the reviewer's required-answer check to the base judge.
- **`improve view` / `next`:** rebuild readable case views and identify who needs to act next.
- **Current files:** `improvement_loop/data/loop/events.jsonl` stores dated events; `cases.jsonl`
  and `cases.md` are rebuilt views. Plans live in `improvement_loop/data/proposals/`.
- **Scratch work:** `IMPROVEMENT_LOOP_DIR` moves working files outside the repository; the Git
  branch still belongs to this repository. Details stay in the README.
- **Re-test calculations:** `retest.py` reads saved runs and calculates frozen-case rates
  and changed case outcomes for `improve measure`.

### Worked improvement: correct a renewal-refund answer

```mermaid
---
title: A reviewed fix for a saved refund-answer failure
---
sequenceDiagram
  actor Person
  participant Planner
  participant Implementer
  participant Evidence as paid live run + agent judge
  participant LoopJudge as improvement_loop/judge.py
  participant Files as loop and eval files
  Note over Person,Files: improvement_loop/improve.py runs the reviewed commands<br/>improvement_loop/diagnose.py classifies failures<br/>improvement_loop/proposals.py checks plans<br/>improvement_loop/artifacts.py checks returned patch paths

  Note over Files: improvement_loop/config.py selects the work directory<br/>improvement_loop/schema.py defines the saved records<br/>improvement_loop/retest.py calculates rates and case changes
  Note over Evidence,Files: a saved paid live run and its judge run already exist
  Person->>Files: scan and diagnose saved evidence as unsupported answer
  Files->>Person: worksheet with the recommended change
  Person->>Planner: approve the recommendation, ask for a plan
  Planner->>Files: words-only plan - state the 14-day refund window
  Person->>Implementer: approve the plan, hand over the fix branch
  Implementer->>Files: retrieval + wording change on fix/renewal-refund-window
  Person->>Evidence: ingest the patch, run before-and-after on the frozen 53
  Evidence->>Files: case now passes, answer_groundedness rose as predicted
  Person->>LoopJudge: answer-meaning case - check sentence and answer support
  LoopJudge->>Files: sentence met, policy text supported, no tool call
  Person->>Files: close appends the case + sentence to regression_cases.jsonl
  Note over Files: make improvement-check re-runs it<br/>with the stand-in model
```

- **Saved failure:** the answer says renewal charges cannot be refunded, although the saved
  policy evidence gives a 14-day window. This is an illustrative case, not a new measured result.
- **First decision:** a person agrees that the saved failure is worth fixing.
- **Second decision:** the person approves a concrete plan and its expected measurement before
  the implementer changes the answer code.
- **Measurement:** a person produces the paid comparison runs. The command compares their saved
  results; it does not launch those paid runs by itself.
- **Meaning check:** the loop judge checks that the recorded answer meets the reviewer's
  required statement about the 14-day window. It also saves the base judge's verdicts
  on whether the policy text and tool result support the answer. The close requires each
  verdict to be `supported` or `not_applicable`.
- **Later regression:** the free stand-in run checks the saved labels and mechanics. It does
  not prove that a live model will keep producing the corrected wording.
- **Failure or rejection:** the case stops or returns for another plan. Those branches are
  described in the stage table rather than folded into the example sequence.
- **How to run it:** [README improvement workflow](../README.md#the-self-improvement-loop).

## Preparing data and starting the service

This expands the preparation command group and service startup from Level 2. Loading the
corpus happens before questions; a request searches the prepared index instead of rebuilding it.

### Policy documents become a search index

- **Inputs:** synthetic documents in `data/corpus/`, document replacement metadata, and optional
  checked summary lines from `data/chunk-summaries.jsonl`.
- **Loader:** `ingest.py` reads documents, splits chunks, checks any summary file, embeds the
  search text, writes the selected store, and records the completed load.
- **Embeddings:** hash mode needs no download. Local mode uses FastEmbed with a cached ONNX model;
  ingestion may download it, but request-time embedding requires the cache to be present.
- **Store implementations:** the loader writes Chroma or PostgreSQL. Both expose the retrieval
  types in `retrieval/store.py`; changing store selection does not create another answer path.
- **Replacement labels:** every chunk keeps `status` and `replaced_by`. Every load creates
  those two columns in the PostgreSQL search table.
- **Load identity:** mode, model, time, optional summary file, and hash are recorded beside the
  Chroma index or in the PostgreSQL one-row load table.
- **Matching settings:** a change of embedding mode/model requires a matching new index and
  request-time configuration. A local PostgreSQL load must also use the current checked summary
  file. The Chroma files on two machines are not automatically shared.

### How a request ranks those chunks

- **Retrieve candidates:** embed the question and ask the selected store for more candidates
  than the final answer window needs.
- **Combine two rankings:** rank candidates by vector distance and by rarity-weighted word
  overlap, then combine their positions. Raw vector and word scores are not added together.
- **Prefer current policy:** move a replaced chunk down when a chunk from its replacement is
  also present among the candidates. Save the earlier combined position as `base_rank`.
- **Return the answer window:** send the top selected chunks to the graph and retain their ids
  for citation checks. Evaluation can separately record the full candidate pool.
- **Why measure again:** corpus changes, embedding changes, and summary changes can all alter
  ranking. Past scores do not establish the quality of the next index.

### Summary writing is a separate paid job

- **Writer:** `offline/chunk_summaries.py` sends the whole source document and selected chunk to the
  configured model to obtain one short summary line.
- **Human decision:** the writer requires explicit confirmation before paid calls. The loader
  imports no model client and does not generate these lines during ingestion.
- **Restart:** each completed call is checkpointed to a `.partial` file. Restart checks the
  model and full-corpus hash before reusing completed work.
- **Cut-off summary:** the writer repeats the original prompt once with the configured larger
  reply limit. If that call also fails, the writer stops and keeps completed chunks.
  The paid-call preview reports both ordinary calls and the maximum with retries.
- **Final file:** replace the adopted output only after every chunk succeeds. Each line has a
  chunk-text hash; `chunk_summary_file.py` checks that the file covers the current chunks.
- **Default use:** local-embedding loads use the adopted lines unless disabled. Hash-mode loads
  stay plain unless a summary file is explicitly selected.
- **Effect on search:** a checked line is placed before the chunk for embedding and stored word
  search. The exact prefixed text is saved in later evaluation evidence.

### Worked preparation: write, load, then measure summaries

```mermaid
---
title: Write summaries, load them, and measure that index
---
sequenceDiagram
  participant Dev
  participant Writer as offline/chunk_summaries.py
  participant Model as llm.py LLMClient
  participant Files as summary file, index, and reports
  participant Ingest as ingest.py
  participant Eval as offline/eval.py

  Dev->>Writer: confirm one paid call per current chunk
  Writer->>Model: whole document and selected chunk
  Model-->>Writer: one summary line
  Writer->>Files: checkpoint each completed paid call with the full-corpus hash
  Writer->>Files: replace final file after every chunk succeeds
  Dev->>Ingest: run a local-embedding load for either store
  Note over Ingest: chunk_summary_file.py<br/>checks coverage and hashes
  Ingest->>Files: read checked lines and write chunks plus a load record
  Dev->>Eval: score the loaded index
  Eval->>Files: check mode and model, then write rank evidence with exact retrieved text
```

- **First:** the person counts and confirms the paid summary work.
- **Then:** ingestion checks hashes and loads either store using matching local embeddings.
- **Finally:** evaluation selects `--use-loaded-index` to measure those exact chunks and save
  rank evidence. A plain comparison load uses the documented opt-out for summaries.
- **Commands:** [README summary workflow](../README.md#using-one-line-chunk-summaries).

### Database setup and image startup

- **Governance setup:** `governance.py` invokes the proposal/audit schema setup before saving an
  action. Request handling does not create those tables.
- **Search loading:** ingestion replaces the policy contents; it is not a harmless readiness probe.
- **Image build:** installs the package, downloads the local embedding model to
  `/app/.fastembed`, and creates the image-local Chroma index with that model and the checked
  summary lines. A later process starts the API; building the image does not start a server.
- **Cloud preparation:** a person loads Cloud SQL through the local proxy. Deploying code does
  not automatically load the policy documents into the selected PostgreSQL database.

### Worked startup: build once, then start the server

```mermaid
---
title: Build the image before starting Uvicorn
---
sequenceDiagram
  actor Developer
  participant Build as Docker build
  participant Image as application image
  participant Runtime as Docker or Cloud Run
  participant API as Uvicorn and FastAPI
  Note over Developer: governance.py creates action tables before use
  Developer->>Build: build from the Dockerfile
  Build->>Image: copy src and synthetic data, install package
  Build->>Image: download the local embedding model into its runtime cache
  Build->>Image: create the local Chroma index with that model and summary lines
  Build-->>Developer: finished image
  Developer->>Runtime: start the image with runtime settings
  Runtime->>API: run the image command on PORT
  API-->>Runtime: server is listening
```

- **What is reused:** the packaged FastAPI entry point is the same for Docker and Cloud Run.
- **What changes at startup:** environment values choose the search store, provider, and access keys.
- **What has to exist first:** the selected index and any proposal tables needed by the workload.
- **Scope:** the sequence omits cloud provisioning and secret delivery; those are explained
  in [option 4](#option-4-cloud-run-hosts-that-server-privately).

### Worked readiness check

```mermaid
---
title: Readiness checks the selected search store
---
sequenceDiagram
  actor Platform
  participant API as app.py /health
  participant Config as config.py
  participant Summaries as data/chunk-summaries.jsonl
  participant Store as the configured VectorStore adapter

  Platform->>API: GET /health
  API->>Config: selected store, embedding mode, and embedding model
  API->>Store: if PostgreSQL, read the completed load record
  Store-->>API: loaded mode, model, and summary hash, or skip for Chroma
  API->>Summaries: if local PostgreSQL, hash the checked summary file
  Summaries-->>API: expected summary hash
  API->>Store: one minimal read query
  Store-->>API: one policy row, no rows, or an error
  API-->>Platform: 200 ready, or 503 degraded JSON
```

- **Caller:** an engineer or a platform explicitly configured to probe `/health`.
- **Work:** `app.py` loads the configured local embedder, compares PostgreSQL's completed-load
  mode and model when PostgreSQL is selected, checks the summary-file hash for local loads, and
  asks the store for one row. This makes no paid model call and never downloads the embedding
  model.
- **Outcome:** 200 when ready, or 503 with degraded details when the check fails.
- **Limits:** search readiness is not a test of model credentials, answer quality, or every
  governance table. A healthy search index does not prove the approval workflow is ready.
- **Access:** the application API key is not required. Private cloud invocation permissions
  still apply when hosted on Cloud Run.

## Module reference

- [`src/deploydesk/offline/review_sheet.py`](../src/deploydesk/offline/review_sheet.py) - reads saved answers and optional judge records, checks imported human decisions against the source hash, and embeds data in the [HTML template](../src/deploydesk/offline/review_sheet.html). The [command shim](../src/review_sheet.py) exposes this offline reader. Browser exports stay separate from scoring. Contracts: its docstrings.

Paths below are the final lookup step after choosing a workflow. Modules under `src/` that
only forward to `deploydesk` keep documented commands working; they are not extra services.
Exact contracts remain in docstrings.

The seven modules under `src/deploydesk/offline/` run only from developer commands or the
separate improvement loop. Shared settings, saved record shapes, policy loading, and search
stay beside the request code because both request and offline paths use them. The import
check in `tests/test_agent_offline_imports.py` catches a request module importing an
offline module or a new request module that no entry command reaches.

- [`src/deploydesk/__init__.py`](../src/deploydesk/__init__.py) - marks the package. Contracts: its docstring.

- [`src/deploydesk/offline/__init__.py`](../src/deploydesk/offline/__init__.py) - marks the offline command package. Contracts: its docstring.

- [`src/deploydesk/app.py`](../src/deploydesk/app.py) - parses HTTP requests, serves the approval routes behind the key check, wires the pieces together, and reports whether the store holds a row written with the selected embedding settings. Its FastAPI lifespan startup adds a root stderr handler when none exists and raises `deploydesk.obs` to INFO. Importing the module does not configure logging. Answering stays in the graph. Contracts: its docstrings.

- [`src/deploydesk/auth.py`](../src/deploydesk/auth.py) - checks the HTTP API key and counts each key's requests inside this one process. It has nothing to do with answering. Contracts: its docstrings.

- [`src/deploydesk/cli.py`](../src/deploydesk/cli.py) - parses arguments, prints results to the terminal, and runs the local approve and reject commands. Answering stays in the graph. Contracts: its docstrings.

- [`src/deploydesk/config.py`](../src/deploydesk/config.py) - reads every setting from the environment: separate answerer, reviewer, and judge provider, model, key, endpoint, reply cap and its API field, and request values, plus retrieval, store, embedding, and data-file settings. Contracts: its docstrings.

- [`src/deploydesk/answer.py`](../src/deploydesk/answer.py) - the plan-act-observe graph with its three-action limit, the answer check that retries or gives up, and the optional review node that accepts a checked draft or routes it to one revision, more evidence, or a handoff. It also owns the simple text-extraction baseline. Contracts: its docstrings.

- [`src/deploydesk/retrieve.py`](../src/deploydesk/retrieve.py) - turns a question into a vector, asks the store for more candidates than needed, merges vector and rarity-weighted word rankings by position, logs what came back, and makes the shared ranked retrieval trace step. Contracts: its docstrings.

- [`src/deploydesk/retrieval/__init__.py`](../src/deploydesk/retrieval/__init__.py) - marks the retrieval adapter package. Contracts: its docstring.

- [`src/deploydesk/retrieval/store.py`](../src/deploydesk/retrieval/store.py) - the shared interface every vector store implements, plus raw candidates and completed-load details used by Chroma, PostgreSQL, and evaluation. Contracts: its docstrings.

- [`src/deploydesk/retrieval/chroma_store.py`](../src/deploydesk/retrieval/chroma_store.py) - sets up the Chroma client, keeps the requested count in range, and unpacks Chroma's results. Contracts: its docstrings.

- [`src/deploydesk/retrieval/pgvector_store.py`](../src/deploydesk/retrieval/pgvector_store.py) - creates the PostgreSQL chunk table and one-row load table, replaces both on each load, reads stored chunks and load details, and converts distances to scores. Contracts: its docstrings.

- [`src/deploydesk/ingest.py`](../src/deploydesk/ingest.py) - reads the documents, splits them into chunks, adds the adopted lines to local-embedding loads unless asked not to, embeds the result, writes it to the selected store, and records each Chroma or PostgreSQL load where that store keeps its record. Hash-mode loads stay plain when no summary file is named. Contracts: its docstrings.

- [`src/deploydesk/chunk_summary_file.py`](../src/deploydesk/chunk_summary_file.py) - owns the adopted file path and reads and writes its source record, one-line summaries, and current-text hashes. It imports no language-model client. Contracts: its docstrings.

- [`src/deploydesk/offline/chunk_summaries.py`](../src/deploydesk/offline/chunk_summaries.py) - asks the configured model for one line per current chunk after a person confirms the paid run, saves each completed call for restart, and replaces the final file only when all chunks succeed. It does not load an index or run an eval. Contracts: its docstrings.

- [`src/deploydesk/governance.py`](../src/deploydesk/governance.py) — the operator command that creates the proposal and history tables in PostgreSQL before anything uses them. Contracts: its docstrings.

- [`src/deploydesk/mcp_server.py`](../src/deploydesk/mcp_server.py) - runs the local stdio MCP server, exposes search and allowlisted reads, and saves ticket requests through `proposals.py`. It offers no approval or execution call. Contracts: its docstrings.

- [`src/deploydesk/embeddings.py`](../src/deploydesk/embeddings.py) - the two ways of turning text into vectors — the fast stand-in and the cached local ONNX model — each with a fixed vector length. Contracts: its docstrings.

- [`src/deploydesk/tools.py`](../src/deploydesk/tools.py) - owns the live fixture directory, runs the read-only look-ups, checks their fixture dates, maps read failures to named reasons, and separately holds the write action that only an approval can trigger. Contracts: its docstrings.

- [`src/deploydesk/proposals.py`](../src/deploydesk/proposals.py) - moves a saved proposal between states in PostgreSQL, runs its approved fixture action once, and reads back its history. Contracts: its docstrings.

- [`src/deploydesk/audit.py`](../src/deploydesk/audit.py) - creates the history table and adds one row per event. There is no code path that updates or deletes a row. Contracts: its docstrings.

- [`src/deploydesk/request_calls.py`](../src/deploydesk/request_calls.py) - counts draft, repair, and review calls within one request and reads provider token deltas and HTTP-send counts, including calls given more reply room after a cut-off answer. The graph passes the same recorder through generation and repair; terminal traces carry its totals into HTTP logs, eval records, and saved loop cases. Older traces retain unknown counts. Contracts: its docstrings.

- [`src/deploydesk/reviewer.py`](../src/deploydesk/reviewer.py) - reviews a checked draft beside all available chunks and tool results using a separate model client and the request recorder. `answer.py` calls it and routes the returned verdict. It names an invented verdict separately from invalid JSON, checks cited ids, and returns the capped critique with usage and truncation fields. See [answer reviewer in the graph](#answer-reviewer-in-the-graph). Contracts: its docstrings.

- [`src/deploydesk/llm.py`](../src/deploydesk/llm.py) - owns the `anthropic` and `openai` provider registry behind `LLMClient` and extracts JSON object text for answer and judge callers; `cli.py`, `app.py`, `offline/eval.py`, `offline/judge.py`, and `offline/chunk_summaries.py` all build clients through it. DeepSeek and Moonshot/Kimi use the `openai` builder with their own base URL and configured reply-cap field. [ADR-0022](adr/0022-runtime-model-provider-registry.md) records the registry and how optional model settings reach the SDK. Contracts: its docstrings.

- [`src/deploydesk/prompting.py`](../src/deploydesk/prompting.py) - loads one named prompt file from the package, rejects missing or unknown fields, and escapes ordinary values before inserting them. Contracts: its docstrings.

- [`src/deploydesk/prompts/`](../src/deploydesk/prompts/) - holds eight text files: answer draft, answer revision, answer repair, reviewer, judge, judge repair, summary, and loop meaning. The offline loop reads its meaning-check prompt through `deploydesk.prompting`. [ADR-0038](adr/0038-packaged-prompts-and-default-escaping.md) explains the file and escape choices.

- [`src/deploydesk/obs.py`](../src/deploydesk/obs.py) - writes the HTTP request line and owns the approved fields for it and the answer-graph trace line, including question and answer text only when configured, and never copying tool argument values. Contracts: its docstrings.

- [`src/deploydesk/schema.py`](../src/deploydesk/schema.py) - the typed shapes for an answer, a citation, a trace with retrieval steps and exact retrieved text, tool results, escalation reason, saved eval and judge records, and the write-approval proposal records, plus the shared JSONL case-id loader and the rule that names a missed or unnecessary escalation. The self-improvement loop's shapes live in `improvement_loop/schema.py`, not here. Contracts: its docstrings.

- [`src/deploydesk/offline/cited_chunks.py`](../src/deploydesk/offline/cited_chunks.py) - gives the judge and label worksheet exact saved retrieved text, falls back to the corpus for older results, and renders retrieved chunks with agent citation marks. Contracts: its docstrings.

- [`src/deploydesk/offline/evidence.py`](../src/deploydesk/offline/evidence.py) - resolves saved successful tool calls against a caller-supplied fixture directory without executing a tool. Contracts: its docstrings.

- [`src/deploydesk/offline/eval.py`](../src/deploydesk/offline/eval.py) - loads and grades labeled JSONL cases, including closed regression labels when requested. It also collects tagged, question-only cases for later human adjudication without grading them. Both use the same paid answer path and index checks. Labeled reports retain full candidate-pool ranks and compare matching earlier scores; adjudication reports retain answers and joined fixture values under separate filenames. Contracts: its docstrings.

- [`src/deploydesk/offline/judge.py`](../src/deploydesk/offline/judge.py) - reads a saved live eval dump, the retrieved policy set, and resolved fixture evidence, then writes a separately priced typed review of the escalation, retrieved-text, and tool checks. It renders human-label rates only when the caller supplies them. It never calls the answer graph. The loop's answer-meaning check lives in `improvement_loop/judge.py`. Contracts: its docstrings.

- [`improvement_loop/diagnose.py`](../improvement_loop/diagnose.py) - classifies one saved eval failure from trace, code, and judge fields. It does not call a model or the answer graph. Contracts: its docstrings.

- [`improvement_loop/artifacts.py`](../improvement_loop/artifacts.py) - shares artifact-directory checks, Markdown fences that contain saved text, and Git patch-file names. `diagnose.py`, `improve.py`, `proposals.py`, and `schema.py` call it. Contracts: its docstrings.

- [`improvement_loop/proposals.py`](../improvement_loop/proposals.py) - checks and writes one planner-created review file and its generated Markdown view under `improvement_loop/data/proposals/`. It does not apply a patch. Contracts: its docstrings.

- [`improvement_loop/retest.py`](../improvement_loop/retest.py) - calculates frozen-case rates and changed case outcomes from saved JSONL for `improve measure`. Contracts: its docstrings.

- [`improvement_loop/improve.py`](../improvement_loop/improve.py) - writes the typed review worksheet, records dated recommendation and plan decisions, writes an approved implementer brief, checks the returned branch patch, compares two frozen-set runs, checks and adds closed cases to the separate regression file, and rebuilds the per-case views. It does not call a paid model, commit, or merge code. Contracts: its docstrings.

- [`improvement_loop/schema.py`](../improvement_loop/schema.py) - the typed shapes used only by the loop: diagnosis, proposal, review decision, lifecycle event, before-and-after measurement, the closed-case reviewer sentence, and the loop judge verdict. Contracts: its docstrings.

- [`improvement_loop/config.py`](../improvement_loop/config.py) - resolves the loop's working directory, defaulting to `improvement_loop/data/loop` and refusing any other in-repository location. Contracts: its docstrings.

- [`improvement_loop/judge.py`](../improvement_loop/judge.py) - runs the agent's base judge for a closing case, then adds one paid check of whether the recorded answer meets the reviewer's required sentence. A person runs it. Contracts: its docstrings.

- [`src/deploydesk/offline/validation.py`](../src/deploydesk/offline/validation.py) - chooses saved eval cases for escalation and evidence labels, adds optional judge-versus-code audit cases without exposing them, carries old escalation labels into the new shape without replacing completed evidence labels, writes the hashes and evidence worksheet, then compares completed labels with a judge dump. It makes no model or network call. Contracts: its docstrings.

- [`src/app.py`](../src/app.py) - keeps the milestone's `uvicorn src.app:app` command pointed at the package FastAPI app. Contracts: its docstring.

- [`src/cli.py`](../src/cli.py) - keeps the milestone's `python3 -m src.cli` command pointed at the package CLI. Contracts: its docstring.

- [`src/eval.py`](../src/eval.py) - keeps the milestone's `python3 -m src.eval --report` command pointed at the package eval runner. Contracts: its docstring.

- [`src/judge.py`](../src/judge.py) - keeps the human-run `python3 -m src.judge` command pointed at the package judge runner. Contracts: its docstring.

- [`src/validate.py`](../src/validate.py) - keeps the human-run `python3 -m src.validate` command pointed at the package validation runner. Contracts: its docstring.

- [`src/ingest.py`](../src/ingest.py) - keeps the milestone's `python3 -m src.ingest` command pointed at the package ingestion command. Contracts: its docstring.

- [`src/summarize_chunks.py`](../src/summarize_chunks.py) - keeps the human-run `python3 -m src.summarize_chunks` command pointed at the package summary command. Contracts: its docstring.

- [`src/governance.py`](../src/governance.py) - keeps the operator's `python3 -m src.governance` command pointed at the table-creation command in the package. Contracts: its docstring.

## Decision records and further reading

The diagrams show structure; these records explain the choices behind it.

- **Request timing and cost:** [time checks and model-call counts](adr/0031-request-time-limits-and-model-call-counts.md).
  [Cut-off replies and repair allowances](adr/0032-cut-off-replies-and-repair-allowances.md)
  supersedes the five-number trace description with six counts for each of draft, repair,
  and review.

- **Request logging:** [optional question and answer text](adr/0029-optional-request-text-logging.md).

- **Foundations:** [initial search store](adr/0001-vector-store-chroma.md),
  [original answer loop](adr/0002-framework-free-loop.md),
  [model-drafted answers](adr/0003-llm-grounded-answerer.md), and
  [action limits and refusal](adr/0004-bounded-autonomy-fail-closed.md).
- **Serving and data:** [FastAPI](adr/0006-http-surface-fastapi.md),
  [pgvector](adr/0005-served-pgvector-store.md), and
  [Cloud SQL access](adr/0007-cloud-run-cloud-sql-socket-private-access.md).
- **Answering:** [LangGraph](adr/0009-langgraph-orchestrator.md),
  [answer checks](adr/0011-runtime-validator.md),
  [injection checks](adr/0013-deterministic-injection-escalation.md), and
  [fixture dates](adr/0014-stale-account-data.md).
- **Approved actions:** [proposal and execution flow](adr/0010-write-path-governance.md) and
  [separate schema setup](adr/0012-governance-schema-migration.md), and
  [local MCP proposal access](adr/0040-local-mcp-proposals.md).
- **Search:** [embedding modes](adr/0008-local-embedding-model.md),
  [image-time model download](adr/0036-download-embedding-model-during-image-build.md),
  [deployed search cutover and rollback](adr/0037-deployed-search-cutover-and-rollback.md),
  [replacement ordering](adr/0017-retrieval-supersession.md),
  [rank combination](adr/0018-retrieval-rank-fusion.md),
  [summary lines](adr/0019-chunk-summary-retrieval.md), and
  [PostgreSQL load records](adr/0020-postgresql-summary-load-record.md).
- **Model review:** [offline judge](adr/0015-offline-llm-judge.md),
  [standalone reviewer and critique cap](adr/0033-standalone-reviewer-and-critique-cap.md),
  [review routes and call limits](adr/0034-review-after-code-checks.md),
  [reviewer failures](adr/0035-deliver-checked-drafts-when-review-fails.md),
  [saved evidence](adr/0016-retrieved-set-judge.md),
  [answerer and judge models](adr/0026-answerer-and-judge-models.md), and
  [provider registry](adr/0022-runtime-model-provider-registry.md), and
  [packaged prompts](adr/0038-packaged-prompts-and-default-escaping.md).
- **Improvement:** [review workflow](adr/0021-self-improvement-loop.md),
  [offline command package](adr/0039-offline-commands-inside-agent-package.md),
  [case views](adr/0023-proposal-intent-and-case-views.md),
  [removed patch-first commands](adr/0041-remove-unused-patch-first-commands.md),
  [planner review](adr/0024-planner-prompt-and-plan-review.md),
  [returned patch checks](adr/0025-implementer-branch-and-return-check.md),
  [separate datasets](adr/0027-separate-regression-and-comparison-sets.md),
  [paid answer support](adr/0042-require-answer-support-to-close-paid-cases.md),
  [fixed comparison input](adr/0030-fixed-comparison-dataset.md), and
  [separate package](adr/0028-detach-self-improvement-loop.md).
- **Risks and limits:** [threat model](threat-model.md) and
  [current quality gaps](../README.md#where-it-currently-falls-short).

## Which version of the system this describes

This guide describes the current checkout. Its measurements were recorded at the
`m6-ring5` tag; moving the prompt text preserved the recorded model requests.
It includes request time checks, model-call accounting, the optional answer
reviewer and its revision routes, saved review evidence, and the deployed local-embedding
search path. The [reviewer comparison](../evals/reports/2026-09-20-t12-reviewer-comparison.md)
failed the agreed acceptance rule, so review stays off by default. The
[deployment report](../evals/reports/2026-09-19-deployed.md) records the checked Cloud Run
revision and search settings. The tagged commit is `a334c80`.

No improvement case has closed end to end. [Milestone 07](../dev/milestones/milestone-07-close-the-loop.md)
owns that measurement. [Worked improvement: correct a renewal-refund answer](#worked-improvement-correct-a-renewal-refund-answer)
is an illustration, not a measured success.
