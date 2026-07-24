# DeployDesk - Architecture

## What it does
DeployDesk answers billing and subscription support questions for a fictional B2B SaaS.
It searches a fixed support corpus, adds allowed read-only account facts, asks the model to
answer only from that context, and returns citations plus a compact trace. The graph observes
each read-only lookup or retrieval before choosing the next bounded action. Its code-based
validator can send a structurally insufficient draft back to planning within that same action
budget; an unfillable gap returns a typed abstention instead of a guess. A write request creates
a pending ticket proposal and an immutable audit record; a separately authenticated operator can
approve it for one fixture execution or reject it permanently.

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

Plumbing omitted from the runtime map: `config.py` is called at CLI, HTTP, LLM, ingest, and
retrieval boundaries for env-var config and runtime data-path discovery; `app.py` applies the
`auth.py` FastAPI dependency to HTTP `/query` and proposal-management routes, so CLI calls and
unauthenticated `/health` probes bypass it; `embeddings.py` supports ingestion, retrieval, and the baseline with
the `hash` default or cache-only `local` ONNX mode; `obs.py` is the structured HTTP request-logging
boundary; `src/app.py`, `src/cli.py`, `src/eval.py`, `src/ingest.py`, and `src/governance.py` are compatibility shims.
`governance.py` runs the operator migration before governed traffic, while `proposals.py` resolves
`DATABASE_URL` only after the graph identifies write intent, so ordinary read-only answers do not need the proposal database.
The retrieval-store decision is recorded in
[ADR-0005](adr/0005-served-pgvector-store.md); its Cloud SQL connection consequence is superseded
by [ADR-0007](adr/0007-cloud-run-cloud-sql-socket-private-access.md). The HTTP surface decision is
recorded in [ADR-0006](adr/0006-http-surface-fastapi.md). Embedding-mode selection and its
re-ingest consequence are recorded in [ADR-0008](adr/0008-local-embedding-model.md). The compiled
graph and its typed trace state are recorded in [ADR-0009](adr/0009-langgraph-orchestrator.md),
which supersedes the framework-free Ring 1 loop decision. Its runtime structural-validator
retry and typed-abstention edge are recorded in [ADR-0011](adr/0011-runtime-validator.md). The
propose-approve-execute audit sequence is recorded in
[ADR-0010](adr/0010-write-path-governance.md). The migration boundary that
keeps schema DDL off those request transactions is recorded in
[ADR-0012](adr/0012-governance-schema-migration.md).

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

