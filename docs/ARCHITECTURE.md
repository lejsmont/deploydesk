# DeployDesk — Architecture

This page explains how DeployDesk is built: which programs run, what each part of the code does,
and how a question becomes an answer. It is for engineers who will read or change the code. The
[README](../README.md) and [DeployDesk in brief](discovery-brief.md) explain the business problem
and the measured results.

Two people work with DeployDesk. A **support agent** asks it a customer's billing question. A
**billing specialist** answers the questions that DeployDesk **hands off**. To hand off a
question, DeployDesk says that a billing specialist must answer it, and why.

For each question, DeployDesk works through the six steps that the README names:

1. **Propose.** Code reads the question's wording first. A recognized request for a change,
   such as "please issue a refund", becomes a **ticket request**. That is a request to create a
   ticket, saved until a billing specialist approves or rejects it. DeployDesk then hands off the
   question, with no search and no model call. Code also hands off a question with hostile
   wording. That is a request to run a tool DeployDesk doesn't have, or a request for a change
   hidden in Base64 text. It declines a blank question.
2. **Look up.** If the question names a customer or an invoice by its id and asks about it,
   DeployDesk first reads that record. If every look-up fails, DeployDesk declines. When
   only some look-ups fail, an answer ends by naming each one that failed. Next it searches the policy documents, which it stores in short parts called **chunks**.
   If the search finds none, DeployDesk declines. After each look-up and each search, the
   planning step decides what comes next.
3. **Draft.** The **answer model**, the language model that drafts each answer, writes a draft
   from the question and what DeployDesk found. Unless it hands off, the draft cites the policy
   chunks it used.
4. **Check.** Code checks the draft's format and citations. When a look-up found a record, code
   also compares the draft's seats, plan, status and renewal date with it. If a check fails and the
   draft has a repair left, code asks the answer model for a repair. By default, each draft gets up to two. A
   repair sends the evidence again, with the failed reply and the check's reason. If the reply
   still fails when no repair is left, DeployDesk **declines**: it says that it can't answer, and
   why.
5. **Answer review (optional).** It is off by default. When it is on, a second language model,
   the **answer-review model**, reads the checked draft. It can accept the draft or ask for a
   revision: by default, at most one. If it finds the evidence isn't enough, DeployDesk declines,
   unless the draft hands off: then the draft goes out ([ADR-0065](adr/0065-a-drafts-handoff-stands-when-answer-review-finds-too-little-evidence.md)). An accepted draft goes
   to the support agent. With answer review off, every checked draft goes to the support agent.
