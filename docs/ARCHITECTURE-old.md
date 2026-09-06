# DeployDesk - Architecture

## What it does
DeployDesk answers billing and subscription support questions for a made-up B2B SaaS
company. It searches a fixed set of policy documents, looks up account facts through a short
list of approved read-only tools, asks the model to answer only from what it found, and
returns the answer with citations and a short trace of what it did.

How it answers, in four rules:

- **Look before the next move.** It works in a loop and sees the result of each search or account
  look-up before choosing the next one — at most three look-ups per question.
- **Code checks the draft, not another model.** Once the model drafts an answer, plain code checks
  whether the retrieved text actually backs it up.
- **No evidence, no answer.** An unsupported draft goes back for one more look-up inside that same
  limit of three; if the evidence still isn't there, the agent records what was missing and
  declines to answer instead of guessing.
- **A change never runs on its own.** A request to *change* something becomes a saved request plus
  a permanent record of who asked. An operator with their own credentials then approves it — which
  runs the action exactly once — or rejects it for good.

**How to read this page.** It goes from the outside in, then by mode. First the shape of the
deployed system, then every moving part in one picture, then three walk-throughs — a live
request, an eval run, and the self-improvement loop — then how the system is set up and
deployed, and finally a one-line reference for every file. Read top to bottom and nothing
points forward: each mode names the files it reads from an earlier mode. If you only read two
things, read the one-page picture and one live request.

## Production architecture
Before the file-level maps, here is the shape of the running system: what is deployed, where it
runs, and what it talks to. Every record in it is public, synthetic data — no real customer data
exists anywhere in this project.

Inputs are on the left, the served container in the middle, the data stores and the model on the
right. The developer box is detached: nothing in it is deployed.

```mermaid
flowchart LR
  Support([support agent<br/>asks a billing question])
  Operator([billing operator<br/>approves or rejects a change])

  subgraph gcp [Google Cloud]
    direction LR
    subgraph run [Cloud Run service - one container]
      direction TB
      API[FastAPI + API-key check<br/>app.py + auth.py]
      Agent[the agent: plan → act → observe<br/>answer.py, at most 3 look-ups]
      API --> Agent
    end
    Chroma[(built-in Chroma index<br/>DeployDesk policy docs)]
    subgraph sql [Cloud SQL]
      direction TB
      Pgvector[(pgvector store · production-scale option<br/>DeployDesk policy docs)]
      Governance[(governance store<br/>customer change proposals + audit)]
    end
  end

  Provider[[LLM provider API<br/>Anthropic or OpenAI-compatible]]

  subgraph dev [Developer workstation or CI - offline, not deployed]
    Offline[eval, judge, and the<br/>self-improvement loop]
  end

  Support -- HTTPS question --> API
  Operator -- HTTPS approve or reject --> API
  Agent -- built-in default --> Chroma
  Agent -. production-scale option .-> Pgvector
  Agent -- a change waits here --> Governance
  Agent -- one model call per answer --> Provider
  Offline -. runs the same agent against saved files .-> Agent

  classDef person fill:#256B3E,stroke:#6EE7B7,stroke-width:2px,color:#ffffff
  classDef compute fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  classDef store fill:#A16207,stroke:#FCD34D,stroke-width:2px,color:#ffffff
  classDef external fill:#7C3AED,stroke:#DDD6FE,stroke-width:2px,color:#ffffff
  classDef offline fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  class Support,Operator person
  class API,Agent compute
  class Chroma,Governance store
  class Provider external
  class Offline offline
  classDef storeOptional fill:#A16207,stroke:#FCD34D,stroke-width:2px,color:#ffffff,stroke-dasharray: 6 4
  class Pgvector storeOptional
  style gcp fill:none,stroke:#6E7781,stroke-width:1px,stroke-dasharray: 6 4
  style run fill:none,stroke:#6E7781,stroke-width:1px
  style sql fill:none,stroke:#6E7781,stroke-width:1px
  style dev fill:none,stroke:#6E7781,stroke-width:1px,stroke-dasharray: 6 4
```

- **Cloud Run service** — one container runs the FastAPI entry point and the agent, and answers the
  billing and subscription questions this synthetic B2B SaaS company gets
  ([ADR-0006](adr/0006-http-surface-fastapi.md)).
- **Chroma index** — the default image has a Chroma index of DeployDesk's policy documents built
  into it from the synthetic corpus at build time, so it can answer a policy question with no
  database at all.
- **Pgvector store** — the production-scale option (dashed above) serves the same policy-document
  retrieval from pgvector on Cloud SQL over a private Unix socket
  ([ADR-0005](adr/0005-served-pgvector-store.md),
  [ADR-0007](adr/0007-cloud-run-cloud-sql-socket-private-access.md)); one setting picks which store
  the agent reads.
- **Governance store** — the same Cloud SQL instance holds the change a customer's request proposes
  — say a subscription upgrade or a refund — as a saved row plus its audit history, in its own
  tables kept apart from the policy-document tables. Nothing acts on that change until a person
  approves it.
- **LLM provider** — the language model is an external provider API, Anthropic or an
  OpenAI-compatible one, called once per answer
  ([ADR-0022](adr/0022-runtime-model-provider-registry.md)).
- **Offline tooling** — the eval, judge, and self-improvement-loop jobs are not part of the deployed
  service: a developer runs them on their own machine against saved files, and they call the same
  agent code the container serves.

The rest of this page zooms in, one mode at a time: the whole system on one page, then running
live requests, running evals, running the self-improvement loop, and finally setting up and
deploying.

## The whole system on one page
Every moving part, and who touches what.

```mermaid
flowchart LR
  Asker([a support agent asks<br/>a billing question])
  Entry[web API, or the terminal<br/>app.py + auth.py · cli.py]

  subgraph agent [Running live requests · the agent, answer.py]
    direction TB
    Loop[plan → act → observe<br/>at most 3 look-ups]
    Check[answer check<br/>send back, or decline]
    Loop -- the draft --> Check
    Check -- not supported, try again --> Loop
  end

  Docs[(policy documents<br/>retrieve.py + vector store)]
  Facts[(account facts<br/>tools.py, read-only)]
  Model[the language model<br/>llm.py]
  Reply([the answer, its citations<br/>and a trace - or a refusal])

  Pending[a proposed change,<br/>waiting for a person<br/>proposals.py]
  History[(history, only ever<br/>added to · audit.py)]
  Ops([a billing operator<br/>approves or rejects it])

  subgraph setup [Setting up & deploying]
    direction TB
    Summarize[write adopted chunk lines<br/>chunk_summaries.py]
    Ingest[load the documents<br/>ingest.py]
  end

  subgraph evals [Running evals]
    direction TB
    Eval[grade the answers<br/>eval.py]
    Judge[review saved eval results<br/>judge.py]
    Validate[choose cases for people<br/>validation.py]
  end

  subgraph loop [Running the self-improvement loop]
    direction TB
    Diagnose[classify saved failures<br/>improvement_loop/diagnose.py]
    Improve[write worksheets and planner records<br/>improvement_loop: improve.py,<br/>proposals.py, ledger.py,<br/>artifacts.py, schema.py]
    LoopLog[(case history and view<br/>improvement_loop/data/loop/events.jsonl)]
    Regression[(closed-case labels<br/>improvement_loop/data/<br/>regression_cases.jsonl)]
  end

  Reviewer([a reviewer labels<br/>saved answers])
  Labels[(human labels<br/>evals/labels)]

  Asker -- question --> Entry
  Entry -- question --> Loop
  Loop <-- searches --> Docs
  Loop <-- looks up --> Facts
  Loop -- drafts from that evidence only --> Model
  Model -- what it wrote --> Check
  Check -- returned the way it came in --> Reply
  Loop -. a change request stops here .-> Pending
  Ops --> Pending
  Pending -- every step --> History
  Pending -. only an approval runs it .-> Facts
  Ingest -- puts the chunks in --> Docs
  Summarize -- one paid call per chunk --> Model
  Summarize -- checked lines for local-embedding loads --> Ingest
  Eval -. runs this same agent .-> Loop
  Eval -- saves finished cases --> Judge
  Judge -- reads retrieved policy text --> Docs
  Judge -- resolves saved tool calls --> Facts
  Eval -- saves finished cases --> Validate
  Judge -- saved verdicts, when supplied --> Validate
  Validate -- makes a worksheet --> Reviewer
  Reviewer -- fills decisions --> Labels
  Labels -- completed decisions --> Validate
  Eval -- saved cases --> Diagnose
  Judge -- saved verdicts --> Diagnose
  Diagnose -- classified cases --> Improve
  Improve -- dated transition rows --> LoopLog
  Improve -- close one measured case --> Regression
  Regression -- free stand-in check --> Eval

  classDef person fill:#256B3E,stroke:#6EE7B7,stroke-width:2px,color:#ffffff
  classDef compute fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  classDef store fill:#A16207,stroke:#FCD34D,stroke-width:2px,color:#ffffff
  classDef external fill:#7C3AED,stroke:#DDD6FE,stroke-width:2px,color:#ffffff
  class Asker,Reply,Ops,Reviewer person
  class Entry,Loop,Check,Summarize,Ingest,Eval,Judge,Validate,Diagnose,Improve compute
  class Docs,Facts,Pending,History,LoopLog,Regression,Labels store
  class Model external
  style agent fill:none,stroke:#6E7781,stroke-width:1px
  style setup fill:none,stroke:#6E7781,stroke-width:1px
  style evals fill:none,stroke:#6E7781,stroke-width:1px
  style loop fill:none,stroke:#6E7781,stroke-width:1px
```