- `gate`: read-only requests route to `plan`; write intent persists a pending proposal before routing to `validate`, while blank requests route there directly.
- `plan`: routes `retrieve`, `tool`, `generate`, or `validate` when the action bound fails closed.
- `act_retrieve` / `act_tool`: successful actions route to `observe`; caught `act_tool` lookup failures short-circuit to `validate`.
- `validate`: routes a retry to `plan`, a terminal deficiency to `abstain`, or a completed answer to end.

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
- [`src/deploydesk/__init__.py`](../src/deploydesk/__init__.py) - marks the package namespace. Contracts: its docstring.
- [`src/deploydesk/app.py`](../src/deploydesk/app.py) - owns FastAPI request parsing, authenticated governance routes, dependency wiring, and store readiness; answer behavior stays in the compiled graph. Contracts: its docstrings.
- [`src/deploydesk/auth.py`](../src/deploydesk/auth.py) - owns HTTP API-key validation and the process-local, per-key request budget; it does not own product-answer behavior. Contracts: its docstrings.
- [`src/deploydesk/cli.py`](../src/deploydesk/cli.py) - owns argument parsing, terminal rendering, and local operator approval/rejection commands; answer behavior stays in the compiled graph. Contracts: its docstrings.
- [`src/deploydesk/config.py`](../src/deploydesk/config.py) - owns local runtime configuration helpers, runtime data-path discovery, LLM key/model config, retrieval-window config, vector-store selection, and embedding-mode/cache selection. Contracts: its docstrings.
- [`src/deploydesk/answer.py`](../src/deploydesk/answer.py) - owns the compiled bounded plan-act-observe graph, its structural validator retry/abstain edge, and the labeled extractor baseline. Contracts: its docstrings.
- [`src/deploydesk/retrieve.py`](../src/deploydesk/retrieve.py) - owns query embedding, candidate over-fetching, reranking, and result logging. Contracts: its docstrings.
- [`src/deploydesk/retrieval/__init__.py`](../src/deploydesk/retrieval/__init__.py) - marks the retrieval adapter namespace. Contracts: its docstring.
- [`src/deploydesk/retrieval/store.py`](../src/deploydesk/retrieval/store.py) - owns the vector-store candidate seam and raw candidate value object. Contracts: its docstrings.
- [`src/deploydesk/retrieval/chroma_store.py`](../src/deploydesk/retrieval/chroma_store.py) - owns Chroma client setup, candidate query clamping, and Chroma result unpacking. Contracts: its docstrings.
- [`src/deploydesk/retrieval/pgvector_store.py`](../src/deploydesk/retrieval/pgvector_store.py) - owns Postgres + pgvector schema setup, replace-on-ingest, l2 candidate queries, and distance normalization. Contracts: its docstrings.
- [`src/deploydesk/ingest.py`](../src/deploydesk/ingest.py) - owns corpus loading, chunking, embedding, and selected-store persistence. Contracts: its docstrings.
- [`src/deploydesk/governance.py`](../src/deploydesk/governance.py) - owns the explicit operator command that initializes PostgreSQL governance storage before proposal traffic. Contracts: its docstrings.
- [`src/deploydesk/embeddings.py`](../src/deploydesk/embeddings.py) - owns hash and cached local ONNX embedding providers, their fixed dimensions, and tokenization. Contracts: its docstrings.
- [`src/deploydesk/tools.py`](../src/deploydesk/tools.py) - owns read-only lookup execution plus separately classified, approval-only fixture writes. Contracts: its docstrings.
- [`src/deploydesk/proposals.py`](../src/deploydesk/proposals.py) - owns PostgreSQL proposal lifecycle transitions, execute-once fixture dispatch, and audit-trail reads after governance storage is initialized. Contracts: its docstrings.
- [`src/deploydesk/audit.py`](../src/deploydesk/audit.py) - owns append-only audit-table setup and lifecycle-event inserts. Contracts: its docstrings.
- [`src/deploydesk/llm.py`](../src/deploydesk/llm.py) - owns the model boundary behind `LLMClient`. Contracts: its docstrings.
- [`src/deploydesk/obs.py`](../src/deploydesk/obs.py) - owns structured request logging without raw query text or tool argument values. Contracts: its docstrings.
- [`src/deploydesk/schema.py`](../src/deploydesk/schema.py) - owns typed answer, citation, trace, and validator-deficiency models. Contracts: its docstrings.
- [`src/deploydesk/eval.py`](../src/deploydesk/eval.py) - owns JSONL eval loading, deterministic grading, the human-run live-model mode, baseline comparison, and Markdown report output. Contracts: its docstrings.
- [`src/app.py`](../src/app.py) - keeps the milestone's `uvicorn src.app:app` command pointed at the package FastAPI app. Contracts: its docstring.
- [`src/cli.py`](../src/cli.py) - keeps the milestone's `python -m src.cli` command pointed at the package CLI. Contracts: its docstring.
- [`src/eval.py`](../src/eval.py) - keeps the milestone's `python -m src.eval --report` command pointed at the package eval runner. Contracts: its docstring.
- [`src/ingest.py`](../src/ingest.py) - keeps the milestone's `python -m src.ingest` command pointed at the package ingestion command. Contracts: its docstring.
- [`src/governance.py`](../src/governance.py) - keeps the operator's `python -m src.governance` command pointed at the package governance migration. Contracts: its docstring.

