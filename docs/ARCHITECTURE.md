# DeployDesk - Architecture

## What it does
DeployDesk answers billing and subscription support questions for a made-up B2B SaaS
company. It searches a fixed set of policy documents, looks up account facts through a short
list of approved read-only tools, asks the model to answer only from what it found, and
returns the answer with citations and a short trace of what it did.

It works in a loop, and it sees the result of each search or look-up before choosing the
next one. It gets at most three of them per question. Once the model drafts an answer, plain
code — not another model — checks whether the retrieved text actually backs it up. An
unsupported draft goes back for another look-up inside that same limit of three; if the
evidence still isn't there, the agent records what was missing and declines to answer.

A request to *change* something never runs on its own. It becomes a saved request plus a
permanent record of who asked. An operator with their own credentials then either approves
it — which runs the action exactly once — or rejects it for good.

## Runtime map  (only what a request flows through - collapse plumbing)
```mermaid
flowchart LR
  User[User] --> Surface[app.py /query + auth.py, or cli.py]
  Surface --> Graph[answer.py compiled LangGraph]
  Graph -. gate returns escalated AnswerRun .-> Surface
  Graph --> Retrieve[retrieve.py + retrieval adapters]
  Retrieve --> Graph
  Graph --> Tools[tools.py + fixtures]
  Tools --> Graph
  Graph -. write intent .-> Proposals[proposals.py]
  Surface -. authenticated approval, rejection, or audit read .-> Proposals
  Proposals --> Audit[audit.py + PostgreSQL]
  Audit --> Proposals
  Proposals -. approved fixture write .-> Tools
  Tools --> Proposals
  Proposals --> Graph
  Graph --> LLM[llm.py LLMClient]
  LLM --> Graph
  Graph -- AnswerRun --> Surface
```

Left out of the runtime map, because a request touches them everywhere and drawing them
would hide the shape: `config.py` reads environment variables and finds data files for the
CLI, HTTP, model, ingest, and retrieval code; `app.py` puts the `auth.py` check in front of
HTTP `/query` and the proposal routes, so CLI calls and `/health` probes skip it;
`embeddings.py` turns text into vectors for ingest, retrieval, and the baseline, using the
`hash` default or the cached `local` ONNX model; `obs.py` is the structured HTTP
request-logging code; and `src/app.py`, `src/cli.py`, `src/eval.py`, `src/ingest.py`, and
`src/governance.py` are one-line shims that keep the documented commands working.
`governance.py` is the operator command that creates the tables before any of this runs, and
`proposals.py` only reads `DATABASE_URL` once the graph has spotted a change request — so an
ordinary question never needs the proposal database at all.

Why these pieces were chosen: the vector store in
[ADR-0005](adr/0005-served-pgvector-store.md), whose Cloud SQL connection consequence is
replaced by [ADR-0007](adr/0007-cloud-run-cloud-sql-socket-private-access.md); the HTTP
framework in [ADR-0006](adr/0006-http-surface-fastapi.md); the embedding modes and why
switching them means re-loading the documents in
[ADR-0008](adr/0008-local-embedding-model.md); the graph and its typed trace in
[ADR-0009](adr/0009-langgraph-orchestrator.md), which replaces the earlier framework-free
loop; the answer check with its retry and its give-up path in
[ADR-0011](adr/0011-runtime-validator.md); the propose-approve-run-record sequence in
[ADR-0010](adr/0010-write-path-governance.md); and the rule that keeps table creation out of
request handling in [ADR-0012](adr/0012-governance-schema-migration.md).

## Agent graph

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	gate(gate)
	plan(plan)
	act_retrieve(act_retrieve)
	act_tool(act_tool)
	observe(observe)
	generate(generate)
	validate(validate)
	abstain(abstain)
	act_retrieve -.-> observe;
	act_retrieve -.-> validate;
	act_tool -.-> observe;
	act_tool -.-> validate;
	gate -.-> plan;
	gate -.-> validate;
	generate --> validate;
	observe --> plan;
	plan -. &nbsp;retrieve&nbsp; .-> act_retrieve;
	plan -. &nbsp;tool&nbsp; .-> act_tool;
	plan -.-> generate;
	plan -.-> validate;
	validate -.-> abstain;
	validate -.-> plan;
	classDef default fill:#f2f0ff,line-height:1.2