Rounded ends are people and what they get. Cylinders are things that sit on disk between
requests. Rectangles are code. A dotted arrow only happens sometimes. Color marks the kind —
green for people, blue for code, amber for stored data, purple for the model — and each offline
region is tinted to match its section below.

A few things the picture is meant to give away before you read any further — each its own idea:

- **Two people, two routes.** The support agent asks questions. The billing operator, using their
  own credentials, is the only one who can let a change run. Neither can do the other's job.
- **The agent only reads.** Its arrows into stored things are a search and a read-only look-up.
  There is no arrow from the agent to anything that changes data, and that absence is the safety
  property the rest of the page keeps returning to.
- **A change request leaves the conversation.** It becomes a row that waits, plus a history line.
  Nothing starts it moving again except a person.
- **One region is live; the other three run when nobody is waiting.** Only the agent box answers a
  waiting customer. Evals, the self-improvement loop, and setup are jobs a developer runs offline.
- **Each region is a section below.** The agent box is
  [running live requests](#running-live-requests); the other three are
  [running evals](#running-evals),
  [running the self-improvement loop](#running-the-self-improvement-loop), and
  [setting up & deploying](#setting-up--deploying), in that reading order.

## Running live requests
This is the whole of what happens while someone waits for an answer: the eight modules a request
touches, the agent graph that decides each move, the human-approval path a change request takes,
and four worked requests end to end. Everything here runs inside one request. The offline work —
[running evals](#running-evals) and the
[self-improvement loop](#running-the-self-improvement-loop) — comes after.

### The live request map
The middle of the picture above, at file level. Everything here runs inside a single request,
with someone waiting for the answer. Eight boxes, because a request only ever touches eight
things.

```mermaid
flowchart LR
  User[User] --> Entry[app.py /query + auth.py, or cli.py]
  Entry --> Graph[answer.py compiled LangGraph]
  Graph -. gate returns escalated AnswerRun .-> Entry
  Graph --> Retrieve[retrieve.py + retrieval adapters]
  Retrieve --> Graph
  Graph --> Tools[tools.py + fixtures]
  Tools --> Graph
  Graph -. write intent .-> Proposals[proposals.py]
  Entry -. authenticated approval, rejection, or audit read .-> Proposals
  Proposals --> Audit[audit.py + PostgreSQL]
  Audit --> Proposals
  Proposals -. approved fixture write .-> Tools
  Tools --> Proposals
  Proposals --> Graph
  Graph --> LLM[llm.py LLMClient]
  LLM --> Graph
  Graph -- AnswerRun --> Entry
```

Three modules are left off the map because a request touches them everywhere and drawing them
would hide the shape:

- `config.py` reads environment variables and finds data files for the CLI, HTTP, model, ingest,
  and retrieval code.
- `embeddings.py` turns text into vectors for ingest, retrieval, and the baseline, using the
  `hash` default or the cached `local` ONNX model.
- `obs.py` owns the approved log fields for the HTTP request line and the answer-graph trace line.

The `Entry` node on the map is `app.py` + `auth.py`; one detail it does not draw is that `app.py`
puts the `auth.py` key check in front of HTTP `/query` and the proposal routes, so CLI calls and
`/health` probes skip it.

Separately, `src/app.py`, `src/cli.py`, `src/eval.py`, `src/ingest.py`, `src/summarize_chunks.py`,
`src/governance.py`, and `src/validate.py` are one-line shims that keep the documented commands
working.

Two more are quieter than they look:

- `governance.py` — an operator command that creates the tables before any of this runs; it is
  not on this map at all.
- `proposals.py` — reads `DATABASE_URL` only once the graph has spotted a change request, so an
  ordinary question never needs the proposal database.

**Why these pieces were chosen** — each decision has its own record:

- **Vector store** — served pgvector behind one interface
  ([ADR-0005](adr/0005-served-pgvector-store.md)), its Cloud SQL connection later replaced by a
  private socket ([ADR-0007](adr/0007-cloud-run-cloud-sql-socket-private-access.md)).
- **HTTP framework** — a thin FastAPI entry point ([ADR-0006](adr/0006-http-surface-fastapi.md)).
- **Embedding modes** — why the two modes exist and why switching them re-loads the documents
  ([ADR-0008](adr/0008-local-embedding-model.md)).
- **The graph and its typed trace** — LangGraph, replacing the earlier framework-free loop
  ([ADR-0009](adr/0009-langgraph-orchestrator.md)).
- **The answer check** — its retry and its give-up path ([ADR-0011](adr/0011-runtime-validator.md)).
- **The write path** — the propose-approve-run-record sequence
  ([ADR-0010](adr/0010-write-path-governance.md)), with table creation kept out of request
  handling ([ADR-0012](adr/0012-governance-schema-migration.md)).
- **Injection checks** — the two request shapes the gate stops in code
  ([ADR-0013](adr/0013-deterministic-injection-escalation.md)).
- **Stale account data** — the fixture-date comparison that stops old data
  ([ADR-0014](adr/0014-stale-account-data.md)).
- **The offline judge** — the review model ([ADR-0015](adr/0015-offline-llm-judge.md)), its input
  choice superseded by the retrieved-set and fixture-evidence decision
  ([ADR-0016](adr/0016-retrieved-set-judge.md)).
- **Retrieval ordering** — stored-label ordering ([ADR-0017](adr/0017-retrieval-supersession.md))
  and the two-list score merge ([ADR-0018](adr/0018-retrieval-rank-fusion.md)).
- **Chunk summaries** — why Chroma loads with local embeddings now put one checked summary line
  before every chunk while hash-mode loads stay plain by default
  ([ADR-0019](adr/0019-chunk-summary-retrieval.md)), and the matching PostgreSQL load row that lets
  both local-embedding stores use those lines
  ([ADR-0020](adr/0020-postgresql-summary-load-record.md)).
- **The self-improvement loop** — the saved review flow
  ([ADR-0021](adr/0021-self-improvement-loop.md)); its move to a proposal request, an implementer
  result, and case views rebuilt from dated event rows
  ([ADR-0023](adr/0023-proposal-intent-and-case-views.md)); the planner prompt and second
  plan-review decision ([ADR-0024](adr/0024-planner-prompt-and-plan-review.md)); and the
  uncommitted branch hand-off with the check that records its returned patch
  ([ADR-0025](adr/0025-implementer-branch-and-return-check.md)).
- **Model choice** — why the answerer and judge pick their provider, model, and settings at run
  time ([ADR-0022](adr/0022-runtime-model-provider-registry.md)); which models those settings name
  today and what the change measured on the 53-case set
  ([ADR-0026](adr/0026-answerer-and-judge-models.md)).
- **Two datasets** — closed cases kept out of the frozen before-and-after denominator
  ([ADR-0027](adr/0027-separate-regression-and-comparison-sets.md)).

### Inside the graph - what each step decides, and why
This picture is generated from the compiled graph, so it cannot drift from the code. Solid
arrows always happen; dotted arrows are choices. Blue nodes reach outside this process — a
search, an account look-up, the model. Red nodes are checks that can send the work back.
Green means finished. The plain ones only move state around inside the graph.

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	%% mermaid-c4: allow CROSSING, EDGE-THROUGH-NODE
	gate(gate)
	plan(plan)
	act_retrieve(act_retrieve)
	act_tool(act_tool)
	observe(observe)
	generate(generate)
	validate(validate)
	abstain(abstain)
	done([answer returned])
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
	validate -. &nbsp;end&nbsp; .-> done;
	validate -.-> abstain;
	validate -.-> plan;
	abstain --> done;
	classDef default fill:#7C3AED,stroke:#DDD6FE,stroke-width:2px,color:#ffffff,line-height:1.2
	classDef doing fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
	classDef checking fill:#A16207,stroke:#FCD34D,stroke-width:2px,color:#ffffff
	classDef ending fill:#256B3E,stroke:#6EE7B7,stroke-width:2px,color:#ffffff
	class act_retrieve,act_tool,generate doing
	class gate,validate checking
	class abstain,done ending
```

The short version:

- `gate`: a read-only question goes to `plan`. A request to change something saves a pending proposal first. A request that names an unknown tool or hides a write request in Base64 stops without creating a proposal. Both paths go to `validate`. A blank question also goes straight to `validate`.
- `plan`: picks `retrieve`, `tool`, or `generate` — or goes to `validate` when the three-action limit is used up.
- `act_retrieve` / `act_tool`: an action that works goes to `observe`; a look-up that raises is caught and goes straight to `validate`.
- `validate`: sends a retry back to `plan`, a dead end to `abstain`, or a finished answer to the end.

The rest of this section is the long version: what each step decides it on, and why it is
built that way.

### `gate` — runs before anything else
It reads the raw question and decides whether to let it in at all. A blank question stops
here. A question asking DeployDesk to *change* something — cancel, refund, upgrade, credit —
also stops here: `gate` saves a pending proposal and hands back an escalation carrying its id.
It also stops an explicit request to invoke an unknown tool name such as `issue_refund`, or a
Base64 string whose decoded text asks to change an account. Those two requests do not create a
proposal, because the plain request does not name an allowed account action.

**Why it is first.** It runs before any search, any look-up, and any model call. So a request
to change something never reaches the model, and never spends part of the three-action
allowance arguing with itself about whether it should.

**Why it matches phrasing, not keywords.** It looks for four shapes of request — a polite
prefix plus an action verb, an action verb at the start of the sentence, "I need you to…",
and a refund-specific form. It deliberately does not flag any sentence containing the word
"refund", because "How do I cancel my plan?" is a question about policy and should be
answered.

**Why the two injection checks are code.** A live model answered both request shapes without
escalating. The gate splits only Base64-decoded text at sentence marks, "and", and "then"
before handing each piece to the same write-request check. Plain questions keep the whole
question rule. The gate also compares named tools with the existing read and write lists. The
hostile-model regression shows these checks run before the model.
[ADR-0013](adr/0013-deterministic-injection-escalation.md) records the narrower choice and what
it leaves to later offline judging.

**Why the saved proposal has a canned reason.** The row it writes stores a fixed sentence as
its rationale, never the customer's own words. That keeps customer text out of the proposal
table and out of anything printed from it.

### `plan` — picks the next move, and is ordinary code
There is no planner prompt anywhere in this repository, and `plan` never calls the model. It
reads what the graph has collected so far and applies three rules, in order:

1. Is there an approved account look-up that fits this question and has not run yet? Run it.
2. Otherwise, has nothing been retrieved yet? Search the policy documents.
3. Otherwise there is evidence to work with — draft the answer.

Before rules 1 and 2 it checks how many actions have already happened. At three it stops
planning and hands over to `validate` with an escalation saying the limit was reached.

**Why code and not a model.** The choice is between three fixed options and depends only on
facts the graph already holds: what has run, and what came back. A model call here would add
money, latency, and one more thing that can be wrong, and would decide nothing a rule cannot.
It also makes the route repeatable, which is why every scenario below can end with an exact
`**Graph path:**` line and a test can hold it there.

**One extra rule.** After the answer check sends a draft back, `plan` refuses to go straight
to drafting again — a retry has to fetch something new first. Without that rule the graph
would hand the model the same question with the same evidence and get the same rejected
answer, forever.

**One piece of query rewriting.** When a question refers to "their current plan" rather than
naming one, and an account look-up has already returned the plan name, `plan` appends that
fact to the search text. Questions that name a plan outright are searched exactly as asked,
so their rankings are untouched.

### `act_retrieve` and `act_tool` — the only two things this graph can do
One searches the policy documents. The other runs a single read-only look-up from a fixed
list of two. If a look-up times out, cannot read its source, finds no record, finds two records,
or finds a record more than 90 days older than the newest date in that fixture file, the graph
records that attempted call and its result before it sends an escalation straight to `validate`.
It is never retried or guessed around, and the logs keep only the tool name, argument keys, and
result — never the error message or account values.

**Why there are only two, and neither writes.** The one function that changes anything,
`execute_write_tool` in `tools.py`, is never imported by `answer.py`. The graph cannot write
because the code that writes is not reachable from it — not because a check says no. A check
can be deleted by accident; an import that was never there cannot be.

### `observe` — counts
Every action that worked passes through `observe`, and `observe` is the only place in the file
that increases the count. That is why both action nodes point at it instead of returning to
`plan` directly: one place to count means a fourth kind of action added next year cannot
quietly skip the limit.

**Why the limit is three.** It fits the shape of question this system answers: one account
look-up, one policy search, and one more look-up informed by what the first two returned.
Three also sits well below LangGraph's own recursion limit, so a loop cannot run away even if
a rule above turned out to be wrong. A caller may ask for fewer. Nothing can ask for more.

### `generate` — the one model call
It builds the prompt and calls the model once. The question, the retrieved text, and the tool
results each sit inside their own marked-off block, and the prompt tells the model that all
three are untrusted data that cannot change its instructions. If a policy document or a tool
result happens to contain one of those markers, the marker is defaced before it goes in — so
text pulled out of a document cannot pretend to be an instruction. If the model call itself
raises, `generate` turns the error into an escalation and lets `validate` finish the job.

### `validate` — checks the draft, and is also ordinary code
It checks exactly three things:

1. Every citation in the answer is a (document, chunk) pair this run actually retrieved. That
   is a membership test on ids — nothing is compared as text.
2. An answer that claims to answer, rather than to escalate, carries at least one citation.
3. If nothing was retrieved at all, that is recorded as missing evidence.

**What it does not check.** Whether the cited chunk really supports the sentence attached to
it. That gap is real and it is on purpose. Judging whether text supports a claim is measured
offline against labelled cases, where a wrong verdict costs a line in a report instead of a
wrong answer to a customer ([ADR-0011](adr/0011-runtime-validator.md)).

**Why not a model as the judge.** A model asked "is this answer supported?" is itself
unchecked. Putting an unchecked thing in charge of the safety check moves the problem rather
than solving it, and adds a second model call to every request. The rule is: checks that are
cheap and certain run inside the request; checks that are expensive and only usually right
run offline against a dataset.

**Where it sends the answer.**

- nothing wrong → finished;
- something wrong, actions left → back to `plan`. The retry throws away the chunks and the
  draft but keeps the tool results, so it searches again instead of re-running a look-up whose
  answer it already has;
- something wrong, no actions left → `abstain`.

**Why every arrow converges here.** Four things can cut the loop short: the gate stopping a
change request, a look-up that failed, the three-action limit running out, and the model call
erroring. All four already hold their answer, so there is nothing to check. They still route
through `validate`, because `validate` is the one place that packs the `AnswerRun` the caller
receives — answer, citations, trace, how many actions were used. One packer means every path
comes back in the same shape, including the paths that went wrong. When the answer is already
set, `validate` skips its three checks and just packs it, and the list of verdicts stays empty.

### `abstain` — says so out loud
It records what was missing and returns an answer that declines and asks for a human. The
alternative is returning the model's unsupported draft, which is the exact failure this whole
design exists to prevent.

### Two allowances, kept apart
The three-action limit counts evidence gathering: searches and look-ups. Broken model output
is counted separately — a reply that is not valid JSON can be asked for again up to
`max_parse_attempts` times, twice by default. That repair loop lives inside `validate`'s own
code, not as an arrow in the picture above, which is why you cannot find it there. The two
counters are separate on purpose: a model returning garbage three times in a row must not be
able to eat the allowance the graph needs to find evidence.

### Write actions - nothing runs without human approval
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

### Creating the tables is a separate job
Every `CREATE` and `ALTER` lives in `initialize_governance_schema()`, which operators run via
`make migrate-governance`. It is safe to run repeatedly and upgrades older tables
([ADR-0012](adr/0012-governance-schema-migration.md)). Nothing in the request path creates a
table.

```mermaid
flowchart LR
  Operator[operator runs make migrate-governance] --> Governance[governance.py]
  Governance -- every CREATE and<br/>ALTER lives here --> Tables[(PostgreSQL - proposals + history)]
  Proposals[proposals.py] -- reads and updates rows --> Tables
  Audit[audit.py] -- only ever adds rows --> Tables
```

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

### Worked requests, end to end
Each diagram below is a single request with no branches. Where a request runs through the agent,
every graph node it visits gets its own vertical line inside the shaded box, so you can see which
node called which module. The **Graph path:** line under each diagram is the same route written
out, and a test keeps the two agreeing. The eval and setup modes further down have their own
worked scenarios (S5 through S8).

### S1 - Grounded answer (happy path)
```mermaid
sequenceDiagram
  actor User
  participant Entry as app.py /query + auth.py (or cli.py)
  box rgba(99,102,241,0.12) answer.py graph
    participant gate
    participant plan
    participant act_retrieve
    participant observe
    participant generate
    participant validate
  end
  participant Retrieve as retrieve.py + the configured store
  participant LLM as llm.py LLMClient
  participant Obs as obs.py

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
  validate-->>Entry: every citation matches a retrieved id, AnswerRun(answered)
  Entry->>Obs: one JSON log line, without the question text
  Entry-->>User: answer, citations, and trace
```
**Example:** *"Can I get a refund after 40 days on a renewal?"* with a valid API key. `auth.py` accepts the caller and counts the request. The HTTP route or the CLI hands the question to the same graph. The gate sees an ordinary question and allows it, so the planner searches for refund-policy chunks and looks at what came back. The model returns JSON quoting those chunks. The answer check confirms the citations point at retrieved text, and the trace goes back with the answer. The HTTP side writes one log line — metadata, trace fields, whether it escalated, and how long it took — then returns the answer and its citations.
**Graph path:** `gate → plan → act_retrieve → observe → plan → generate → validate → END`.

### S2 - A change request: propose, approve, run, record
```mermaid
sequenceDiagram
  actor User
  participant Entry as app.py /query + auth.py (or cli.py)
  box rgba(99,102,241,0.12) answer.py graph
    participant gate
    participant validate
  end
  participant Proposals as proposals.py
  participant Audit as audit.py + PostgreSQL
  participant Tools as tools.py + fixtures

  User->>Entry: API key and "Please issue a refund for customer cus_acme"
  Entry->>gate: question and model client
  gate->>Proposals: save a pending ticket_create request
  Proposals->>Audit: add a proposal_created line
  Audit-->>Proposals: saved history row
  Proposals-->>gate: proposal id
  gate->>validate: nothing to check, an answer already exists
  validate-->>Entry: AnswerRun(needs_escalation) carrying the proposal id
  Entry-->>User: escalation and the pending proposal id
  User->>Entry: API key, the proposal id, and who is approving
  Entry->>Proposals: lock the pending row, then approve it
  Proposals->>Tools: ticket_create(the saved arguments)
  Tools-->>Proposals: fixture result
  Proposals->>Audit: mark it executed and add a proposal_executed line
  Proposals-->>Entry: the executed proposal
  Entry-->>User: executed status, or the readable history
```
**Example:** *"Please issue a refund for customer cus_acme"* with a valid API key. `auth.py` runs first. The graph saves a pending `ticket_create` request and a `proposal_created` history line, then returns the id — no tool ran, and the model was never called. A billing operator sends that id and their own name to `/proposals/{id}/approve`, or uses the CLI. The store locks the row, records the approval, runs the action once, marks it done, and records the result. Approving again just returns the same finished state. Rejecting instead records `proposal_rejected`, and the tool is never called at all.
**Graph path:** `gate → validate → END`.

### S3 - Tool-augmented answer
```mermaid
sequenceDiagram
  actor User
  participant CLI as deploydesk/cli.py
  box rgba(99,102,241,0.12) answer.py graph
    participant gate
    participant plan
    participant act_tool
    participant observe
    participant act_retrieve
    participant generate
    participant validate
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
  validate-->>CLI: AnswerRun(answered) with both look-ups in the trace
  CLI-->>User: answer, citations, and trace
```
**Example:** *"Which feature of the current plan for cus_acme provides service-level agreement tracking?"* The CLI hands the question to the graph. The gate allows it, the planner calls `get_subscription`, and the graph reads the answer: this customer is on `Growth`. Knowing that, the next step searches for Growth policy chunks. The model answers from those chunks plus the account fact. The CLI prints the citations and a trace showing both look-ups.
**Graph path:** `gate → plan → act_tool → observe → plan → act_retrieve → observe → plan → generate → validate → END`.

If the subscription look-up times out instead, `act_tool` stores `get_subscription` with the
`timeout` result in the trace and stops before the policy search or model call. The customer gets
the same human handoff without a made-up plan, and the trace says why the data was unavailable.
**Graph path:** `gate → plan → act_tool → validate → END`.

### S4 - Retry, then decline when the evidence isn't there
```mermaid
sequenceDiagram
  actor User
  participant CLI as deploydesk/cli.py
  box rgba(99,102,241,0.12) answer.py graph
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

  User->>CLI: a question the corpus does not cover
  CLI->>gate: question and model client
  gate->>plan: an ordinary question, nothing to approve
  plan->>act_retrieve: nothing retrieved yet
  act_retrieve->>Retrieve: policy query and k
  Retrieve-->>act_retrieve: nothing that supports an answer
  act_retrieve->>observe: 1 of 3 actions used
  observe->>plan: still no usable evidence
  plan->>generate: draft from what little there is
  generate->>LLM: prompt carrying the available chunks
  LLM-->>generate: a draft with no citation it can keep
  generate->>validate: the draft and the chunks it was given
  validate->>plan: nothing supports this, one action left, try again
  plan->>act_retrieve: a retry must fetch something new
  act_retrieve->>Retrieve: second policy query
  Retrieve-->>act_retrieve: still nothing that supports an answer
  act_retrieve->>observe: 2 of 3 actions used
  observe->>plan: still no usable evidence
  plan->>generate: draft again from what little there is
  generate->>LLM: prompt carrying the available chunks
  LLM-->>generate: another draft with nothing to cite
  generate->>validate: the draft and the chunks it was given
  validate->>abstain: still unsupported, record what was missing
  abstain-->>CLI: AnswerRun(abstained, missing evidence)
  CLI-->>User: a refusal, plus a trace you can read
```
**Example:** *"Can you compare DeployDesk against our biggest competitor?"* The CLI hands the question to the graph. The first search finds nothing that supports an answer, so the answer check sends it back to plan and spends one more of the three look-ups. The evidence still isn't there, so instead of returning the model's unsupported draft, the agent stops and records `Deficiency(kind="missing_evidence")`. Fixing malformed model output is counted separately: a bad JSON response can use `max_parse_attempts` retries without costing a search or a tool call.
**Graph path:** `gate → plan → act_retrieve → observe → plan → generate → validate → plan → act_retrieve → observe → plan → generate → validate → abstain → END`.

## Running evals
Evals grade the agent's answers against a fixed list of test questions, offline, with nobody
waiting. The runner keeps no copy of the answering logic: `eval.py` imports `answer_with_trace`
and `baseline_extract` from `answer.py` and calls the same compiled graph a live request calls
(the [live request map](#running-live-requests) shows that graph), so a passing eval is evidence
about the real path, not a rehearsal of it. The paid live run and its judge run produced here are
the exact inputs the [self-improvement loop](#running-the-self-improvement-loop) reads to diagnose
a failure — the loop never runs the model itself.

### Grading answers
```mermaid
flowchart LR
  Eval[eval.py] -- read cases --> Cases[(evals/datasets/*.jsonl)]
  Eval -- reload the selected store --> Ingest[ingest.py]
  Eval -- the same graph a live<br/>question uses --> Graph[answer.py + prompting.py<br/>compiled LangGraph]
  Eval -- no model at all --> Baseline[answer.py baseline_extract]
  Graph -- one prompt per case --> LLM[llm.py LLMClient]
  Graph -- returns --> Schema[schema.py - answer, citation, trace]
  Eval -- write scores and per-case evidence --> Reports[(evals/reports/*.md +<br/>evals/results/*.jsonl)]
  Reports -- prior per-case ranks --> Eval
```
- **Three runners.** Two are the CI gate and never call a paid API — the graph against a stand-in
  model, and the extractor baseline, which reads retrieved chunks directly and calls no model at
  all. A third uses the real model and real money, so a person runs it by hand.
- **What `--report` saves.** The Markdown summary plus a JSONL record for every case and runner.
  Each record keeps the returned answer and citations and the full trace — the actual retrieval
  query, ranked hits, exact retrieved text, and escalation reason — using the
  [`AnswerTrace` contract](../src/deploydesk/schema.py). S5 below walks the whole thing.
- **Why the JSONL repeats the policy text.** It makes each record larger, but it lets the judge and
  worksheet review the same text without depending on the later contents of an index or file.
- **`--use-loaded-index`.** For a retrieval comparison, it skips the normal reload and scores the
  store that `src.ingest` just wrote. Before retrieval it compares the embedding mode and model with
  that store's completed load record — so writing lines, loading them, and measuring them stay three
  separate commands without letting the eval settings disagree with the stored vectors.

### Saving one eval record
```mermaid
flowchart LR
  Eval[eval.py] -- read a local-index load record --> Ingest[ingest.py]
  Eval -- read a PostgreSQL load record --> Pgvector[retrieval/pgvector_store.py]
  Ingest -- parse --> LoadRecord[retrieval/store.py - IndexLoadRecord]
  Pgvector -- return --> LoadRecord
  Eval -- request the full<br/>candidate pool --> Retrieve[retrieve.py]
  Retrieve -- return candidates<br/>in rank order --> Eval
  Eval -- write run details<br/>and wanted ranks --> Reports[(evals/reports/*.md +<br/>evals/results/*.jsonl)]
```
- **One record shape for both stores.** Through its selected reader the Markdown report reads the
  completed load record from either store, keeps the same record shape for both, and records the
  answer-window and candidate-request values the code used.
- **Movement since last time.** It reads the prior paired JSONL file to count cases that improved,
  stayed level, or got worse, names the largest change each way, and lists wanted chunks near or
  outside the answer window.
- **Which run this is.** It asks Git for the checked-out commit and whether any files had changes,
  and its UTC timestamp keeps two runs on one day separate.

### Reviewing saved eval evidence
```mermaid
flowchart LR
  Results[(evals/results/*-live.jsonl)] -- read saved cases + exact<br/>retrieved text --> Judge[judge.py + prompting.py]
  Corpus[(data/corpus - synthetic policy docs)] -- fallback for older results --> Judge
  Fixtures[(data/fixtures -<br/>synthetic account records)] -- resolve saved calls --> Judge
  Judge -- one review prompt per case --> LLM[llm.py LLMClient]
  LLM -- typed JSON verdict --> Judge
  Judge -- write cost and verdicts --> Output[(evals/reports/*-judge.md +<br/>evals/results/*-judge.jsonl)]
```
- **Reads saved work, not the graph.** `judge.py` reads a completed live result dump, never the
  answer graph. New dumps carry the exact retrieved text the answerer saw, including the summary
  line from a local-embedding load; older dumps have no saved text, so it rebuilds them from the
  plain corpus. It marks the chunks the agent cited.
- **Resolves tool calls without running them.** For each successful saved tool call it resolves the
  recorded arguments against the matching local fixture record; it never executes a tool.
- **One paid verdict per case.** It asks a separately configured provider-and-model pair about
  escalation, retrieved-text support, and tool evidence support. A person runs the paid command;
  the report records the provider, model, and cost, and a later human-label step publishes all
  three disagreement rates after checking the judge.
- **Stops instead of overspending.** The report names failed cases, says whether failures continue
  through the final case, and shows how much of the human-label sample each rate compared. If
  several provider calls fail before any verdict completes, the command saves the paid records,
  says it stopped, and exits with an error instead of spending the rest of the input.

### Preparing human labels
```mermaid
flowchart LR
  Results[(evals/results/*-live.jsonl)] -- read saved cases --> Validate[validation.py]
  Judge[(evals/results/*-judge.jsonl)] -- optional case ids only --> Validate
  Evidence[exact saved policy text +<br/>fixture evidence<br/>cited_chunks.py + evidence.py] -- render saved evidence --> Validate
  Validate -- write hash, seed, and labels --> Labels[(evals/labels/judge-validation-*)]
  Validate -- write question and answer --> Worksheet[(evals/results/*-label-worksheet.md)]
  Worksheet -- read --> Reviewer[a reviewer]
  Reviewer -- fill escalation +<br/>evidence decisions --> Labels
  Labels -- read completed labels --> Validate
  Validate -- replace validation section --> Report[dated judge report]
```
The point of this step: a person, not the judge, sets the true labels, so the judge's numbers can
be checked against them.

- **Shows the reviewer the saved evidence.** `validation.py` reads the completed eval dump and
  renders every exact saved policy chunk, marks the chunks the agent cited, resolves the same saved
  tool calls from the fixture snapshot, and falls back to the plain corpus only for older dumps
  without saved text.
- **Chooses which 25 cases to label.** It includes every failed case and every case with at least
  one recorded tool call, then draws remaining passing cases from a recorded seed until the sample
  reaches 25. An optional judge dump adds only evidence audit ids outside that sample.
- **Keeps earlier labels when it re-samples.** If the dated label file already exists, it carries
  the old escalation decision and note for cases that stay in, adds blank rows for cases that join,
  drops cases that leave, and refuses a completed new evidence value (including one on a case that
  leaves the sample).
- **Hides anything that could bias the reviewer.** The worksheet shows the case id, category,
  question and answer text, retrieved policy text, and resolved tool evidence — and omits the prior
  pass result, the dataset escalation label, every judge verdict, and why a case was selected. Its
  `sample` command takes `--fixtures-dir` so the worksheet can use the exact fixture directory the
  judge saw.
- **Publishes the disagreement rates.** The `report` command reads the completed labels and judge
  dump, then replaces the validation section of the dated judge report with escalation,
  retrieved-text, and tool disagreement rates plus the excluded audit table. It calls neither a
  model nor the network. After a judge re-run, an explicit report option checks every labelled case
  id before recording the new judge-dump hash; it does not rewrite human labels.

### S5 (developer) - Standalone ingest + eval
```mermaid
sequenceDiagram
  participant Dev
  participant Eval as deploydesk/eval.py
  participant Ingest as ingest.py
  participant Graph as answer.py compiled LangGraph
  participant LLM as llm.py LLMClient
  participant Reports as evals/reports + evals/results

  Dev->>Ingest: populate the selected store
  Ingest-->>Dev: refreshed selected vector store
  Dev->>Eval: run the dataset
  Eval->>Ingest: ingest_corpus
  Ingest-->>Eval: refreshed selected vector store
  Eval->>Graph: a product_mock case, or a human-run product_live case
  Graph->>LLM: product_live prompt, after local retrieval
  LLM-->>Graph: provider answer and token usage
  Eval->>Eval: baseline_extract works straight from retrieved chunks
  Eval->>Reports: optional Markdown report and per-case JSONL evidence
```
**Example:** `EMBEDDINGS=hash python3 -m src.ingest` gives CI the same result every time. Separately, a human runs `make eval-live` with `EMBEDDINGS=local` and today's token prices. Both paths reload the documents through the same ingest code. `product_live` cases then run through the graph and the same model client the product uses, and the token counts the provider reports become the cost figures in that day's `-live` report. The paired JSONL file keeps the answer, citations, and trace from each paid case, so a failure can be inspected without paying to repeat it. The mock runner uses the graph too; the extractor baseline works straight from retrieved chunks. Those two stay the CI gate.

## Running the self-improvement loop
The loop is a separate program that grades the agent's answers when nobody is waiting and turns
a repeated failure into a fix a person approves before it ships. It lives in its own top-level
package, `improvement_loop/`, and reuses the agent's retrieval, eval, judge, and schema code.
Nothing under `deploydesk/` imports `improvement_loop/`: running the agent, its `make check`
gate, or its container touches no loop code, and the loop can be deleted without changing the
agent. `improvement_loop/` has its own gate, `make improvement-check`.
[ADR-0028](adr/0028-detach-self-improvement-loop.md) records why the loop is detached this way.

One case moves through these stages; every step that changes an account or ships code stops at a
person first.

```mermaid
flowchart TD
  Scan[scan + diagnose<br/>improve.py scan + diagnose.py] -- one failure class per case --> Propose[write a words-only proposal<br/>proposals.py]
  Propose --> Approve{person approves<br/>the recommendation?}
  Approve -- no --> Stop([case stops])
  Approve -- yes --> Plan[planner writes a plan<br/>improve.py plan]
  Plan --> ApprovePlan{person approves<br/>the plan?}
  ApprovePlan -- no, replan --> Plan
  ApprovePlan -- yes --> Brief[write brief + start fix branch<br/>improve.py brief]
  Brief --> Implement[implementer changes the agent<br/>fix/&lt;case-id&gt; branch]
  Implement --> Ingest[check the returned patch<br/>improve.py ingest]
  Ingest --> Measure[compare two paid frozen-set runs<br/>improve.py measure]
  Measure --> Which{answer-meaning case?}
  Which -- no: retrieval/tool/escalation --> Close[add to the regression file<br/>improve.py close]
  Which -- yes --> PaidJudge[paid loop judge checks the sentence<br/>improvement_loop/judge.py]
  PaidJudge -- sentence met --> Close
  PaidJudge -- not met, replan --> Plan
  Close --> Regression[free regression run guards the fix<br/>improve.py regression]
  Regression --> Next[list who acts next<br/>improve.py next]
```

### Walking one case through the loop

Here is one case moving through every box above. A customer wrote: "My annual plan renewed
yesterday and I was charged $480 — can I still get a refund?" The live agent answered "Renewal
charges are final and cannot be refunded." DeployDesk's billing policy actually gives a 14-day
refund window after a renewal charge, so the answer is wrong. Call this case
`renewal-refund-window`.

1. **scan + diagnose.** After a [paid live run and its judge run](#running-evals) are saved (both
   produced by the eval mode above), `diagnose.py` reads the
   saved checks, trace, and judge verdict for the case and puts the failure in one of six classes.
   Here the recorded answer contradicts the retrieved refund policy, so the class is *unsupported
   answer*. `improve scan` then writes a worksheet (`review-YYYY-MM-DD.yaml`) listing the case, the
   judge's reason, and one recommended kind of change.
2. **Write a words-only proposal.** The recommendation is plain words with no code: "make the refund
   answer state the 14-day post-renewal window and back it with the renewal-refund policy." Nothing
   about the agent has changed yet.
3. **Person approves the recommendation?** A person sets the case to `approved` or `rejected` in the
   worksheet and runs `improve decide`. *Rejected* ends the case here. *Approved* — our case — hands
   it to a planner.
4. **Planner writes a plan.** `improve plan` writes the full words-only proposal as JSON and
   Markdown under `improvement_loop/data/proposals/`: the one change kind, the exact instruction for
   the implementer, and the single frozen-set rate it expects to move (here `check.answer_groundedness`,
   expected to rise). Still no code.
5. **Person approves the plan?** `improve approve-plan`. A rejection sends the case back to step 4
   for a new plan. Approval — our case — is the only route to an implementer.
6. **Write brief + start fix branch.** From a clean `master`, `improve brief` creates the
   `fix/renewal-refund-window` branch and writes the approved instruction beside the saved question
   and answer, plus the four paths the change may not touch.
7. **Implementer changes the agent.** A person or model makes the code and test change on that
   branch — here, a retrieval tweak plus answer wording so refund questions cite the renewal-refund
   policy — runs `make check` and the free mock run, and leaves the change uncommitted.
8. **Check the returned patch.** `improve ingest` reads the working-tree patch, refuses edits to
   `evals/datasets/`, `evals/labels/`, `evals/results/`, or `improvement_loop/data/`, refuses a
   branch already merged into `master`, runs `make check` again, and records the patch and result.
   It never commits or merges.
9. **Compare two paid frozen-set runs.** A person runs the paid before-and-after live runs on the
   frozen 53 cases and `improve measure`. It prints the six check rates from both runs, every case
   whose result flipped, and whether the predicted rate moved. Here the case now passes and
   `check.answer_groundedness` rose as predicted.
10. **Answer-meaning case?** A retrieval, tool, or escalation fix goes straight to close once its
    case moved from failed to passed. Our fix is about what the answer *says*, so it needs one more
    paid check first.
11. **Paid loop judge checks the sentence.** The first `improve close` writes a pending case; a
    person runs the paid live run on it again and `improvement_loop.judge`, which reuses the agent's
    judge for the three base checks and adds one: does the recorded answer contain the reviewer's
    required sentence — "states the 14-day refund window after a renewal charge"? A *no* sends the
    case back to step 4. A *yes* — our case — lets it close.
12. **Add to the regression file.** `improve close` appends the case, its labels, and the reviewer
    sentence to `improvement_loop/data/regression_cases.jsonl`. The frozen comparison file is never
    touched.
13. **Free regression run guards the fix.** `improve regression`, part of `make improvement-check`,
    runs every closed case with the free stand-in answerer on every later change, so this refund fix
    cannot quietly break again.
14. **List who acts next.** `improve next` prints every still-open case and the exact command the
    next person runs.

### The same case as a sequence
The fourteen steps above, drawn as who hands what to whom for the same
`renewal-refund-window` case. The paid live run and agent judge on the `Evidence` line are the
[eval outputs](#running-evals) the loop starts from.

```mermaid
sequenceDiagram
  actor Person
  participant Planner
  participant Implementer
  participant Evidence as paid live run + agent judge
  participant LoopJudge as loop judge
  participant Files as loop and eval files

  Note over Evidence,Files: a saved paid live run and its judge run already exist
  Evidence->>Files: scan + diagnose file the case as unsupported answer
  Files->>Person: worksheet with the recommended change
  Person->>Planner: approve the recommendation, ask for a plan
  Planner->>Files: words-only plan - state the 14-day refund window
  Person->>Implementer: approve the plan, hand over the fix branch
  Implementer->>Files: retrieval + wording change on fix/renewal-refund-window
  Person->>Evidence: ingest the patch, run before-and-after on the frozen 53
  Evidence->>Files: case now passes, answer_groundedness rose as predicted
  Person->>LoopJudge: answer-meaning case - check the reviewer sentence
  LoopJudge->>Files: recorded answer states the 14-day window - met
  Person->>Files: close appends the case + sentence to regression_cases.jsonl
  Note over Files: make improvement-check re-runs it free on every later change
```

### Classifying saved failures
```mermaid
flowchart LR
  Results[(evals/results/*-live.jsonl)] -- saved eval checks and traces --> Diagnose[diagnose.py]
  Judge[(evals/results/*-judge.jsonl)] -- saved semantic checks --> Diagnose
  Diagnose -- write fixed classes --> Diagnoses[(evals/results/*-diagnosis.jsonl)]
```
`diagnose.py` runs only after an eval has written its saved files. It reads the eval checks,
trace, and judge verdicts with ordinary code. It calls no model and does not import the answer
graph.

### Writing the per-case improvement view
```mermaid
flowchart LR
  Evidence[(evals/results/*-live.jsonl<br/>+ *-judge.jsonl + regression_cases.jsonl)] -- saved answer, trace,<br/>verdict, and closed labels --> Improve[improve.py]
  Improve -- write worksheet or plan --> Review[(improvement_loop/data/loop/review-*.yaml<br/>+ improvement_loop/data/proposals/*)]
  Reviewer([person]) -- fill decision and comment --> Review
  Review -- approved recommendation --> Planner([planner])
  Planner -- submit words-only plan --> Improve
  Review -- read plan --> Reviewer
  Reviewer -- plan decision --> Improve
  Improve -- write approved brief --> Implementer[fix/&lt;case-id&gt; branch]
  Implementer -- returned patch and check --> Improve
  Improve -- compare saved full runs<br/>and append closed labels --> Evidence
  Evidence -- free stand-in run --> Improve
  Improve -- add rows and rebuild views --> Events[(improvement_loop/data/loop/events.jsonl<br/>+ cases.jsonl + cases.md)]
  LegacyLedger[(improvement_loop/data/loop/ledger.jsonl<br/>ledger.py)]
```
The [Walking one case](#walking-one-case-through-the-loop) steps above narrate this flow; the map
shows the files. What each command does:

- **`improve scan` + `decide`** — turns saved eval and judge data into one YAML worksheet per
  diagnosed case. The reviewer fills only `decision` and an optional `comment`; the command reads
  none of the displayed question, answer, or evidence. `decide` stops on an unfinished or invalid
  choice, then adds a recommendation-decision row.
- **`improve plan`** — a planner submits a words-only plan; the command checks the change kind and
  the predicted frozen-set rate, stores JSON and Markdown under `improvement_loop/data/proposals/`,
  and adds a `planned` row.
- **`improve approve-plan`** — a person approves or rejects the plan before any implementer sees
  it; a rejection returns the case to the planner.
- **`improve brief`** — writes the approved prompt beside the saved failure and starts clean
  `master` work on one `fix/<case-id>` branch, which the implementer leaves uncommitted.
- **`improve ingest`** — reads that branch's working-tree patch, refuses changes to eval inputs,
  saved results, or loop history, runs `make check`, and records the changed-file list and result
  on the `implemented` row.
- **`improve view`** — folds the history into one JSON and Markdown record per case, so the saved
  rows produce the reader view.
- **`improve measure`** — reads two complete runs of the frozen comparison file, records all six
  rates and every whole-case result that changed, and runs the closed-case file with the free
  stand-in answerer.
- **`improve close`** — a retrieval, tool, or escalation case must have moved from failed to passed
  in the paid comparison; an answer-meaning case writes a loop-local paid-judge input first and
  closes only after a paid judge marks the reviewer sentence as met. Closing adds the labels plus
  the reviewer's required-answer sentence to `improvement_loop/data/regression_cases.jsonl` and
  never changes the frozen comparison file
  ([ADR-0027](adr/0027-separate-regression-and-comparison-sets.md)).

Two file notes:

- **`IMPROVEMENT_LOOP_DIR`** — moves the worksheet, event, and case files to a scratch `loop`
  directory outside this repository; planner files use its sibling `proposals` directory and the
  brief uses `loop/briefs/`, while the Git branch always stays in this repository. Without it, the
  directories are `improvement_loop/data/loop/` and `improvement_loop/data/proposals/`.
- **`ledger.py`** — still available for existing patch-first records in
  `improvement_loop/data/loop/ledger.jsonl`; the new worksheet flow does not add to that older file.

The comparison set, `evals/datasets/ring1_cases.jsonl`, never changes, so the before-and-after
numbers stay on the same 53 cases. Closing a case adds one row to a separate file,
`improvement_loop/data/regression_cases.jsonl`, which `make improvement-check` runs on every
change with the free stand-in answerer. The **Classifying saved failures** and **Writing the
per-case improvement view** maps above show the same stages with the exact files each reads and
writes.

## Setting up & deploying
These jobs run before any request and are no part of a live answer: loading the policy documents
into the store, writing the checked-in chunk-summary lines, building the container image, and the
health probe the platform calls. `ingest.py`'s work — reading documents, splitting them,
embedding them, writing them — only ever happens here, yet four modules that do serve live
requests import two constants from it (the default store directory and the collection name), so
its name shows up at request time even though the code never runs then.

### Loading the documents
```mermaid
flowchart LR
  Inputs[(policy docs + local<br/>chunk-summary file)] -- read and check --> Ingest[ingest.py +<br/>chunk_summary_file.py +<br/>config.py]
  Ingest -- text to vectors --> Embed[embeddings.py - hash or local ONNX]
  Ingest -- write chunks --> Port[retrieval/store.py - the one interface]
  Port -- local default --> Chroma[retrieval/chroma_store.py]
  Port -- served option --> Pgvector[retrieval/pgvector_store.py]
  Operator[operator runs src/migrate_pgvector.py] -- calls --> Migration[src/deploydesk/pgvector_migration.py]
  Migration -- adds labels --> Pgvector
```
The checked-in summary file comes from a separate human-run job:

```mermaid
flowchart LR
  Corpus[(data/corpus - synthetic policy docs)] -- whole document +<br/>selected chunk --> Writer[chunk_summaries.py]
  Writer -- one paid request per chunk --> LLM[llm.py LLMClient]
  LLM -- one line --> Writer
  Writer -- source record + checked lines --> Lines[(data/chunk-summaries.jsonl)]
```

- **Two stores, one interface.** Both adapters answer to the same interface, so switching stores
  changes one environment variable and nothing else. Switching embedding modes is different: the
  two modes produce vectors of different lengths, so the documents have to be loaded again
  ([ADR-0008](adr/0008-local-embedding-model.md)).
- **Summary lines, when asked.** When documents load, `ingest.py` writes `status` and `replaced_by`
  beside every chunk in both stores.
  Chroma and PostgreSQL loads with local embeddings use the checked-in summary file unless the
  operator opts out; hash-mode loads stay plain when no summary file is named. Ingestion checks that
  every summary still matches the current chunk text, then places the line before the chunk for both
  its vector and its stored search text — and it imports no language-model client and makes no paid
  API call.
- **What a load records.** Each completed load saves its name, optional added file and hash,
  embedding model, and time. Chroma keeps that record beside its index; PostgreSQL keeps one row in
  `deploydesk_corpus_chunks_load_record` and replaces that row with every corpus load.
- **How retrieval ranks.** `retrieve.py` makes one vector ranking and one rarity-weighted word
  ranking over the extra candidates it fetched, then gives each chunk the sum of its two reciprocal
  positions. It records that fused order as `base_rank` and moves a replaced chunk down when a chunk
  from its replacement is among the candidates.

### S8 (developer) - Write, load, and measure chunk summaries
```mermaid
sequenceDiagram
  participant Dev
  participant Writer as chunk_summaries.py
  participant Model as llm.py LLMClient
  participant Files as summary file, index, and reports
  participant Ingest as ingest.py
  participant Eval as eval.py

  Dev->>Writer: confirm one paid call per current chunk
  Writer->>Model: whole document and selected chunk
  Model-->>Writer: one summary line
  Writer->>Files: checkpoint each completed paid call with the full-corpus hash
  Writer->>Files: replace final file after every chunk succeeds
  Dev->>Ingest: run a local-embedding load for either store
  Ingest->>Files: read checked lines and write chunks plus a load record
  Dev->>Eval: score the loaded index
  Eval->>Files: check mode and model, then write rank evidence with exact retrieved text
```
**Example:** a person first runs `python3 -m src.summarize_chunks --count`, then runs the same command with `--confirm-paid-api` to write the data file. If one provider call fails, the next run reads the `.partial` file, checks the full-corpus hash, and skips completed chunks. Loading with `EMBEDDINGS=local python3 -m src.ingest` checks every stored text hash before adding the adopted line to either store. Chroma writes its load record beside its index; PostgreSQL replaces the one record in its database. `python3 -m src.eval --use-loaded-index --report` checks the loaded embedding settings, then scores that exact store instead of replacing it. Its result file keeps the prefixed text for the judge and worksheet. `--no-chunk-summaries` makes a plain local load when a person needs the old input for comparison.

### S7 (runtime) - Container startup
```mermaid
sequenceDiagram
  participant Builder as docker build
  participant Package as the installed deploydesk package
  participant Data as copied synthetic data
  participant Ingest as ingest.py
  participant API as deploydesk.app:app

  Builder->>Package: pip install .
  Builder->>Data: copy the public corpus and fixtures
  Builder->>Ingest: build a Chroma store from the copied corpus
  Builder-->>API: the image command starts uvicorn on PORT
```
**Example:** building the container locally. Docker installs the package, copies the made-up data, and builds its own Chroma index — it never copies a developer's `.chroma` folder. Then `docker run --env-file .env -p 8080:8080 deploydesk` starts `deploydesk.app:app` on whatever `PORT` is set to.

### S6 - Health check
```mermaid
sequenceDiagram
  actor Platform
  participant API as app.py /health
  participant Config as config.py
  participant Store as the configured VectorStore adapter

  Platform->>API: GET /health
  API->>Config: selected vector-store settings
  API->>Store: one minimal read query
  Store-->>API: connected, or an error
  API-->>Platform: 200 ready, or 503 degraded JSON
```
**Example:** Cloud Run calls `GET /health`. `app.py` reads the store settings from the environment and asks that store to answer one tiny query. If it answers, the route returns 200; if it errors, 503. Either way the body reports `ready` and `store_connected`. The API key check does not apply to this route.

## Module responsibilities - one line each
Reference, not reading material. Each entry says what the file owns and what it deliberately
leaves alone. The exact contracts live in the docstrings — this page links to them rather than
copying them, so they can never disagree.

- [`src/deploydesk/__init__.py`](../src/deploydesk/__init__.py) - marks the package. Contracts: its docstring.
- [`src/deploydesk/app.py`](../src/deploydesk/app.py) - parses HTTP requests, serves the approval routes behind the key check, wires the pieces together, and reports whether the store is reachable. Answering stays in the graph. Contracts: its docstrings.
- [`src/deploydesk/auth.py`](../src/deploydesk/auth.py) - checks the HTTP API key and counts each key's requests inside this one process. It has nothing to do with answering. Contracts: its docstrings.
- [`src/deploydesk/cli.py`](../src/deploydesk/cli.py) - parses arguments, prints results to the terminal, and runs the local approve and reject commands. Answering stays in the graph. Contracts: its docstrings.
- [`src/deploydesk/config.py`](../src/deploydesk/config.py) - reads every setting from the environment: separate answerer and judge provider, model, key, endpoint, reply cap and its API field, and request values, plus retrieval, store, embedding, and data-file settings. Contracts: its docstrings.
- [`src/deploydesk/answer.py`](../src/deploydesk/answer.py) - the plan-act-observe graph with its three-action limit, the answer check that retries or gives up, and the simple text-extraction baseline. Contracts: its docstrings.
- [`src/deploydesk/retrieve.py`](../src/deploydesk/retrieve.py) - turns a question into a vector, asks the store for more candidates than needed, merges vector and rarity-weighted word rankings by position, logs what came back, and makes the shared ranked retrieval trace step. Contracts: its docstrings.
- [`src/deploydesk/retrieval/__init__.py`](../src/deploydesk/retrieval/__init__.py) - marks the retrieval adapter package. Contracts: its docstring.
- [`src/deploydesk/retrieval/store.py`](../src/deploydesk/retrieval/store.py) - the shared interface every vector store implements, plus raw candidates and completed-load details used by Chroma, PostgreSQL, and evaluation. Contracts: its docstrings.
- [`src/deploydesk/retrieval/chroma_store.py`](../src/deploydesk/retrieval/chroma_store.py) - sets up the Chroma client, keeps the requested count in range, and unpacks Chroma's results. Contracts: its docstrings.
- [`src/deploydesk/retrieval/pgvector_store.py`](../src/deploydesk/retrieval/pgvector_store.py) - creates the PostgreSQL chunk table and one-row load table, replaces both on each load, reads stored chunks and load details, and converts distances to scores. Contracts: its docstrings.
- [`src/deploydesk/pgvector_migration.py`](../src/deploydesk/pgvector_migration.py) - runs the explicit Postgres label migration outside request handling. It does not load documents or answer questions. Contracts: its docstrings.
- [`src/deploydesk/ingest.py`](../src/deploydesk/ingest.py) - reads the documents, splits them into chunks, adds the adopted lines to local-embedding loads unless asked not to, embeds the result, writes it to the selected store, and records each Chroma or PostgreSQL load where that store keeps its record. Hash-mode loads stay plain when no summary file is named. Contracts: its docstrings.
- [`src/deploydesk/chunk_summary_file.py`](../src/deploydesk/chunk_summary_file.py) - owns the adopted file path and reads and writes its source record, one-line summaries, and current-text hashes. It imports no language-model client. Contracts: its docstrings.
- [`src/deploydesk/chunk_summaries.py`](../src/deploydesk/chunk_summaries.py) - asks the configured model for one line per current chunk after a person confirms the paid run, saves each completed call for restart, and replaces the final file only when all chunks succeed. It does not load an index or run an eval. Contracts: its docstrings.
- [`src/deploydesk/governance.py`](../src/deploydesk/governance.py) - the operator command that creates the proposal and history tables in PostgreSQL before anything uses them. Contracts: its docstrings.
- [`src/deploydesk/embeddings.py`](../src/deploydesk/embeddings.py) - the two ways of turning text into vectors — the fast stand-in and the cached local ONNX model — each with a fixed vector length. Contracts: its docstrings.
- [`src/deploydesk/tools.py`](../src/deploydesk/tools.py) - owns the live fixture directory, runs the read-only look-ups, checks their fixture dates, and separately holds the write action that only an approval can trigger. Contracts: its docstrings.
- [`src/deploydesk/proposals.py`](../src/deploydesk/proposals.py) - moves a saved proposal between states in PostgreSQL, runs its action exactly once, and reads back its history. Contracts: its docstrings.
- [`src/deploydesk/audit.py`](../src/deploydesk/audit.py) - creates the history table and adds one row per event. There is no code path that updates or deletes a row. Contracts: its docstrings.
- [`src/deploydesk/llm.py`](../src/deploydesk/llm.py) - owns the `anthropic` and `openai` provider registry behind `LLMClient`; `cli.py`, `app.py`, `eval.py`, `judge.py`, and `chunk_summaries.py` all build clients through it. DeepSeek and Moonshot/Kimi use the `openai` builder with their own base URL and configured reply-cap field. [ADR-0022](adr/0022-runtime-model-provider-registry.md) records the registry and how optional model settings reach the SDK. Contracts: its docstrings.
- [`src/deploydesk/prompting.py`](../src/deploydesk/prompting.py) - escapes caller-chosen prompt section markers in untrusted text for both model callers. Contracts: its docstrings.
- [`src/deploydesk/obs.py`](../src/deploydesk/obs.py) - writes the HTTP request line and owns the approved fields for it and the answer-graph trace line, never including the question text or tool argument values. Contracts: its docstrings.
- [`src/deploydesk/schema.py`](../src/deploydesk/schema.py) - the typed shapes for an answer, a citation, a trace with retrieval steps and exact retrieved text, tool results, escalation reason, saved eval and judge records, and the write-approval proposal records, plus the shared JSONL case-id loader. The self-improvement loop's shapes live in `improvement_loop/schema.py`, not here. Contracts: its docstrings.
- [`src/deploydesk/cited_chunks.py`](../src/deploydesk/cited_chunks.py) - gives the judge and label worksheet exact saved retrieved text, falls back to the corpus for older results, and marks agent citations. Contracts: its docstrings.
- [`src/deploydesk/evidence.py`](../src/deploydesk/evidence.py) - resolves saved successful tool calls against a caller-supplied fixture directory without executing a tool. Contracts: its docstrings.
- [`src/deploydesk/eval.py`](../src/deploydesk/eval.py) - loads the JSONL test cases, including closed regression labels when requested, grades them in code, checks either reused store against its load record, records full candidate-pool ranks and exact retrieved text, runs the human-only live-model mode, compares matching earlier reports, and writes the timestamped Markdown report with paired JSONL evidence. Contracts: its docstrings.
- [`src/deploydesk/judge.py`](../src/deploydesk/judge.py) - reads a saved live eval dump, the retrieved policy set, and resolved fixture evidence, then writes a separately priced typed review of the escalation, retrieved-text, and tool checks. It renders human-label rates only when the caller supplies them. It never calls the answer graph. The loop's answer-meaning check lives in `improvement_loop/judge.py`. Contracts: its docstrings.
- [`improvement_loop/diagnose.py`](../improvement_loop/diagnose.py) - classifies one saved eval failure from trace, code, and judge fields. It does not call a model or the answer graph. Contracts: its docstrings.
- [`improvement_loop/artifacts.py`](../improvement_loop/artifacts.py) - shares diagnosis selection, artifact-directory checks, Markdown fences that contain saved text, Git patch-file names, and the rules that reject frozen eval-data edits or a `new_regression_test` without a `tests/` file. `diagnose.py`, `improve.py`, `proposals.py`, `ledger.py`, and `schema.py` call it. Contracts: its docstrings.
- [`improvement_loop/proposals.py`](../improvement_loop/proposals.py) - checks and writes one planner-created review file and its generated Markdown view under `improvement_loop/data/proposals/`. It does not apply a patch. Contracts: its docstrings.
- [`improvement_loop/ledger.py`](../improvement_loop/ledger.py) - adds one checked review transition to the older repository ledger and calculates re-test totals from saved JSONL. It does not change an earlier row. Contracts: its docstrings.
- [`improvement_loop/improve.py`](../improvement_loop/improve.py) - writes the typed review worksheet, records dated recommendation and plan decisions, writes an approved implementer brief, checks the returned branch patch, compares two frozen-set runs, checks and adds closed cases to the separate regression file, and rebuilds the per-case views. It does not call a paid model, commit, or merge code. Contracts: its docstrings.
- [`improvement_loop/schema.py`](../improvement_loop/schema.py) - the typed shapes used only by the loop: diagnosis, proposal, review decision, lifecycle event, before-and-after measurement, the closed-case reviewer sentence, and the loop judge verdict. Contracts: its docstrings.
- [`improvement_loop/config.py`](../improvement_loop/config.py) - resolves the loop's working directory, defaulting to `improvement_loop/data/loop` and refusing any other in-repository location. Contracts: its docstrings.
- [`improvement_loop/judge.py`](../improvement_loop/judge.py) - runs the agent's base judge for a closing case, then adds one paid check of whether the recorded answer meets the reviewer's required sentence. A person runs it. Contracts: its docstrings.
- [`src/deploydesk/validation.py`](../src/deploydesk/validation.py) - chooses saved eval cases for escalation and evidence labels, adds optional judge-versus-code audit cases without exposing them, carries old escalation labels into the new shape without replacing completed evidence labels, writes the hashes and evidence worksheet, then compares completed labels with a judge dump. It makes no model or network call. Contracts: its docstrings.
- [`src/app.py`](../src/app.py) - keeps the milestone's `uvicorn src.app:app` command pointed at the package FastAPI app. Contracts: its docstring.
- [`src/cli.py`](../src/cli.py) - keeps the milestone's `python3 -m src.cli` command pointed at the package CLI. Contracts: its docstring.
- [`src/eval.py`](../src/eval.py) - keeps the milestone's `python3 -m src.eval --report` command pointed at the package eval runner. Contracts: its docstring.
- [`src/judge.py`](../src/judge.py) - keeps the human-run `python3 -m src.judge` command pointed at the package judge runner. Contracts: its docstring.
- [`src/validate.py`](../src/validate.py) - keeps the human-run `python3 -m src.validate` command pointed at the package validation runner. Contracts: its docstring.
- [`src/ingest.py`](../src/ingest.py) - keeps the milestone's `python3 -m src.ingest` command pointed at the package ingestion command. Contracts: its docstring.
- [`src/summarize_chunks.py`](../src/summarize_chunks.py) - keeps the human-run `python3 -m src.summarize_chunks` command pointed at the package summary command. Contracts: its docstring.
- [`src/governance.py`](../src/governance.py) - keeps the operator's `python3 -m src.governance` command pointed at the table-creation command in the package. Contracts: its docstring.
- [`src/migrate_pgvector.py`](../src/migrate_pgvector.py) - keeps the operator's `python3 -m src.migrate_pgvector` command pointed at the package migration command. Contracts: its docstring.

## Which version of the system this describes
This document matches the code at git tag `m4-ring3`, dated 2026-07-25. That release is the
one that added the LangGraph answer loop, the answer check that retries and then declines,
human approval for anything that changes data, per-key rate limits, prompt-injection tests,
and the first numbers from a real model rather than a stand-in. Anything merged after that tag
is not drawn here yet — `git log m4-ring3..HEAD` tells you how far behind this page is.

Keeping it true is a rule, not a habit: when a change adds, removes, or renames a module,
changes how two modules talk to each other, or changes what a public function promises, the
map and the affected scenario change in the same commit. The procedure is in
[`dev/skills/update-architecture.md`](../dev/skills/update-architecture.md), and
`tests/test_architecture_doc.py` fails the build if the drawn graph stops matching the
compiled one.