## Governed write tool (write-path governance)
The property everything hangs on: the answer graph can *propose* a write but physically
cannot *run* one. The only function that performs a side effect — `execute_write_tool`
(`tools.py`) — is never imported by the graph; all the graph can reach is `create_pending()`,
which writes an inert `pending` row. So "nothing executes without human approval" holds *by
construction*, not by a check that could be forgotten. A write therefore stops at the gate
before retrieval, tools, or the model — reaching no LLM — and returns an escalation carrying
the new `proposal_id`. Scenario S2 below is the end-to-end flow; the decision record is
[ADR-0010](adr/0010-write-path-governance.md), and the schema-migration boundary is
[ADR-0012](adr/0012-governance-schema-migration.md).

### Proposal lifecycle
```mermaid
stateDiagram-v2
  direction LR
  [*] --> pending: create_pending()
  pending --> executed: approve() runs the write ONCE
  pending --> rejected: reject() never runs the write
  executed --> executed: approve() again — idempotent, no re-run
  rejected --> rejected: reject() again — idempotent
  executed --> [*]
  rejected --> [*]
```
`executed` and `rejected` are terminal: `approve()` on a rejected proposal or `reject()` on an
executed one raises `ProposalLifecycleError` (HTTP 409). Two enforcement layers agree — a
PostgreSQL `CHECK (status IN ...)` constraint and the branch logic in `approve`/`reject` — and a
`SELECT ... FOR UPDATE` row-lock serializes concurrent approvals so an approved write executes
exactly once.

### Split powers: two Protocols
Authority is a type-level fact, not a convention. The graph is handed only `ProposalStore`
(just `create_pending()`); the HTTP and CLI operator surfaces are handed
`ProposalGovernanceStore` (`approve()`, `reject()`, `read()`). `PostgresProposalStore`
implements both against PostgreSQL and owns every transaction. Because the two interfaces are
separate, the graph can create a proposal but has no way to decide or execute one.

### The objects (cast of characters)
Per-object contracts live in the linked module docstrings; this table maps *which object does
what, and why it exists* — not full signatures.

| Object | Where | What it is / does | Why it exists |
| --- | --- | --- | --- |
| `ToolCall` | `tools.py` | value object `{name, args}`; `select_write_tool_call()` turns a write request into `ticket_create(args)` | separates *deciding what to do* from *doing it* |
| `WRITE_TOOL_ALLOWLIST` | `tools.py` | `frozenset({"ticket_create"})`, distinct from the read-only allowlist; checked by `assert_write_tool()` | only explicitly blessed actions can ever be a write |
| `Proposal` | `schema.py` | durable record of an intended write (`id, action, args, rationale, created_at, status`) | intent made persistent and inert |
| `ProposalAuditEvent` | `schema.py` | one immutable ledger line (`proposal_id, event_type, created_at, metadata`) | every transition leaves a stamp; metadata never carries raw customer text |
| `ProposalDetail` | `schema.py` | a `Proposal` plus its ordered audit events | what `GET /proposals/{id}` returns — state + full history in one read |
| `ProposalStore` *(Protocol)* | `proposals.py` | the creation boundary — `create_pending()` only | all the graph is given |
| `ProposalGovernanceStore` *(Protocol)* | `proposals.py` | the operator boundary — `approve()`, `reject()`, `read()` | given to the HTTP/CLI surfaces |
| `PostgresProposalStore` | `proposals.py` | concrete class implementing both Protocols; owns every transaction | one place that persists, locks, executes, and audits atomically |
| `execute_write_tool` | `tools.py` | the only function that runs a real write: re-asserts the allowlist, then calls `ticket_create(**args)` | deliberately unreachable from the graph — called only from `approve()` |

### Why it's built this way
- **Split Protocols** put who-can-do-what in the type system, not in a remembered rule.
- **T4a before T4b:** the data model shipped while no executor existed anywhere, so "nothing executes" was grep-provable before the dangerous half arrived.
- **Lock + idempotent replay = exactly once:** `FOR UPDATE` serializes approvals and an already-`executed` proposal just returns itself, so two operators can't double-charge a customer.
- **Append-only audit, minimal metadata:** no `UPDATE`/`DELETE` path on the audit table; metadata stores action/actor/result only, never raw request text.
- **One transaction per transition:** persist-and-audit, or approve-execute-audit, each commit as a unit — a state change never lands without its audit stamp.
- **The gate runs first:** the fail-closed write check precedes retrieval, tools, and the model, so a write reaches no LLM.
- **Schema DDL off the request path:** all `CREATE`/`ALTER` live in `initialize_governance_schema()`, run by operators via `make migrate-governance`; it is idempotent and upgrades legacy T4a tables ([ADR-0012](adr/0012-governance-schema-migration.md)).