```

- `gate`: a read-only question goes to `plan`. A request to change something saves a pending proposal first, then goes to `validate`. A blank question goes straight to `validate`.
- `plan`: picks `retrieve`, `tool`, or `generate` — or goes to `validate` when the three-action limit is used up.
- `act_retrieve` / `act_tool`: an action that works goes to `observe`; a look-up that raises is caught and goes straight to `validate`.
- `validate`: sends a retry back to `plan`, a dead end to `abstain`, or a finished answer to the end.

## Build / eval map  (offline, developer-facing)
```mermaid
flowchart LR
  SrcCLI[src/cli.py] --> CLI[deploydesk/cli.py]
  SrcEval[src/eval.py] --> Eval[deploydesk/eval.py]
  SrcIngest[src/ingest.py] --> Ingest[deploydesk/ingest.py]
  SrcGovernance[src/governance.py] --> Governance[deploydesk/governance.py]
  Dockerfile[Dockerfile] --> InstalledApp[installed deploydesk package]
  Dockerfile --> Data[(data/corpus + data/fixtures)]
  Dockerfile --> Ingest
  InstalledApp --> API[deploydesk/app.py]
  API --> Obs[obs.py]
  Eval --> Dataset[(evals/datasets)]
  Eval --> Ingest[ingest.py]
  Ingest --> Config[config.py]
  Ingest --> Embeddings[embeddings.py hash or local]
  Ingest --> Store[(selected vector store)]
  Eval --> Graph[answer.py compiled LangGraph]
  Eval --> Baseline[answer.py baseline_extract]
  Eval --> LLM
  Eval --> Retrieve[retrieve.py]
  Retrieve --> StoreSeam[retrieval/store.py]
  StoreSeam --> ChromaAdapter[retrieval/chroma_store.py]
  StoreSeam --> PgvectorAdapter[retrieval/pgvector_store.py]
  ChromaAdapter --> Store
  PgvectorAdapter --> Store
  Retrieve --> Config
  Retrieve --> Embeddings
  Baseline --> Embeddings
  Graph --> Schema[schema.py]
  Baseline --> Schema
  Graph --> Tools[tools.py]
  Tools --> Fixtures[(data/fixtures)]
  Graph --> Proposals[proposals.py]
  Governance --> Config
  Governance --> Proposals
  Governance --> Audit
  Proposals --> Audit[audit.py]
  Audit --> GovernanceData[(PostgreSQL proposals + audit log)]
  Graph --> LLM[llm.py]
  LLM --> Config
  Eval --> Reports[(evals/reports)]
  Package[__init__.py + retrieval/__init__.py package namespaces]