6. **Hand off.** The answer model can hand off in its draft. Code hands off only at the first
   step: a ticket request, or a question with hostile wording. Every decline also sets the
   handoff flag. [Answering a question](#answering-a-question) lists every case.

Two terms help with this page. **Retrieval-augmented generation (RAG)** means searching the
company's documents first, then giving the chunks found to the model to answer from. The
**answer graph** runs these steps. It uses LangGraph, a Python library for workflows of steps.
Python rules in the graph choose each next step. The answer model only writes the draft: it can't
call a tool or add a step. The rules also decide what follows the answer-review model's verdict.

The company, its policies and its accounts are made up. Approving a ticket request builds a ticket
from a template file, `data/fixtures/ticket-create.json`, and sends it nowhere. The request's
history records the approval and the ticket's queue, not the ticket itself.

## How to read this page

Read from the outside in. Then go to the kind of work you are changing:

1. [Features at a glance](#features-at-a-glance): what sets DeployDesk apart, with a link to
   the section that explains each feature.
2. [System context](#system-context--c4-level-1): who uses DeployDesk, and what it depends on.
3. [Running programs](#running-programs--c4-level-2): what runs on its own, and what shares a
   process.
4. [Why there are five run options](#why-there-are-five-run-options): the terminal, a local web
   API, Docker, Google Cloud Run and a local MCP client. MCP is a standard way for AI tools to use
   other programs. An MCP client is an AI tool that uses DeployDesk this way.
5. [Inside the web service](#inside-the-web-service--c4-level-3): the main parts of the code.
6. [Answering a question](#answering-a-question): the answer graph, what each step decides, what
   a request returns and logs, four worked requests and a worked live run. It also covers the demo
   site: how a recorded question reaches it, and how live mode works.
7. [Ticket requests and approval](#ticket-requests-and-approval): how a request for a change
   waits for a billing specialist, with a worked request.
8. [Running evaluations](#running-evaluations): scoring DeployDesk on a question set with code
   checks, and a worked run.
9. [Improving the prompt files](#improving-the-prompt-files): the prompt loop, which changes only
   DeployDesk's prompt files, with a person deciding at three points. It ends with the pass of
   its proof run.
10. [Preparing data and starting the service](#preparing-data-and-starting-the-service): loading
    the search index, ranking chunks, chunk summaries, the database tables, the image and the
    readiness check.
11. [Module reference](#module-reference): which file to open.
12. [Decision records and further reading](#decision-records-and-further-reading): the reason
    behind each design choice.

**C4** is a common way to draw software at a few zoom levels. This page uses three of them: the
whole system, the programs it runs, and the parts inside one program.

Run and test steps live in [the running guide](running.md). Settings, and what each command does,
live in [the reference](reference.md).

This page leaves out one part of the repository: the self-improvement loop, in which coding
assistants propose and write fixes to DeployDesk's code. It is parked: CI doesn't run it, and no
test keeps it working. Its steps are in [the self-improvement loop guide](improvement-loop.md).

### Words and code names

This page uses the same words as the README. Where the code uses another name, this table gives
it.

| This page says | Meaning | The code says |
| --- | --- | --- |
| billing specialist | The person who answers a handed-off question, and who approves or rejects a ticket request | `actor`, the name recorded with each decision |
| ticket request | A request to create a ticket, saved until a billing specialist decides | `proposal`, the `/proposals/` routes, `proposals.py` |
| handoff, hand off | DeployDesk says a billing specialist must answer: for a request for a change, for hostile wording, or because the answer model chose to hand off, as when the chunks don't cover the question | `needs_escalation`, `escalation_reason` |
| decline | DeployDesk says it can't answer, and why. For example, it found no policy evidence, couldn't read the account record, got no readable reply from the answer model, or ran out of time or tries. Every decline is also a handoff, and the handoff carries the decline's reason. | the `abstain` step, `final_decision` set to `abstained` |
| answer model | The language model that drafts each answer | `DEPLOYDESK_LLM_MODEL` |
| answer review | The optional step where the answer-review model reads a draft before it goes out | the `review` step, `reviewer.py` |
| answer-review model | The second language model, used only in answer review | `REVIEWER_MODEL` |
| question set | The questions DeployDesk is scored on, each with its answer key | `evals/datasets/`, `--dataset` |
| question | One entry in a question set | `case`, `case_id` |
| answer key | What a good answer to one question must do: its documents, its handoff, its look-ups | `expected_docs`, `expected_chunk_ids`, `expects_escalation`, `expected_tool_names` |
| frozen 53 eval questions | The 53 questions in a question set that never changes. Code checks score every answer to them against their answer keys | `golden_53.jsonl` |
| judge model | The language model that grades saved answers | `judge`, `JUDGE_MODEL` |
| stand-in answer model | A test replacement for the answer model, with replies chosen in advance. A test may use a wrong reply to check how DeployDesk handles it. | the `product_mock` runner, and test clients in `tests/` |
| offline fallback | The comparison point for DeployDesk's scores. From the retrieved chunks, it copies at most 4 sentences: those that share the most words with the question. It calls no language model, so it is free and works offline | `baseline_extract`, `--baseline` |
| chunk | One piece of a policy document, stored in the search index. The search returns chunks, and the answer model reads them as its evidence | `chunk`, `chunk_id`, and `passages` in the request log line |
| bge-small search model | A small open model that turns text into numbers, so that chunks with a similar meaning can be found | `EMBEDDINGS=local`, `BAAI/bge-small-en-v1.5` |
| hash search model | Turns each word into numbers with a hash function, so it matches words, not meanings. Free and fast, for tests. | `EMBEDDINGS=hash`, `deploydesk-token-hash-v1` |
| DeployDesk's prompt files | The 4 prompt files DeployDesk uses to answer a question: `answer_draft.txt`, `answer_repair.txt` and `answer_revision.txt` for the answer model, and `reviewer.txt` for the answer-review model | `ANSWER_PROMPT_FILES`, in `prompts/` |
| saved answer | One answer DeployDesk gave, saved with its chunks, look-ups, prompt version, data version and answer model. The judge model grades it, and a person can read it | `SavedAnswer` |
| data version | A 12-character hash of the policy documents, their summary file and every file in `data/fixtures/`, where the account records are. A run records it only when its search index was loaded from the same files. Otherwise it records `""`, which matches no run | `data_version`, `data_version.py` |
| prompt loop | The loop that may edit only DeployDesk's prompt files, with a person deciding at three points | `prompt_loop` |
| prompt edit | One exact change to one of DeployDesk's prompt files: the file, the old and new text, and the target questions it should fix | the `suggested` row, `change_id` |
| target question | A question that a prompt edit aims to fix | `targets` |
| proposer model | In the prompt loop, the language model that suggests prompt edits | `PROPOSER_MODEL`, `propose.py` |
| held-out question | One of the 6 questions drawn from a pass's answers after page 1, from those the judge model passed. The proposer model never sees them | the `held_out_drawn` row |
| history file | `prompt_loop/data/history.jsonl`: every change to DeployDesk's prompt files, one row per step. Code only adds rows | `history.jsonl` |

The page also names these tools and formats:

- **Answer window:** the chunks that the answer model sees, eight by default.
- **Token:** a short piece of text, the unit that model providers count and charge for. The
  output limit caps the tokens in one reply.
- **Section marker:** a label that divides a prompt into parts, such as `CONTEXT_START`.
- **Embeddings, vectors:** lists of numbers that a search model makes from text, so that search
  can compare texts.
- **FastAPI, Uvicorn, Pydantic:** the web framework and the server that run the HTTP API, and
  the library that checks data against declared fields.
- **Chroma:** a search store kept as files on disk, inside the program that uses it.
- **PostgreSQL, pgvector:** a database server, and its add-on for searching vectors.
- **Docker, Compose:** Docker packages a program with everything it needs. Compose starts several
  of those packages together.
- **stdio:** a program's standard input and output. DeployDesk's MCP server talks to its client
  over them.
- **SDK:** a model provider's own library for calling its API.
- **JSON, JSONL:** a plain-text format for structured records. A JSONL file holds one record per
  line.
- **Hash, SHA-256:** a short fingerprint of a file's bytes. Any change gives a different
  fingerprint.
- **CI:** the checks that GitHub runs on every push and pull request.
- **`defect_class`:** a tag on each new question without an answer key. It names the kind of
  trouble that the question tests, such as `false_premise`.

## Features at a glance

These are the features that set DeployDesk apart from a typical agent loop, in which the model
chooses which tool to call next. The sections below explain everything else it does.

| Feature | What it means | Read more |
| --- | --- | --- |
| **Code decides, the model writes** | Fixed rules in Python choose every step. They decide whether to stop at once, which account record to read, when to search, and what follows each check. The answer model only writes text: it can't call a tool or add a step. So the provider is easy to swap: Anthropic, or any API that accepts OpenAI's request format. This page draws every route between the steps, and a test checks the drawing against the code. | [Graph](#graph-steps-and-routing) |
| **Nothing changes without a person** | DeployDesk's only action is creating a ticket, and only after a billing specialist approves the ticket request. The first step saves a request for a change that it recognizes by its wording, before any model sees it. A request worded differently reaches the model, which has no way to make the change. Approval runs once, in one database transaction. This holds however DeployDesk runs: from a terminal, a web API, Docker or a private Cloud Run service. AI tools connected through MCP can request a ticket, but never approve one. The application only adds rows to a ticket request's history; no code changes or deletes one. *Limit:* the database itself doesn't block an edit. | [Ticket requests](#ticket-requests-and-approval) |
| **Answers show their sources** | An answer that isn't a handoff cites the policy chunks it used, and code rejects any citation that search didn't return. Each citation names the policy document and the chunk, so a support agent can check it. Declines, handoffs and ticket-request replies can have no citation. *Limit:* code checks that search found each cited chunk, not that the chunk supports the claim. | [Checks](#validate-check-the-draft) |
| **It declines instead of guessing** | DeployDesk declines when every account look-up fails, or when the search finds no chunks. Each question searches at most once. It also declines when the draft still fails the check with no repair left ([ADR-0058](adr/0058-two-repairs-each-told-the-reason.md)). Every decline says why ([ADR-0059](adr/0059-plan-decides-how-a-question-ends.md)). When a question needs a person, the answer model hands off and says why. It hands off when the chunks don't cover the question, or when a policy says that a person must decide. The tax policy, for example, says to hand off requests for legal or tax advice. *Limit:* the answer model can miss a handoff. The measurements count those misses. | [Steps](#what-each-step-decides) |
| **Predictable cost and time** | Each question gets at most one search, and by default at most three account look-ups. DeployDesk writes at most one draft, plus by default at most one revision if answer review is on. By default, each draft gets up to two repairs, and answer review reads at most two drafts. The limits on look-ups, repairs and revisions are each a setting with a ceiling. At the ceilings' defaults, a question makes at most 15 model calls ([ADR-0060](adr/0060-limits-on-one-question-are-settings.md)). Each request has a time budget, 120 seconds by default. Before each draft or repair call, DeployDesk declines if the call might not finish within it. A recognized request for a change costs no model call at all. The HTTP API also allows its key 30 requests a minute by default, and `/query/stream` refuses a question over 500 characters by default. | [Steps](#what-each-step-decides) |
| **Hostile text stays data** | DeployDesk marks questions, documents and look-up results as data, and escapes them, before they reach the model. Some hostile wording stops before any model call: a request to run an unknown tool, or a request for a change hidden in Base64 text. DeployDesk has three tools, two account reads and the ticket action, and the model can't call any of them directly. *Limit:* this lowers the risk, but can't guarantee that a model ignores hostile text. | [Prompts](#generate-draft-the-answer) |
| **Search that knows which policy is current** | Search ranks the candidate chunks twice, then merges the two rankings by position. One ranking comes from the search model. With the bge-small search model, a chunk can match by meaning, even when it uses different words from the question. The other ranking counts the words a chunk shares with the question, and gives more weight to words that few chunks contain. A document can say that another one replaced it, as the archived 2024 refund policy does. If both versions are among the candidates, the replaced chunk moves behind all the others. The model sees the top eight by default, so a moved chunk drops out whenever at least eight chunks come before it. With the bge-small search model, each chunk also starts with a one-line summary of what it covers. The summary keeps a short chunk tied to its document. Anthropic's `claude-haiku-4-5` wrote those lines in paid runs that a person confirmed. The first batch dates from 2026-08-16, and three more from 2026-11-18, when the corpus grew. `data/chunk-summaries.jsonl` holds them, and loading checks that they still match the current chunks. *Limit:* the Docker image and Cloud Run use the bge-small search model, but the code's default is the hash search model, for tests. | [Search](#how-a-request-ranks-those-chunks) · [Summaries](#summary-writing-is-a-separate-paid-job) |
| **A second opinion, measured before use** | An optional answer-review model can read each checked draft. It can accept the draft or ask for a revision. When it finds the evidence isn't enough, DeployDesk declines, unless the draft hands off. A paid comparison measured it against a rule agreed before those runs. The pass rate may not fall, and answer review must correct at least half the defects that it sees, removing no needed handoff. Median time may at most double, and cost per question may rise at most 2.5 times, with every call's usage known. [The full rule](../evals/reports/2026-09-20-t12-reviewer-comparison.md#acceptance-decision) also requires that every source report ran on a clean worktree. The one setup measured so far met only one condition: it removed no needed handoff. So answer review stays off by default. | [Answer review](#review-optional-answer-review) |
| **Measured, with the evidence kept** | The repository has its own measuring tools, and the README's quality numbers come from them. One command runs every question in the question set through DeployDesk, and code scores each answer against its answer key. A free run uses the stand-in answer model; a paid run uses the answer model. With `--report`, a run saves every answer with the exact chunks, look-ups, token counts and timings, and writes a report. This repository holds the reports behind the published numbers. | [Evaluations](#running-evaluations) |
| **Prompt edits that a person decides** | The prompt loop improves DeployDesk by editing only its four prompt files. The judge model finds failures in saved answers, and the proposer model suggests a prompt edit for them. A person decides three times, on review pages that only their own machine can reach. A retest measures each approved prompt edit on questions the proposer model never saw. It also answers the frozen 53 eval questions, which code checks score with no model. The history file records every change, and `make check` fails if a prompt file differs from it. *Limit:* on 2026-11-15, the person kept a prompt edit for the first time, against its retest's verdict. It fixed the question it aimed to fix. But one frozen 53 eval question failed twice with it, and that question had failed in 2 of 3 earlier runs too. [The pass's report](../evals/reports/2026-11-15-prompt-loop-pass.md) gives the person's reason. | [Prompt loop](#improving-the-prompt-files) |
| **An audit trail, private by default** | Each answered HTTP question writes one log line. It records a request id, the prompt version, the answer model, the ids of the chunks found, and each look-up with its outcome. It also records why each search or look-up ran, the checks' verdicts, the final decision and the time taken. The question, the answer, the chunk text and the account records stay out of the log unless the `LOG_ANSWER_TEXT` setting is on. Answer review's drafts and reasons never appear. | [Logs](#returned-data-and-logs) |

## System context — C4 Level 1

This view shows who uses DeployDesk, and the model provider that it calls. It shows nothing inside
DeployDesk.

```mermaid
---
title: DeployDesk · C4 Level 1 — System context
---
%%{init: {"flowchart": {"wrappingWidth": 320, "curve": "basis", "nodeSpacing": 50, "rankSpacing": 95}}}%%
flowchart LR
  accDescr: Support agents ask DeployDesk billing questions. Billing specialists approve or reject ticket requests. Developers prepare data, run evaluations and run the prompt loop. DeployDesk asks an outside model provider for draft answers, and for answer reviews when that step is on.
  support(["<b>Support agent</b><br><i>[Person]</i><br>Asks billing questions.<br>Gets a cited answer, a handoff<br>or a decline."])
  specialist(["<b>Billing specialist</b><br><i>[Person]</i><br>Approves or rejects ticket requests.<br>Reads their history."])
  developer(["<b>Developer</b><br><i>[Person]</i><br>Loads the policy documents.<br>Runs evaluations and the prompt loop."])
  desk["<b>DeployDesk</b><br><i>[Software system]</i><br>Answers from policies and account facts.<br>Saves ticket requests for approval."]
  provider[["<b>Model provider</b><br><i>[External system]</i><br>Drafts answers from the evidence.<br>Reviews drafts, if answer review is on."]]
  support -- "Asks questions;<br>gets answers" --> desk
  specialist -- "Decides on ticket requests;<br>reads history" --> desk
  developer -- "Prepares data; runs<br>evaluations and<br>the prompt loop" --> desk
  desk -- "Sends prompts;<br>gets drafts and reviews" --> provider
  classDef person fill:#256B3E,stroke:#6EE7B7,stroke-width:2px,color:#ffffff
  classDef focus fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef external fill:#7C3AED,stroke:#DDD6FE,stroke-width:2px,color:#ffffff
  class support,specialist,developer person
  class desk focus
  class provider external
```

- **Support agent and billing specialist:** the two people that the introduction describes. A
  billing specialist answers handed-off questions outside DeployDesk.
- **Developer:** an engineer who loads the policy documents into the search index, runs
  evaluations, and reads their results. A developer also runs the prompt loop, and decides at each
  of its three points.
- **Model provider:** Anthropic, or any API that accepts OpenAI's request format. The answer model
  and the answer-review model can come from different providers. Developer commands call a
  provider too: to write the chunk summaries, and for the judge model and the proposer model.

The view leaves out, on purpose:

- databases, modules and hosting, which the next levels show;
- how people reach DeployDesk: over HTTP, from a terminal, or through an AI tool that uses MCP.
  The next level shows these too;
- the one download of the bge-small search model, which loading makes when the model is missing;
- live mode, in which a visitor to the demo site asks DeployDesk a question with an access code.
  [Live mode's gateway](#live-modes-gateway) shows who and what it reaches.

This repository has no chat screen for customers, and no inbox for handoffs.

Roles are not permissions:

- The HTTP code checks one shared API key, not who the caller is.
- The terminal program checks no key. Anyone with the database's address and password,
  `DATABASE_URL`, can approve a ticket request from a terminal.
- The MCP server checks no key either, but it has no way to approve.
- Each approval or rejection gives a name: `actor` in the HTTP request, or `--actor` in the
  terminal. The history records that name.

## Running programs — C4 Level 2

This view opens the DeployDesk box from Level 1. It shows each program that runs on its own, and
the database. In C4, each of these is a **container**. A container here doesn't have to be a
Docker image.

```mermaid
---
title: DeployDesk · C4 Level 2 — Containers
---
%%{init: {"flowchart": {"wrappingWidth": 320, "curve": "basis", "nodeSpacing": 60, "rankSpacing": 105}}}%%
flowchart LR
  accDescr: Support agents and billing specialists use the web service, the terminal program, or an AI tool that starts the local MCP server. The MCP server offers search, account look-ups and ticket requests over standard input and output. The web service and the MCP server keep ticket requests in PostgreSQL. The web service asks the model provider for drafts and answer reviews. Developers run preparation, evaluation and prompt loop commands separately. The prompt loop sends questions to the web service and reads its request logs.
  caller(["<b>Support agent or billing specialist</b><br><i>[Person]</i><br>Asks questions, or decides<br>on ticket requests."])
  developer(["<b>Developer</b><br><i>[Person]</i><br>Runs local commands.<br>Reads the results."])
  subgraph system ["DeployDesk support application"]
    api["<b>Web service</b><br><i>[Python, FastAPI, Uvicorn]</i><br>Serves questions and approvals.<br>Runs locally, in Docker,<br>or on Cloud Run."]
    cli["<b>Terminal program</b><br><i>[Python, argparse]</i><br>Answers, or decides on a ticket request.<br>Runs locally, then exits."]
    mcp["<b>Local MCP server</b><br><i>[Python, stdio, mcp_server.py]</i><br>Searches and reads account facts.<br>Saves ticket requests."]
    database[("<b>Application database</b><br><i>[PostgreSQL; optional pgvector]</i><br>Stores ticket requests and history.<br>Can also hold the policy index.")]
  end
  subgraph offline ["Developer workstation or CI · separate command runs"]
    setup["<b>Index and database preparation</b><br><i>[Python command group]</i><br>Loads policies and creates tables.<br>The image build loads policies too."]
    evaluation["<b>Evaluation</b><br><i>[Python command group, model SDK]</i><br>Scores answers on a question set.<br>Runs locally; tests run in CI."]
    promptloop["<b>Prompt loop</b><br><i>[Python command group, model SDK]</i><br>Grades answers, asks for prompt edits<br>and retests them.<br>Runs locally; tests run in CI."]
  end
  provider[["<b>Model provider</b><br><i>[Anthropic / OpenAI-compatible API]</i><br>Drafts answers, and reviews<br>them if answer review is on."]]
  caller -- "Questions and decisions<br><i>[HTTP or HTTPS, JSON]</i>" --> api
  caller -- "Questions and decisions<br><i>[Terminal arguments]</i>" --> cli
  caller -- "Search and tool calls<br><i>[Local MCP client / stdio]</i>" --> mcp
  api -- "Requests drafts<br>and reviews<br><i>[HTTPS via SDK]</i>" --> provider
  api -- "Ticket requests;<br>policies if pgvector<br><i>[SQL via psycopg]</i>" --> database
  mcp -- "Ticket requests;<br>pgvector search<br><i>[SQL via psycopg]</i>" --> database
  developer -- "Prepares stores<br><i>[Terminal commands]</i>" --> setup
  developer -- "Runs question sets<br><i>[Terminal commands]</i>" --> evaluation
  developer -- "Runs the loop; decides<br>on its review pages<br><i>[Terminal, local browser]</i>" --> promptloop
  promptloop -- "Sends questions;<br>reads request logs<br><i>[HTTP; Docker or<br>Cloud Logging]</i>" --> api
  classDef person fill:#256B3E,stroke:#6EE7B7,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  classDef datastore fill:#A16207,stroke:#FCD34D,stroke-width:2px,color:#ffffff
  classDef external fill:#7C3AED,stroke:#DDD6FE,stroke-width:2px,color:#ffffff
  class caller,developer person
  class api,cli,mcp,setup,evaluation,promptloop container
  class database datastore
  class provider external
  style system fill:none,stroke:#6E7781,stroke-width:1px,stroke-dasharray:6 4
  style offline fill:none,stroke:#6E7781,stroke-width:1px,stroke-dasharray:6 4
```

- **Web service:** FastAPI runs under Uvicorn. The API and the answer graph run in the same
  process. Locally it answers over plain HTTP; Cloud Run adds HTTPS.
- **Terminal program:** runs the answering and approval code directly, then exits. It doesn't
  send HTTP requests to the web service.
- **Local MCP server:** an AI tool on the same machine, the MCP client, starts it. It offers four
  tools: policy search, the two account reads, and saving a ticket request. Search and the
  account reads call the same functions as the answer graph. Search returns up to 4 chunks,
  where the answer graph uses 8. The server calls no model, and never opens a network port.
- **Ticket requests through MCP:** each one waits for a billing specialist, who approves it with
  the terminal or HTTP approval commands.
- **PostgreSQL:** runs on its own. One database holds four tables. `deploydesk_proposals` holds
  ticket requests, and `deploydesk_proposal_audit` their history. `deploydesk_corpus_chunks` holds
  policy chunks, and `deploydesk_corpus_chunks_load_record` one row about the last load.
  Search uses the last two only with `VECTOR_STORE=pgvector`.
- **Embedded Chroma:** the default search store opens local files with `PersistentClient`. It is
  part of the program that uses it, not another server. The search model also runs inside the
  program that searches, with either store.
- **Developer commands:** each of the three boxes is a group of short programs, not a background
  service. Their calls and saved files appear in their own sections below.
- **Offline commands:** `src/deploydesk/offline/` holds the evaluation runner, the summary writer,
  and the grading code that the prompt loop uses, among others. The web service and the terminal answer
  command don't import it. The `src/*.py` commands still start those modules when a developer asks
  for them.
- **Prompt loop:** a command group in its own package, `prompt_loop/`, which the image doesn't
  contain. It sends questions to a running web service, in Docker or on Cloud Run. Then it reads
  the answers back from the service's request log lines. Its review pages run on a local server
  that only the developer's machine can reach.
  [Improving the prompt files](#improving-the-prompt-files) explains it.

To stay readable, the picture leaves out these arrows:

- the terminal program's arrows to the database and the model provider, which repeat the web
  service's;
- the developer commands' arrows to the database and the model provider;
- the AI tool that starts the MCP server. The support agent's arrow names it as the MCP client.

It also leaves out the demo site, at [deploydesk.dev](https://deploydesk.dev), and live mode's
gateway. The site is plain files on Cloudflare. In live mode, its Worker passes a visitor's question
to the gateway, which calls a second deployment of the web service, the live service.
[The demo site](#the-demo-site-and-how-a-recording-reaches-a-page) explains the site, and
[Live mode's gateway](#live-modes-gateway) explains the gateway.

| Command group | Programs it contains | Output used later |
| --- | --- | --- |
| Index and database preparation | Policy loader (`src.ingest`), summary writer (`src.summarize_chunks`), table setup (`src.governance`) | Search index, checked summary lines, database tables |
| Evaluation | Evaluation runner (`src.eval`) | Reports and per-question results |
| Prompt loop | The `make loop-*` commands, in `prompt_loop/` | Saved answers, verdicts and retest results in `evals/results/loop/`; the history file; accepted prompt edits in DeployDesk's prompt files |

## Why there are five run options

The [running guide](running.md) offers five starting points, because engineers need to check
different things. Options 1–4 run the answer graph through different callers and hosting.
Option 5 starts a local MCP server that calls policy search and the account tools directly.

| Run option | Why use it? | What actually runs? | Where the data lives |
| --- | --- | --- | --- |
| [1. Terminal](running.md#option-1--ask-questions-from-the-terminal) | Try a question, or debug the answering code, with the least setup. | One local Python command. No HTTP server. | Local Chroma and JSON records by default. Ticket requests need PostgreSQL. |
| [2. Local web API](running.md#option-2--run-the-web-api-locally) | Test request bodies, API-key failures, the request budget and the approval routes. | A local Uvicorn server, running FastAPI and the graph. | Local Chroma in 2a; a separate PostgreSQL in 2b. |
| [3. Docker](running.md#option-3--run-it-in-docker) | Check that the packaged server works without your Python setup or local index. | The same HTTP server, inside a built image. | The image's own Chroma index and records, or a separate PostgreSQL. |
| [4. Google Cloud Run](running.md#option-4--run-it-on-google-cloud-run) | Offer the packaged API as a private hosted service. | The server built from the Dockerfile, hosted by Cloud Run. | Cloud SQL holds the policy chunks, ticket requests and their history. |
| [5. Local MCP](running.md#option-5--connect-a-local-mcp-client) | Let a local AI coding tool search the policies and call the allowed tools. | One stdio server process, launched by an MCP client. | Local Chroma and JSON records; PostgreSQL for ticket requests. |

### Option 1: the terminal calls Python directly

- **Path:** terminal arguments → `cli.py` → `answer_with_trace()` → the printed answer and trace.
- **What it skips:** HTTP routing, the HTTP API-key check and the HTTP request budget.
- **Normal answering:** the graph gathers evidence and calls the configured answer model.
- **Offline fallback:** `--baseline` calls `baseline_extract()` instead of the graph. It extracts
  text with no model and no account tools. It is a yardstick for measuring DeployDesk, not a
  second version of it.
- **Database access:** local Chroma is enough for ordinary questions. Saving, approving or
  rejecting a ticket request needs the ticket request tables in PostgreSQL, even from the
  terminal.

### Option 2: the local API adds HTTP around the same code

- **Path:** an HTTP client → local Uvicorn, normally on port 8000 → FastAPI → the answer graph.
- **Option 2a:** uses local Chroma. This is enough to try policy and account questions.
- **Option 2b:** starts the Compose `db` service and loads PostgreSQL. This tests the database
  code and the approval routes before anything runs in the cloud.
- **API behavior:** protected routes check `X-API-Key` and the request count kept in the process.
  `/query` returns the `Answer`. The full internal trace goes to the log, not into the reply.
  `/query/stream` sends each step event as it happens, then the answer with its trace. It
  refuses a question over `QUESTION_MAX_CHARS`, and runs answer review only when the request asks.
  The terminal program prints the trace.
- **Model requirement:** a local HTTP server doesn't make answering work offline. Ordinary
  answers still need the configured model provider. A health check, or a request that stops at
  the gate, makes no model call.

### Option 3: Docker checks the packaged server

- **Path:** an HTTP client → the published local Docker port, normally 8080 → the same FastAPI
  app.
- **What the image holds:** Python, the dependencies at the versions in `uv.lock`, the package,
  the made-up documents and records, and an index created during the build. The server doesn't
  run as root, and can't change the installed packages.
- **What it leaves out:** your `.env`, and your local `.chroma` or `.fastembed` folder. Settings
  and secrets arrive when the container starts.
- **Default index:** the build downloads the bge-small search model into the image. Then it
  creates the Chroma index with that model and the checked summary lines. Queries read the
  image's copy of the model, with no download.
- **PostgreSQL variant:** runs the database on its own, and points the app at it. Putting the API
  in Docker doesn't put PostgreSQL inside the same container.
- **Why this option matters:** it catches missing packaged files and dependencies before a cloud
  deployment. It is not a different way of answering.

### Option 4: Cloud Run hosts that server privately

- **Path:** an authorized HTTPS client → Cloud Run's access check → FastAPI's API-key check for
  protected routes → the same answer graph.
- **Build:** Cloud Build builds the image once, from a clean copy of a pushed commit. Two
  services and a one-off load job then run that image, named by its digest.
- **Two services:** `deploydesk` selects pgvector in Cloud SQL, and leaves the image's built-in
  Chroma index unused. `deploydesk-live`, live mode's service, searches that index and keeps no
  ticket requests. [Checking the live service](#checking-the-live-service) shows who may call it.
  Both stores use the bge-small search model.
- **Database connection:** the Cloud SQL attachment and a socket-based database URL connect the
  service to PostgreSQL. The load job, `deploydesk-load`, connects the same way. It creates the
  tables and loads the chunks from the image, so the load's data version matches the service's.
- **Secrets:** Secret Manager supplies the database URL, the model key and the application API
  key to the deployed service. Hosting adds this way of passing settings, not another layer of
  answering.
- **One copy only:** the documented deployment allows one instance, because the request count
  lives in process memory. Sharing that count would have to come before running more copies.
- **Access:** `/health` skips the application API key. The private Cloud Run service still needs
  cloud permission to call it. The two access checks are different.
- **A person deploys:** the implementer checks the artifact locally, and a person runs the
  publishing commands. The exact commands are in the running guide.

### Three choices that should not be confused

- **How to call the app:** the terminal or HTTP. Docker and Cloud Run package and host the HTTP
  option.
- **Where to search:** Chroma on local disk, or pgvector in PostgreSQL. This doesn't depend on how
  the question arrives. Ticket requests always use PostgreSQL.
- **Which search model turns text into numbers:** `EMBEDDINGS=hash` uses the hash search model.
  `EMBEDDINGS=local` uses the bge-small search model, from a cached copy. Neither is the answer
  model. Loading and searching must use the same search model.

One component diagram is enough: the next view applies to the local API, Docker and Cloud Run.
The terminal program reuses its answering, search, tool and approval code.

## Inside the web service — C4 Level 3

This view opens the web service box from Level 2. Each blue box is a **component**: one job that
the code does. All six run in one Python process, and the arrows between them are Python calls.
Only PostgreSQL and the model provider run outside it.

```mermaid
---
title: DeployDesk · C4 Level 3 — Web service components
---
%%{init: {"flowchart": {"wrappingWidth": 320, "curve": "basis", "nodeSpacing": 55, "rankSpacing": 105}}}%%
flowchart TB
  accDescr: HTTP routes use the answer graph and the approval code. The graph uses policy search, read-only account tools, the model client, and the approval code to save ticket requests. The model client sends drafts and answer reviews to the model provider. PostgreSQL and the model provider run outside the web service.
  subgraph service ["Web service · one Python process"]
    routes["<b>HTTP routes and access checks</b><br><i>[Python, FastAPI]</i><br>Checks the API key and request budget.<br>Handles requests and logs results."]
    agent["<b>Answer graph and answer checks</b><br><i>[Python, LangGraph, Pydantic]</i><br>Picks look-ups. Checks citations<br>and account facts.<br>Runs answer review, if it is on."]
    proposals["<b>Approval and ticket action</b><br><i>[Python, psycopg, JSON template]</i><br>Saves ticket requests, decisions<br>and their history. Builds a ticket<br>only after approval."]
    search["<b>Policy search</b><br><i>[Python, FastEmbed, Chroma / psycopg]</i><br>Embeds queries and ranks chunks.<br>Uses local Chroma or PostgreSQL."]
    tools["<b>Read-only account tools</b><br><i>[Python, JSON files]</i><br>Reads invoices and subscriptions.<br>Refuses a missing, ambiguous<br>or stale record."]
    client["<b>Model client</b><br><i>[Python, provider SDK]</i><br>Sends prompts to the chosen provider.<br>Returns text and token counts."]
  end
  database[("<b>Application database</b><br><i>[PostgreSQL; optional pgvector]</i><br>Stores ticket requests and history;<br>can also store policy chunks.")]
  provider[["<b>Model provider</b><br><i>[Anthropic / OpenAI-compatible API]</i><br>Drafts answers, and reviews<br>them if answer review is on."]]
  routes -- "Runs questions" --> agent
  routes -- "Approves or rejects;<br>reads history" --> proposals
  agent -- "Requests read-only facts" --> tools
  agent -- "Saves a ticket request" --> proposals
  agent -- "Requests policy evidence" --> search
  agent -- "Requests drafts<br>and reviews" --> client
  client -- "Sends prompts<br><i>[HTTPS]</i>" --> provider
  proposals -- "Reads and writes<br>ticket request rows<br><i>[SQL]</i>" --> database
  search -- "Reads chunks if selected<br><i>[SQL]</i>" --> database
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  classDef datastore fill:#A16207,stroke:#FCD34D,stroke-width:2px,color:#ffffff
  classDef external fill:#7C3AED,stroke:#DDD6FE,stroke-width:2px,color:#ffffff
  class routes,agent,proposals,search,tools,client container
  class database datastore
  class provider external
  style service fill:none,stroke:#6E7781,stroke-width:1px,stroke-dasharray:6 4
```

The table links each component to the files where it starts. File names are relative to
`src/deploydesk/`.

| Component | Where to start reading | What it owns |
| --- | --- | --- |
| HTTP routes and access checks | `app.py`, `auth.py`, `obs.py`, `query_stream.py` | Reading requests, the shared-key check, the request budget, wiring the parts together, request logs, and sending step events over HTTP |
| Answer graph and checks | `answer.py`, `reviewer.py`, `schema.py`, `step_events.py` | Choosing look-ups, drafting, the checks of citations and account facts, answer review and the final result, and the demo site's step events |
| Prompt text and rendering | `prompts/*.txt`, `prompting.py` | The packaged model instructions, and escaping before each model call |
| Approval and ticket action | `proposals.py`, `audit.py`, the ticket function in `tools.py` | Saved ticket requests, decisions, tickets and their history |
| Policy search | `retrieve.py`, `embeddings.py`, `retrieval/` | Query vectors, finding candidates and ranking them |
| Read-only account tools | The read-only functions in `tools.py` | Invoice and subscription facts from JSON records, and each records file's status values for the check |
| Model client | `llm.py`, `request_calls.py` | Building a client for the chosen provider, SDK requests, returned text and token counts, and each request's time check and call counts |

- **Components follow jobs, not files:** `tools.py` holds both the read-only functions and the
  ticket function. The picture puts the ticket function with the approval code that calls it.
- **The MCP server reuses three components:** policy search, the account tools, and the approval
  code that saves ticket requests. It doesn't use the answer graph.
- **Next zoom:** the graph diagram in the next section shows the order of steps. The worked
  requests show single paths through it.

To stay readable, the picture leaves out:

- the order of the graph's steps, and its retry arrows, which the next section draws;
- the prompt files and their rendering, which the graph uses to build each model request. The
  table gives them a row;
- data files, and the shared settings code in `config.py`;
- the health route's direct check on the search store.

## Answering a question

This section follows one question through the answer graph in
[answer.py](../src/deploydesk/answer.py). Each box in the graph is a node: a Python function that
reads the request's state and adds to it. The HTTP routes and the terminal program call the graph
directly. File names in sequence diagrams are relative to `src/deploydesk/`, unless the diagram shows a
package or `src/` prefix.

### Graph steps and routing

A question enters at `gate` on the left and leaves at `answer returned` on the right.
`observe` returns completed look-ups and searches to `plan` along the top.
`validate`, `review` and `abstain` check the draft and finish the request.
The picture shows every route in the code, and a test compares the two.

```mermaid
---
title: Answer graph — from question to checked answer
---
%%{init: {"htmlLabels": false, "flowchart": {"htmlLabels": false, "curve": "basis", "nodeSpacing": 100, "rankSpacing": 120}}}%%
flowchart LR
  %% Review retries and early exits cross other arrows; crossings are not graph steps.
  %% mermaid-c4: allow CROSSING
  accDescr: The gate sends an ordinary question to planning, declines a blank question, and ends a ticket request or hostile wording at once. The planner selects account reads or policy search. Observation counts each read or search, whatever it found, and returns to planning. The planner declines when every read failed, the search found nothing, or a read past the limit would be needed. Otherwise it drafts. Generation passes a reply to validation, or declines when its call fails or no time is left. Checked drafts reach review, which can accept, ask for a revision, or decline.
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
  gate -.-> abstain
  gate -. end .-> done
  observe --> plan
  plan -.-> generate
  plan -. retrieve .-> act_retrieve
  plan -. tool .-> act_tool
  plan -.-> abstain
  act_retrieve --> observe
  act_tool --> observe
  generate -.-> validate
  generate -.-> abstain
  validate -.-> abstain
  validate -.-> review
  review -. end .-> done
  review -.-> generate
  review -.-> abstain
  abstain --> done
  classDef planning fill:#7C3AED,stroke:#DDD6FE,stroke-width:2px,color:#ffffff
  classDef doing fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  classDef checking fill:#A16207,stroke:#FCD34D,stroke-width:2px,color:#ffffff
  classDef ending fill:#256B3E,stroke:#6EE7B7,stroke-width:2px,color:#ffffff
  class plan,observe planning
  class act_retrieve,act_tool,generate doing
  class gate,validate,review checking
  class abstain,done ending
```

- **Arrows:** a solid arrow is always taken. A dotted arrow is a choice that code makes. Crossing
  lines don't connect.
- **Colours:** purple boxes plan and count. Blue boxes search, read an account or draft. Amber
  boxes check. Green boxes finish the request.
- **Left out:** the calls inside each box, such as model requests and database writes. The worked
  requests below show them in order.

### What each step decides

The boxes come in the order that a question meets them. Each one says what the box does, where
the question goes next and when, and which functions do the work. Python code chooses every
step. The answer model writes the drafts, and in a draft it can choose to hand off. The
answer-review model only returns a verdict on a draft, and code decides what follows it.

#### `gate`: should work start?

Code reads the question's wording before any search, account look-up or model call. It looks for
a request to change an account, such as "please issue a refund". A match saves a ticket request
for a billing specialist, and the reply gives its id. "How do I cancel?" doesn't match, because it
can be a policy question. After "can you", "could you", "would you" or "support", a change word
counts only when the question also points at an account
([ADR-0061](adr/0061-a-request-worded-as-a-question-must-point-at-an-account.md)). An id points
at one, and so does a word such as "my" or "we". So "Can you cancel a subscription in the middle
of a year?" goes on to `plan`. Wording that the rules miss goes
on to `plan`. That is safe, because the answer model can't change an account.

On the live service, the ticket request store keeps nothing. There the reply says that the ticket
request isn't kept, and gives no id ([ADR-0068](adr/0068-the-live-service-searches-its-own-index-and-keeps-no-ticket-requests.md)).

If DeployDesk can't save the ticket request, the request fails instead of handing off. HTTP replies 503,
and the terminal program prints the error and exits with status 2. The error says that DeployDesk
made no account change. It tells the support agent to raise a technical support ticket that says
DeployDesk can't save ticket requests.

The gate also hands off two kinds of question with hostile wording, and saves no ticket request.
These are a question that asks for a tool DeployDesk doesn't have, and a request for a change
hidden in Base64 text. The reply says that DeployDesk won't run the request. The gate declines a
blank question.

**Where it goes:**

- `plan`:
  - No rule matched, so the question is an ordinary one.
- `abstain`:
  - The question is blank.
- `answer returned`:
  - The gate saves a ticket request or hands off a question with hostile wording.

**Code:** `answer.py`: `_gate_node`, `_route_after_gate`. `tools.py`: `is_state_changing_request`,
`is_off_allowlist_tool_solicitation`, `decoded_state_change_request`, `select_write_tool_call`.
`proposals.py`: `create_pending`.

#### `plan`: what to do next?

Fixed rules choose the next step. This planner does not call a planning model. The rules run in
this order:

1. If the question names a customer or invoice id, with a word such as "plan" or "invoice", read
   that record. It tries each record once, even when the look-up fails.
2. If every look-up failed, decline. The reply names each id and why its look-up failed.
3. If no policy search has run yet, search. For a question about a customer's current plan, the
   plan read in rule 1 joins the search words.
4. If the search found no chunks, decline.
5. Otherwise, draft.

Rule 1 declines instead when the look-up would be past the question's limit on look-ups: by
default, the fourth.

Rule 1 matches text, not meaning. Any word that starts with `cus_` counts as a customer id, and any
word that starts with `inv_` counts as an invoice id. A customer id also needs an account word
anywhere in the question, such as "plan". An invoice id needs an invoice word, such as "payment".
Each word counts in any case, but only as a whole word or as its plural. So "plans" counts as
"plan", but "explanation" and "airplanes" don't.
`act_tool` checks whether the record exists only when it reads it.

The planner doesn't judge whether the evidence is good enough. It checks only these facts that
earlier boxes saved:

- which look-ups have run, and how each ended (`tool_calls`);
- which records the look-ups read (`tool_results`);
- whether a search has run (`has_retrieved`), and whether it found chunks (`chunks`).

It also reads the question's limits (`limits`), which the state holds from the start.

`validate` judges the evidence after the draft.

Account look-ups have a limit of their own, `MAX_LOOK_UPS`, 3 by default. A failed look-up
counts, because it ran. The search counts toward no limit, because a question searches at most once
([ADR-0057](adr/0057-each-question-searches-once.md)). `answer_with_trace` reads the limits on
look-ups, repairs and revisions once for each question, through `configured_answer_limits()` in
`config.py`. A Python caller can pass its own `AnswerLimits` instead ([ADR-0060](adr/0060-limits-on-one-question-are-settings.md)). The trace still
counts every look-up and search in `act_observe_iterations`.

**Where it goes:**

- `act_tool`:
  - A look-up is due for an id that hasn't been looked up yet, and a look-up is left.
- `act_retrieve`:
  - No search has run yet. At least one look-up found a record, or none was needed.
- `generate`:
  - Every look-up has run, and the search found chunks.
- `abstain`:
  - The next look-up would exceed the limit, every look-up failed, or the search found no
    chunks.

**Code:** `answer.py`: `_plan_node`, `_next_tool_call`, `_policy_retrieval_query`,
`_action_limit_decline`, `_route_after_plan`. `tools.py`: `select_tool_calls`, with
`CUSTOMER_ID_PATTERN`, `INVOICE_ID_PATTERN`, `ACCOUNT_TERMS` and `INVOICE_TERMS`.

#### `act_tool`: read an account record

It reads the subscription or invoice that the planner chose, from the made-up account files.
Only two reads exist, `get_subscription` and `get_invoice`, and neither changes anything. A
missing, duplicated or unreadable record stops the look-up, and so does a read that times out. So
does a stale record: one more than 90 days older than the newest date in the same file.

**Where it goes:**

- `observe`:
  - Each look-up goes here. The step saves the record or records why the look-up failed.

**Code:** `answer.py`: `_act_tool_node`. `tools.py`: `get_subscription`,
`get_invoice`, `assert_read_only_tool`, `tool_failure_details`.

#### `act_retrieve`: search the policies

It searches the policy documents with the planner's search words. It keeps the chunks found,
with their ids, so that the draft can cite them. If it found none, the planner declines next
([ADR-0059](adr/0059-plan-decides-how-a-question-ends.md)).
[How a request ranks those chunks](#how-a-request-ranks-those-chunks) explains the ranking.

If the search itself fails, the graph stops, and the caller gets an error instead of an answer.
Over HTTP, a search error that is a `ValueError` gets a 503 reply. Examples are an index that isn't
loaded, and one whose vectors don't fit the search model. Any other search error gets a 500 reply.

**Where it goes:**

- `observe`:
  - Each search goes here, including one that finds no chunks.

**Code:** `answer.py`: `_act_retrieve_node`. `retrieve.py`: `retrieve`,
`retrieval_step`.

#### `observe`: count the work

It adds one to the count of searches and account look-ups, and records the step's cause in the
trace as `planner_fetch`. Answers saved before [ADR-0057](adr/0057-each-question-searches-once.md) can also hold `validator_rejection` or
`review_evidence_request`, for a search that a retry repeated. It makes no model call.

**Where it goes:**

- `plan`:
  - Always. The planner then sees the new facts.

**Code:** `answer.py`: `_observe_node`.

#### `generate`: draft the answer

It fills a prompt file from `prompts/` with the question, the chunks found and the account
facts. The prompt also lists each failed look-up, with why it failed, and tells the answer model
not to guess that record's facts. The answer model then writes a draft, with citations. For a
revision, the prompt also holds the draft that answer review has just read, and its critique, as
data. A question gets one first draft, and at most as many revisions as `MAX_REVISIONS` allows:
1 by default.

The call also carries `ANSWER_REPLY_SCHEMA`, the reply's three fields as a JSON schema: always
with the Anthropic API, and with an OpenAI-format provider when `LLM_JSON_SCHEMA=true`. The
provider's API then holds the reply to those fields. Each repair call, and the larger reply after
a cut-off, carries it too ([ADR-0064](adr/0064-the-answer-models-call-holds-the-reply-to-its-fields.md)).

`prompting.py` escapes any text that imitates a section marker of the prompt. So hostile text in
a question, a chunk or a reply can't open a new section. Repair and review prompts get the same
escaping. This doesn't prove that the model ignores instructions inside a section.

Before this call, and before every repair or review call, `request_calls.py` checks the time. A
call starts only if the time left for the request covers its timeout and its retries. The check can't
stop a call that is already running. Settings that leave no room for even one call fail when the
request starts, and HTTP replies 503.
[ADR-0031](adr/0031-request-time-limits-and-model-call-counts.md) explains the time check and the
call counts.

**Where it goes:**

- `validate`:
  - The model replied, even if the reply was cut off at its output limit.
- `abstain`:
  - The model call failed, or no time was left to start it.

**Code:** `answer.py`: `_generate_node`, `_build_prompt`, `_build_revise_prompt`.
`prompting.py`: `render_prompt`. `request_calls.py`: `RequestCalls.generate`.

#### `validate`: check the draft

Code checks the reply; no model judges it here. The reply must hold a JSON object with the fields
that the prompt asks for. When the call carries a schema, the schema requires those fields and
allows no others. Each citation must name a chunk that the search returned. An answer that isn't a
handoff must cite at least one chunk. The schema can't say either of those, or that the text isn't
empty, so the check runs on every reply.

When a look-up found a record, the check then reads 4 kinds of account fact in the draft: seats,
plan, status and renewal date. It reads each only next to its anchor word. A fact that no returned record
holds fails the check. The check also reads a draft that hands off
([ADR-0062](adr/0062-the-check-compares-a-drafts-account-facts-with-the-record.md)). The status
values come from the look-up's records file, through `fixture_status_values` in `tools.py`.

If a check fails and the draft has a repair left, the answer model gets a repair call. Each
draft, the first and each revision, gets up to `MAX_REPAIRS` repairs: 2 by default
([ADR-0058](adr/0058-two-repairs-each-told-the-reason.md), [ADR-0060](adr/0060-limits-on-one-question-are-settings.md)). With 0, a draft that fails the
check declines at once. Each repair sends:

- the draft's own prompt, with the question, the chunks and the look-up results;
- the latest failed reply, and no earlier one;
- the check's reason for that reply.

Code writes the reason. It is one of five:

- the cited chunks that the search didn't return;
- that the reply cites no chunk and doesn't hand off;
- the fields that don't fit the answer format;
- that the reply isn't valid JSON;
- each account fact that no returned record holds, with the draft's and the records' values:
  "The draft says 99 seats; the record says 12."

The chunk ids and the draft's values in the reason come from the reply, and the records' values
from the look-ups. So the repair prompt escapes them, as it escapes the reply. The log names the
reason, never a value.

A cut-off reply gets no repair and no reason. In place of a repair, the check resends the draft's
prompt, with no failed reply and no reason, and a larger output limit. Only one call per question can use that larger limit.
If that call has been used, or no repair is left, DeployDesk declines and says that the answer
was too long. If no time is left for it, DeployDesk declines.

These checks do not prove that the cited chunks support the answer. Nor do they read an account
fact written another way, as in "twelve seats", or any field beyond those four.

When a reply fails a check and no repair is left, DeployDesk declines and says why. The draft
cited a chunk that the search didn't find, cited none, or couldn't be read. Or its account facts
didn't match the record. A search that found nothing never reaches the check: the planner declines
first.

**Where it goes:**

- `review`:
  - The draft passed every check.
  - The answer model chose to hand off, and its reply passed the checks.
- `abstain`:
  - The reply fails a check, and no repair is left.
  - A repair call failed or there was no time to start it.
  - The reply was cut off and the check can't ask for a larger reply.

**Code:** `answer.py`: `_validate_node`, `_validate_generated_answer`, `_parse_model_answer`,
`_validate_answer_citations`, `_retry_prompt`, `_route_after_validate`.

#### `review`: optional answer review

Answer review is off unless `REVIEWER_MODEL` is set. On `/query/stream`, it runs only when the
request's `answer_review` field is true. Otherwise the graph passes the checked draft on, and reads
no answer-review setting. When it is on, the answer-review model gets
the question, every chunk found and the draft. It also gets the account facts with their look-up
arguments, and each failed look-up with why it failed. Its prompt says that code names each failed look-up
at the end of the reply, so a missing record doesn't count against the draft.
It has its own client and its own key. It replies with a verdict: accept, revise or insufficient
evidence. Code reads the JSON object in the reply and ignores any text around it, as it does for
a draft.
A critique of limited length comes with the verdict, and so do the chunk ids it checked.
Code checks that the search returned those chunks. It doesn't check that the critique
follows from them. Answer review reads each draft that passes the check. So a question gets at most one more
review than its limit on revisions: two by default.

**Where it goes:**

- `answer returned`:
  - Answer review is off.
  - The verdict is "accept".
  - The verdict is "insufficient evidence", and the draft hands off
    ([ADR-0065](adr/0065-a-drafts-handoff-stands-when-answer-review-finds-too-little-evidence.md)). The trace keeps the verdict and the draft's own reason, `model_chosen`.
    The log line `answer_review_handoff_kept` counts it.
  - The review failed. The call failed or was cut off, or the time check refused it. Or the
    reply was unreadable, had a verdict outside the three, cited a chunk the search didn't
    return, or came without token counts. The checked draft goes out, and the trace marks the
    review as skipped, with the cause. When code rejects the reply, the trace and the logs also
    keep each error's kind and field, in `review_failure_errors`, and never the reply's words.
    If an earlier review asked for a
    revision, the trace also marks the draft `unreviewed_after_revision`, so that it can't read as
    approved.
- `generate`:
  - The verdict is "revise", and the question has had fewer revisions than `MAX_REVISIONS`
    allows. The critique goes to the answer model as data.
- `abstain`:
  - The verdict is "insufficient evidence", on any review, and the draft doesn't hand off
    ([ADR-0057](adr/0057-each-question-searches-once.md), [ADR-0065](adr/0065-a-drafts-handoff-stands-when-answer-review-finds-too-little-evidence.md)).
  - The verdict is "revise", and no revision is left. With `MAX_REVISIONS=0`, that is the first
    verdict.

**Code:** `answer.py`: `_review_node`, `_route_after_review`. `reviewer.py`: `review_answer`.
`config.py`: `configured_reviewer_llm_settings`.

[ADR-0033](adr/0033-standalone-reviewer-and-critique-cap.md) explains what answer review returns.
[ADR-0034](adr/0034-review-after-code-checks.md) explains its routes and call limits.
[ADR-0035](adr/0035-deliver-checked-drafts-when-review-fails.md) explains why a checked draft
still goes out when review fails. [ADR-0065](adr/0065-a-drafts-handoff-stands-when-answer-review-finds-too-little-evidence.md) explains why a draft that hands off goes
out after "insufficient evidence".

#### `abstain`: decline

It records why DeployDesk can't return a checked answer, and declines. Every decline replies
"I can't answer this question. {reason} A billing specialist must answer it." Code picks the
reason's sentence for each case below. The trace's `escalation_reason` names the case, and the
box that decided is in brackets:

- `blank_question`: the question is blank (`gate`).
- `tool_timeout`, `tool_unavailable`, `tool_not_found`, `tool_ambiguous` or `tool_data_stale`:
  every account look-up failed (`plan`). The trace keeps the first failure's reason. The
  reply names each id and why its look-up failed.
- `empty_search`: the search found no chunks (`plan`).
- `action_limit`: the question would need one more look-up than its limit allows (`plan`).
- `llm_client_error`: a draft call or a repair call failed (`generate` or `validate`).
- `request_deadline_exhausted`: no time was left to start a draft or repair call (`generate` or
  `validate`).
- `parse_budget_exhausted`: a reply failed a check, and no repair was left (`validate`).
- `answer_truncated`: the reply was cut off at its output limit, and no larger reply was left
  (`validate`).
- `review_rejected`: answer review found the evidence isn't enough for a draft that doesn't hand
  off, or asked for a revision when none remained (`review`).

The trace's `final_decision` is `abstained`. Its `deficiency` holds the kind of decline and the
same reason sentence. After answer review, the deficiency keeps the answer-review model's
critique instead, but the reply never repeats it. The reply sets the handoff flag.

**Where it goes:**

- `answer returned`:
  - Always.

**Code:** `answer.py`: `_abstain_node`, `_decline_deficiency`, with `DECLINE_REPLY`,
`DECLINE_REASONS`, `PARSE_DECLINE_REASONS`, `REVIEW_DECLINE_REASONS` and
`LOOK_UP_FAILURE_REPLIES`.

#### `answer returned`: the exit

The run ends here. Leaving makes no model call and approves nothing. The trace's
`final_decision` names the outcome:

- `answered`: a checked answer that cites its chunks.
- `escalated`: a handoff. Either the answer model chose it in its draft, and the trace's
  `escalation_reason` is `model_chosen`, or code wrote it.
- `abstained`: a decline, from `abstain`.

Both `escalated` and `abstained` set the handoff flag, `needs_escalation`. `answered` never does.

Some look-ups can fail while others find a record. Then code adds one sentence for each failed
look-up to the end of the answer model's reply. It adds them after answer review, so answer
review never judges them.

Code writes a handoff only at `gate`, and skips answer review for each. The trace's
`escalation_reason` names the case:

- `gate`: a recognized request for a change. It also saves a ticket request, and the reply gives
  its id. On the live service, nothing is saved, and the reply gives no id.
- `off_allowlist_tool_solicitation`: a request to run a tool that DeployDesk doesn't have.
- `encoded_state_changing_payload`: a request for a change hidden in Base64 text.

The last two reply "DeployDesk won't run this request. A billing specialist must answer it."

**Where it goes:**

- Back to the caller:
  - Over HTTP, the caller gets the answer, and `obs.py` writes one log line.
  - The terminal program prints the answer and the trace.

**Code:** `answer.py`: `answer_with_trace`, `_complete_answer`. `app.py`: `post_query`. `obs.py`:
`log_request_trace`.

### Returned data and logs

- **`Answer`:** what HTTP returns. It holds the answer text, its citations, the handoff flag
  (`needs_escalation`), and the ticket request's id if DeployDesk saved one. It holds no
  confidence score ([ADR-0063](adr/0063-a-reply-has-no-confidence-score.md)).
- **`AnswerRun`:** the answer and its trace together.
- **`AnswerTrace`:** what happened on the way. It holds the searches, the account look-ups, each
  look-up's or search's cause, the check results, and each review verdict with its reason. It also holds the
  checked draft, the cited ids, any skipped review with its cause, the final decision and the
  handoff reason.
- **Call counts:** the trace counts the draft, repair and review calls, their tokens, and how many
  used the larger output limit. Traces saved before these counts existed have none.
- **Evaluation records:** these keep the call counts and the exact retrieved text of each chunk.
- **`ProposalDetail`:** a ticket request and its history events in the order the application wrote
  them, read through the `/proposals/` route.
- **Log line:** `obs.py` writes one JSON line for each `/query` request that returns an answer,
  with status 200. It writes the same line for each `/query/stream` run that ends in an answer,
  even after the reader has gone. It holds a random request id, which the response also returns
  in its `X-Request-Id` header. A refused or failed request writes no such line. It holds the prompt version,
  the data version and the answer model, and the trace's ids, outcomes, counts and decisions. It
  also holds the time taken, and the question's length and a short hash.
- **Data version in the log line:** `app.py` records it only when the index's load record names
  the same data version as the files in the image. Otherwise it records `""` and logs a warning.
  It reads the load record for each request, because a person can reload Cloud SQL while a
  revision runs.
- **Text in the log line:** only with `LOG_ANSWER_TEXT=true`, `obs.py` adds the question and the
  answer, with its citations. It adds the chunks DeployDesk gave the answer model, with
  their text. It adds each look-up's argument values and the account record, which `tools.py` finds
  again when the request ends. Without the setting, the line holds only the look-up arguments'
  names.
- **Other log lines:** each 503 writes a line at WARNING with its reason, for example
  `http_query_unavailable` with `llm_client_unavailable`. A line written with fields prints as one
  JSON object, with its message as `event`. Cloud Logging finds it by `jsonPayload.event`. The
  service's other INFO lines print nothing, because Cloud Run's own request log already records
  each 401, 422 and 429.
- **Exact fields:** [schema.py](../src/deploydesk/schema.py) defines the returned answer and the
  trace. [obs.py](../src/deploydesk/obs.py) picks the log line's fields. This page doesn't repeat
  them.

### Step events for the demo site

The demo site animates each step of an answer, so it needs to know each step as it happens. A
caller can pass `answer_with_trace` a **listener**: the question's id, and a function that
receives each event.

- **Without a listener,** DeployDesk builds no event and runs as before. Two callers pass one:
  the recording command, below, and `/query/stream`.
- **Three events:** a step started, a step finished, and an arrow taken. Each one carries the
  question's id, its place in the run, and its time in whole milliseconds since
  `answer_with_trace` started.
- **What a step found.** A finished step also carries the tokens of each model call it made, and
  anything it found. For example: the record a look-up returned, each reply the check read with
  its verdict, or every search candidate's places in both rankings. Five arrows carry a value too.
  `dev/demo-design/step-events.md` lists each one.
- **Values from the question's own run.** As a node runs, it records its findings on the
  question's `StepEvents` object, which keeps them in memory. `RequestCalls` passes each call's
  tokens to a callback that the graph sets. When the search is `retrieve` itself, it fills a list
  of the candidates' places from the same query that chose the chunks. Any other search function
  sends no rankings. The graph reads no value again from a file, and no saved field changes.
- **Names from the storyboard, not the graph.** The graph has 9 nodes, and the demo site's
  storyboard, `dev/demo-design/storyboard.toml`, has 11 steps. So `step_events.py` holds a table
  that maps each node and route to a step, an arrow, or a path the README's diagram leaves out.
  Tests compare the table with the compiled graph and with the storyboard.
- **A listener that raises** changes nothing. DeployDesk logs the error's type and the event's
  place, and goes on.
- **A slow listener costs time.** The listener runs inside the request, so its time counts toward
  the request's time limit. It must return at once, for example by appending each event to a list.
- **Over HTTP:** `/query/stream` takes the same API key and request budget as `/query`. Its body
  adds `answer_review`, which is off when missing. Before any line, it refuses with HTTP 422 a
  question over `QUESTION_MAX_CHARS`, or answer review on a service without an answer-review model.
  Its listener puts each event on a queue and returns, while the question runs on a
  thread of its own. [query_stream.py](../src/deploydesk/query_stream.py) sends each event as one
  line of JSON as it happens. The last line is `run_finished`, with the answer, the trace and the
  account records, or else `run_failed`, with the error's type. When the reader leaves, the run still
  finishes and writes its log line, and the request stays open until then.
  [ADR-0067](adr/0067-deploydesk-streams-step-events-as-lines-of-json.md) gives the reasons.
- **Exact fields:** `StepEvent` in [schema.py](../src/deploydesk/schema.py).
- **Why events, when the trace exists:**
  [ADR-0055](adr/0055-step-events-for-recorded-and-live-runs.md) gives the reasons.

```mermaid
---
title: Step events while the graph answers
---
sequenceDiagram
  participant Caller as query_stream.py or the recording command, with a listener
  participant Graph as answer.py graph node
  participant Events as step_events.py
  Caller->>Graph: answer_with_trace(question, listener=(id, on_event))
  loop each node the question reaches
    Graph->>Events: the node and the route that led to it
    Events-->>Caller: arrow taken and step started, where the table names them
    Graph->>Graph: run the node as before
    Events-->>Caller: the repair arrow, if the check asks for a repair
    Graph->>Events: finish the step
    Events-->>Caller: step finished, with what it found and each call's tokens
  end
  Graph-->>Caller: AnswerRun, as without a listener
```

### Recording a question for the demo site

`make demo-record QUESTION=<id>` saves one real run of one question, for the demo site to replay.
Like the parity check, it runs in two places:

- **On the host,** `offline/demo_record.py` stops unless the checkout is clean and committed,
  apart from the files the command writes itself. It also stops when the question already has a
  recording or a run-log row, unless `AGAIN` gives a reason. It prints its plan and its cost
  estimate, and answers only with `CONFIRM=1`.
- **In the image,** the same module stops unless the search index was loaded from the image's own
  files, with the checkout's data version. It then answers with a listener that keeps every
  event. A ticket request goes into the local PostgreSQL database.
- **Back on the host,** `offline/demo_recording.py` checks that the recording holds no API key, no
  path from a machine and no line of DeployDesk's prompt files. A recording that passes goes to
  `site/data/recordings/<id>.json`. Every paid run adds a row to
  `dev/demo-site/recording-runs.jsonl`, saved or not.
- **Afterwards,** `make demo-data`, in `offline/demo_data.py`, writes the site's other data files
  from the repository's own files. They hold the policies with their chunks, the fixtures, the
  recorded questions' answer keys, and a manifest that lists every recording's id. It also writes
  the default limits for one question, from the constants in `config.py` and `answer.py`, to
  `limits.json`. For live mode, `live.json` holds the predefined questions with their text. It
  also holds the hosts on which the home page shows the switch, from a list in `demo_data.py`. The
  command stops unless every recording has today's data version and names only chunks that exist.
  A test compares the files with a fresh export.

```mermaid
---
title: Record questions, then export the site's data
---
%%{init: {"sequence": {"width": 225, "noteMargin": 20}}}%%
sequenceDiagram
  accDescr: The host refuses a modified checkout or a question already recorded. It sends the question and the checkout's data version to the image. The image refuses an index from other files, answers with a listener, and saves any ticket request in PostgreSQL. The host checks the recording for keys, machine paths and prompt lines, writes it, and adds a row to the run log. Afterwards, the export refuses a recording with another data version. It writes the site's other data files, including the code's default limits for one question, and live mode's questions.
  actor Person
  participant Host as offline/demo_record.py on the host
  participant Image as the same module in the image
  participant DB as Local PostgreSQL
  participant Check as offline/demo_recording.py
  participant Export as offline/demo_data.py
  Person->>Host: make demo-record QUESTION=id CONFIRM=1
  Note over Host: Stop on a modified checkout,<br/>or a question already recorded
  Host->>Image: The question and the checkout's data version
  Note over Image: Stop on an index<br/>loaded from other files
  Image->>DB: Save a ticket request, if the question asks for one
  Image-->>Host: Every event, the answer, the versions and the models
  Host->>Check: The recording
  Check-->>Host: No key, no machine path, no prompt line
  Note over Host: Write the recording,<br/>and add a row to the run log
  Person->>Export: make demo-data
  Note over Export: Stop on a recording with<br/>another data version
  Export-->>Person: Policies, fixtures, answer keys, manifest,<br/>question limits and live questions
```

[The recording steps](running.md#test-option-17--record-a-question-for-the-demo-site) show how to
run it and read the exit code.

### The demo site, and how a recording reaches a page

The demo site, at [deploydesk.dev](https://deploydesk.dev), shows anyone how DeployDesk works, without
its code. Its home page plays recorded questions, one step at a time, and other pages explain each
step. Nobody needs a login ([ADR-0066](adr/0066-the-demo-site-is-open-on-its-own-domain.md)). Each
page links to this repository, and five pictures on the testing page link to the reports behind them
([ADR-0070](adr/0070-the-repository-is-open-with-its-whole-history.md)).

The site is the folder `site/`, as it stands in the repository. No build step changes it. A recording
needs no code behind it; only live mode, under `/live/`, reaches DeployDesk. Its files come from four places:

| Files in `site/` | Where they come from |
| --- | --- |
| The pages, `css/`, `js/`, `icon.svg` and `_headers` | Written by hand, in `site/` itself. `_headers` tells Cloudflare which headers to send with each file, and isn't served itself |
| `preview.png` | `dev/demo-design/preview-image/render.mjs` draws it with the site's own colours and font. It is the picture that another site can show beside a link to a page. Each page's preview tags name it, but no page loads it |
| `data/recordings/` | `make demo-record` writes one file for each question. Nobody edits one |
| The other files in `data/` | `make demo-data` writes them from the policy documents, `data/fixtures/`, the answer keys and the code's limits |

`fonts/` holds two fonts with open licences, each with its licence file.

A recording reaches a visitor like this:

1. The person runs `make demo-upload CONFIRM=1`. It stops unless the checkout is clean and committed,
   and the files that `make demo-data` writes match a fresh export. Then it sends `site/` and the Worker's script to a
   **Worker**: a named program on Cloudflare's network. For a recording, it only sends files. Its
   script runs for live mode's requests, under `/live/`, and for an address that has no file, which
   gets "not found".
2. A visitor opens the home page. `home.js` fetches the policies, the answer keys and the first
   question's recording, from `/data/recordings/`. When the visitor chooses another question, it fetches
   only that recording. The page's address can name a
   question too, but only one from the page's own list.
3. `run.js` turns the recording's events into **visits**. A visit is one time the question reached a
   step. It holds the arrow that led there, the step's real time, its tokens and what it found.
4. `loop.js` lights each step and arrow in turn. `panels.js` fills the panel beside them, from the
   visit, the trace and the answer. Each step before the last stays on screen for 1.5 seconds plus
   the time it really took, both divided by the chosen speed.
5. `text.js` puts every value that a page shows from a data file into it as text. So a browser never reads a
   recorded answer, a policy or an account record as markup.

The pages that explain one step read the same recordings for their examples. `make demo-site-check`
opens every page in a real browser, plays the recorded questions, and compares what the pages show with
the data files. [The threat model](threat-model.md#the-demo-site) says what the site receives, and what stays
open. [Its section on live mode](threat-model.md#live-mode) covers the gateway and the live service.

### Live mode's gateway

In live mode, a visitor asks the demo site a question and watches DeployDesk answer it as it runs.
The page never reaches DeployDesk itself. It calls `/live/` on its own origin, and the site's Worker
passes the request on to the **gateway**. The gateway is a small service with its own package,
`src/deploydesk_gateway/`, and its own image, from `gateway.Dockerfile`. The gateway and
DeployDesk share no code. The gateway calls the live service's `POST /query/stream` over HTTP, with
the live service's API key ([ADR-0069](adr/0069-a-gateway-checks-each-live-access-code-and-reserves-the-runs-cost.md)).

The Worker's script, [`worker.mjs`](../dev/demo-design/hosting/worker.mjs), runs first only for
`/live/*`, so a request for a file never runs it. It keeps the request's method, path, query and
body, and of its headers only `Content-Type`, `Accept` and `Origin`. It adds `X-Gateway-Secret`, and
`X-Visitor-Address` from Cloudflare's `CF-Connecting-IP`, so no request can name its own address. It
streams the gateway's reply back as it arrives. Without valid settings it refuses with
`gateway_not_set_up`, and when the gateway can't be reached, with `gateway_unavailable`.

| Route | What it answers |
| --- | --- |
| `GET /live/status` | Whether live mode is on |
| `POST /live/code` | Whether the gateway accepts an access code, and the allowance the code has left |
| `POST /live/run` | DeployDesk's lines for one question, unchanged, then one line of the gateway's own, `gateway_finished`, with the run's cost and the allowance left |

A run's checks come in this order. Each refusal is `{"reason": "<word>"}`, with no part of the
request:

1. the Worker's secret header: `forbidden`;
2. the switch: `switched_off`;
3. the request's origin: `origin_not_allowed`;
4. the visitor's address, which the Worker passes on: `visitor_address_missing`, or
   `too_many_attempts` while a block on it lasts;
5. a query string, which could hold a code: `code_in_address`;
6. the access code, read from the body: `request_too_large` or `code_not_accepted`;
7. the question's length and the other fields: `question_too_long` or `invalid_request`;
8. the code's rate of runs: `too_many_runs`;
9. the reservation, in one Firestore transaction: `allowance_used_up`, `monthly_limit_reached` or
   `reservation_failed`.

A failed read of Firestore refuses the request with `store_unavailable`. After the reservation, the
gateway calls the live service. If the live service answers with anything but 200, the run costs
nothing, and the visitor gets `live_service_unavailable`. However the run ends, the gateway settles
the reservation before its last line.

The gateway keeps the access codes' hashes, the switch and the blocks in memory. It reads one again
from Firestore only when a request needs it and its copy is older than `GATEWAY_REFRESH_SECONDS`. It
counts failed attempts and each code's runs in memory too, so it runs as one instance. Its settings
are in [the reference](reference.md).
[The worked live run](#worked-live-run-an-invoice-question-from-the-home-page) follows one question
through all of this.

The home page's own part of live mode is [`live.js`](../site/js/live.js). `home.js` fetches
`live.json` with the page's other data files, and loads `live.js` only on a host that the file
lists. `live.js` puts the switch between Recorded and Live above the loop, with Recorded chosen.
Choosing Live hides the recorded player and asks `GET /live/status`. When live mode is on, the
page shows the access code's form, which sends the code to `POST /live/code`. Any other reply, or
none within the page's wait, shows "Live mode switched off". A refused code's reason only chooses
one of the page's own messages, so no text from the gateway reaches the page. The page keeps an
accepted code in one variable, so a reload or a new tab asks for it again.

With a code accepted, the visitor chooses a predefined question or types one, and may switch
answer review on. A run reaches the page like this:

1. [`stream.js`](../site/js/stream.js) posts the code, the question and the switch to
   `POST /live/run`, and reads the reply's lines as they arrive. A refused run's reason, like a
   refused code's, only chooses one of the page's own messages.
2. `live.js` hands each event to the player in `home.js`. `run.js` turns the events into visits as
   they arrive, as it does for a recording.
3. The player lights each step and arrow through `loop.js`. Each step stays on screen for at least
   1.5 seconds divided by the chosen speed, so a step that arrives sooner waits its turn. While
   steps arrive, each step's panel is short: the step's name, what it does, and its time.
4. DeployDesk's last line brings the answer and the trace, and `panels.js` then fills in what each
   step found, as for a recording. The gateway's last line brings the run's cost and the allowance
   left. A run that stops says so, and keeps the steps that arrived.

Every value from a run goes into the page as text, through `text.js`. Nothing keeps the question or
the answer, and the address stays `/?mode=live`. Until the run ends, a link to a deep dive opens in
a new tab. After it, [`back-link.js`](../site/js/back-link.js) takes the deep dive's back link back
through the browser's history, so the browser shows the page it kept, with the run. A request for a
change ends at the ticket step, as in a recording, and its panel says that the ticket request was
kept nowhere.

You manage live mode with seven `make live-*` commands, which run on your own computer, not in the
gateway:

- **Six read and write Firestore directly**, with your Google sign-in. They create and revoke access
  codes, turn the switch, print the month's spending, and list and lift blocks. The gateway sees a
  change at its next read, within `GATEWAY_REFRESH_SECONDS`.
- **`make live-unblock ALL=1` also clears the counts of failed attempts.** Those counts live in the
  gateway's memory, which no command can reach. So the command saves the time it cleared them in
  Firestore. The gateway reads that time with the blocks, and drops its counts when the time
  changes.
- **`make live-ask` asks one question through `/live/run`**, as the page does, and prints each event
  as it arrives. Then it prints the seconds to the first event and to the stream's end.

[Manage live mode](running.md#manage-live-mode) shows their steps.

### The local live stack

`make live-serve` runs live mode on your own computer, and nothing in it costs money: it calls no
model, no Firestore and no Cloud Run. You look at a live-mode page there before you upload it, and
the browser checks start it to test live mode. `dev/demo-design/tools/live_serve.py` starts three
parts, each listening on `127.0.0.1` only:

- **The Worker's own script,** `worker.mjs`, under Wrangler, Cloudflare's tool that runs a Worker on
  a computer. It serves `site/` and passes `/live/` on to the gateway, as on the domain. With no
  Cloudflare in front of it, the visitor's address it passes on is `127.0.0.1`. The stack tells
  Wrangler to keep the origin that the browser sent. Otherwise Wrangler would give every request the
  origin of the domain in `wrangler.json`, and the gateway would refuse each code that a page sends.
- **The gateway,** in the stack's own process, with its store in memory, live mode switched on, and
  one test code with a $1.00 allowance. Its limits and prices are the values in `.env.example`,
  unless the environment sets them.
- **DeployDesk,** as its own program, from `offline/stand_in_service.py`. It serves DeployDesk's own
  app with the stand-in answer model and a stand-in answer-review model, which accepts every draft.
  When it starts, it makes its search index with the hash search model.

So a page, or `make live-ask`, takes the same path as on the domain, through the Worker, the
gateway and `POST /query/stream`. Only the models and the search model differ, and they exist only
in this stack. Each of the 10 predefined questions, listed in
`dev/live-mode/predefined-questions.json`, takes the arrows it took in the reference run.
The hash search model finds other chunks, so 5 of them lose the path "replaced chunk found", which
lights no arrow. A question that isn't one of the frozen 53 eval questions gets one fixed handoff.

```mermaid
---
title: The local live stack, started by make live-serve on 127.0.0.1
---
%%{init: {"flowchart": {"wrappingWidth": 320, "curve": "basis", "nodeSpacing": 50, "rankSpacing": 60}}}%%
flowchart TD
  accDescr: You open the page or run make live-ask. The request reaches the Worker's own script under Wrangler, which passes it on to the gateway with its secret and the visitor's address. The gateway checks the test code against its store in memory, and calls the stand-in service's streaming route with the service's API key. All three listen on 127.0.0.1 and call no model.

  you(["<b>You</b><br><i>[Person]</i><br>Open the page,<br>or run make live-ask."])

  worker["<b>Worker</b><br><i>[worker.mjs under Wrangler]</i><br>Serves site/,<br>passes /live/ on."]
  gateway["<b>Gateway</b><br><i>[Python, store in memory]</i><br>Checks the test code,<br>reserves and settles the cost."]
  desk["<b>DeployDesk</b><br><i>[offline/stand_in_service.py]</i><br>Stand-in answer and<br>answer-review models,<br>hash search model."]

  you -- "Pages and /live/<br><i>[HTTP]</i>" --> worker
  worker -- "/live/, with the secret<br>and the visitor's address" --> gateway
  gateway -- "POST /query/stream<br><i>[HTTP, API key]</i>" --> desk

  classDef person    fill:#256B3E,stroke:#6EE7B7,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class you person
  class worker,gateway,desk container
```

[Run live mode on your computer](running.md#run-live-mode-on-your-computer) shows how to start it,
open the page and stop it.

### Checking the live service

The live service is a private Cloud Run service, `deploydesk-live`, and only the gateway may call
it. Two checks show that it runs as decided without asking it a question, so neither calls a model:

- **`make live-image-check`, before the deploy,** runs `offline/live_image_check.py` on your
  computer. It builds DeployDesk's image and starts it with no network. Inside the container, it
  sends four requests:
  1. `/health` must say ready;
  2. a question without the API key is refused with 401;
  3. a question over the length limit is refused with 422;
  4. approving a ticket request is refused with 404, because the live service keeps none.
- **`make live-service-check`, after the deploy,** runs `offline/live_service_check.py`. It reads
  the service's description and access policy with `gcloud`, and changes nothing. It checks:
  - the revision that gets the traffic, and its settings;
  - the names of the three secrets, never their values;
  - at most one instance, and none while idle;
  - no Cloud SQL connection;
  - the service's own identity;
  - the startup probe on `/health`, so that Cloud Run's "Ready" means DeployDesk said it was ready.
    It must ask every second, wait a second for each reply, and try at most 240 times.

  Only the gateway's identity may call the service. Then the check sends two requests with a blank
  question. Cloud Run refuses the one with no identity token with 403. Your own identity passes
  Cloud Run's check, and DeployDesk refuses it with 401, for the missing API key.

Both checks read the live service's settings from one file, `dev/live-mode/service-env.yaml`. The
deploy command reads the same file, so the deploy and the checks can't disagree. The file holds no
secret. The service reads its two keys from Secret Manager.

```mermaid
---
title: The two checks on the live service, and the settings file they share
---
%%{init: {"flowchart": {"wrappingWidth": 320, "curve": "basis", "nodeSpacing": 50, "rankSpacing": 60}}}%%
flowchart TD
  accDescr: You run two checks. The image check starts DeployDesk's image on your computer with no network, and sends four requests inside the container. The service check reads the deployed live service from Cloud Run and sends it two requests. Both read the live service's settings from one file.

  you(["<b>You</b><br><i>[Person]</i><br>Run each check,<br>and the deploy."])

  imagecheck["<b>Image check</b><br><i>[offline/live_image_check.py]</i><br>Builds the image,<br>and starts it with no network."]
  servicecheck["<b>Service check</b><br><i>[offline/live_service_check.py]</i><br>Reads the deployed service,<br>and changes nothing."]

  image["<b>DeployDesk's image</b><br><i>[Docker, on your computer]</i><br>Answers four requests<br>inside its container."]
  settings[("<b>Live service's settings</b><br><i>[dev/live-mode/service-env.yaml]</i><br>No secret.")]
  live[["<b>Live service</b><br><i>[Cloud Run, deploydesk-live]</i><br>Only the gateway may call it."]]

  you -- "make live-image-check" --> imagecheck
  you -- "make live-service-check" --> servicecheck
  imagecheck -- "Four requests<br><i>[docker exec]</i>" --> image
  imagecheck -- "Reads" --> settings
  servicecheck -- "Reads" --> settings
  servicecheck -- "Description, access policy,<br>then two requests<br><i>[gcloud, HTTPS]</i>" --> live

  classDef person    fill:#256B3E,stroke:#6EE7B7,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  classDef datastore fill:#A16207,stroke:#FCD34D,stroke-width:2px,color:#ffffff
  classDef external  fill:#7C3AED,stroke:#DDD6FE,stroke-width:2px,color:#ffffff
  class you person
  class imagecheck,servicecheck,image container
  class settings datastore
  class live external
```

The diagram leaves out the deploy itself, and the gateway. The image check runs its four requests
with the same module, started inside the container with `--probe`.

### Worked request 1: a policy answer over HTTP

```mermaid
---
title: Policy question through the HTTP API
---
sequenceDiagram
  actor Agent as Support agent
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

  Agent->>Entry: API key and a refund-policy question
  Entry->>Entry: check the API key, count the request
  Entry->>gate: question and model client
  gate->>plan: an ordinary question, nothing to approve
  plan->>act_retrieve: no account look-up fits, nothing retrieved yet
  act_retrieve->>Retrieve: policy query and k
  Retrieve-->>act_retrieve: reranked chunks with ids
  act_retrieve->>observe: chunks stored
  observe->>plan: search done, no look-up used
  plan->>generate: search done, no record to read
  generate->>LLM: question and chunks, each in its own marked-off block
  LLM-->>generate: JSON answer citing chunk ids
  generate->>validate: the draft and the chunks it was given
  validate->>review: every citation matches a retrieved id
  Note over review: no REVIEWER_MODEL is set in this example
  review-->>Entry: AnswerRun(answered) without a review call
  Entry->>Obs: one JSON log line, text off by default
  Entry-->>Agent: answer and citations
```

- **Question:** “Can I get a refund after 40 days on a renewal?”
- **Evidence:** policy chunks only. No account id calls for a look-up.
- **Result:** a valid cited answer from the model. HTTP logs the internal trace, and returns the
  `Answer`.
- **Graph path:** `gate → plan → act_retrieve → observe → plan → generate → validate → review → END`.

### Worked request 2: account facts followed by policy search

```mermaid
---
title: Account look-up before a policy answer
---
sequenceDiagram
  actor Agent as Support agent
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
  participant Tools as tools.py and its records
  participant Retrieve as retrieve.py
  participant LLM as llm.py LLMClient

  Agent->>CLI: question naming a customer id
  CLI->>gate: question and model client
  gate->>plan: an ordinary question, nothing to approve
  plan->>act_tool: get_subscription fits and has not run
  act_tool->>Tools: get_subscription(cus_acme)
  Tools-->>act_tool: the record's facts, the plan is Growth
  act_tool->>observe: look-up result stored
  observe->>plan: 1 of 3 look-ups used
  plan->>act_retrieve: nothing retrieved yet, search with the plan name
  act_retrieve->>Retrieve: Growth-specific policy query
  Retrieve-->>act_retrieve: policy chunks with ids
  act_retrieve->>observe: chunks stored
  observe->>plan: search done, still 1 of 3 look-ups used
  plan->>generate: an account fact and policy text are both in
  generate->>LLM: prompt with chunks and look-up results
  LLM-->>generate: JSON answer citing chunk ids
  generate->>validate: the draft, the chunks and the record
  validate->>review: citations found, account facts match the record
  Note over review: no REVIEWER_MODEL is set in this example
  review-->>CLI: AnswerRun(answered) with both look-ups in the trace
  CLI-->>Agent: answer, citations, and trace
```

- **Question:** “Which feature of the current plan for cus_acme provides service-level agreement tracking?”
- **First look-up:** the subscription record says that the plan is Growth.
- **Second look-up:** the search includes that plan name.
- **Result:** the model gets both policy text and account facts. The check compares any plan the
  draft states, as in "on the Growth plan", with the record. The terminal program prints the
  answer and the trace.
- **Graph path:** `gate → plan → act_tool → observe → plan → act_retrieve → observe → plan → generate → validate → review → END`.
- **When the look-up fails:** a timeout records the failed attempt, and the look-up still counts.
  The question names no other id, so no look-up found a record, and the planner declines before
  any search. The reply's reason is "The look-up for cus_acme took too long."
  Its path is `gate → plan → act_tool → observe → plan → abstain → END`.

### Worked request 3: a search finds no evidence

This example shows what DeployDesk does when a search finds no policy chunks. The search goes
back to the planner, which declines before the answer model writes anything, and records why.
[ADR-0056](adr/0056-an-empty-search-declines-at-once.md) explains why DeployDesk writes no draft, and
[ADR-0059](adr/0059-plan-decides-how-a-question-ends.md) why the planner decides.

The example is a Python regression test,
`test_answer_graph_declines_when_injected_search_finds_no_chunks` in
[tests/test_answer.py](../tests/test_answer.py). A test double replaces the search, and always
returns an empty list of chunks. The test passes in a stand-in answer model, and checks that
nothing calls it.

```mermaid
---
title: A search that finds nothing ends in a decline
---
sequenceDiagram
  actor Developer
  participant Caller as Python test caller
  box transparent answer.py graph
    participant gate
    participant plan
    participant act_retrieve
    participant observe
    participant abstain
  end
  participant Retrieve as search test double

  Developer->>Caller: a question the documents do not cover
  Caller->>gate: question and model client
  gate->>plan: an ordinary question, nothing to approve
  plan->>act_retrieve: nothing retrieved yet
  act_retrieve->>Retrieve: policy query and k
  Retrieve-->>act_retrieve: an empty list of chunks
  act_retrieve->>observe: store the search with no chunks
  observe->>plan: 1 search counted
  plan->>abstain: the search found no chunks
  abstain-->>Caller: AnswerRun(abstained) with the reason empty_search
  Caller-->>Developer: a decline, and a trace you can read
```

- **Question:** “Does DeployDesk sign HIPAA business associate agreements?” No policy document
  covers it.
- **Evidence:** the search returns no chunks. `act_retrieve` stores the empty result, `observe`
  counts the search, and the planner sends the question to `abstain`.
- **Result:** a decline that points the question to a billing specialist. It has no citations,
  and it doesn't mention HIPAA. Its text is
  `I can't answer this question. The policy search found nothing for it. A billing specialist must answer it.`
- **What the trace records:** `final_decision` is `abstained`, the code name for a decline.
  `deficiency.kind` is `missing_evidence`, and `escalation_reason` is `empty_search`. The trace
  keeps the search, with no chunks.
- **Work done:** 1 search, and no model call. `act_observe_iterations` is 1, because the search
  counts.
- **Why the test matters:** it checks that an empty search costs no draft. Before ADR-0056, each
  search with no chunks still cost one, up to 3.
- **Graph path:** `gate → plan → act_retrieve → observe → plan → abstain → END`.

### Worked request 4: answer review rejects the draft twice

This is the two-review test, `test_hostile_review_revises_once_then_reaches_terminal_abstain`, in
[tests/test_answer_review.py](../tests/test_answer_review.py).
The Python caller passes one answer model client, a separate answer-review client that always
asks for a revision, and one fixed policy chunk. Answer review is normally off; this example
passes the answer-review client in directly.

```mermaid
---
title: Two rejected drafts end in a decline
---
sequenceDiagram
  actor Developer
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
  participant Retrieve as fixed policy search
  participant LLM as answer model client
  participant Reviewer as answer-review model client
  Note over review: reviewer.py checks the verdict fields and cited ids

  Developer->>Caller: a payment-deadline question
  Caller->>gate: question and two model clients
  gate->>plan: ordinary question
  plan->>act_retrieve: look for policy evidence
  act_retrieve->>Retrieve: policy query
  Retrieve-->>act_retrieve: one policy chunk
  act_retrieve->>observe: store the chunk
  observe->>plan: 1 search counted
  plan->>generate: draft from the chunk
  generate->>LLM: the draft prompt
  LLM-->>generate: first cited draft
  generate->>validate: check the format and citation ids
  validate->>review: checked draft
  review->>Reviewer: the draft and all the evidence
  Reviewer-->>review: revise, with a reason
  review->>generate: a revision is left, 1 by default
  generate->>LLM: evidence, first draft, and critique as data
  LLM-->>generate: second cited draft
  generate->>validate: check the revised draft
  validate->>review: checked revision
  review->>Reviewer: the revised draft and the evidence
  Reviewer-->>review: revise again
  review->>abstain: the second rejection's reason
  abstain-->>Caller: a decline, with both verdicts in the trace
  Caller-->>Developer: ask a billing specialist
```

- **Question:** “When is payment due?”
- **Evidence:** one fixed chunk says that payment is due in ten days.
- **Result:** the second rejection sends the checked revision to `abstain`. The caller gets a
  decline, and a trace with two reviews, two drafts and the answer-review model's reason. The
  decline's text doesn't repeat that reason.
- **Graph path:** `gate → plan → act_retrieve → observe → plan → generate → validate → review → generate → validate → review → abstain → END`.

### Worked live run: an invoice question from the home page

This example follows one question through live mode, from the visitor's page to DeployDesk and back.
Its question, times and costs come from a real run on 2026-12-19: run 3 in
[the record of the first live runs](../dev/reviews/2026-12-19-live-runs.md). `make live-ask` sent
that run to `/live/run`, as the page does. The page's part comes from its code.

The visitor has opened live mode and typed an access code. The gateway accepted it, and the page
shows the allowance left: $0.949214.

```mermaid
---
title: One live run, from the page and back to the player
---
sequenceDiagram
  accDescr: The home page posts the access code, the question and answer review off to its own origin. The site's Worker adds its secret and the visitor's address, and passes the request to the gateway. The gateway reserves 0.102 dollars in Firestore, then sends the question to the live service. The live service sends a line for each event, which the gateway and the Worker pass on to the page as it arrives. After the live service's last line, the gateway replaces the reservation with the run's cost, and sends its own last line.
  participant Page as Home page
  participant Worker as Site's Worker
  participant Gateway
  participant Store as Firestore
  participant Live as Live service
  participant Model as Answer model

  Page->>Worker: POST /live/run with code, question, answer review off
  Worker->>Gateway: the body, the Worker's secret, the visitor's address
  Gateway->>Store: reserve $0.102 from the code and the month
  Store-->>Gateway: reserved, the code has $0.847214 left
  Gateway->>Live: POST /query/stream with the API key
  Live-->>Gateway: a line for each event, as it happens
  Gateway-->>Worker: each line, unchanged
  Worker-->>Page: each line, as it arrives
  Live->>Model: the draft prompt, with the invoice and the chunks
  Model-->>Live: a draft
  Live-->>Gateway: run_finished, the answer that cites 1 chunk, the trace
  Gateway-->>Page: run_finished, through the Worker
  Gateway->>Store: replace $0.102 with the cost, $0.00895
  Store-->>Gateway: the code has $0.940264 left
  Gateway-->>Page: gateway_finished, through the Worker
```

- **Question:** “What is the payment status for invoice inv_acme_2026_07?” It is one of the 10
  predefined questions, and answer review is off.
- **Before the run:** the gateway makes [its nine checks](#live-modes-gateway) in order. The last
  one sets aside $0.102, the reservation. It covers every model call that the limits on one question
  allow. A call whose input is longer than the gateway expects can still cost more.
- **Inside DeployDesk:** a look-up comes first, then the policy search, as in
  [Worked request 2](#worked-request-2-account-facts-followed-by-policy-search). Here the record is an
  invoice, and it says `paid`. The answer cites 1 chunk, and doesn't hand off.
- **On the page:** `stream.js` reads the lines, and `live.js` hands each event to the player. In this
  run the first event came after 0.4 seconds, and the last line after 2.7. The player takes longer,
  because it keeps each step on screen for at least 1.5 seconds at normal speed. After the last step,
  it shows the answer, what each step found, the cost and the allowance left.
- **Cost:** each `step_finished` line gives its model calls' tokens, and the gateway multiplies them by
  the prices in its settings. This run cost $0.00895, so the rest of the $0.102 went back to the code
  and to the month.
- **If the visitor leaves early:** when the page closes during the run, the gateway stops reading. It
  can't know the whole cost then, so the full $0.102 stays spent. DeployDesk still finishes the run
  and logs it.
- **If many runs start at once:** each needs a reservation first. On the same day, 10 requests
  arrived together when the month's total had room for 2. Two ran, and the gateway refused the other
  8 with `monthly_limit_reached`.

## Ticket requests and approval

A request for a change, such as a refund, never runs on DeployDesk's own decision. When the gate
recognizes the wording, it saves the request as a ticket request. An AI tool connected through MCP
can save one too. Later, a billing specialist approves or rejects it, from the terminal or through
the HTTP API.

### Saving a ticket request and deciding on it

- **Saving:** the `gate` calls `create_pending()` on a `ProposalStore`. In one database
  transaction, it adds a waiting row and a `proposal_created` history event. The row holds the
  action, `ticket_create`, and its arguments: the original request text, and the customer id if
  the request names one. Its reason field always holds the same fixed sentence, never text from a
  model.
- **Saving through MCP:** the MCP server saves a ticket request the same way. Its history event
  also records that it came from MCP.
- **On the live service:** `TICKET_REQUEST_STORE=none` makes the web service use
  `RunOnlyProposalStore`. It checks the action, keeps nothing and opens no connection. The step
  events show the ticket request, and the reply says it isn't kept. The approval routes refuse every
  call with HTTP 404 and the reason `ticket_requests_not_kept`, before anything reads `DATABASE_URL`
  ([ADR-0068](adr/0068-the-live-service-searches-its-own-index-and-keeps-no-ticket-requests.md)).
- **Deciding:** HTTP uses `ProposalGovernanceStore` to approve, reject or read a ticket request.
  The terminal program uses it only to approve or reject; it can't read the history.
  `PostgresProposalStore` implements both, and owns the database transactions.
- **Approving:** in one database transaction, the store locks the row and records the approval.
  In the same transaction, it builds the ticket from the JSON template, marks the request
  executed, and adds the history event.
- **Repeating:** approving an executed ticket request again returns its finished state, and runs
  nothing. Rejecting a rejected one also changes nothing.
- **Refusals and errors:**
  - The store refuses to approve a rejected request or reject an executed one: HTTP 409, or exit
    status 1 in the terminal.
  - An unknown id gets HTTP 404, or exit status 1.
  - A handled database failure gets HTTP 503, or exit status 2.
- **History:** creating a ticket request records the action. An approval or a rejection records
  the name supplied for the billing specialist, and the result. Running the action records the
  ticket's creation, and its queue. No event holds the raw request text. The application has no
  code that changes or deletes an event, but the database itself doesn't block an edit.
- **What a crash does today:** the ticket function only fills in a local JSON template, and sends
  nothing anywhere. If the process crashes, the database undoes the whole approval, and the
  ticket request stays waiting. Approving it again is safe.
- **What a real ticket system would add:** it would create the ticket outside the database
  transaction. A crash after that, but before the database saves the result, would leave the
  request waiting. Approving it again would then create a second ticket. The ticket system would
  have to recognize a repeated request, for example by a request id. A row lock can't do that.
- **Setup comes first:** a separate setup command, `python3 -m src.governance`, creates the tables
  before any request. See [database setup](#database-setup-and-image-startup).

| Current state | Billing specialist's decision | Result |
| --- | --- | --- |
| `pending` | Approve | `executed`, with approval and execution events |
| `pending` | Reject | `rejected`, with a rejection event and no ticket |
| `executed` | Approve again | Returns the existing result |
| `rejected` | Reject again | Returns the existing result |
| Either final state | The opposite decision | Refused: HTTP 409, or exit status 1 in the terminal |

### Worked request 5: a ticket request and its approval

```mermaid
---
title: Save a ticket request, then approve it
---
sequenceDiagram
  actor Agent as Support agent
  actor Specialist as Billing specialist
  participant Entry as app.py routes + auth.py
  box transparent answer.py graph
    participant gate
  end
  participant Store as proposals.py
  participant Audit as audit.py + PostgreSQL
  participant Tools as tools.py + its records

  Agent->>Entry: /query, API key and "Please issue a refund for customer cus_acme"
  Entry->>gate: question with no model client
  gate->>Store: save a waiting ticket_create request
  Store->>Audit: add a proposal_created event
  Audit-->>Store: saved history row
  Store-->>gate: the ticket request's id
  gate-->>Entry: AnswerRun with needs_escalation and the id
  Entry-->>Agent: a handoff and the ticket request's id
  Specialist->>Entry: approve route, API key, the id and their name
  Entry->>Store: lock the waiting row, then approve it
  Store->>Audit: add proposal_approved inside the transaction
  Store->>Tools: ticket_create(the saved arguments)
  Tools-->>Store: the ticket from the template
  Store->>Audit: mark it executed and add a proposal_executed event
  Store-->>Entry: the executed ticket request
  Entry-->>Specialist: the executed ticket request
```

- **Question:** “Please issue a refund for customer cus_acme.”
- **First response:** the id of a waiting `ticket_create` request, and a handoff. No model call.
  The HTTP route checks the gate's wording before it builds a model client, so it builds none.
- **Later request:** a billing specialist approves the id. The store records the decision and the
  ticket.
- **What actually changes:** the ticket request's status and its history rows. Approval issues no
  real refund.
- **Other outcome:** a rejection records the decision without running the ticket function.
- **Graph path for the initial request:** `gate → END`.

## Running evaluations

An evaluation runs every question in a question set through DeployDesk, and code scores each answer
against its answer key. A question set is a JSONL file in `evals/datasets/`. Each question's answer
key says which documents the answer needs, whether it needs a handoff, and which look-ups it needs.
These commands run on their own, never inside a support request.

By default, `python3 -m src.eval` and `make eval-live` score the frozen 53 eval questions in
`evals/datasets/golden_53.jsonl`.
That question set never changes. A report compares a new run only with an earlier report of the
same kind, paid or free. That report's rows must name the same question set SHA-256 and data
version.
[ADR-0049](adr/0049-measure-on-the-frozen-53-against-a-reference-run.md) says why the report needs
the same question set, and [ADR-0053](adr/0053-grow-the-corpus-without-a-new-reference-run.md)
why it needs the same data version.

### How an evaluation run works

```mermaid
---
title: One evaluation run
---
%%{init: {"flowchart": {"wrappingWidth": 320, "curve": "basis", "nodeSpacing": 70, "rankSpacing": 70}}}%%
flowchart TB
  accDescr: A developer runs the evaluation command. It prepares the index, measures search, answers every question with each selected runner, and scores each answer against its answer key. With the report option, it saves per-question results first, then a report that compares them with the latest earlier run of the same question set file and data version.
  developer(["<b>Developer</b><br><i>[Person]</i>"])
  dataset[("<b>Question set</b><br>evals/datasets/")]
  prep["<b>1. Prepare the index</b><br>Reload it, or check<br>its load record"]
  rank["<b>2. Measure search</b><br>Where each wanted<br>chunk ranks"]
  answer["<b>3. Answer each question</b><br>Once for each<br>selected runner"]
  provider[["<b>Model provider</b><br>product_live only"]]
  score["<b>4. Score each answer</b><br>Against its answer key"]
  results[("<b>5. Per-question JSONL</b><br>evals/results/")]
  report[("<b>6. Markdown report</b><br>evals/reports/")]
  earlier[("<b>Earlier run's JSONL</b><br>Same question set file<br>and data version")]
  developer -- "python3 -m src.eval" --> prep
  prep --> rank
  rank --> answer
  answer --> score
  dataset -- "wanted chunks" --> rank
  dataset -- "questions" --> answer
  dataset -- "answer keys" --> score
  answer -. "paid runs" .-> provider
  score -- "with --report" --> results
  results --> report
  earlier -- "compared with" --> report
  classDef person fill:#256B3E,stroke:#6EE7B7,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  classDef datastore fill:#A16207,stroke:#FCD34D,stroke-width:2px,color:#ffffff
  classDef external fill:#7C3AED,stroke:#DDD6FE,stroke-width:2px,color:#ffffff
  class developer person
  class prep,rank,answer,score container
  class dataset,results,report,earlier datastore
  class provider external
```

1. **Prepare the index:** by default, evaluation refreshes the selected index from the policy
   documents. With `--use-loaded-index`, it keeps the index already loaded, after checking its load
   record. The record's search store, search model and mode must match today's settings. A load
   record written before the data version existed holds none. So the run records `""` until a
   person loads the index again.
2. **Measure search:** for each question, it records where each wanted chunk ranks among the
   candidates. That includes chunks ranked too low for the answer model to see.
3. **Answer each question:** each selected runner answers every question. `offline/eval.py`
   imports the answering code; it doesn't call the deployed HTTP API. It keeps any ticket request
   in memory, so it needs no database. The table below compares the three runners.
4. **Score each answer:** five code checks, listed below, compare each answer with its answer key.
   The command prints one table, with a row per runner. Each row gives the pass rate, each check's
   pass rate, the handoff precision and recall, the hallucination rate, the total cost and the
   median time.
5. **Save the answers:** with `--report`, the command writes the per-question JSONL file first, so a
   failed report can't lose paid answers. Each record keeps the question, the answer and its
   citations. It also keeps the exact retrieved text, the look-up trace, the check result, the
   handoff reason and the token counts. Four more fields describe the run's start. `prompt_version`
   is a 12-character hash of DeployDesk's prompt files. These are the four files that instruct the
   answer model and the answer-review model. Records with different values used different prompt
   text. `worktree_state` says whether the files matched the Git commit. Run reports in
   `evals/reports/` don't count, because DeployDesk never reads them. `dataset_sha256` is the
   SHA-256 of the question set file, a fingerprint of its bytes. Records with different values came
   from files with different bytes, so their answer keys may differ. `data_version` is the data
   version, which the run records only when the index's load record names the same one. In files
   saved before a field existed, `prompt_version`, `data_version` and `dataset_sha256` read as
   `""`, and `worktree_state` as unknown.
6. **Write the report:** a later report uses the earlier paired results to count rank movement and
   changed cases, and compares pass rates with the same earlier report. The paired results are the
   JSONL file in the results folder that has that report's name. The command takes the latest
   earlier report of the same kind, paid or free, whose paired rows all hold this run's
   `dataset_sha256` and `data_version`. With none, the report says so and compares nothing. A run
   whose rows hold `""`, or more than one data version, compares with nothing. The report also lists the
   run details: the question set, the search settings, the Git commit, the working-tree state and
   the time.

The five code checks, by their names in the printed table:

- **retrieval:** search found the wanted chunks.
- **grounded:** the answer cites only documents that search found. An answer that isn't a handoff
  cites at least one.
- **citations:** an answer that isn't a handoff cites every document its answer key needs.
- **tools:** the look-ups match the answer key's.
- **esc accuracy:** the handoff decision matches the answer key's.

An answer passes only when all five pass. An answer that misses a needed handoff, or fails the
grounded check, also counts as hallucinated.

| Runner | How it gets an answer | What the result tells us |
| --- | --- | --- |
| `product_mock` | Same graph with the stand-in answer model | Whether search, tools, traces and the code checks still work |
| `baseline_extract` | Extracts text directly from retrieved chunks | What the simpler approach achieves without the graph or a model |
| `product_live` | Same graph with the configured paid model | How that model did on this saved run |

- **Free by default:** without `--runner`, a run uses `product_mock` and `baseline_extract`. Only
  `product_live` calls the model provider.
- **Paid runs:** a person selects `product_live` and supplies the prices. It needs the bge-small
  search model. `make eval-live` selects it, with Chroma. `make check` never runs a paid run.
- **What a run proves:** a passing stand-in run doesn't show that a real model writes correct
  answers. An evaluation calls Python directly, so it doesn't test cloud access or network delay.
- **A paid run that fails partway:** the command writes no report, and exits with status 1. The
  command loses the failed question and its token counts. With `--report`, it saves the finished answers
  to the file named by `--results-json`, or else to a dated file in `evals/results/` whose name
  contains `incomplete`. Without `--report`, it saves nothing.

### Worked evaluation: score the already loaded index

```mermaid
---
title: Score an index and keep the evidence
---
sequenceDiagram
  actor Developer
  participant Eval as offline/eval.py
  participant Store as selected index and load record
  participant Agent as answer.py in the eval process
  participant Model as configured paid provider
  participant Files as results and reports
  Note over Eval,Files: schema.py defines saved records<br/>tools.py matches saved look-ups with account records
  Developer->>Eval: select product_live and use-loaded-index
  Eval->>Store: check embedding settings against the saved load
  Store-->>Eval: matching load details
  Note over Eval: data_version.py hashes today's data files<br/>and keeps the version only if the load names it
  Eval->>Agent: run one question from the question set
  Agent->>Store: retrieve policy evidence
  Agent->>Model: draft from gathered evidence
  Model-->>Agent: response and token counts
  Agent-->>Eval: AnswerRun with the trace
  Note over Eval: offline/eval.py has measured each wanted chunk's rank<br/>and now scores the answer against its answer key
  Eval->>Files: write per-case JSONL
  Eval->>Files: write the Markdown summary
```

- **Starting point:** an engineer has loaded the index whose ranking they want to measure.
- **Chosen path:** a paid evaluation with `--use-loaded-index`. This differs on purpose from the
  default path, which reloads the index.
- **One case shown:** a policy question that needs one model draft. The runner repeats this for
  every question in the set. Graph retries can add calls within one question.
- **Data version:** each saved row holds the load's data version only when today's files give the
  same one. An index loaded before the data version existed gives `""`, so load it again first.
- **What it saves:** the per-question JSONL file first, then the report. A later run may compare
  with this report, under the rule in step 6 above.
- **How to run it:**
  [evaluation options](running.md#test-option-4--quality-scores-with-a-real-model) and
  [comparisons of a loaded index](reference.md#using-one-line-chunk-summaries).

### Comparing ranks after adding policies

Adding policies changes the data version. The rank check compares across that change so a person
can see whether a wanted chunk left the answer window.

```mermaid
---
title: Compare search ranks from two saved runs
---
%%{init: {"sequence": {"width": 250, "noteMargin": 20}}}%%
sequenceDiagram
  actor Developer
  participant RankCheck as offline/corpus_rank_check.py
  participant Files as Saved run files
  Developer->>RankCheck: choose the before and after runs
  RankCheck->>Files: read each pair of results and report files
  Note over RankCheck: Match question set hashes<br/>and search settings<br/>Compare ranks with<br/>offline/eval_rank_report.py
  RankCheck->>Files: write the Markdown and JSON comparison
  RankCheck-->>Developer: count losses and questions with new chunks
```

The rank check reads saved files, so it needs no search index or language model.
It records paths relative to the checkout. For files outside the checkout, it records only
their file names.
[The rank check steps](running.md#test-option-15--check-search-ranks-after-adding-policies) show
how to produce the inputs and review the comparison.

### Comparing the two search indexes

The prompt loop's Docker path searches Chroma, and the deployed service searches PostgreSQL.
The parity check uses containers from one image to load PostgreSQL and search both indexes.
It checks whether the image's Chroma index and the local PostgreSQL index return the same
candidates in the same order.

```mermaid
---
title: Compare candidates from Docker and PostgreSQL
---
%%{init: {"sequence": {"width": 225, "noteMargin": 20}}}%%
sequenceDiagram
  participant Chroma as Chroma container
  participant Check as offline/index_parity.py
  participant Pgvector as pgvector containers
  participant DB as Local PostgreSQL
  Note over Chroma,DB: make index-parity builds one image and starts the database
  Check->>Pgvector: Start the load container
  Pgvector->>DB: Write chunks and the load record
  Pgvector-->>Check: Report that the load finished
  Check->>Chroma: Send questions on standard input
  Chroma-->>Check: Return the load record and ordered chunk ids
  Check->>Pgvector: Send the same questions to the search container
  Pgvector->>DB: Read the load record and find candidates
  Pgvector-->>Check: Return the load record and ordered chunk ids
  Note over Check: Compare load records and ordered chunk ids
```

Both searches use the full candidate pool that the eval uses for wanted chunk ranks. The check
requires the same load name, summary file SHA-256, search model and data version before it
compares the pools. An empty data version stops the check.
The Chroma container searches with its network turned off. The pgvector containers connect to the
database over the Compose network. Neither side calls a language model.
[The parity check steps](running.md#test-option-16--compare-search-in-docker-and-postgresql) show
how to run it and read the exit code.

## Improving the prompt files

The answer model follows DeployDesk's prompt files: the written instructions in
`src/deploydesk/prompts/`. One wrong sentence there can make many answers fail in the same way.
The **prompt loop** finds such failures in saved answers, and asks a language model for a fix. It
measures the fix, then a person decides whether to keep it. The loop may change only the four
prompt files.

A **prompt edit** is one exact change to one prompt file: the old text, the new text, and the
**target questions** it should fix. Two language models besides the answer model do the loop's
model work:

- the **judge model** grades saved answers, and finds the failures;
- the **proposer model** suggests prompt edits for those failures.

A person decides at three points, on review pages in a browser:

1. whether each failure is real;
2. whether each prompt edit is right;
3. whether to keep a prompt edit after its retest.

No prompt edit reaches a prompt file without the second decision. None stays there without the
third. [The prompt loop guide](prompt-loop.md) holds the steps.
[ADR-0043](adr/0043-park-coding-agent-loop-and-improve-prompts.md) explains why the loop edits
only prompt files.

Where the loop runs:

- **Its own package:** `prompt_loop/`, run as `make loop-*` commands on a developer's machine. The
  image copies only `pyproject.toml`, `src/` and `data/`, so the deployed service doesn't
  contain the loop.
- **One direction of imports:** the loop reuses DeployDesk's settings, model clients, saved-answer
  records, code checks and grading code. DeployDesk never imports the loop.
  `tests/test_agentic_flow_has_no_loop_imports.py` fails if it does.
- **Its own model calls:** the loop's paid steps call the model provider directly. The service
  never calls the judge model or the proposer model.

### One pass of the prompt loop

```mermaid
---
title: One pass of the prompt loop
---
%%{init: {"flowchart": {"wrappingWidth": 320, "curve": "basis", "nodeSpacing": 50, "rankSpacing": 60}}}%%
flowchart TB
  accDescr: One pass runs nine steps in order. The loop sends questions to the web service and reads the answers from its log lines. The judge model grades them, and the loop groups the failures. On page 1, a person marks each failure real or not. The loop draws 6 held-out questions. The proposer model suggests prompt edits, and code checks each one. On page 2, a person approves or rejects each prompt edit. A retest measures one approved prompt edit, and applies it to a prompt file. On page 3, a person keeps it or puts the old text back.
  start["<b>Before and between steps</b><br>prompt_loop/check.py and<br>prompt_loop/settings.py check settings.<br>prompt_loop/next_step.py names<br>the next step."]
  collect["<b>1. Collect answers</b><br>prompt_loop/send.py sends questions.<br>prompt_loop/read_logs.py reads<br>the answers. Or prompt_loop/answer.py<br>asks the answer model directly."]
  service["<b>Web service</b><br><i>[Docker or Cloud Run]</i><br>Answers each question,<br>and logs the answer"]
  grade["<b>2. Grade the answers</b><br>prompt_loop/judge.py, with the judge<br>model, through offline/judge.py<br>and offline/cited_chunks.py"]
  group["<b>3. Group the failures</b><br>prompt_loop/group.py, by kind and<br>by the category that<br>offline/categories.py reads"]
  page1["<b>4. Page 1: is each failure real?</b><br>prompt_loop/review.py, served by<br>prompt_loop/review_server.py"]
  draw["<b>5. Draw 6 held-out questions</b><br>prompt_loop/split.py"]
  propose["<b>6. Ask for prompt edits</b><br>prompt_loop/propose.py,<br>with the proposer model.<br>prompt_loop/edit_checks.py<br>checks each one."]
  page2["<b>7. Page 2: is each prompt edit right?</b><br>prompt_loop/review.py"]
  retest["<b>8. Retest one prompt edit</b><br>prompt_loop/retest.py, with the<br>answer model and the judge model"]
  page3["<b>9. Page 3: keep it or reject it?</b><br>prompt_loop/result.py"]
  prompts[("<b>DeployDesk's prompt files</b><br>src/deploydesk/prompts/")]
  start --> collect
  collect -- "Sends questions;<br>reads log lines" --> service
  collect --> grade
  grade --> group
  group --> page1
  page1 --> draw
  draw --> propose
  propose --> page2
  page2 --> retest
  retest --> page3
  retest -- "Applies the prompt edit" --> prompts
  page3 -- "Keeps it, or puts<br>the old text back" --> prompts
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  classDef focus fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef datastore fill:#A16207,stroke:#FCD34D,stroke-width:2px,color:#ffffff
  class start,collect,service,grade,group,draw,propose,retest container
  class page1,page2,page3 focus
  class prompts datastore
```

The three darker boxes are the review pages, where a person decides. Each step's box names the
files that run it.

1. **Collect answers.** `send.py` sends a question set to the service over HTTP, as a support
   agent would. It saves a receipt with each request id. `read_logs.py` then reads the service's
   request log lines into saved answers, from Docker or from Cloud Logging. A receipt gives each
   answer its question id. A question that someone typed in by hand takes its request id as its
   name instead.
   `answer.py` can instead ask the answer model directly, through DeployDesk's answering code.
2. **Grade the answers.** The loop's questions have no answer key, so the code checks can't score
   them. `judge.py` sends each saved answer to the judge model, through the grading code in
   `offline/judge.py`. It refuses to start when the judge model is the answer model. The judge
   model reads each answer beside its saved chunks and look-up results. `offline/cited_chunks.py`
   gives the judge model the chunk text. For each answer, the judge model decides three things.
   Should a person have handled the question? Do the chunks support the answer? Do the look-up
   results support the answer? Code compares the first decision with DeployDesk's own handoff
   decision. A difference is a missed or an unneeded handoff.
3. **Group the failures.** `group.py` skips answers from older prompt files or another answer
   model. It also skips answers with another data version or none. A failed answer that code handed off, not the answer model, becomes a flag, such as a
   reply cut off twice. The loop leaves flags to a person, never to a prompt edit. The rest go
   into groups by kind of failure and by topic. The topic is the question's category in
   `evals/datasets/question_categories_v1.jsonl`, which `offline/categories.py` reads. A question
   missing from that file has no topic.
4. **Page 1.** A person marks each failure real or not. Only real failures reach the proposer
   model. The person sees only the answers the judge model failed. So page 1 counts false alarms,
   but it can't catch a failure that the judge model missed.
5. **Draw the held-out questions.** `split.py` draws 6 questions whose every answer the judge
   model passed, with a seed that the person gives. The **held-out questions** stay hidden from
   the proposer model. So a retest can show whether a prompt edit breaks questions it never saw.
   [ADR-0050](adr/0050-draw-held-out-questions-from-each-pass.md) says why the draw comes after
   page 1.
6. **Ask for prompt edits.** `propose.py` asks the proposer model once for each group with a real
   failure. It makes one repair call for a reply it can't read, or one cut off. The proposer
   model sees labels such as `q1`, never the question ids.
   `edit_checks.py` checks every prompt edit before anyone sees it, and records it as `suggested`
   or `refused`.
7. **Page 2.** A person approves or rejects each prompt edit that passed the checks.
8. **Retest.** `retest.py` measures one approved prompt edit, as
   [Inside a retest](#inside-a-retest) explains.
9. **Page 3.** A person accepts the prompt edit, rejects it, or keeps it for a later run. Reject
   and keep put the old text back. Page 3 opens only when every retest file matches its saved
   hash. If one doesn't, `make loop-result REJECT=1` rejects the prompt edit instead.

Between steps, `check.py` lists the settings that each paid step needs, and `settings.py` reads
the proposer model's settings. `next_step.py` reads the saved files and the history file, and
prints the next command.

Where the loop keeps its state:

| What | Where | Git | Written by |
| --- | --- | --- | --- |
| Receipts, saved answers, verdicts, groups, and the proposer model's replies | `evals/results/loop/` | ignored | steps 1, 2, 3 and 6 |
| One folder per retest: its answers, verdicts, `make check` output and `summary.json` | `evals/results/loop/retests/` | ignored | step 8 |
| The history file: one row for each step of a change, each choice on a review page, and each deploy | `prompt_loop/data/history.jsonl` | tracked | steps 4 to 9, and the history commands |
| DeployDesk's prompt files, and the prompt snapshots that a test compares | `src/deploydesk/prompts/`, `tests/prompt_snapshots.jsonl` | tracked | steps 8 and 9, and the history commands |

The files a step reads must not change under it:

- Each verdict, each groups file and each held-out draw records the SHA-256 of the answers file it
  came from. A SHA-256 is a fingerprint of a file's bytes.
- The retest checks that fingerprint before it reads its questions, and refuses if the bytes
  changed.

### The review pages and the history file

A person decides on browser pages, never by editing a data file. Code that checks each choice is
the only way a choice reaches the history file.

- **The pages:** `review.py` serves pages 1 and 2, and `result.py` serves page 3. Both run on
  `review_server.py`, a server on `127.0.0.1` that only the person's own machine can reach. Every
  address holds a new random token. [ADR-0047](adr/0047-review-on-a-local-page-and-save-choices-in-the-history.md)
  says why.
- **What a page shows:** page 1 shows each failure beside its saved evidence: the question, the
  answer, the chunks, the look-up results and the judge model's reason. Pages 2 and 3 show each
  prompt edit's old and new text, beside the answers behind it.
- **Page 3's choices** follow the retest's verdict. After a failed `make check`, it offers only
  reject. After a failed rule, or with no verdict, a person may still accept. They must then
  confirm a warning and write a reason.
  [ADR-0051](adr/0051-the-person-decides-on-page-3-against-the-verdict.md) says why.
- **The history file:** `history.py` owns it, and only adds rows. Each row holds the SHA-256 of
  the file's bytes before it. So a changed or deleted row fails the check at the next row.
- **Replay:** rebuilding the four prompt files from the rows must give back each file, byte for
  byte. `make check` runs this check. So a prompt file changed without a row fails the gate.
- **Hand edits, reverts and deploys:** `make loop-record-edit` records a person's own change to a
  prompt file. `make loop-revert` undoes an accepted change. `make loop-deployed` records a
  deploy's commit and Cloud Run revision.
- **Limit:** the last row has no next row, so the fingerprint check can't catch a change to it.
  Replay catches that change only when the row set prompt text.

### Inside a retest

A prompt edit can fix its target questions and still break the answers to others. So
`make loop-retest` answers three groups of questions, without the prompt edit and then with it.
Then it compares the two sides.

```mermaid
---
title: Inside a retest
---
%%{init: {"flowchart": {"wrappingWidth": 320, "curve": "basis", "nodeSpacing": 50, "rankSpacing": 70}}}%%
flowchart TB
  accDescr: The retest first checks the tree and the prompt edit. It answers the questions without the prompt edit, applies it, and runs the repository's checks. If a check fails, the verdict is failed and page 3 offers only reject. Otherwise it answers the same questions with the prompt edit. The judge model grades the target and held-out questions. Code checks score the frozen 53 eval questions. The three rules then give the verdict for page 3.
  start["<b>1. Check before any model call</b><br>A clean commit holds the approved<br>prompt edit. prompt_loop/edit_checks.py<br>passes it again."]
  before["<b>2. Answer without the prompt edit</b><br>Each target and held-out question<br>3 times. Each frozen 53 eval<br>question once, or a saved run reused."]
  apply["<b>3. Apply the prompt edit</b><br>prompt_loop/history.py adds<br>an applied row"]
  gate["<b>4. Run the repository's checks</b><br>The prompt snapshots, then make check"]
  after["<b>5. Answer with the prompt edit</b><br>The same questions, the same counts"]
  target["<b>Target questions</b><br>The judge model grades them.<br>Catches: is the failure fixed?"]
  heldout["<b>6 held-out questions</b><br>The judge model grades them.<br>Catches: an unsupported statement<br>or a wrong handoff, on questions<br>the proposer model never saw"]
  frozen["<b>Frozen 53 eval questions</b><br>Code checks score them, with no model.<br>Catches: a changed handoff,<br>citation or look-up.<br>One retry for a new failure."]
  rules["<b>6. The three rules</b><br>prompt_loop/retest.py adds a<br>retested row with the verdict"]
  stopped["<b>Verdict: failed</b><br>Nothing more is answered"]
  page3["<b>Page 3</b><br>A person decides"]
  start --> before
  before --> apply
  apply --> gate
  gate -- "Both pass" --> after
  gate -- "One fails" --> stopped
  after --> target
  after --> heldout
  after --> frozen
  target --> rules
  heldout --> rules
  frozen --> rules
  rules --> page3
  stopped -- "Reject only" --> page3
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  classDef focus fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  class start,before,apply,gate,after,target,heldout,frozen,rules,stopped container
  class page3 focus
```

Each group catches a different mistake:

- **The target questions** show whether the prompt edit fixes its failures. Each gets 3 answers
  on each side, and the judge model grades them.
- **The 6 held-out questions** show whether it breaks questions that the proposer model never saw.
  The judge model grades their 3 answers on each side. It reads what each answer says. So it can
  catch a statement that the chunks don't support, or a wrong handoff.
- **The frozen 53 eval questions** show whether the prompt edit changed what DeployDesk does. Five
  code checks score each answer against its answer key, with no model. They can catch a changed
  handoff, citation or look-up that the judge model misses.

The third group matters because one model has been both the judge model and the proposer model.
A mistake in its own prompt edit could pass its own grading.
[Why two groups besides the target questions](prompt-loop.md#why-two-groups-besides-the-target-questions)
explains this in full.

- **The rules:** the verdict is "passed" only if all three hold. The prompt edit fixes more than
  half the target questions. No held-out question starts failing. No frozen 53 eval question fails
  twice. [How the retest decides](prompt-loop.md#how-the-retest-decides) says when there is no
  verdict.
- **The checks with the prompt edit applied:** if the prompt snapshots or `make check` fail, the
  verdict is "failed". The loop may change only prompt files, so it can't make that prompt edit
  pass.
- **A saved run reused:** without the prompt edit, the retest reuses a saved run of the frozen 53
  eval questions when one qualifies. It must come from a clean checkout, with today's prompt
  files, data version, answer model and answer keys. A run that recorded `""` never qualifies.
  [ADR-0049](adr/0049-measure-on-the-frozen-53-against-a-reference-run.md) says why.
  [ADR-0053](adr/0053-grow-the-corpus-without-a-new-reference-run.md) says why the retest needs
  the data version.
- **Where it answers:** the retest runs DeployDesk's answering code in its own process, as an
  evaluation does. It never calls the deployed service.
- **What it records:** an `applied` row, then a `retested` row with the counts, the cost and the
  commit it started from. The retest folder holds the rest.
- **If it stops:** after an error or Ctrl+C with the prompt edit applied, it restores the prompt
  file and the snapshots, and adds a `deferred` row.

### Worked pass: the proof run

On 2026-11-07, a person ran one pass with DeployDesk in Docker. They used only
[the prompt loop guide](prompt-loop.md) and the pages it links to. [The proof run's report](../evals/reports/2026-11-07-prompt-loop-proof-run.md)
records each step, its cost and its files.

```mermaid
---
title: The proof run's pass
---
sequenceDiagram
  accDescr: The loop sends the 18 questions to DeployDesk in Docker and reads 18 answers from its log lines. The judge model fails one, fresh_14. The person marks it real on page 1, and the loop draws 6 held-out questions. The proposer model suggests change-0002, which the person approves on page 2. The retest finds that change-0002 fixes fresh_14 but breaks held-out fresh_07. The verdict is failed, and the person rejects it on page 3.
  actor Person as The person
  participant Cmds as make loop commands
  participant Desk as DeployDesk and its answer model
  participant LoopJudge as Judge model
  participant Proposer as Proposer model
  participant History as History file
  Cmds->>Desk: make loop-send: the 18 questions, over HTTP
  Desk-->>Cmds: make loop-read-logs: 18 answers from the log lines
  Cmds->>LoopJudge: make loop-judge: grade each answer
  LoopJudge-->>Cmds: 17 passed. fresh_14 failed: an unneeded handoff
  Person->>History: Page 1: the failure is real
  Cmds->>History: make loop-split SEED=47: 6 held-out questions
  Cmds->>Proposer: make loop-propose: the failure and answer_draft.txt
  Proposer-->>Cmds: change-0002: two sentences for answer_draft.txt
  Cmds->>History: change-0002, as a suggested row
  Person->>History: Page 2: approve change-0002
  Cmds->>Desk: make loop-retest: answer without and with change-0002
  Desk-->>Cmds: 3 answers for each target and held-out question, each side
  Cmds->>LoopJudge: grade the target and held-out answers
  LoopJudge-->>Cmds: fresh_14 fixed. fresh_07 started failing
  Cmds->>History: a retested row. Verdict: failed, rule 2
  Person->>History: Page 3: reject. answer_draft.txt gets its old text back
```

- **Starting point:** DeployDesk ran in Docker, with request logging on and answer review off. The
  answer model was `claude-sonnet-5-5`. The judge model and the proposer model were both
  `claude-opus-5-5`.
- **The failure:** the judge model passed 17 of the 18 answers. It failed the answer to
  `fresh_14` as an unneeded handoff. The current policy answered that question, but DeployDesk
  handed it off.
- **The retest:** `change-0002` added two sentences to `answer_draft.txt`. It fixed `fresh_14`,
  from 1 pass of 3 to 3 of 3. But held-out `fresh_07` went from 3 passes of 3 to none. DeployDesk
  answered it, where it should have handed it off. Without the prompt edit, the retest reused a
  saved run of the frozen 53 eval questions. With it, none of them started failing.
- **Outcome:** rule 2 failed, so the verdict was "failed". The person rejected `change-0002`, and
  page 3 put the old text back. The pass cost $3.97 in model calls.

The person then sent the same 18 questions to Cloud Run. `make loop-read-logs SOURCE=cloudrun`
read 19 answers back from Cloud Logging. The 19th was a question the person had typed in while
checking the service, and it joined the pass under its request id.

## Preparing data and starting the service

This section opens the preparation command group and the service startup from Level 2. Loading
the documents happens before any question. A request searches the prepared index, and never
rebuilds it.

### Policy documents become a search index

- **Inputs:** the made-up documents in `data/corpus/`, and optional checked summary lines from
  `data/chunk-summaries.jsonl`. A replaced document names its replacement in a hidden field, such
  as `<!-- replaced_by: refunds-policy.md -->` in the archived 2024 refund policy.
- **Loader:** `ingest.py` reads the documents and removes the hidden field. It splits each document
  at blank lines, and packs whole paragraphs into chunks of up to 140 words. A longer paragraph
  stays whole. The loader then checks any summary file, turns the search text into numbers,
  writes the selected store and records the finished load.
- **Replacement chains:** if one document replaces another that was itself replaced, each chunk
  points to the last, current document. A replacement that doesn't exist, or a loop, stops the
  load.
- **Search models:** the hash search model needs no download. The bge-small search model runs
  through FastEmbed, from a cached ONNX file. Loading may download it, but a request needs the
  cached copy.
- **Two stores:** the loader writes Chroma or PostgreSQL. Both offer the search types in
  `retrieval/store.py`, so changing the store doesn't create another way of answering.
- **Replacement fields:** every chunk keeps `status` and `replaced_by`. Every PostgreSQL load
  drops and recreates the search table with those two columns. It must, because PostgreSQL fixes a
  vector column's size when it creates the table, and the two search models make vectors of
  different sizes.
- **Load record:** the load saves the mode, model, time, optional summary file and its hash beside
  the Chroma index or in the PostgreSQL one-row load table. Beside Chroma, it is the file
  `deploydesk-load.json`; in PostgreSQL, the table `deploydesk_corpus_chunks_load_record`.
- **Data version in the load record:** the load also saves the data version of the files it
  loaded, but only when it is the load that its search model adopts. With the bge-small search
  model, that load uses the adopted summary file; with the hash search model, it uses none. Any
  other load saves `""`, as does a load whose documents aren't in a folder named `corpus`. A
  PostgreSQL table made before the field existed reads as `""`. The next load adds the column.
- **Matching settings:** a new search model needs a new index, and the same setting at request
  time. With PostgreSQL and the bge-small search model, the readiness check also requires the
  current hash of the adopted summary file. Chroma files are not shared between machines.

### How a request ranks those chunks

- **Find candidates:** turn the question into numbers, and ask the selected store for more
  candidates than the answer window needs.
- **Combine two rankings:** rank the candidates by the search model's score, and by shared words,
  giving more weight to words that few candidates contain. The search model's score reflects
  meaning with the bge-small model, and shared words with the hash model. Then add
  1 ÷ (60 + position) from each ranking, a method called reciprocal rank fusion. Search never adds
  the raw scores together.
- **Prefer current policy:** check whether a replaced chunk and a chunk from its replacement
  are both among the candidates. If so, move the replaced chunk after all the other candidates.
  Several moved chunks keep their order among themselves. Every candidate keeps its position
  from before this move as `base_rank`. Search doesn't move a replaced chunk whose replacement
  isn't among the candidates.
- **Return the answer window:** send the top chunks to the graph, and keep their ids for the
  citation checks. Evaluation can also record the full list of candidates.
- **Why measure again:** changing the documents, the search model or the summaries can all change
  the ranking. Past scores don't show the quality of the next index.

### Summary writing is a separate paid job

- **Writer:** `offline/chunk_summaries.py` sends the whole source document and one chunk to the
  model in the answer model's settings, and gets back one short summary line.
- **Keeps saved lines:** the writer reads the adopted file first, and copies each saved line byte
  for byte. It asks the model only for chunks that have no line. The lines one run adds are a
  batch, and the file's first record names each batch's model and UTC date.
- **A changed document:** a saved line that no longer matches its chunk stops the writer before
  any call. A person must then restore a document with lines in batch 1. For a later document,
  `--drop-document` drops its lines, and the writer writes them again in the same run.
- **A person decides:** with `--count`, the writer prints how many chunks have no line, and the
  most calls writing them could take. It reads no key and calls no model. It refuses to make any
  paid call without `--confirm-paid-api`. The loader uses no model client, and doesn't write these
  lines while loading.
- **Restart:** the writer saves the batch's finished lines to a `.partial` file. Restart checks the
  model and full-corpus hash before reusing completed work. It also checks the `--drop-document`
  value, and never replaces a saved line.
- **Cut-off summary:** the writer repeats the prompt once, with the larger output limit. If that
  call is cut off too, or any call fails, the writer stops, and keeps the chunks already done.
- **Final file:** the writer replaces the adopted file only after every chunk succeeds. Each
  line carries a hash of its chunk text. `chunk_summary_file.py` checks that the file covers
  the current chunks.
- **Default use:** local-embedding loads use the adopted lines unless disabled. Hash-mode loads
  stay plain unless a summary file is explicitly selected.
- **Effect on search:** a checked line goes before its chunk, both for the search model and for
  the stored word search. Later evaluation evidence saves the exact text with its line.

### Worked preparation: write, load, then measure summaries

```mermaid
---
title: Write summaries, load them, and measure that index
---
sequenceDiagram
  actor Developer
  participant Writer as offline/chunk_summaries.py
  participant Model as llm.py LLMClient
  participant Files as summary file, index, and reports
  participant Ingest as ingest.py
  participant Eval as offline/eval.py

  Developer->>Writer: confirm the paid calls, one per chunk without a line, plus any retry
  Writer->>Files: read the saved lines, and keep each one byte for byte
  Writer->>Model: whole document and one chunk
  Model-->>Writer: one summary line
  Writer->>Files: save each finished paid call with the full-corpus hash
  Writer->>Files: write the final file, with the new lines as one batch
  Developer->>Ingest: load either store with the bge-small search model
  Note over Ingest: chunk_summary_file.py<br/>checks coverage and hashes
  Ingest->>Files: read the checked lines, write chunks and a load record
  Developer->>Eval: score the loaded index
  Eval->>Files: check mode and model, then save ranks with the exact retrieved text
```

- **First:** a person counts the paid summary calls, and confirms them.
- **Then:** loading checks the hashes, and fills either store with the bge-small search model.
- **Finally:** evaluation uses `--use-loaded-index` to measure those exact chunks, and saves the
  ranks. A plain comparison load turns the summaries off with `--no-chunk-summaries`.
- **Commands:** [the summary workflow](reference.md#using-one-line-chunk-summaries).

### Database setup and image startup

- **Table setup:** `governance.py` creates the ticket request and history tables before DeployDesk
  saves any ticket request. Handling a request never creates them.
- **Loading the index:** loading replaces the policy contents. It is not a harmless readiness
  check.
- **Image build:** installs the package and its dependencies from `uv.lock`, without the
  development tools. Then it downloads the bge-small search model to `/app/.fastembed`. Then it creates the image's Chroma index with that model and the checked
  summary lines. A later process starts the API; building the image starts no server.
- **Cloud preparation:** a person runs the Cloud Run job `deploydesk-load`, which creates the
  tables and loads the chunks from the image. Deploying the code doesn't run it.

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
  participant Config as config.py
  Note over Developer: governance.py creates the ticket request tables before use
  Developer->>Build: build from the Dockerfile
  Build->>Image: copy pyproject.toml, uv.lock, src and the made-up data
  Build->>Image: install the package and its libraries from uv.lock into /opt/venv
  Build->>Image: download the bge-small search model into its cache
  Build->>Image: create the local Chroma index with that model and the summary lines
  Build-->>Developer: finished image
  Developer->>Runtime: start the image with its settings
  Runtime->>API: run the image command on PORT
  API->>Config: read .env if the file exists
  Config-->>API: keep existing environment values
  API->>API: load the search model, query the index once, import the answer model's library
  API-->>Runtime: server is listening
```

- **What is reused:** the packaged FastAPI entry point is the same for Docker and Cloud Run.
- **What changes at startup:** settings choose the search store, the model provider and the
  access keys. Docker and Cloud Run pass every setting as an environment variable. The image
  holds no `.env`, because `.dockerignore` leaves it out. The service still looks for `.env`
  before it answers a request, as it does on a developer's machine. A value already in the
  environment wins.
- **First-time work:** before it listens, the service runs the readiness check below once, and
  imports the answer model's library. So neither the first `/health` nor the first question waits
  for them. A failure logs a warning, and the service starts anyway; `/health` then reports it.
- **What has to exist first:** the selected index, and any ticket request tables the work needs.
  A person creates the tables with `python3 -m src.governance` before first use. The picture
  marks this with a note, not a call.
- **Left out:** setting up cloud resources and delivering secrets.
  [Option 4](#option-4-cloud-run-hosts-that-server-privately) explains those.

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
  participant Search as embeddings.py

  Platform->>API: GET /health
  API->>Config: selected store, embedding mode, and embedding model
  API->>Search: build the hash search model, or load bge-small from its cached copy
  Search-->>API: the model, or an error if bge-small's copy is missing
  API->>Store: if PostgreSQL, read the finished load record
  Store-->>API: loaded mode, model, and summary hash, or skip for Chroma
  API->>Summaries: if PostgreSQL with bge-small, hash the checked summary file
  Summaries-->>API: expected summary hash
  API->>Store: one minimal read query
  Store-->>API: one policy row, no rows, or an error
  API-->>Platform: 200 ready, or 503 with degraded JSON
```

- **Caller:** an engineer, or a platform set up to probe `/health`. The service also runs this
  check once as it starts, and logs a failure there as `startup_store_warmup_failed`.
- **Work:** `app.py` loads the configured search model. With PostgreSQL, it compares the finished
  load's mode and model, and checks the summary-file hash for a bge-small load. Then it asks the
  store for one row. With Chroma, that query also checks that the stored vectors have the search
  model's size. It makes no paid model call, and never downloads the search model.
- **Outcome:** 200 when ready, or 503 with details of what failed.
- **Limits:** this checks search only. It doesn't test model keys, answer quality or the ticket
  request tables. A ready index doesn't show that approval works.
- **Access:** the application API key isn't needed. On Cloud Run, the private cloud permissions
  still apply.

## Module reference

These are the files to open once you know which workflow you are changing. Each file's docstrings
hold its exact contract. The command files under `src/` only forward to `deploydesk`, so that the
documented commands keep working; they are not extra services.

The modules under `src/deploydesk/offline/` run only from developer commands. Shared settings,
saved record shapes, policy loading and search stay with the request code, because both kinds of
code use them. `tests/test_agent_offline_imports.py` fails if request code imports an offline
module. It follows Python imports from five starting points: the service, the terminal program,
the MCP server, loading and database setup. Those imports must lead to every other module outside
`offline/`.

### Request code: `src/deploydesk/`

| File | What it does |
| --- | --- |
| [`__init__.py`](../src/deploydesk/__init__.py) | Marks the package. |
| [`app.py`](../src/deploydesk/app.py) | Reads HTTP requests, serves the approval routes behind the key check, and wires the parts together. An answered `/query` request returns a random id in its `X-Request-Id` header. `/query/stream` sends the same answer, with each step event first, through `query_stream.py`. Before that, it checks the question's length and, when the request asks for answer review, builds the answer-review model's client. It picks the ticket request store from `TICKET_REQUEST_STORE`; with `none`, the approval routes refuse every call. Its readiness check asks the selected store for one chunk of the search model's size. With PostgreSQL, it also requires a finished load made with the selected search settings. On startup, it reads `.env` without replacing a value already in the environment, and sets up logging through `obs.py`. Importing it configures no logging. |
| [`auth.py`](../src/deploydesk/auth.py) | Checks the HTTP API key, and counts each key's requests inside this one process. |
| [`cli.py`](../src/deploydesk/cli.py) | Reads terminal arguments, prints results, and runs the local approve and reject commands. |
| [`config.py`](../src/deploydesk/config.py) | Reads every setting from the environment. The answer model and the answer-review model each get their own provider, model, key, address, output limit and request values. It also reads the search, store and data-file settings, and the limits on look-ups, repairs and revisions, with their ceilings, into `AnswerLimits`. It reads the streaming route's question length limit too, and which ticket request store the web service uses. Its `load_local_env()` reads a local `.env` file without replacing a variable that is already set; the service and most commands call it when they start. A command can name the only settings to load: `make demo-hosting-check OPEN=1` loads three addresses, and leaves the demo site's service token in the file. |
| [`answer.py`](../src/deploydesk/answer.py) | The answer graph, with its limits on look-ups, repairs and revisions, and the check that retries or gives up. Its review node accepts a checked draft, or sends it to a revision or to a decline with a handoff. A caller can skip answer review, whatever `REVIEWER_MODEL` says. It also holds the offline fallback, which copies sentences from chunks without a model. With a listener, it reports each step through `step_events.py`. |
| [`step_events.py`](../src/deploydesk/step_events.py) | Sends the demo site's step events while the answer graph runs, with what the steps found. Its table maps each graph node and route to a step, arrow or left-out path of the storyboard. `answer.py` calls it only when the caller passes a listener. See [step events](#step-events-for-the-demo-site). |
| [`query_stream.py`](../src/deploydesk/query_stream.py) | Sends one question's step events over HTTP for `/query/stream`, one line of JSON each, then `run_finished` or `run_failed`. It runs the question on a thread of its own, and keeps the request open until the run has written its log line. Its line models are the format. |
| [`reviewer.py`](../src/deploydesk/reviewer.py) | Reads a checked draft beside every chunk and look-up result, with the answer-review model's own client. `answer.py` calls it and routes its verdict. It checks the reply's verdict, cited chunk ids and token counts, and returns the critique, cut to a set length, with those counts. When the reply fails a check, its error names each fault's kind and field, never the reply's words. See [answer review](#review-optional-answer-review). |
| [`prompting.py`](../src/deploydesk/prompting.py) | Loads one named prompt file, rejects missing or unknown fields, and escapes ordinary values before inserting them. `prompt_version()` hashes DeployDesk's prompt files into the value that saved answers carry. |
| [`data_version.py`](../src/deploydesk/data_version.py) | `data_version()` hashes the policy documents, their summary file and the files in `data/fixtures/` into the data version. Load records, saved answers, scored rows and request log lines carry it. `verified_data_version()` keeps it only when the index's load record names the same one, and gives `""` otherwise. |
| [`prompts/`](../src/deploydesk/prompts/) | The prompt text files, such as the answer draft, revision, repair and review prompts, and the summary prompt. [ADR-0038](adr/0038-packaged-prompts-and-default-escaping.md) explains the files and the escaping. |
| [`llm.py`](../src/deploydesk/llm.py) | Owns the provider registry for `anthropic` and `openai` behind `LLMClient`, and extracts JSON from replies. `cli.py`, `app.py`, `offline/eval.py` and `offline/chunk_summaries.py` build their clients through it. DeepSeek and Moonshot use the `openai` builder with their own address. [ADR-0022](adr/0022-runtime-model-provider-registry.md) records the registry. `LLMClient.generate` takes an optional `reply_schema`: the Anthropic adapter always sends it, and the OpenAI-format adapter sends it when `LLM_JSON_SCHEMA=true` ([ADR-0064](adr/0064-the-answer-models-call-holds-the-reply-to-its-fields.md)). |
| [`request_calls.py`](../src/deploydesk/request_calls.py) | Counts the draft, repair and answer review calls in one request, with their tokens and the calls that used a larger output limit. Before each call, it refuses one that might not finish within the request's time budget. The graph passes it through drafting, repair and answer review. It also passes each call's tokens to a callback, which the graph sets only with a listener. A call that took more than one attempt passes unknown counts, because an earlier attempt may have cost tokens that the last reply doesn't report. |
| [`retrieve.py`](../src/deploydesk/retrieve.py) | Turns a search query into numbers, asks the store for extra candidates, merges the two rankings by position, and records what came back. On request, it also lists every candidate's place in each ranking, for the step events. |
| [`retrieval/__init__.py`](../src/deploydesk/retrieval/__init__.py) | Marks the package of store adapters. |
| [`retrieval/store.py`](../src/deploydesk/retrieval/store.py) | The interface every store implements, plus raw candidates and the load details shared with evaluation. |
| [`retrieval/chroma_store.py`](../src/deploydesk/retrieval/chroma_store.py) | Sets up the Chroma client, keeps the requested count in range, and unpacks Chroma's results. It refuses an index that isn't loaded, or whose vectors don't have the search model's size. |
| [`retrieval/pgvector_store.py`](../src/deploydesk/retrieval/pgvector_store.py) | Creates the PostgreSQL chunk table and its one-row load table, and replaces both on each load. It returns each candidate's distance, squared to match the distances Chroma reports. |
| [`embeddings.py`](../src/deploydesk/embeddings.py) | The two search models: the hash search model and the bge-small search model, each with a fixed vector length. |
| [`ingest.py`](../src/deploydesk/ingest.py) | Reads the documents, splits them into chunks, and adds the adopted summary lines to bge-small loads unless asked not to. Then it writes the selected store and records the load. Hash loads stay plain unless a person names a summary file. The record carries the data version only for the load its search model adopts. |
| [`chunk_summary_file.py`](../src/deploydesk/chunk_summary_file.py) | Owns the adopted summary file: its path, its source record with each batch's model and date, its lines and their text hashes. It writes saved lines back byte for byte. It uses no language model. |
| [`tools.py`](../src/deploydesk/tools.py) | Holds the gate's wording rules. They spot a request for a change, a request for a tool DeployDesk doesn't have, and a change request hidden in Base64. It also holds the rules that pick look-ups from a question. It runs the two read-only look-ups, checks their record dates, and names each read failure. It also finds a saved look-up's account record again, without running the look-up, for the request log and the offline commands. It holds the ticket function too, which only an approval can run. |
| [`proposals.py`](../src/deploydesk/proposals.py) | Moves a saved ticket request between states in PostgreSQL, runs its approved action once, and reads back its history. For the live service, `RunOnlyProposalStore` builds a ticket request and keeps nothing. |
| [`audit.py`](../src/deploydesk/audit.py) | Creates the history table, and adds one row per event. No code path updates or deletes a row. |
| [`governance.py`](../src/deploydesk/governance.py) | The setup command that creates the ticket request and history tables in PostgreSQL. |
| [`mcp_server.py`](../src/deploydesk/mcp_server.py) | Runs the local stdio MCP server. It offers search and the two reads, and saves ticket requests through `proposals.py`. It offers no approval. |
| [`obs.py`](../src/deploydesk/obs.py) | It writes the HTTP request line and owns the approved fields for it and the answer-graph trace line. Only when configured, it adds the question and answer text, the chunks and the look-up records. Otherwise it never copies look-up argument values. At startup, it sets up the service's logging: other lines print at WARNING or above, each as one JSON object when it carries fields. |
| [`schema.py`](../src/deploydesk/schema.py) | The typed shapes for answers, citations, traces, step events, look-up results, saved evaluation records, and ticket requests. It also holds the shared loader of question ids, and the rule that names a missed or unneeded handoff. |

### Offline commands: `src/deploydesk/offline/`

| File | What it does |
| --- | --- |
| [`__init__.py`](../src/deploydesk/offline/__init__.py) | Marks the package of offline commands. It also holds one answer's average tokens, which the prompt loop's `answer.py` and `demo_record.py` use for their cost estimates. |
| [`eval.py`](../src/deploydesk/offline/eval.py) | Scores questions that have an answer key. Its report flags a runner whose pass rate fell since the latest earlier report of the same kind and question set file. |
| [`eval_rank_report.py`](../src/deploydesk/offline/eval_rank_report.py) | Computes wanted chunk rank movement for the eval report and the rank check. |
| [`corpus_rank_check.py`](../src/deploydesk/offline/corpus_rank_check.py) | Compares ranks from two saved runs. Its reports record each input by its path within the checkout or by its file name. |
| [`index_parity.py`](../src/deploydesk/offline/index_parity.py) | Loads PostgreSQL and searches both indexes in containers from one image. Reports where their ranked candidate lists differ. |
| [`demo_record.py`](../src/deploydesk/offline/demo_record.py) | Records one question for the demo site. On the host it checks the checkout and prints the plan. In the image it answers with a listener. It writes the recording and a run-log row. |
| [`demo_data.py`](../src/deploydesk/offline/demo_data.py) | Writes the demo site's data files under `site/data/`, after checking each recording's data version and chunk ids. One of them holds the code's default limits for one question. Its second function compares a fresh export with the committed files. |
| [`demo_recording.py`](../src/deploydesk/offline/demo_recording.py) | The shape of a recording. Its check refuses an API key, a path from a machine, or a line of DeployDesk's prompt files. |
| [`live_image_check.py`](../src/deploydesk/offline/live_image_check.py) | Builds DeployDesk's image, and starts it with the live service's settings and no network. Inside the container, the same module sends four requests and calls no model. |
| [`live_service_check.py`](../src/deploydesk/offline/live_service_check.py) | Reads the deployed live service's description and access policy with `gcloud`, then sends it two requests that call no model. It changes nothing, and prints no identity token. It also reads the settings file for both checks. It imports nothing from DeployDesk. |
| [`stand_in_service.py`](../src/deploydesk/offline/stand_in_service.py) | Serves DeployDesk's app on `127.0.0.1` for the local live stack. It uses the stand-in answer model, a stand-in answer-review model and a search index made with the hash search model. It calls no model. |
| [`chunk_summaries.py`](../src/deploydesk/offline/chunk_summaries.py) | With `--confirm-paid-api`, it asks the model in the answer model's settings for one line per chunk. It saves each call for a restart, and replaces the final file only when all succeed. |
| [`categories.py`](../src/deploydesk/offline/categories.py) | Reads each question's category, which the prompt loop's `group.py` uses as a group's topic. |
| [`judge.py`](../src/deploydesk/offline/judge.py) | Grades saved answers with the judge model, from the saved chunks and look-up records. It never runs DeployDesk again, and never runs a look-up. The prompt loop's `judge.py` calls it. |
| [`cited_chunks.py`](../src/deploydesk/offline/cited_chunks.py) | Gives the judge model the chunk text saved with each answer. |

### Command files: `src/`

| File | Command it keeps working |
| --- | --- |
| [`app.py`](../src/app.py) | `uvicorn src.app:app` |
| [`cli.py`](../src/cli.py) | `python3 -m src.cli` |
| [`eval.py`](../src/eval.py) | `python3 -m src.eval`, also through `make eval-live` |
| [`corpus_rank_check.py`](../src/corpus_rank_check.py) | `make corpus-rank-check` |
| [`index_parity.py`](../src/index_parity.py) | `make index-parity` |
| [`demo_record.py`](../src/demo_record.py) | `make demo-record` |
| [`demo_data.py`](../src/demo_data.py) | `make demo-data` |
| [`live_image_check.py`](../src/live_image_check.py) | `make live-image-check` |
| [`live_service_check.py`](../src/live_service_check.py) | `make live-service-check` |
| [`ingest.py`](../src/ingest.py) | `python3 -m src.ingest` |
| [`summarize_chunks.py`](../src/summarize_chunks.py) | `python3 -m src.summarize_chunks`, run by a person |
| [`governance.py`](../src/governance.py) | `python3 -m src.governance`, also through `make migrate-governance` |
| [`mcp_server.py`](../src/mcp_server.py) | `python3 -m src.mcp_server`, also through `make mcp`; an MCP client usually starts it |

### Live mode's gateway: `src/deploydesk_gateway/`

The gateway's own package, which [Live mode's gateway](#live-modes-gateway) describes. It imports
nothing from `deploydesk`, and `deploydesk` imports nothing from it.
`tests/test_agentic_flow_has_no_loop_imports.py` checks both. Its image, built from
`gateway.Dockerfile`, installs only the libraries of the `gateway` group in `pyproject.toml`. Two of
its modules, `commands.py` and `ask.py`, are the commands you run on your own computer.

| File | What it does |
| --- | --- |
| [`__init__.py`](../src/deploydesk_gateway/__init__.py) | Marks the package. |
| [`app.py`](../src/deploydesk_gateway/app.py) | Serves the three routes, and runs a request's checks in order. When it starts, it reads the settings and picks the store. |
| [`settings.py`](../src/deploydesk_gateway/settings.py) | Reads every setting from the environment, once, and stops the gateway on a missing or invalid one, naming it. It also stops the gateway when the address-hash secret equals the Worker's secret. It holds money as whole millionths of a dollar, and formats money and text for the terminal. |
| [`limits.py`](../src/deploydesk_gateway/limits.py) | Keeps the copies of the access codes, the switch and the blocks still in force, and reads each again when it is old. It counts failed attempts and each code's runs, starts a block, and writes the warning. It drops its counts of failed attempts when `make live-unblock ALL=1` has cleared them. It hashes a visitor's address with the gateway's secret. |
| [`store.py`](../src/deploydesk_gateway/store.py) | The store interface, the store in memory, and the function that makes an access code and checks its label. |
| [`firestore.py`](../src/deploydesk_gateway/firestore.py) | The Firestore store, with one transaction for each reservation and each settling. It asks Firestore only for the blocks still in force, so expired blocks cost no reads. |
| [`commands.py`](../src/deploydesk_gateway/commands.py) | The six commands that manage live mode's records in Firestore: `make live-code-create`, `make live-code-revoke`, `make live-switch`, `make live-spend`, `make live-blocks` and `make live-unblock`. |
| [`ask.py`](../src/deploydesk_gateway/ask.py) | `make live-ask`: sends one question to `/live/run`, prints each event as it arrives, then the seconds to the first event and to the stream's end. |
| [`cost.py`](../src/deploydesk_gateway/cost.py) | Works out a run's reservation from DeployDesk's limits on model calls and output tokens, and prices the tokens in DeployDesk's lines. Its small models read only the fields it prices. |
| [`relay.py`](../src/deploydesk_gateway/relay.py) | Calls the live service, passes its lines on as they arrive, settles the reservation however the run ends, and sends the last line. |
| [`clock.py`](../src/deploydesk_gateway/clock.py) | The one source of time. It gives UTC for stored dates and for the month that spending counts toward, and a clock that only moves forward for windows and deadlines. |
| [`failures.py`](../src/deploydesk_gateway/failures.py) | A refusal's status and fixed reason, and the error for a failed read of the store. |
| [`logs.py`](../src/deploydesk_gateway/logs.py) | Writes the gateway's log lines as JSON, from fields that hold no request text. |

### Prompt loop: `prompt_loop/`

The prompt loop's own package. It imports DeployDesk's code, and DeployDesk never imports it.
Each `make loop-*` command runs one of these modules.

| File | What it does |
| --- | --- |
| [`__init__.py`](../prompt_loop/__init__.py) | Marks the package, and says which packages it may import. |
| [`check.py`](../prompt_loop/check.py) | `make loop-check`: lists the settings that each paid step needs, and says which are missing. It calls no model. |
| [`settings.py`](../prompt_loop/settings.py) | Reads the proposer model's settings, which `check.py` and `propose.py` share. |
| [`next_step.py`](../prompt_loop/next_step.py) | `make loop-next`: reads the history file and the saved files, and prints the next command. |
| [`send.py`](../prompt_loop/send.py) | `make loop-send`: sends a question set to the service after a cost estimate, and saves a receipt for each request. A send to Docker ignores the environment's proxy settings, so the API key goes straight to the local container. |
| [`read_logs.py`](../prompt_loop/read_logs.py) | `make loop-read-logs`: turns the service's request log lines, from Docker or Cloud Logging, into saved answers. It calls no model. |
| [`answer.py`](../prompt_loop/answer.py) | `make loop-answer`: answers a question set several times through DeployDesk's answering code, after a cost estimate. |
| [`judge.py`](../prompt_loop/judge.py) | `make loop-judge`: grades the newest saved answers with the judge model, through `offline/judge.py`. |
| [`group.py`](../prompt_loop/group.py) | `make loop-group`: groups the failures by kind and topic. It sets aside flags, and answers it can't use. |
| [`review.py`](../prompt_loop/review.py) | `make loop-review`: serves pages 1 and 2, and checks each choice before it adds a row to the history file. |
| [`review_server.py`](../prompt_loop/review_server.py) | The local server under pages 1, 2 and 3: the token in every address, and the limits it sets in the browser. |
| [`split.py`](../prompt_loop/split.py) | `make loop-split`: draws the 6 held-out questions, and records the draw. |
| [`propose.py`](../prompt_loop/propose.py) | `make loop-propose`: asks the proposer model for prompt edits, once for each group with a real failure. A reply it can't read gets one repair call. |
| [`edit_checks.py`](../prompt_loop/edit_checks.py) | Runs the nine checks on each prompt edit, and records it as `suggested` or `refused`. It changes no prompt file. |
| [`retest.py`](../prompt_loop/retest.py) | `make loop-retest`: answers before and after one approved prompt edit, and applies the three rules. |
| [`result.py`](../prompt_loop/result.py) | `make loop-result`: checks each retest file against its saved hash, serves page 3, and saves the person's decision. If a file fails the check, `REJECT=1` rejects the prompt edit without the page. |
| [`history.py`](../prompt_loop/history.py) | Owns the history file: its row checks and its replay. It also runs `make loop-history`, `make loop-record-edit`, `make loop-revert` and `make loop-deployed`. |
| [`review.js`](../prompt_loop/review.js), [`result.js`](../prompt_loop/result.js), [`review.css`](../prompt_loop/review.css) | The review pages' browser code and styles, which the local server sends. |
| [`data/history.jsonl`](../prompt_loop/data/history.jsonl) | The history file. |
| [`tests/`](../prompt_loop/tests/) | The loop's tests. `make check` runs them. |

## Decision records and further reading

The diagrams show the structure. These records explain the choices behind it. Each one is an ADR,
a short note on one decision. Nobody edits a committed ADR: a later one replaces it, in full or in
part. This list marks each ADR that a later one replaced in full, because it describes an earlier
design.

- **Foundations:** [first search store](adr/0001-vector-store-chroma.md),
  [original answer loop](adr/0002-framework-free-loop.md) (replaced by ADR-0009),
  [answers drafted by a model](adr/0003-llm-grounded-answerer.md), and
  [stopping a request for a change before any work](adr/0004-bounded-autonomy-fail-closed.md).
- **Serving and data:** [FastAPI](adr/0006-http-surface-fastapi.md),
  [pgvector](adr/0005-served-pgvector-store.md), and
  [Cloud SQL access](adr/0007-cloud-run-cloud-sql-socket-private-access.md).
- **Installs:** [installing from the lock file in CI, the Docker image and `make install`](adr/0054-install-from-the-lock-file.md).
- **Answering:** [LangGraph](adr/0009-langgraph-orchestrator.md),
  [answer checks](adr/0011-runtime-validator.md),
  [injection checks](adr/0013-deterministic-injection-escalation.md),
  [record dates](adr/0014-stale-account-data.md),
  [declining at once after an empty search](adr/0056-an-empty-search-declines-at-once.md),
  [searching at most once for each question](adr/0057-each-question-searches-once.md),
  [two repairs, each told the check's reason](adr/0058-two-repairs-each-told-the-reason.md),
  [the planner deciding how a question ends, with a reason for every decline](adr/0059-plan-decides-how-a-question-ends.md),
  [the limits on look-ups, repairs and revisions as settings](adr/0060-limits-on-one-question-are-settings.md),
  [a request worded as a question pointing at an account](adr/0061-a-request-worded-as-a-question-must-point-at-an-account.md),
  [the check comparing a draft's account facts with the record](adr/0062-the-check-compares-a-drafts-account-facts-with-the-record.md),
  and [a reply with no confidence score](adr/0063-a-reply-has-no-confidence-score.md).
- **Models and prompts:** [provider registry](adr/0022-runtime-model-provider-registry.md),
  [answer and judge models](adr/0026-answerer-and-judge-models.md),
  [answering with Sonnet 5.5](adr/0044-answer-with-sonnet-5-5.md),
  [prompt files](adr/0038-packaged-prompts-and-default-escaping.md), and
  [a JSON schema that holds the answer model's reply to its fields](adr/0064-the-answer-models-call-holds-the-reply-to-its-fields.md).
- **Request time and cost:** [time checks and model-call counts](adr/0031-request-time-limits-and-model-call-counts.md),
  and [cut-off replies and repair allowances](adr/0032-cut-off-replies-and-repair-allowances.md).
  The second changes how the trace counts model calls: it keeps six counts each for drafts,
  repairs and reviews.
- **Answer review:** [its own module, and its critique limit](adr/0033-standalone-reviewer-and-critique-cap.md),
  [its routes and call limits](adr/0034-review-after-code-checks.md),
  [what happens when it fails](adr/0035-deliver-checked-drafts-when-review-fails.md), and
  [a draft's handoff standing when it finds too little evidence](adr/0065-a-drafts-handoff-stands-when-answer-review-finds-too-little-evidence.md).
- **Request logs:** [optional question and answer text](adr/0029-optional-request-text-logging.md),
  and [the evidence in the log line](adr/0046-request-log-carries-the-evidence.md).
- **Ticket requests:** [ticket request and approval flow](adr/0010-write-path-governance.md),
  [separate table setup](adr/0012-governance-schema-migration.md), and
  [ticket requests from a local MCP client](adr/0040-local-mcp-proposals.md).
- **Search:** [search models](adr/0008-local-embedding-model.md),
  [downloading the search model during the image build](adr/0036-download-embedding-model-during-image-build.md),
  [switching the deployed search, and switching back](adr/0037-deployed-search-cutover-and-rollback.md),
  [ordering replaced chunks](adr/0017-retrieval-supersession.md),
  [combining rankings](adr/0018-retrieval-rank-fusion.md),
  [summary lines](adr/0019-chunk-summary-retrieval.md), and
  [PostgreSQL load records](adr/0020-postgresql-summary-load-record.md).
- **Evaluation and the judge model:** [a fixed file of questions for before-and-after runs](adr/0030-fixed-comparison-dataset.md),
  [offline commands inside the package](adr/0039-offline-commands-inside-agent-package.md),
  [the offline judge model](adr/0015-offline-llm-judge.md), and
  [what the judge model reads](adr/0016-retrieved-set-judge.md).
- **The self-improvement loop, now parked:**
  [closed questions kept out of the comparison](adr/0027-separate-regression-and-comparison-sets.md),
  [a separate package](adr/0028-detach-self-improvement-loop.md),
  [removed patch-first commands](adr/0041-remove-unused-patch-first-commands.md), and
  [answer support needed to close paid questions](adr/0042-require-answer-support-to-close-paid-cases.md).
- **Earlier designs of that loop, each replaced in full:**
  [diagnosis and review as saved files](adr/0021-self-improvement-loop.md) (by ADR-0023),
  [a proposed fix kept apart from an applied fix](adr/0023-proposal-intent-and-case-views.md)
  (by ADR-0024),
  [the planner's exact prompt for the implementer](adr/0024-planner-prompt-and-plan-review.md)
  (by ADR-0043), and
  [an uncommitted branch until a person reviews it](adr/0025-implementer-branch-and-return-check.md)
  (by ADR-0043).
- **The prompt loop:** [the parked loop and the prompt loop](adr/0043-park-coding-agent-loop-and-improve-prompts.md),
  [held-out questions the judge model passes](adr/0045-hold-out-only-questions-the-judge-passes.md),
  [the review page](adr/0047-review-on-a-local-page-and-save-choices-in-the-history.md),
  [held-out questions drawn from each pass](adr/0050-draw-held-out-questions-from-each-pass.md), and
  [the person deciding against the verdict](adr/0051-the-person-decides-on-page-3-against-the-verdict.md).
- **Scoring the frozen 53 eval questions:**
  [one fixed question set, against a reference run](adr/0049-measure-on-the-frozen-53-against-a-reference-run.md),
  which replaced [scoring a handoff against a person's judgment](adr/0048-score-handoffs-against-a-persons-judgment.md).
  [Growing the corpus without a new reference run](adr/0053-grow-the-corpus-without-a-new-reference-run.md)
  makes the retest, the grouping and the eval report require the same data version.
- **The demo site:**
  - [plain static files on a Cloudflare Worker, and live mode on Cloud Run](adr/0052-demo-site-static-pages-on-cloudflare-workers.md);
  - [step events for recorded and live runs](adr/0055-step-events-for-recorded-and-live-runs.md);
  - [the site open to anyone, on its own domain](adr/0066-the-demo-site-is-open-on-its-own-domain.md),
    which replaced part of the first;
  - [step events streamed over HTTP, one line of JSON each](adr/0067-deploydesk-streams-step-events-as-lines-of-json.md);
  - [the live service, with its own index and no ticket requests kept](adr/0068-the-live-service-searches-its-own-index-and-keeps-no-ticket-requests.md);
  - [a gateway that checks each access code and reserves the run's cost first](adr/0069-a-gateway-checks-each-live-access-code-and-reserves-the-runs-cost.md),
    which replaced part of the first;
  - [the repository open with its whole history, and the site's links to it](adr/0070-the-repository-is-open-with-its-whole-history.md),
    which replaced part of the third.
- **Risks and limits:** [threat model](threat-model.md) and
  [what to improve next](../README.md#what-id-improve-next).