### What the audit trail looks like
An approved proposal, fully stamped — `GET /proposals/{id}` returns this as a `ProposalDetail`:
```
proposal_created   2026-07-21T09:14:02Z  {"action": "ticket_create"}
proposal_approved  2026-07-21T09:31:47Z  {"actor": "ops:lena", "result": "approval_recorded"}
proposal_executed  2026-07-21T09:31:47Z  {"actor": "ops:lena", "result": "ticket_created", "queue": "billing"}
```
A rejected proposal shows `proposal_created` then `proposal_rejected`, and no `proposal_executed`
line can ever exist.

## Scenarios
For each scenario: a short sequence diagram, then its worked example directly under it.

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
  Surface->>Surface: authenticate and reserve request budget;
  Surface->>Graph: question and client;
  Graph->>Graph: gate permits, then plans retrieval;
  Graph->>Retrieve: policy query and k;
  Retrieve-->>Graph: reranked chunks with ids;
  Graph->>Graph: observe retrieval, then plan generation;
  Graph->>LLM: generate prompt with chunks;
  LLM-->>Graph: JSON answer citing retrieved chunks;
  Graph->>Graph: validator accepts structural evidence and builds typed trace;
  Graph-->>Surface: AnswerRun(answered);
  Surface->>Obs: JSON request trace without raw query text;
  Surface-->>User: answer and citations;
```
**Example:** *"Can I get a refund after 40 days on a renewal?"* with a valid HTTP API key -> `auth.py` accepts the caller and reserves its request budget -> the HTTP route or CLI passes the question to the same compiled graph -> its gate permits the read-only question, then the planner retrieves and observes refund-policy chunks through the configured store seam -> the LLM returns cited JSON from those chunks -> the validator returns the typed trace with the answer -> the HTTP surface emits one JSON request log with metadata, trace fields, escalation decision, and latency before returning the cited answer.
**Graph path:** `gate → plan → act_retrieve → observe → plan → generate → validate → END`.

### S2 - Governed write lifecycle (propose, approve, execute, audit)
```mermaid
sequenceDiagram
  actor User;
  participant Surface as app.py /query + auth or deploydesk/cli.py;
  participant Graph as answer.py compiled LangGraph;
  participant Proposals as proposals.py;
  participant Audit as audit.py + PostgreSQL;
  participant Tools as tools.py + fixtures;

  User->>Surface: API key + "Please issue a refund for customer cus_acme";
  Surface->>Surface: authenticate and reserve request budget;
  Surface->>Graph: question and client;
  Graph->>Graph: gate detects write intent;
  Graph->>Proposals: persist pending ticket_create proposal;
  Proposals->>Audit: append proposal_created event;
  Audit-->>Proposals: durable audit row;
  Proposals-->>Graph: proposal id;
  Graph-->>Surface: AnswerRun(needs_escalation, proposal id);
  Surface-->>User: escalation + pending proposal id;
  User->>Surface: API key + approve proposal id + actor;
  Surface->>Surface: authenticate and reserve request budget;
  Surface->>Proposals: lock pending proposal;
  Proposals->>Audit: append proposal_approved event;
  Proposals->>Tools: ticket_create(persisted args);
  Tools-->>Proposals: fixture result;
  Proposals->>Audit: set executed + append proposal_executed;
  Proposals-->>Surface: executed proposal;
  Surface-->>User: executed status or readable audit trail;