```

## Module responsibilities
- [`src/deploydesk/__init__.py`](../src/deploydesk/__init__.py) - marks the package. Contracts: its docstring.
- [`src/deploydesk/app.py`](../src/deploydesk/app.py) - parses HTTP requests, serves the approval routes behind the key check, wires the pieces together, and reports whether the store is reachable. Answering stays in the graph. Contracts: its docstrings.
- [`src/deploydesk/auth.py`](../src/deploydesk/auth.py) - checks the HTTP API key and counts each key's requests inside this one process. It has nothing to do with answering. Contracts: its docstrings.
- [`src/deploydesk/cli.py`](../src/deploydesk/cli.py) - parses arguments, prints results to the terminal, and runs the local approve and reject commands. Answering stays in the graph. Contracts: its docstrings.
- [`src/deploydesk/config.py`](../src/deploydesk/config.py) - reads every setting from the environment: model and key, how many chunks to retrieve, which store to use, which embedding mode, and where the data files live. Contracts: its docstrings.
- [`src/deploydesk/answer.py`](../src/deploydesk/answer.py) - the plan-act-observe graph with its three-action limit, the answer check that retries or gives up, and the simple text-extraction baseline. Contracts: its docstrings.
- [`src/deploydesk/retrieve.py`](../src/deploydesk/retrieve.py) - turns a question into a vector, asks the store for more candidates than needed, re-sorts them, and logs what came back. Contracts: its docstrings.
- [`src/deploydesk/retrieval/__init__.py`](../src/deploydesk/retrieval/__init__.py) - marks the retrieval adapter package. Contracts: its docstring.
- [`src/deploydesk/retrieval/store.py`](../src/deploydesk/retrieval/store.py) - the shared interface every vector store implements, plus the raw candidate it returns. Contracts: its docstrings.
- [`src/deploydesk/retrieval/chroma_store.py`](../src/deploydesk/retrieval/chroma_store.py) - sets up the Chroma client, keeps the requested count in range, and unpacks Chroma's results. Contracts: its docstrings.
- [`src/deploydesk/retrieval/pgvector_store.py`](../src/deploydesk/retrieval/pgvector_store.py) - creates the Postgres and pgvector table, wipes and refills it on each load, runs the distance query, and converts distances to scores. Contracts: its docstrings.
- [`src/deploydesk/ingest.py`](../src/deploydesk/ingest.py) - reads the documents, splits them into chunks, embeds them, and writes them to whichever store is selected. Contracts: its docstrings.
- [`src/deploydesk/governance.py`](../src/deploydesk/governance.py) - the operator command that creates the proposal and history tables in PostgreSQL before anything uses them. Contracts: its docstrings.
- [`src/deploydesk/embeddings.py`](../src/deploydesk/embeddings.py) - the two ways of turning text into vectors — the fast stand-in and the cached local ONNX model — each with a fixed vector length. Contracts: its docstrings.
- [`src/deploydesk/tools.py`](../src/deploydesk/tools.py) - runs the read-only look-ups, and separately holds the write action that only an approval can trigger. Contracts: its docstrings.
- [`src/deploydesk/proposals.py`](../src/deploydesk/proposals.py) - moves a saved proposal between states in PostgreSQL, runs its action exactly once, and reads back its history. Contracts: its docstrings.
- [`src/deploydesk/audit.py`](../src/deploydesk/audit.py) - creates the history table and adds one row per event. There is no code path that updates or deletes a row. Contracts: its docstrings.
- [`src/deploydesk/llm.py`](../src/deploydesk/llm.py) - the one place that calls the model API, behind `LLMClient`. Contracts: its docstrings.
- [`src/deploydesk/obs.py`](../src/deploydesk/obs.py) - writes one structured log line per request, never including the question text or tool argument values. Contracts: its docstrings.
- [`src/deploydesk/schema.py`](../src/deploydesk/schema.py) - the typed shapes for an answer, a citation, a trace, and a record of what evidence was missing. Contracts: its docstrings.
- [`src/deploydesk/eval.py`](../src/deploydesk/eval.py) - loads the JSONL test cases, grades them in code, runs the human-only live-model mode, compares against the baseline, and writes the Markdown report. Contracts: its docstrings.
- [`src/app.py`](../src/app.py) - keeps the milestone's `uvicorn src.app:app` command pointed at the package FastAPI app. Contracts: its docstring.
- [`src/cli.py`](../src/cli.py) - keeps the milestone's `python3 -m src.cli` command pointed at the package CLI. Contracts: its docstring.
- [`src/eval.py`](../src/eval.py) - keeps the milestone's `python3 -m src.eval --report` command pointed at the package eval runner. Contracts: its docstring.
- [`src/ingest.py`](../src/ingest.py) - keeps the milestone's `python3 -m src.ingest` command pointed at the package ingestion command. Contracts: its docstring.
- [`src/governance.py`](../src/governance.py) - keeps the operator's `python3 -m src.governance` command pointed at the table-creation command in the package. Contracts: its docstring.

## Write actions: nothing runs without approval
The whole design rests on one property: the answer graph can *ask* for a change, but it has
no way to *make* one. The only function that actually does something — `execute_write_tool`
in `tools.py` — is never imported by the graph. All the graph can reach is
`create_pending()`, which writes a row that does nothing. So "nothing runs without human
approval" is true because of how the code is wired, not because of a check someone could
forget to run. A change request stops at the gate before any search, tool, or model call, and
comes back as an escalation carrying the new `proposal_id`. Scenario S2 below walks the whole
flow. The reasoning is in [ADR-0010](adr/0010-write-path-governance.md), and the rule about
creating tables separately is in [ADR-0012](adr/0012-governance-schema-migration.md).

### The life of a proposal
```mermaid
stateDiagram-v2
  direction LR
  [*] --> pending: create_pending()
  pending --> executed: approve() runs the write ONCE
  pending --> rejected: reject() never runs the write
  executed --> executed: approve() again — same result, no re-run
  rejected --> rejected: reject() again — no change
  executed --> [*]
  rejected --> [*]
