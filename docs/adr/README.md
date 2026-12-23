# Decision records

DeployDesk is a system that answers billing questions for the support desk of a made-up software
company. Each record in this folder explains one design choice in DeployDesk:

- what the choice is;
- why it was made, and not the obvious alternative;
- what it costs;
- what would make the project change it.

Nobody edits a record once it is committed. When a decision changes, a new record replaces the
old one, in full or only in part. Any part it doesn't replace still holds, and the old record
stays as it was. So an older record can use words, and describe code, that have since changed.
This page helps with both:

- [Words the records use](#words-the-records-use) explains the older words.
- [The records](#the-records) lists every record, and the later records that replace it.

The architecture document, [ARCHITECTURE.md](../ARCHITECTURE.md), describes the system as it is
now. It leaves out the parked coding-agent loop, which
[docs/improvement-loop.md](../improvement-loop.md) describes.
[docs/prompt-loop.md](../prompt-loop.md) gives the prompt loop's commands and pages in full.

## Words the records use

The records date from July to December 2026, and older ones use older words. The tables
below give each word's meaning, and today's term where it changed. Today's terms come from the
terms table in [AGENTS.md](../../AGENTS.md#plain-language-every-file), the rules that everyone
who works on this repository follows. An empty "Today's term" cell means that table has no term
for that meaning.

A word with two meanings appears in each group where it has one. Where the meaning depends on
the record, the first column names the records.

### Stages of the build

| In the records | Meaning | Today's term |
| --- | --- | --- |
| `Ring 1` to `Ring 7` | One stage of building this repository. The table below lists them. | |
| `T3a`, `T5b` and similar | One task in a stage's task guide. The task guides are in [dev/milestones/](../../dev/milestones/). | |
| `gate`, in ADRs 0003, 0007, 0011, 0028 and 0039 | A check that must pass before work goes on. In ADRs 0028 and 0039, it is a check command such as `make check`, which AGENTS.md calls the quality gate. For the answer step called the gate, see Answering a question. | |

Each stage has a task guide, which lists the stage's tasks and how each one was checked. The
groups below explain the terms in this table.

| Stage | What it added | Task guide |
| --- | --- | --- |
| Ring 1 | The first working version: search, answers with citations, read-only account look-ups, and scoring | [milestone 02](../../dev/milestones/milestone-02-ring1-vertical-slice.md) |
| Ring 2 | PostgreSQL search, the HTTP API, a container image, and Google Cloud Run | [milestone 03](../../dev/milestones/milestone-03-ring2-production-engineering.md) |
| Ring 3 | The answer graph, ticket requests with approval, the bge-small search model, an API key and rate limit on the HTTP API, and prompt-injection tests | [milestone 04](../../dev/milestones/milestone-04-ring3-orchestration-governance.md) |
| Ring 4 | The judge model, the self-improvement loop, a code check for hostile questions, better search ranking, and a run-time choice of model provider | [milestone 05](../../dev/milestones/milestone-05-ring4-self-improvement-loop.md) |
| Ring 5 | Answer review, request time limits and model-call counts, and the bge-small search model in the deployed service | [milestone 06](../../dev/milestones/milestone-06-ring5-answer-review.md) |
| Ring 6 | Readiness for new readers: CI, prompt files, MCP access for local AI assistants, and reviews | [milestone 08](../../dev/milestones/milestone-08-ring6-ready-for-readers.md) |
| Ring 7 | A loop that improves the prompt files, and the coding-agent loop parked | [milestone 09](../../dev/milestones/milestone-09-ring7-prompt-loop.md) |

[Milestone 07](../../dev/milestones/milestone-07-close-the-loop.md) belongs to no stage. It
planned to take one real failure through the self-improvement loop, and the person parked it on 2026-10-18.

### Answering a question

| In the records | Meaning | Today's term |
| --- | --- | --- |
| `the agent`, and `support agent` in ADR-0001 | The system that answers billing questions | DeployDesk |
| `support agent`, from ADR-0046 on | The person who asks DeployDesk a customer's question | support agent |
| `the loop`, in ADRs 0002 and 0004 | The plain Python loop that answered a question before the answer graph | |
| `answer graph`, `graph`, `node` | The workflow, built with the LangGraph library, that runs one question step by step. A node is one step. | |
| `gate`, in ADRs 0004 and 0006 | The first check in the plain answer loop. It hands off any request to change an account, and saves nothing. | |
| `gate`, in ADRs 0009, 0013, 0034 and 0068 | The graph's first step, before any search or model call. It hands off requests to change an account. From ADR-0010 on, it saves a plainly worded one as a ticket request. From ADR-0013 on, it also hands off two kinds of hostile request, such as one hidden in Base64 text. It saves no ticket request for them. Today it declines a blank question. | |
| `tool`, `tool call`, `tool result`, except in ADR-0040 | An account look-up, or the action that creates a ticket. A tool result is what one returned. | |
| `tool`, in ADR-0040 | One of the four actions the MCP server offers: policy search, the two account look-ups, and saving a ticket request | |
| `planner`, in ADRs 0002 to 0011 | The graph step that chooses the next search or look-up | |
| `validator`, `validate`, and `the check` in ADR-0056 | The step where code checks a draft's format and citations. It sent a draft back for another search until ADR-0057, and for a new draft until ADR-0058. | |
| `repair` | One more model call, asking for a reply that passes the check. From ADR-0058 on, it gives the check's reason, and each draft gets up to two. The larger reply after a cut-off one takes the place of a repair, and gives no reason (ADR-0032). | |
| `adapter`, in ADRs 0022, 0031, 0032 and 0035 | The class that sends one request to a model provider and returns its reply. For a store adapter, see Search, and running the service. | |
| `recorder`, in ADRs 0031 to 0034 | The object that counts every model call one request makes. It also refuses a model call that couldn't finish in the time the request has left. | |
| `label`, in ADRs 0031 and 0032 | The kind of model call the recorder counts it under: draft, repair or review | |
| `trust label`, in ADR-0038 | The mark a caller puts on a prompt field whose text is fixed syntax or already escaped, so the prompt code doesn't escape it again | |
| `answerer` | The language model that drafts each answer | answer model |
| `model review` | The optional step where the answer-review model reads a draft before it goes out | answer review |
| `reviewer`, `reviewer model`, in ADRs 0031 to 0035 | The second language model, used only in answer review | answer-review model |
| `verdict`, in ADRs 0015, 0016, 0022, 0032 to 0035, 0042, 0057 and 0065, and for judge grades in ADR-0043 | A model's decision about one answer: the judge model's grade, or answer review's decision on a draft. For a retest's verdict, see The prompt loop. | |
| `reading`, in ADRs 0057 and 0065 | One time the answer-review model reads a draft. By default, a question gets at most two. | |
| `escalation`, `escalate`, `needs_escalation` | DeployDesk says a billing specialist must answer, and why | handoff |
| `abstain`, `abstention`, `Deficiency` | DeployDesk says it can't answer. It declines when it finds no evidence, runs out of time before a model call, or answer review rejects a draft with no try left. From ADR-0059 on, it also declines when every look-up fails, or a call to the answer model fails. So does a reply that still fails after the last repair. The reply says why. A decline also sets the handoff flag, `needs_escalation`. `Deficiency` is the reason DeployDesk records. | decline |
| `chunk`, and `passage` in ADRs 0016, 0034 and 0046 to 0048 | One piece of a policy document, stored in the search index. Search returns chunks, not whole documents, and the answer model reads them as its evidence. | chunk |
| `answer window`, `eight-chunk window`, `eight-result window` | The chunks that the answer model sees: eight by default | |
| `corpus` | The made-up policy documents in [data/corpus/](../../data/corpus/) | |
| `fixture`, `fixture record` | A made-up account record in [data/fixtures/](../../data/fixtures/) | |
| `trace` | The record of what DeployDesk did for one question | |
| `confidence`, in ADRs 0046 and 0063 | A number that the answer model wrote in each reply, which the check held between 0 and 1. ADR-0063 removed it. | |
| `JSON schema`, in ADR-0064 | A description of a reply's fields and their types, sent with the request. The provider's API holds the reply to it. | |
| `step event`, in ADRs 0055, 0056, 0057, 0059 and 0065 | A message saying that a step of the answer started or finished, or that the loop took an arrow. The demo site's player reads them. | |

### Search, and running the service

| In the records | Meaning | Today's term |
| --- | --- | --- |
| `embeddings`, `embedding model` | Numbers that stand for a text, so that search can find the chunks closest to a question. DeployDesk can make them in the two ways below. | |
| `hash embeddings`, `hash mode`, `hash stand-in` | Turns each word into numbers with a hash function, so it matches words, not meanings; free and fast, for tests | hash search model |
| `local embeddings`, `local embedding model`, `local model` | A small open model that turns text into numbers, so that chunks with a similar meaning can be found | bge-small search model |
| `FastEmbed`, `ONNX` | FastEmbed is the library that runs the bge-small search model. ONNX is the file format of that model. | |
| `store`, `vector store`, `Chroma`, `pgvector` | What holds the searchable chunks: Chroma's files on disk, or PostgreSQL with the pgvector add-on | |
| `adapter`, in ADRs 0005, 0006, 0008 and 0018 | The class that runs search on one store, Chroma or PostgreSQL | |
| `replacement labels`, in ADRs 0017 and 0018 | The `status` and `replaced_by` fields stored with each chunk. They say whether the chunk's policy was replaced, and by which document. | |
| `summary writer`, `chunk-summary command` | The command that writes the one checked summary line for each chunk | |
| `discriminator corpus` | The policy documents and questions of the Ring 3 stage, built so that search can miss. Some questions share few words with the chunk that answers them. | |
| `live service`, `deploydesk-live`, from ADR-0068 on | The Cloud Run service that live mode calls. It runs the same image as `deploydesk`, searches the index built into that image, and has no database. | |
| `load record`, `completed-load record` | The record that each load of the policy documents keeps beside the chunks in its store. From ADR-0053 on, it also names the data version, when the load reads `data/` and is the load its search model adopts. With the bge-small search model, that load uses its usual summary file; with the hash search model, it uses none. Otherwise it names `""`. | |
| `parity check`, `make index-parity` | A check that searches each frozen 53 eval question in both stores, Chroma and pgvector, inside one container image. It fails when the 32 candidates differ, or come in another order. | |
| `ingest`, `load` | Load the policy documents into a store. The self-improvement loop's `improve ingest` is a different command: it records the change an implementer left on its branch. | |
| `operator`, except in ADRs 0010 and 0040 | The person who runs the service: sets it up, changes its settings, loads its data, deploys it or restores it | |
| `lock file`, `uv.lock` | The file that names one version of every Python library DeployDesk uses, and the hash of each file that uv may download for it. From ADR-0054 on, CI, the Docker image and `make install` install from it. | |
| `make install` | Installs DeployDesk and its development tools, at the versions in `uv.lock`, into the virtual environment of the `Makefile`'s Python. | |

### Account changes

| In the records | Meaning | Today's term |
| --- | --- | --- |
| `proposal`, in ADRs 0010, 0012, 0013 and 0040, and `pending proposal`, `write request`, `governed write` | A request to create a ticket, saved until a billing specialist decides. DeployDesk saves one for each plainly worded request to change an account. | ticket request |
| `write path`, `write-path` | The steps for a request to change an account: save it, wait for approval, run it once, and log each step | |
| `ticket request store`, `TICKET_REQUEST_STORE`, `RunOnlyProposalStore`, from ADR-0068 on | What keeps ticket requests: PostgreSQL by default. On the live service it keeps none, and only the run's events show the ticket request. | |
| `operator`, in ADRs 0010 and 0040, and `actor` | The person who answers a handed-off question, and who approves or rejects a ticket request | billing specialist |

### Scoring answers

| In the records | Meaning | Today's term |
| --- | --- | --- |
| `eval` | A scoring run over a question set, or the code that runs it | |
| `eval set`, `dataset` | The questions DeployDesk is scored on, each with its answer key | question set |
| `case` | One entry in a question set | question |
| `gold chunk`, `expected` fields, answer-key `labels` | What a good answer to one question must do: its documents, its handoff, its look-ups | answer key |
| human `label` | A person's own grade for one saved answer, used to check the judge model | label |
| `the two reviewers`, in ADR-0016 | The person who labels saved answers, and the judge model | |
| `worksheet`, in ADR-0016 | The sheet a person fills in to label saved answers. It shows the same evidence as the judge model sees. | |
| `comparison set`, `the 53`, `frozen` set, `comparison_53.jsonl`, `golden_53.jsonl` | The 53 questions in `evals/datasets/comparison_53.jsonl`, a copy of the question set that never changes. Records before ADR-0030 (2026-09-06) mean the 53 questions then in `ring1_cases.jsonl`, which has changed since. Code checks, which call no model, score DeployDesk's answers to them against their answer keys. From ADR-0048 on, a retest's handoff check uses a person's judgment instead, where one exists. From ADR-0049 on, they are in `golden_53.jsonl`: the same questions, with 4 answer keys a person corrected. Every handoff check uses the answer key again. | frozen 53 eval questions |
| `reference run`, from ADR-0049 on | The 3 `make eval-live` runs of the frozen 53 eval questions, kept to compare DeployDesk's scores before and after a change | reference run |
| `answer record` | One answer DeployDesk gave, saved with its chunks, look-ups, prompt version and answer model, for the judge model to grade. ADR-0023's answer records held neither the prompt version nor the answer model. | saved answer |
| `judge`, `offline judge`, `base judge` | The language model that grades saved answers, after a run and never during a request | judge model |
| `mock`, `product_mock`, `stand-in answerer` | A test replacement for the answer model, with replies chosen in advance. `product_mock` builds its replies from each question's answer key. | stand-in answer model |
| `baseline`, `baseline_extract`, `extractor` | The comparison point for DeployDesk's scores. From the retrieved chunks, it copies at most 4 sentences: those that share the most words with the question. It calls no language model. | offline fallback |
| `data version`, `data_version` | A 12-character hash of the policy documents, their summary file and every file in `data/fixtures/`. A run records it only when its search index's load record names the same data version as the run's own files. Otherwise it records `""`, which matches no run. | data version |
| `saved run` | The scored eval rows of one run of a question set | |
| `rank check`, `make corpus-rank-check` | A check that compares where search ranks each chunk that an answer key names, in two runs with the stand-in answer model. It fails when a wanted chunk leaves the 8 chunks the answer model reads. | |
| `product_live`, `live run`, `paid run` | A run with a real answer model, which costs money | |

### The self-improvement loop

| In the records | Meaning | Today's term |
| --- | --- | --- |
| `the loop`, in ADRs 0021 to 0042, and `improvement case` | The self-improvement loop: commands that take one failed question to a reviewed, measured fix. An improvement case is one failed question on that path. | |
| `coding-agent loop` | ADR-0043's name for the self-improvement loop, which it parked: CI doesn't run it, and no test keeps it working. In ADR-0043, `the loop` can mean either loop; the sentence says which. | |
| `proposal`, in ADRs 0021, 0023, 0024, 0028 and 0041, and `ImprovementProposal`, `patch-first record` | The reviewable fix for one failed question. A patch-first record is an older kind, which held the code change itself. | improvement plan |
| `worksheet`, in ADRs 0023 and 0024 | The short file, `dev/loop/review-<date>.yaml`, that a person edits to approve or reject a recommended fix | |
| `ledger`, `ledger.jsonl` | `dev/loop/ledger.jsonl`, the first file of loop steps, one row per step. From ADR-0023 on, new steps go to `events.jsonl` instead. ADR-0041 found that no ledger was ever committed, and removed its commands. | |
| `regression file`, `regression cases`, `regression_cases.jsonl` | The closed questions, each with its answer key and a person's sentence about what the answer must say. A free check reruns them. ADR-0028 moved the file from `evals/datasets/` to `improvement_loop/data/`. | |
| `planner`, from ADR-0023 on | The AI coding assistant that writes the improvement plan for an approved question | |
| `implementer` | The AI coding assistant, in a separate session, that writes the code and tests for an approved plan | |
| `reviewer`, in ADRs 0021 to 0028 and 0042 | The person who reviews a plan or a fix, or who writes a sentence about what a fixed answer must say | |
| `loop judge` | The self-improvement loop's judge model check. It runs the base judge, then checks the answer against a person's sentence about what it must say. | |

### The prompt loop

| In the records | Meaning | Today's term |
| --- | --- | --- |
| `prompt loop` and `prompt_loop` from ADR-0043 on, and `the loop` from ADR-0044 on | The loop that may edit only DeployDesk's prompt files, with a person deciding at three points | prompt loop |
| `answer prompt files` | The 4 prompt files DeployDesk uses to answer a question: `answer_draft.txt`, `answer_repair.txt` and `answer_revision.txt` for the answer model, and `reviewer.txt` for the answer-review model | DeployDesk's prompt files |
| `proposer` | The language model that suggests prompt edits | proposer model |
| `edit` | One exact change to one of DeployDesk's prompt files: the file, the old and new text, and the target questions it should fix. The proposer model suggests it. A person approves it, then keeps or rejects it after its retest. | prompt edit |
| `target`, `targets` | A question that a prompt edit aims to fix | target question |
| `held-out question` | One of the 6 questions kept out of the failures sent to the proposer model. A retest checks that a prompt edit doesn't break them, and the judge model grades their answers. Before ADR-0050, the loop drew them once, before any answers. From ADR-0050 on, it draws them from each pass's answers, after page 1. | held-out question |
| `pass`, in ADR-0050 | One round of the prompt loop, from one answers file. It covers the judge model's grades of those answers, page 1's choices, the draw and the prompt edits for its failures | |
| `retest` | The step that measures one approved prompt edit. It answers each target and held-out question 3 times without the prompt edit and 3 times with it. Without the edit, it reuses a saved run of the frozen 53 eval questions, if one used the same prompt files and answer model. That run must come from a checkout with no uncommitted changes. From ADR-0053 on, it must also name today's data version. Otherwise it answers each of them once. With the edit, it answers each once, and once more if it newly fails. | |
| `before-run` | A retest's answers to the frozen 53 eval questions without the prompt edit. It can be a saved run that the retest reuses. | |
| `verdict`, in ADR-0048, and for a retest in ADR-0043 | A retest's result for one prompt edit: "passed" or "failed", decided by code from three rules. If no target question reproduces its failure, there is no verdict. | |
| `history file`, `history.jsonl` | `prompt_loop/data/history.jsonl`: every change to DeployDesk's prompt files, one row per step. From ADR-0047 on, it also holds each review choice. Code only adds rows. | history file |
| `groups file` | The file that sorts the judge model's failures by kind and topic, and lists the flags. `make loop-group` saves it beside the judge model's grades. | |
| `flag` | A note for a person, which nothing ever applies. In ADR-0043: a prompt edit that code refused, or a suggestion to change a file outside DeployDesk's prompt files. In ADR-0047: a failed answer whose handoff code made, not the answer model. | |
| `false alarm` | A failure the judge model found, which a person marks not real | |

### The demo site

| In the records | Meaning | Today's term |
| --- | --- | --- |
| `recorded mode` | The demo site replays a run that was saved earlier. It calls no model. | |
| `live mode` | The demo site shows a question while DeployDesk answers it. From ADR-0069 on, a visitor needs an access code to use it. | |
| `recording`, for the demo site | The file of one real run of one question, which recorded mode replays | |
| `player` | The part of the home page that shows a question moving through the steps | |
| `listener`, in ADR-0055 | A question's id and a function that a caller gives DeployDesk, to receive each step event | |
| `storyboard`, in ADR-0055 | The design file that names the player's 11 steps and the arrows between them | |
| `Worker` | A named program on Cloudflare's network. The demo site's Worker sends the site's files. From ADR-0069 on, its script also passes live mode's requests on to the gateway. | |
| `gateway`, `deploydesk-gateway`, `deploydesk_gateway`, from ADR-0069 on | The small service between live mode's page and the live service. It checks each request's access code and limits, reserves the run's cost, and passes DeployDesk's lines on. | |
| `access code`, `code`, for live mode | A random string the operator hands out, which a visitor types to ask live questions. The gateway keeps only its SHA-256. | |
| `allowance`, for live mode, from ADR-0069 on | The dollars one access code may spend. ADR-0032's repair allowance is a different thing: how many repairs an answer may use. | |
| `monthly ceiling` | The most live mode may spend in one calendar month, in UTC | |
| `reservation`, `settle` | Before a run starts, the gateway sets an amount aside for it, from the code's allowance and the month's total. The amount covers every model call that the limits on one question allow, though a run can still cost more. Settling replaces that amount with the run's cost, priced from the tokens in DeployDesk's lines. | |
| `the switch`, for live mode | One Firestore document that turns live mode on or off, with no deploy | |
| `Cloudflare Access`, `Access` | Cloudflare's login for a site. It stood in front of the demo site until 2026-12-12. | |

### Words the rules now rule out

[AGENTS.md](../../AGENTS.md#plain-language-every-file) asks writers to name the concrete thing
instead of these words. ADRs 0001 to 0012 were written before that rule, and still use them.

| In the records | Meaning |
| --- | --- |
| `bounded` | With a fixed limit |
| `fail closed`, `fail-closed` | Stop and hand off instead of guessing |
| `seam` | A point where a developer can swap one part without changing the rest |
| `boundary` | The point where one part of the code hands work to another |
| `surface` | The part of DeployDesk that callers can reach, such as the HTTP API. As a verb: show. |
| `governed` | Held until a person approves it, and written to the audit log |
| `deterministic` | Gives the same result for the same inputs |
| `idempotently` | So that running it twice is safe |
| `idempotency-key` | A value sent with a request, so that the receiver can spot a repeat and skip it |
| `attributable` | Traceable to one cause, such as one change |
| `entailment` | Whether the chunks support each claim in an answer |
| `replace-on-reingest` | Delete the stored chunks and load them all again |
| `append-only` | Code only adds rows, and never changes or deletes one |

## The records

The table lists every record in number order. For each record it gives:

- its title, copied word for word from the record, so it can use older words;
- what it decides, in today's words;
- each later record that replaces it, in full or in part.

Where a later record replaces only part of an earlier one, the cell names that part, and the
rest still holds. An empty cell means that no later record replaces any part of it.

ADR-0023 and ADR-0024 say only that they supersede an earlier record, and name no part. The rows
for ADR-0021 and ADR-0023 say so. ADR-0009 names no part either, but ADR-0002 itself says that a
later record will replace it, so its cell says "in full".

The lines at the top of some records use words of their own:

- **"Status:"** stays as first written: nobody updates it after committing the record. So a record
  that a later one replaces still says "Accepted": ADR-0024 and ADR-0025, which ADR-0043
  replaces in full, are two. The "Replaced by" column tells you whether a record still holds.
- **"Accepted for attempt 1", "2" and "3"** (ADRs 0017 to 0019) mark three tries at one search
  problem. ADR-0019 and the Ring 4 task guide call that problem F2. All three have the status Accepted.
  ADR-0019 says the first two still hold. ADR-0018 replaces one part of ADR-0017.
- **"Builds on:"** names earlier records that this one depends on. It replaces nothing.
- **"Expected to be superseded in Ring 2"**, or Ring 3 (ADRs 0001 and 0002), was a plan when
  the record was written. The table shows what later replaced them.
- **"Number chain:"** (ADR-0022) says which task added each of ADRs 0019 to 0022.
- **"Ring:"** names the stage that wrote the record.

| Record | Title | What it decides | Replaced by |
| --- | --- | --- | --- |
| [ADR-0001](0001-vector-store-chroma.md) | `Chroma with local hash embeddings for Ring 1 retrieval` | Search Chroma's files on disk with the hash search model, so the first version needs no servers. | ADR-0005, the choice of store for the deployed service. |
| [ADR-0002](0002-framework-free-loop.md) | `Framework-free agent loop for Ring 1; LangGraph deferred to Ring 3` | Run the first version as a plain Python loop, and add LangGraph later. | ADR-0009, in full. |
| [ADR-0003](0003-llm-grounded-answerer.md) | `LLM-grounded answerer; extractor retained as a labeled baseline` | Let a language model write each answer from the chunks found; keep the offline fallback as a comparison. |  |
| [ADR-0004](0004-bounded-autonomy-fail-closed.md) | `Bounded autonomy fails closed before retrieval, tools, or the model` | Hand off any request for a change before any search, look-up or model call. | ADR-0010 extends it, and replaces nothing. ADR-0004's Status line gives that record no number. |
| [ADR-0005](0005-served-pgvector-store.md) | `Served pgvector store behind a VectorStore seam` | Put every store behind one interface, so that PostgreSQL with pgvector can replace Chroma. | ADR-0007, how the deployed service connects to Cloud SQL. |
| [ADR-0006](0006-http-surface-fastapi.md) | `Thin FastAPI HTTP surface` | Serve DeployDesk over HTTP with a thin FastAPI layer around the same answer code. |  |
| [ADR-0007](0007-cloud-run-cloud-sql-socket-private-access.md) | `Cloud Run Cloud SQL socket connector and private Ring 2 access` | Connect Cloud Run to Cloud SQL through a socket, and keep the service private. |  |
| [ADR-0008](0008-local-embedding-model.md) | `Local ONNX embedding model behind the embed seam` | Add the bge-small search model, which runs on the machine, beside the hash search model. |  |
| [ADR-0009](0009-langgraph-orchestrator.md) | `LangGraph orchestrator for Ring 3` | Run the answer steps as a LangGraph workflow, with the same behaviour as before. |  |
| [ADR-0010](0010-write-path-governance.md) | `Governed write-path approval and execute-once lifecycle` | Save a request for a change as a ticket request. Run it once, only after a person approves, and record each step in the audit log. |  |
| [ADR-0011](0011-runtime-validator.md) | `Runtime structural validator for bounded retries` | Let code send a draft back for another search when evidence is missing, within the same limits. | ADR-0056, for a search with no chunks: it declines at once, so the check never sees it. ADR-0057, for the search: the answer model redrafts from the chunks already found. ADR-0058, for that new draft: the check repairs the draft instead. |
| [ADR-0012](0012-governance-schema-migration.md) | `Run governance schema migration outside request handling` | Create the ticket-request tables with a separate setup command, not while answering requests. |  |
| [ADR-0013](0013-deterministic-injection-escalation.md) | `Stop two injection request shapes before model generation` | Hand off two kinds of hostile request before any search, look-up or model call. |  |
| [ADR-0014](0014-stale-account-data.md) | `Compare account records with their fixture snapshot` | Judge an account record's age against the newest date in its file, not against today. |  |
| [ADR-0015](0015-offline-llm-judge.md) | `Judge saved eval results away from customer requests` | Grade saved answers with a judge model after a run, never during a request. | ADR-0016, what the judge model reads. |
| [ADR-0016](0016-retrieved-set-judge.md) | `Judge the retrieved set and saved tool evidence` | Show the judge model every chunk found and the account facts, not only the cited chunks. |  |
| [ADR-0017](0017-retrieval-supersession.md) | `Carry replacement labels into retrieval ordering` | Move a replaced policy's chunks below the other results when a chunk of its replacement is also found. | ADR-0018, its ordering by score. Its rule for replaced policies still holds. |
| [ADR-0018](0018-retrieval-rank-fusion.md) | `Merge vector and word rankings by position` | Combine the meaning ranking and the word ranking by position, not by score. |  |
| [ADR-0019](0019-chunk-summary-retrieval.md) | `Put one checked summary line before each indexed chunk` | Put one checked summary line before each chunk when loading Chroma with the bge-small search model. | ADR-0020, its limits for PostgreSQL. Its Chroma and hash search model rules still hold. |
| [ADR-0020](0020-postgresql-summary-load-record.md) | `Keep one completed-load record with PostgreSQL chunks` | Keep a record of each PostgreSQL load, so that PostgreSQL loads can use summaries too. |  |
| [ADR-0021](0021-self-improvement-loop.md) | `Keep diagnosis and review changes as saved files` | Keep diagnoses and proposed fixes for failed questions as saved files. | ADR-0023, which names no part. ADR-0028, the file layout of the loop's code. |
| [ADR-0022](0022-runtime-model-provider-registry.md) | `Choose model providers at run time` | Choose the model provider from settings at run time, separately for answers and the judge model. | ADR-0064, for `output_config` on a call that carries the reply's schema: the Anthropic adapter sends it as a named argument, with the schema in it. |
| [ADR-0023](0023-proposal-intent-and-case-views.md) | `Split a proposed change from an applied change` | Keep a proposed fix apart from the applied change, with a short worksheet for the person. | ADR-0024, which names no part. Its Decision adds the implementer's prompt to the plan, and the command that records the person's approval of the plan. ADR-0028, the file layout of the loop's code. ADR-0041, its rejected alternative "Replace the older ledger". |
| [ADR-0024](0024-planner-prompt-and-plan-review.md) | `Give the implementer the planner's exact prompt` | Show the person the exact prompt that the implementer will get, before they approve it. | ADR-0028, the file layout of the loop's code. ADR-0043, in full. |
| [ADR-0025](0025-implementer-branch-and-return-check.md) | `Keep implementer work on an uncommitted branch until a person reviews it` | Keep the implementer's work uncommitted on a branch until a person reviews it. | ADR-0028, the file layout of the loop's code. ADR-0043, in full. |
| [ADR-0026](0026-answerer-and-judge-models.md) | `Run the answerer on Sonnet 5 and the judge on Opus 5` | Answer with Anthropic's `claude-sonnet-5`, and run the judge model on Anthropic's `claude-opus-5`. | ADR-0028, the file layout of the loop's code. ADR-0043, the judge model. ADR-0044, the answer model. |
| [ADR-0027](0027-separate-regression-and-comparison-sets.md) | `Keep closed cases separate from the before-and-after comparison` | Keep closed questions in their own file, apart from the before-and-after comparison. | ADR-0028, the file layout of the loop's code. ADR-0030, the file that supplies the before-and-after rates. ADR-0042, the check that adds a closed question to its file. |
| [ADR-0028](0028-detach-self-improvement-loop.md) | `Move the self-improvement loop into its own top-level package` | Move the self-improvement loop into its own package. | ADR-0043, the loop's check in CI, and, for the prompt loop's package only, the rule that `make check` runs no loop code. |
| [ADR-0029](0029-optional-request-text-logging.md) | `Optional question and answer text in request logs` | Let a setting add the question and answer text to request logs; it is off by default. | ADR-0046, what the log line holds with the setting on. ADR-0029 has no Status or Date line; see the note below the table. |
| [ADR-0030](0030-fixed-comparison-dataset.md) | `Give before-and-after runs a fixed dataset file` | Use a fixed copy of the question set for before-and-after comparisons. | ADR-0049, the file that before-and-after numbers come from, and the eval command's default question set. |
| [ADR-0031](0031-request-time-limits-and-model-call-counts.md) | `Request time checks and model-call accounting` | Check the time left before each model call, and count the model calls and their tokens. | ADR-0032, how many counts each kind of model call keeps. ADR-0060, for the most calls one question can cost: the limits are settings now. |
| [ADR-0032](0032-cut-off-replies-and-repair-allowances.md) | `Give cut-off replies one existing repair call` | Give a cut-off answer one retry with a larger output limit, inside its existing repair. The summary writer retries the same way; the judge model keeps its ordinary limit. | ADR-0056, for the case after a search with no chunks: no reply is asked for, so none can be cut off. ADR-0059, for a second cut-off reply: DeployDesk declines instead of handing off. |
| [ADR-0033](0033-standalone-reviewer-and-critique-cap.md) | `Build the answer reviewer before connecting it to requests` | Build answer review as its own module first, with a limit on the critique's length. | ADR-0034, its statement that no request calls answer review yet. |
| [ADR-0034](0034-review-after-code-checks.md) | `Review checked answers within the existing request limits` | Review only checked drafts, within the existing request limits. | ADR-0057, for the verdict "insufficient evidence": it declines at once, instead of sending the question back for another search. ADR-0060, for its one revision and two readings: the revisions are a setting, `MAX_REVISIONS`. |
| [ADR-0035](0035-deliver-checked-drafts-when-review-fails.md) | `Deliver a checked draft when its model review fails` | Send the checked draft when answer review fails, marked as not reviewed. |  |
| [ADR-0036](0036-download-embedding-model-during-image-build.md) | `Download the embedding model during the image build` | Download the bge-small search model while building the image, not when the service starts. |  |
| [ADR-0037](0037-deployed-search-cutover-and-rollback.md) | `Cut over the deployed search store during a maintenance window` | Switch the deployed search to the bge-small search model during a pause in requests, with a way back. |  |
| [ADR-0038](0038-packaged-prompts-and-default-escaping.md) | `Keep model instructions in package files and escape inserted text` | Keep prompts in package files, and escape inserted text unless the code marks it as trusted. |  |
| [ADR-0039](0039-offline-commands-inside-agent-package.md) | `Keep offline commands inside the installed agent package` | Keep the offline commands inside the installed package, apart from the request code. |  |
| [ADR-0040](0040-local-mcp-proposals.md) | `Offer local MCP calls without action approval` | Offer search, account reads and ticket requests to an AI assistant on the same machine, through MCP. MCP is a standard way for AI assistants to call tools. The assistant can't approve a ticket request. |  |
| [ADR-0041](0041-remove-unused-patch-first-commands.md) | `Remove unused patch-first commands` | Remove the loop commands that read a kind of record nobody ever saved. |  |
| [ADR-0042](0042-require-answer-support-to-close-paid-cases.md) | `Require answer support before closing a paid case` | Close a paid improvement case only when the judge model finds the answer supported. |  |
| [ADR-0043](0043-park-coding-agent-loop-and-improve-prompts.md) | `Park the coding-agent loop, and improve the prompt files instead` | Stop running the coding-agent loop in CI, and build a loop that edits only the prompt files, with a person deciding at three points. | ADR-0044, its sentence keeping `claude-sonnet-5`. ADR-0049, the file that holds the frozen 53 eval questions. ADR-0048 replaced its handoff check of each question a person judged, until ADR-0049 replaced ADR-0048. ADR-0050, its working questions. ADR-0051, its rule that after no verdict the person can only reject or keep. |
| [ADR-0044](0044-answer-with-sonnet-5-5.md) | `Answer with Sonnet 5.5, and record the model in every saved answer` | Answer with Anthropic's `claude-sonnet-5-5`, and record the answer model in every saved answer. | ADR-0045, its sentence that a person reads two full runs of the new model's answers before drawing the held-out questions. ADR-0050, its exclusions file and its draw of one question of each kind. |
| [ADR-0045](0045-hold-out-only-questions-the-judge-passes.md) | `Hold out only questions the judge passes, and check only what it fails` | Hold out only questions the judge model passes, and have a person check only the answers it fails. | ADR-0050, when the draw happens, which questions it draws from, and the exclusions file. |
| [ADR-0046](0046-request-log-carries-the-evidence.md) | `The request log carries the evidence when its text setting is on` | With the text setting on, log the chunks, look-up records, citations and confidence too. Give every log line a request id, the prompt version and the answer model. | ADR-0063, for the confidence: no reply holds one, so the log line doesn't either. |
| [ADR-0047](0047-review-on-a-local-page-and-save-choices-in-the-history.md) | `A person reviews the prompt loop's failures on a local page, and each choice goes into the history file` | Review the prompt loop's failures on a page served only to the person's own machine, and save each choice in the history file. Its link labelled `docs/running.md` opens `docs/prompt-loop.md`, which now describes the history file. |  |
| [ADR-0048](0048-score-handoffs-against-a-persons-judgment.md) | `In a retest, score the handoff of a question of the 53 against a person's judgment, where one exists` | In a retest, score the handoff of a frozen 53 eval question against a person's judgment, where one exists. | ADR-0049, in full. |
| [ADR-0049](0049-measure-on-the-frozen-53-against-a-reference-run.md) | `Measure DeployDesk on the frozen 53 eval questions, against a reference run` | Score every run against `golden_53.jsonl`, which never changes, and compare later results with a reference run of 3 `make eval-live` runs on it. | ADR-0053, which run a report compares with: the report also needs the same data version. |
| [ADR-0050](0050-draw-held-out-questions-from-each-pass.md) | `Draw the held-out questions from each pass's answers, after page 1` | Draw the 6 held-out questions from each pass's answers after page 1, from the questions whose every answer the judge model passed. Its worked example's diagram sends the retest's questions to DeployDesk's service; the retest answers them on the person's own machine instead. Its "Answers with the same text" means answers to questions with the same text, ignoring case and spacing. |  |
| [ADR-0051](0051-the-person-decides-on-page-3-against-the-verdict.md) | `The person decides on page 3, even against the retest's verdict` | Let the person accept against a failed or absent verdict, after a warning and with a reason, but not after a failed `make check`. Page 3 also sums up the retest. |  |
| [ADR-0052](0052-demo-site-static-pages-on-cloudflare-workers.md) | `The demo site is plain static files on a Cloudflare Worker, and live mode calls Cloud Run` | Serve the demo site as plain HTML, CSS and JavaScript from a Cloudflare Worker, behind Cloudflare Access until it goes public. Live mode's page calls Cloud Run directly. | ADR-0066, for who can see the pages, their address, and whether search engines may index them. Also for when the domain is bought, and which files an upload sends. ADR-0069, for how live mode's page reaches Cloud Run: through the site's Worker, whose script now passes `/live/` requests on, and the gateway. |
| [ADR-0053](0053-grow-the-corpus-without-a-new-reference-run.md) | `Grow the corpus without a new reference run, and compare only runs on the same data` | Add 18 policy documents and new account records without paying for a new reference run. The retest, the prompt loop's grouping and the eval report use a saved answer only when it names the same data version. It said a later record would decide which runs `make category-rates` may count together. None has, so that command still counts runs from every data version. |  |
| [ADR-0054](0054-install-from-the-lock-file.md) | `Install from the lock file in CI, the Docker image and make install` | Install the versions that `uv.lock` names in CI, the Docker image and a new `make install`, and stop when the lock doesn't match `pyproject.toml`. |  |
| [ADR-0055](0055-step-events-for-recorded-and-live-runs.md) | `DeployDesk sends step events, and one format serves recorded and live runs` | Send a message as each step starts and finishes, and as the question takes each arrow. A listener gets a copy of each, so changing one doesn't change the answer. The demo site replays the messages from a saved run. |  |
| [ADR-0056](0056-an-empty-search-declines-at-once.md) | `A search that finds no chunks declines at once` | When a search returns no chunks, decline straight away, with missing evidence, and make no model call. | ADR-0057, for its edge case of a search after answer review asked for more evidence: that search no longer happens. ADR-0059, for its route and reply: the search goes back to Plan the next step, which declines and says why. No ADR, for its edge case of `--k 0`: since 2026-12-12, the command line refuses it. |
| [ADR-0057](0057-each-question-searches-once.md) | `Each question searches at most once` | Draft again from the chunks already found when the check sends a draft back, and decline at once on answer review's "insufficient evidence". | ADR-0058, for a draft whose evidence is still missing after its repair: it gets a second repair with the check's reason, and no new draft. ADR-0060, for a revision on the first reading only: answer review may ask while a revision is left. ADR-0065, for a draft that hands off: "insufficient evidence" lets it go out as it is. |
| [ADR-0058](0058-two-repairs-each-told-the-reason.md) | `A failed reply gets up to two repairs, each told the check's reason` | Give each draft up to two repairs, each with the check's reason, and stop asking for a new draft after a failed repair. | ADR-0059, for a reply still unreadable after the last repair: DeployDesk declines instead of handing off. ADR-0060, for the two repairs: the repairs are a setting, `MAX_REPAIRS`. ADR-0062, for the reason: it can also name account facts that no returned record holds, and quote the draft's value. |
| [ADR-0059](0059-plan-decides-how-a-question-ends.md) | `Plan the next step decides how a question ends, and every decline says why` | Send every look-up and every search back to Plan the next step. It declines when every look-up failed or the search found no chunks, and the reply says why. Code hands off only at the first step: a request for a change, or hostile wording. | ADR-0060, for the shared limit of three look-ups and searches: look-ups get a limit of their own, and the search counts toward none. |
| [ADR-0060](0060-limits-on-one-question-are-settings.md) | `The limits on look-ups, repairs and revisions are settings, each with a ceiling` | Make the limits on look-ups, repairs and revisions settings, each with a ceiling that is a setting too. Only look-ups count toward the look-up limit. Its 15 model calls are at the ceilings' defaults. At the settings' defaults, a question with answer review on makes at most 8. |  |
| [ADR-0061](0061-a-request-worded-as-a-question-must-point-at-an-account.md) | `A request worded as a question must point at an account` | After "can you", "could you", "would you" or "support", count a change word as a request only when the question points at an account. An id does that, and so does a word such as "my" or "we". |  |
| [ADR-0062](0062-the-check-compares-a-drafts-account-facts-with-the-record.md) | `The check compares a draft's account facts with the record` | After a look-up finds a record, read the draft's seats, plan, status and renewal date next to their anchor words. A fact that no returned record holds gets a repair. |  |
| [ADR-0063](0063-a-reply-has-no-confidence-score.md) | `A reply has no confidence score` | Ask the answer model for three fields: the text, the citations and the handoff flag. No answer that DeployDesk returns, logs or saves holds a confidence. |  |
| [ADR-0064](0064-the-answer-models-call-holds-the-reply-to-its-fields.md) | `The answer model's call holds the reply to its fields` | Send the reply's three fields as a JSON schema with each call to the answer model. The Anthropic API always gets it, and an OpenAI-format provider gets it when `LLM_JSON_SCHEMA=true`. The check and the repairs stay. |  |
| [ADR-0065](0065-a-drafts-handoff-stands-when-answer-review-finds-too-little-evidence.md) | `A draft's handoff stands when answer review finds too little evidence` | When the checked draft hands off and answer review says "insufficient evidence", send the draft out as it is, on either reading. A draft that doesn't hand off still declines. |  |
| [ADR-0066](0066-the-demo-site-is-open-on-its-own-domain.md) | `The demo site is open to anyone, on its own domain` | Serve the demo site at `deploydesk.dev` with no login, since its pages were reviewed. Let search engines index it. Each upload is public at once, and comes only from a clean commit. | ADR-0069, its statement that the Worker runs no code of ours: the Worker's script now passes `/live/` requests to the gateway. ADR-0070, for its statement that the site can't link to the code or the reports, because the repository is private. ADR-0070 also answers the two events at which it says to revisit it. |
| [ADR-0067](0067-deploydesk-streams-step-events-as-lines-of-json.md) | `DeployDesk streams a question's step events over HTTP, one line of JSON each` | Send each step event from `POST /query/stream` as one line of JSON as it happens. A last line holds the answer, the trace and the account records, or says why the run failed. The run goes on its own thread, and finishes and logs even when the reader leaves. |  |
| [ADR-0068](0068-the-live-service-searches-its-own-index-and-keeps-no-ticket-requests.md) | `The live service searches its own index and keeps no ticket requests` | Run live mode's service from the same image, with its image's index and no database. Its ticket request store keeps nothing: the events show the ticket request, the reply says it isn't kept, and the approval routes refuse every call. |  |
| [ADR-0069](0069-a-gateway-checks-each-live-access-code-and-reserves-the-runs-cost.md) | `A gateway checks each live access code and reserves the run's cost first` | Put a small service between live mode's page and the live service. It holds the live service's API key, and accepts a question only with a valid access code. Before the run, it sets aside enough for every model call that the limits allow, from the code's allowance and the month's total. |  |
| [ADR-0070](0070-the-repository-is-open-with-its-whole-history.md) | `The repository is open with its whole history, and the demo site links to it` | Let anyone read the repository, under the MIT licence, with every commit as it was. Every page of the demo site links to it, and five pictures on the testing page link to their reports, at one commit. |  |

ADR-0029 has no Status or Date line. A `LEARNINGS.md` entry dated 2026-09-06 records the same
decision and links to it.

A new record starts from [the template](0000-adr-template.md) and follows
[the writing guide](../../dev/skills/write-adr.md). The same change adds the record to this list,
and any new word to the word list.