```
**Example:** *"Please issue a refund for customer cus_acme"* with a valid HTTP API key -> `auth.py` completes before the shared graph persists a pending `ticket_create` proposal and `proposal_created` event -> it returns the id with no tool call -> an authenticated billing operator submits the id and an audit actor to `/proposals/{id}/approve` or the CLI -> the store row-locks, records approval, runs the fixture once, marks it executed, and records the result. A repeated approval only returns the executed state; rejection instead records `proposal_rejected` and never calls the tool.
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
  Graph->>Graph: gate permits, then plans account lookup;
  Graph->>Tools: get_subscription(cus_acme);
  Tools-->>Graph: fixture facts;
  Graph->>Graph: observe account facts and plan policy retrieval;
  Graph->>Retrieve: Growth-specific policy query;
  Retrieve-->>Graph: policy chunks with ids;
  Graph->>LLM: generate prompt with chunks and facts;
  LLM-->>Graph: JSON answer citing retrieved chunks;
  Graph-->>CLI: AnswerRun(answered, tool trace);
  CLI-->>User: answer, citations, and trace;
```
**Example:** *"Which feature of the current plan for cus_acme provides service-level agreement tracking?"* -> CLI passes the question to the compiled graph -> its gate permits the read-only request, the planner calls `get_subscription`, and the graph observes the returned `Growth` fact -> the next plan retrieves Growth policy chunks -> the LLM answers from those chunks plus the account fact -> CLI renders citations and the typed two-action trace.
**Graph path:** `gate → plan → act_tool → observe → plan → act_retrieve → observe → plan → generate → validate → END`.

### S4 - Validator retry and abstention on ungroundable evidence
```mermaid
sequenceDiagram
  actor User;
  participant CLI as deploydesk/cli.py;
  participant Graph as answer.py compiled LangGraph;
  participant Retrieve as retrieve.py;
  participant LLM as LLMClient;

  User->>CLI: out-of-corpus question;
  CLI->>Graph: question and client;
  Graph->>Graph: gate permits, then plans retrieval;
  Graph->>Retrieve: policy query and k;
  Retrieve-->>Graph: no supporting chunks;
  Graph->>Graph: observe retrieval, then plan generation;
  Graph->>LLM: generate prompt with available chunks;
  LLM-->>Graph: structured draft;
  Graph->>Graph: validator rejects missing evidence and re-enters plan;
  Graph->>Retrieve: retry within the same action budget;
  Retrieve-->>Graph: no supporting chunks;
  Graph->>Graph: action budget spent -> typed Deficiency abstention;
  Graph-->>CLI: AnswerRun(abstained, Deficiency);
  CLI-->>User: escalation and inspectable trace;
```
**Example:** *"Can you compare DeployDesk against our biggest competitor?"* -> CLI passes the question to the compiled graph -> the first empty retrieval makes the validator re-enter planning and spend one more read-only action -> the evidence remains absent, so the action budget ends in an abstention carrying `Deficiency(kind="missing_evidence")`, never the model's unsupported draft. The JSON-repair budget is separate: a malformed response can use `max_parse_attempts` without spending another retrieval or tool action.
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
**Example:** `EMBEDDINGS=hash python -m src.ingest` keeps CI deterministic, while a human runs `make eval-live` with `EMBEDDINGS=local` and current token prices -> the shared ingestion implementation refreshes the local Chroma store -> `product_live` cases go through the compiled graph and its existing LLM boundary -> provider token usage becomes the dated `-live` report's cost evidence. The mock runner still uses the graph, while the extractor works directly from retrieved chunks; both remain the CI gate.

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
  Store-->>API: connected or readiness error;
  API-->>Platform: 200 ready or 503 degraded JSON;
```
**Example:** Cloud Run calls `GET /health` -> `app.py` reads the selected store settings from environment config -> the configured adapter accepts a minimal read query or returns a readiness error -> the route returns 200 when ready or 503 when degraded, with JSON for `ready` and `store_connected`.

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
**Example:** local container build -> Docker installs the package, copies public synthetic data, and creates the default Chroma index without copying a developer `.chroma` directory -> `docker run --env-file .env -p 8080:8080 deploydesk` starts `deploydesk.app:app` on the configured `PORT`.

## Reflects: m4-ring3 T4b approval surface + execute-once audit (2026-07-21)