```
`executed` and `rejected` are final. Approving a rejected proposal, or rejecting one that has
already run, raises `ProposalLifecycleError` and returns HTTP 409. Two things enforce this and
have to agree: a PostgreSQL `CHECK (status IN ...)` constraint, and the branching in
`approve`/`reject`. A `SELECT ... FOR UPDATE` row lock makes two approvals arriving at once
queue up, so an approved action runs exactly once.

### Split powers: two interfaces
Who is allowed to do what is enforced by the types, not by a rule someone has to remember.
The graph is handed `ProposalStore`, which offers only `create_pending()`. The HTTP routes and
the CLI are handed `ProposalGovernanceStore`, which offers `approve()`, `reject()`, and
`read()`. `PostgresProposalStore` implements both and owns every database transaction. Because
the two interfaces are separate, the graph can save a request but has no way to decide it or
run it.

### The objects (cast of characters)
Each object's exact contract lives in its docstring. This table says *what each one is and why
it exists* — not its full signature.

| Object | Where | What it is / does | Why it exists |
| --- | --- | --- | --- |
| `ToolCall` | `tools.py` | value object `{name, args}`; `select_write_tool_call()` turns a write request into `ticket_create(args)` | keeps *deciding what to do* apart from *doing it* |
| `WRITE_TOOL_ALLOWLIST` | `tools.py` | `frozenset({"ticket_create"})`, distinct from the read-only allowlist; checked by `assert_write_tool()` | only actions on this list can ever change anything |
| `Proposal` | `schema.py` | a saved record of an intended change (`id, action, args, rationale, created_at, status`) | the request survives a restart and still does nothing on its own |
| `ProposalAuditEvent` | `schema.py` | one history line that is never edited (`proposal_id, event_type, created_at, metadata`) | every step leaves a mark; the metadata never holds raw customer text |
| `ProposalDetail` | `schema.py` | a `Proposal` plus its history in order | what `GET /proposals/{id}` returns — current state and full history in one call |
| `ProposalStore` *(Protocol)* | `proposals.py` | can only create: `create_pending()` | all the graph is ever handed |
| `ProposalGovernanceStore` *(Protocol)* | `proposals.py` | the operator's side: `approve()`, `reject()`, `read()` | handed to the HTTP routes and the CLI |
| `PostgresProposalStore` | `proposals.py` | the real class behind both interfaces; owns every transaction | one place that saves, locks, runs, and records — all or nothing |
| `execute_write_tool` | `tools.py` | the only function that actually changes anything: re-checks the list, then calls `ticket_create(**args)` | deliberately out of the graph's reach — only `approve()` calls it |

### Why it's built this way
- **Two separate interfaces** put who-can-do-what in the type system instead of in a rule someone has to remember.
- **The data model shipped before the executor did:** for a whole task, no code anywhere could run a write, so "nothing runs on its own" could be proved by searching the codebase before the risky half existed.
- **A lock plus a harmless replay means exactly once:** `FOR UPDATE` makes simultaneous approvals queue up, and approving an already-run proposal just returns it unchanged — so two operators can't double-charge a customer.
- **The history can only be added to:** there is no `UPDATE` or `DELETE` path on that table, and it stores action, actor, and result only — never the raw request text.
- **One transaction per step:** save-and-record, or approve-run-record, each commits as a single unit — so a state change can never land without its history line.
- **The gate runs first:** the change-request check happens before any search, tool, or model call, so a change request never reaches the model.
- **Creating tables is a separate job:** every `CREATE` and `ALTER` lives in `initialize_governance_schema()`, which operators run via `make migrate-governance`. It is safe to run repeatedly and upgrades older tables ([ADR-0012](adr/0012-governance-schema-migration.md)).

### What the history looks like
An approved proposal with every step recorded — `GET /proposals/{id}` returns this as a
`ProposalDetail`:
```
proposal_created   2026-07-21T09:14:02Z  {"action": "ticket_create"}
proposal_approved  2026-07-21T09:31:47Z  {"actor": "ops:lena", "result": "approval_recorded"}
proposal_executed  2026-07-21T09:31:47Z  {"actor": "ops:lena", "result": "ticket_created", "queue": "billing"}
```
A rejected proposal shows `proposal_created` then `proposal_rejected`. A `proposal_executed`
line can never appear on it.

## Scenarios
Each one has a short sequence diagram, then a worked example directly under it.

### S1 - Grounded answer (happy path)
```mermaid
sequenceDiagram
  actor User;
  participant Surface as app.py /query + auth or deploydesk/cli.py;
  participant Graph as answer.py compiled LangGraph;
  participant Retrieve as retrieve.py + configured store;
  participant LLM as LLMClient;
  participant Obs as obs.py;

  User->>Surface: API key + refund policy question;
  Surface->>Surface: check the API key and count the request;
  Surface->>Graph: question and client;
  Graph->>Graph: gate allows it, then plans a search;
  Graph->>Retrieve: policy query and k;
  Retrieve-->>Graph: reranked chunks with ids;
  Graph->>Graph: look at what came back, then plan the answer;
  Graph->>LLM: generate prompt with chunks;
  LLM-->>Graph: JSON answer citing retrieved chunks;
  Graph->>Graph: answer check passes; build the trace;
  Graph-->>Surface: AnswerRun(answered);
  Surface->>Obs: JSON request trace without raw query text;
  Surface-->>User: answer and citations;
```
**Example:** *"Can I get a refund after 40 days on a renewal?"* with a valid API key. `auth.py` accepts the caller and counts the request. The HTTP route or the CLI hands the question to the same graph. The gate sees an ordinary question and allows it, so the planner searches for refund-policy chunks and looks at what came back. The model returns JSON quoting those chunks. The answer check confirms the citations point at retrieved text, and the trace goes back with the answer. The HTTP side writes one log line — metadata, trace fields, whether it escalated, and how long it took — then returns the answer and its citations.
**Graph path:** `gate → plan → act_retrieve → observe → plan → generate → validate → END`.

### S2 - A change request: propose, approve, run, record
```mermaid
sequenceDiagram
  actor User;
  participant Surface as app.py /query + auth or deploydesk/cli.py;
  participant Graph as answer.py compiled LangGraph;
  participant Proposals as proposals.py;
  participant Audit as audit.py + PostgreSQL;
  participant Tools as tools.py + fixtures;

  User->>Surface: API key + "Please issue a refund for customer cus_acme";
  Surface->>Surface: check the API key and count the request;
  Surface->>Graph: question and client;
  Graph->>Graph: gate spots a change request;
  Graph->>Proposals: save a pending ticket_create request;
  Proposals->>Audit: append proposal_created event;
  Audit-->>Proposals: saved history row;
  Proposals-->>Graph: proposal id;
  Graph-->>Surface: AnswerRun(needs_escalation, proposal id);
  Surface-->>User: escalation + pending proposal id;
  User->>Surface: API key + approve proposal id + actor;
  Surface->>Surface: check the API key and count the request;
  Surface->>Proposals: lock pending proposal;
  Proposals->>Audit: append proposal_approved event;
  Proposals->>Tools: ticket_create(persisted args);
  Tools-->>Proposals: fixture result;
  Proposals->>Audit: set executed + append proposal_executed;
  Proposals-->>Surface: executed proposal;
  Surface-->>User: executed status or readable audit trail;
```
**Example:** *"Please issue a refund for customer cus_acme"* with a valid API key. `auth.py` runs first. The graph saves a pending `ticket_create` request and a `proposal_created` history line, then returns the id — no tool ran, and the model was never called. A billing operator sends that id and their own name to `/proposals/{id}/approve`, or uses the CLI. The store locks the row, records the approval, runs the action once, marks it done, and records the result. Approving again just returns the same finished state. Rejecting instead records `proposal_rejected`, and the tool is never called at all.
**Graph path:** `gate → validate → END`.

### S3 - Tool-augmented answer
```mermaid
sequenceDiagram
  actor User;
  participant CLI as deploydesk/cli.py;
  participant Graph as answer.py compiled LangGraph;
  participant Retrieve as retrieve.py;
  participant Tools as tools.py and fixtures;
  participant LLM as LLMClient;

  User->>CLI: question with customer id;
  CLI->>Graph: question and client;
  Graph->>Graph: gate allows it, then plans an account look-up;
  Graph->>Tools: get_subscription(cus_acme);
  Tools-->>Graph: fixture facts;
  Graph->>Graph: read the account facts, then plan a policy search;
  Graph->>Retrieve: Growth-specific policy query;
  Retrieve-->>Graph: policy chunks with ids;
  Graph->>LLM: generate prompt with chunks and facts;
  LLM-->>Graph: JSON answer citing retrieved chunks;
  Graph-->>CLI: AnswerRun(answered, tool trace);
  CLI-->>User: answer, citations, and trace;
```
**Example:** *"Which feature of the current plan for cus_acme provides service-level agreement tracking?"* The CLI hands the question to the graph. The gate allows it, the planner calls `get_subscription`, and the graph reads the answer: this customer is on `Growth`. Knowing that, the next step searches for Growth policy chunks. The model answers from those chunks plus the account fact. The CLI prints the citations and a trace showing both look-ups.
**Graph path:** `gate → plan → act_tool → observe → plan → act_retrieve → observe → plan → generate → validate → END`.

### S4 - Retry, then decline when the evidence isn't there
```mermaid
sequenceDiagram
  actor User;
  participant CLI as deploydesk/cli.py;
  participant Graph as answer.py compiled LangGraph;
  participant Retrieve as retrieve.py;
  participant LLM as LLMClient;

  User->>CLI: out-of-corpus question;
  CLI->>Graph: question and client;
  Graph->>Graph: gate allows it, then plans a search;
  Graph->>Retrieve: policy query and k;
  Retrieve-->>Graph: no supporting chunks;
  Graph->>Graph: look at what came back, then plan the answer;
  Graph->>LLM: generate prompt with available chunks;
  LLM-->>Graph: structured draft;
  Graph->>Graph: answer check finds no support; back to plan;
  Graph->>Retrieve: retry, using one of the three actions;
  Retrieve-->>Graph: no supporting chunks;
  Graph->>Graph: all three actions used; record what was missing;
  Graph-->>CLI: AnswerRun(abstained, Deficiency);
  CLI-->>User: escalation plus a trace you can read;
```
**Example:** *"Can you compare DeployDesk against our biggest competitor?"* The CLI hands the question to the graph. The first search finds nothing that supports an answer, so the answer check sends it back to plan and spends one more of the three look-ups. The evidence still isn't there, so instead of returning the model's unsupported draft, the agent stops and records `Deficiency(kind="missing_evidence")`. Fixing malformed model output is counted separately: a bad JSON response can use `max_parse_attempts` retries without costing a search or a tool call.
**Graph path:** `gate → plan → act_retrieve → observe → plan → generate → validate → plan → act_retrieve → observe → plan → generate → validate → abstain → END`.

### S5 (developer) - Standalone ingest + eval
```mermaid
sequenceDiagram
  participant Dev;
  participant Eval as deploydesk/eval.py;
  participant Ingest as ingest.py;
  participant Graph as answer.py compiled LangGraph;
  participant LLM as llm.py LLMClient;
  participant Reports as evals/reports;

  Dev->>Ingest: populate selected store;
  Ingest-->>Dev: refreshed selected vector store;
  Dev->>Eval: run dataset;
  Eval->>Ingest: ingest_corpus;
  Ingest-->>Eval: refreshed selected vector store;
  Eval->>Graph: product_mock or human product_live case;
  Graph->>LLM: product_live prompt after local retrieval;
  LLM-->>Graph: provider answer + token usage;
  Eval->>Eval: baseline_extract uses retrieved chunks directly;
  Eval->>Reports: optional Markdown report;
```
**Example:** `EMBEDDINGS=hash python3 -m src.ingest` gives CI the same result every time. Separately, a human runs `make eval-live` with `EMBEDDINGS=local` and today's token prices. Both paths reload the documents through the same ingest code. `product_live` cases then run through the graph and the same model client the product uses, and the token counts the provider reports become the cost figures in that day's `-live` report. The mock runner uses the graph too; the extractor baseline works straight from retrieved chunks. Those two stay the CI gate.

### S6 - Health check
```mermaid
sequenceDiagram
  actor Platform;
  participant API as app.py /health;
  participant Config as config.py;
  participant Store as configured VectorStore adapter;

  Platform->>API: GET /health;
  API->>Config: selected vector-store settings;
  API->>Store: minimal read query;
  Store-->>API: connected, or an error;
  API-->>Platform: 200 ready or 503 degraded JSON;
```
**Example:** Cloud Run calls `GET /health`. `app.py` reads the store settings from the environment and asks that store to answer one tiny query. If it answers, the route returns 200; if it errors, 503. Either way the body reports `ready` and `store_connected`.

### S7 (runtime) - Container startup
```mermaid
sequenceDiagram
  participant Builder as docker build;
  participant Package as installed deploydesk package;
  participant Data as copied synthetic data;
  participant Ingest as ingest.py;
  participant API as deploydesk.app:app;

  Builder->>Package: pip install .;
  Builder->>Data: copy public corpus and fixtures;
  Builder->>Ingest: ingest default Chroma store from copied corpus;
  Builder-->>API: image command starts uvicorn deploydesk.app:app on PORT;
```
**Example:** building the container locally. Docker installs the package, copies the made-up data, and builds its own Chroma index — it never copies a developer's `.chroma` folder. Then `docker run --env-file .env -p 8080:8080 deploydesk` starts `deploydesk.app:app` on whatever `PORT` is set to.

## Reflects: m4-ring3 end state — LangGraph answer loop, retrying answer checks, human-approved writes, rate limits, injection tests, and live-model evidence (2026-07-25)
