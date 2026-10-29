# Decision records

Each record here explains one choice in DeployDesk: what the choice is, why, and what it costs.
Nobody edits a committed record. When a decision changes, a new record replaces it, and the
old one stays unchanged. So an older record can use words, and describe code,
that have since changed. [ARCHITECTURE](../ARCHITECTURE.md) describes the system as it is now.

## Words the records use

The records span several months, and older ones use older words. This list gives
each word's meaning, and today's term where it changed. Today's terms come from the table in
[AGENTS.md](../../AGENTS.md#plain-language-every-file).

| In the records | Meaning | Today's term |
| --- | --- | --- |
| `Ring 1` to `Ring 7` | One stage of building this repository. The table below lists them. | |
| `T3a`, `T5b` and similar | One task inside a stage's task guide, in [dev/milestones/](../../dev/milestones/) | |
| `escalation`, `escalate`, `needs_escalation` | DeployDesk says that a billing specialist must answer, and why | handoff |
| `abstain`, `abstention`, `typed abstention`, `Deficiency` | DeployDesk says that it can't give a checked answer, and why | decline |
| `proposal`, `pending proposal`, `write request`, `governed write` | In ADRs about account changes: a request for a change, saved until a billing specialist approves or rejects it | ticket request |
| `proposal`, `ImprovementProposal`, `patch-first record` | In the self-improvement loop's ADRs: a reviewed fix for one failed question, saved as files | improvement plan |
| `operator`, `approver`, `actor` | For ticket decisions: the person who approves or rejects a ticket request. In deployment records: the person who loads, deploys or restores the service. | billing specialist, for ticket decisions |
| `answerer` | The language model that drafts each answer | answer model |
| `reviewer`, `reviewer model` | In answer review: the second language model, which reads a checked draft. In the loop's records: the person, or the code reviewer, who reviews a fix. | answer-review model, for answer review |
| `eval`, `eval set`, `dataset` | The questions DeployDesk is scored on. A `frozen` set never changes. | question set |
| `comparison set`, `the 53`, `comparison_53.jsonl` | The 53 questions in `evals/datasets/comparison_53.jsonl`, a copy of the question set that never changes. A retest answers them without and with a prompt edit. Code checks score those answers against their answer keys, with no model. | frozen 53 eval questions |
| `case` | One entry in a question set | question |
| `gold chunk`, `expected` fields, answer-key `labels` | What a good answer to one question must do or cite | answer key |
| human `label` | A person's grade of one saved answer, used to check the judge | label |
| `chunk` | A short part of a policy document, found by search | passage |
| `answer window`, `eight-chunk window` | The passages that the answer model sees; eight by default | |
| `corpus` | The made-up policy documents in `data/corpus/` | |
| `fixture`, `fixture record` | A made-up account record in `data/fixtures/` | |
| `answer graph`, `graph`, `node` | The workflow that runs one question step by step. A node is one step. | |
| `gate` | The graph's first step. It stops blank and hostile questions, and saves a recognized request for a change. | |
| `validator`, `validate` | The step where code checks a draft's format and citations | |
| `planner` | In ADRs 0002 to 0011, the step that chooses the next search or look-up. From ADR-0021 on, the model in the self-improvement loop that writes a plan for a fix. | |
| `the loop`, `improvement case` | The self-improvement loop: commands that turn a failed question into a reviewed, measured fix | |
| `coding-agent loop` | From ADR-0043 on, the self-improvement loop above, now parked: CI no longer runs its check | |
| `prompt loop`, `prompt_loop` | From ADR-0043 on, the loop that may edit only DeployDesk's prompt files, with a person approving each prompt edit | |
| `proposer` | In the prompt loop, the model that suggests prompt edits | proposer model |
| `edit`, `suggested edit` | In the prompt loop, one exact change to one of DeployDesk's prompt files. A person approves it, then keeps or rejects it after its retest. | prompt edit |
| `target`, `targets` | In the prompt loop, a question that a prompt edit aims to fix | target question |
| `held-out question`, `held-out set` | In the prompt loop, one of 6 questions the proposer model never sees. A retest answers them without and with a prompt edit, and the judge model grades those answers. | |
| `history file`, `history.jsonl` | In the prompt loop, the record of every prompt change and every review choice. Rows are only added. | |
| `groups file` | In the prompt loop, the judge's failures sorted by kind and topic, saved beside the judge file | |
| `flag` | In the prompt loop, an item for a person that no prompt edit can fix. It is a failed answer whose handoff code made, not the answer model. Or it is a refused prompt edit to a file the loop may not edit. | |
| `false alarm` | A failure the judge found that a person marks not real | |
| `implementer` | In the loop, the coding model that writes the fix | |
| `judge`, `offline judge`, `base judge`, `loop judge` | A language model that grades saved answers after a run, never during a request. The loop judge adds one check of a person's required sentence. | judge model |
| `hash embeddings`, `hash mode` | A search model that matches words, not meanings; free and fast, for tests | hash search model |
| `local embeddings`, `local model` | A small open model that finds passages with a similar meaning | bge-small search model |
| `FastEmbed`, `ONNX` | FastEmbed is the library that runs the bge-small search model; ONNX is the file format of that model | |
| `store`, `vector store`, `Chroma`, `pgvector` | What holds the searchable passages: Chroma's files on disk, or PostgreSQL with the pgvector add-on | |
| `ingest`, `load` | Load the policy documents into a store. The loop's `improve ingest` is a different command. | |
| `trace` | The record of what DeployDesk did for one question | |
| `mock`, `product_mock`, `label-backed` | An answer model that answers from the answer key, for free tests | stand-in answer model |
| `baseline`, `baseline_extract`, `extractor` | Quotes passages without a language model, as a comparison | offline fallback |
| `product_live`, `live run`, `paid run` | A run with a real answer model, which costs money | |
| `repair` | One more model call, asking for a reply that code can read | |
| `fail closed` | Stop and hand off instead of guessing | |
| `seam` | A point where a developer can swap one part without changing the rest | |
| `bounded` | With a fixed limit | |
| `deterministic` | Gives the same result for the same inputs | |
| `idempotent` | Safe to run twice | |

| Stage | What it added | Task guide |
| --- | --- | --- |
| Ring 1 | The first working version: search, answers with citations, and scoring | [milestone 02](../../dev/milestones/milestone-02-ring1-vertical-slice.md) |
| Ring 2 | PostgreSQL search, the HTTP API, and Google Cloud Run | [milestone 03](../../dev/milestones/milestone-03-ring2-production-engineering.md) |
| Ring 3 | The answer graph, ticket requests with approval, and security checks | [milestone 04](../../dev/milestones/milestone-04-ring3-orchestration-governance.md) |
| Ring 4 | The judge and the self-improvement loop | [milestone 05](../../dev/milestones/milestone-05-ring4-self-improvement-loop.md) |
| Ring 5 | Answer review, request time limits and model-call counts | [milestone 06](../../dev/milestones/milestone-06-ring5-answer-review.md) |
| Ring 6 | Readiness for new readers: CI, prompt files, MCP and reviews | [milestone 08](../../dev/milestones/milestone-08-ring6-ready-for-readers.md) |
| Ring 7 | A loop that improves the prompt files, and the coding-agent loop parked | [milestone 09](../../dev/milestones/milestone-09-ring7-prompt-loop.md) |

## The records

"Replaced in part by" names a later record that changes part of this one. The rest still holds.

| Record | What it decides | Replaced in part by |
| --- | --- | --- |
| [ADR-0001](0001-vector-store-chroma.md) | Search Chroma's files on disk with the hash search model, so the first version needs no servers. | ADR-0005 |
| [ADR-0002](0002-framework-free-loop.md) | Run the first version as a plain Python loop, and add LangGraph later. | ADR-0009, in full |
| [ADR-0003](0003-llm-grounded-answerer.md) | Let a language model write each answer from the passages found; keep the offline fallback as a comparison. | |
| [ADR-0004](0004-bounded-autonomy-fail-closed.md) | Hand off any request for a change before any search, look-up or model call. | Extended by ADR-0010 |
| [ADR-0005](0005-served-pgvector-store.md) | Put every store behind one interface, so that PostgreSQL with pgvector can replace Chroma. | ADR-0007 |
| [ADR-0006](0006-http-surface-fastapi.md) | Serve DeployDesk over HTTP with a thin FastAPI layer around the same answer code. | |
| [ADR-0007](0007-cloud-run-cloud-sql-socket-private-access.md) | Connect Cloud Run to Cloud SQL through a socket, and keep the service private. | |
| [ADR-0008](0008-local-embedding-model.md) | Add the bge-small search model, which runs on the machine, beside the hash search model. | |
| [ADR-0009](0009-langgraph-orchestrator.md) | Run the answer steps as a LangGraph workflow, with the same behaviour as before. | |
| [ADR-0010](0010-write-path-governance.md) | Save a request for a change as a ticket request, and run it once, only after a person approves. | |
| [ADR-0011](0011-runtime-validator.md) | Let code send a draft back for another search when evidence is missing, within the same limits. | |
| [ADR-0012](0012-governance-schema-migration.md) | Create the ticket-request tables with a separate setup command, not while answering requests. | |
| [ADR-0013](0013-deterministic-injection-escalation.md) | Stop two kinds of hostile request before any model call. | |
| [ADR-0014](0014-stale-account-data.md) | Judge an account record's age against the newest date in its file, not against today. | |
| [ADR-0015](0015-offline-llm-judge.md) | Grade saved answers with a judge model after a run, never during a request. | ADR-0016 |
| [ADR-0016](0016-retrieved-set-judge.md) | Show the judge every passage found and the account facts, not only the cited passages. | |
| [ADR-0017](0017-retrieval-supersession.md) | Rank a replaced policy's passages below those of its replacement. | ADR-0018 |
| [ADR-0018](0018-retrieval-rank-fusion.md) | Combine the meaning ranking and the word ranking by position, not by score. | |
| [ADR-0019](0019-chunk-summary-retrieval.md) | Put one checked summary line before each passage when loading Chroma with the bge-small model. | ADR-0020 |
| [ADR-0020](0020-postgresql-summary-load-record.md) | Keep a record of each PostgreSQL load, so that PostgreSQL loads can use summaries too. | |
| [ADR-0021](0021-self-improvement-loop.md) | Keep diagnoses and proposed fixes for failed questions as saved files. | ADR-0023, in full |
| [ADR-0022](0022-runtime-model-provider-registry.md) | Choose the model provider from settings at run time, separately for answers and the judge. | |
| [ADR-0023](0023-proposal-intent-and-case-views.md) | Keep a proposed fix apart from the applied change, with a short worksheet for the person. | ADR-0024, ADR-0041 |
| [ADR-0024](0024-planner-prompt-and-plan-review.md) | Show the person the exact prompt that the implementer will get, before they approve it. | ADR-0043, in full |
| [ADR-0025](0025-implementer-branch-and-return-check.md) | Keep the implementer's work uncommitted on a branch until a person reviews it. | ADR-0043, in full |
| [ADR-0026](0026-answerer-and-judge-models.md) | Answer with Anthropic Sonnet 5, and judge with Anthropic Opus 5. | ADR-0043, the judge's model; ADR-0044, the answer model |
| [ADR-0027](0027-separate-regression-and-comparison-sets.md) | Keep closed questions in their own file, apart from the before-and-after comparison. | ADR-0030, ADR-0042 |
| [ADR-0028](0028-detach-self-improvement-loop.md) | Move the self-improvement loop into its own package. | ADR-0043, the loop's check in CI |
| [ADR-0029](0029-optional-request-text-logging.md) | Let a setting add the question and answer text to request logs; it is off by default. | ADR-0046, what the log line holds with the setting on. ADR-0029 has no Status line. Its commit date is 2026-09-06. |
| [ADR-0030](0030-fixed-comparison-dataset.md) | Use a fixed copy of the question set for before-and-after comparisons. | |
| [ADR-0031](0031-request-time-limits-and-model-call-counts.md) | Check the time left before each model call, and count the model calls and their tokens. | ADR-0032 |
| [ADR-0032](0032-cut-off-replies-and-repair-allowances.md) | Give a cut-off answer one retry with a larger output limit, inside its existing repair. The summary writer retries the same way; the judge keeps its ordinary limit. | |
| [ADR-0033](0033-standalone-reviewer-and-critique-cap.md) | Build answer review as its own module first, with a limit on the critique's length. | ADR-0034 |
| [ADR-0034](0034-review-after-code-checks.md) | Review only checked drafts, within the existing request limits. | |
| [ADR-0035](0035-deliver-checked-drafts-when-review-fails.md) | Send the checked draft when answer review fails, marked as not reviewed. | |
| [ADR-0036](0036-download-embedding-model-during-image-build.md) | Download the bge-small search model while building the image, not when the service starts. | |
| [ADR-0037](0037-deployed-search-cutover-and-rollback.md) | Switch the deployed search to the bge-small model during a pause, with a way back. | |
| [ADR-0038](0038-packaged-prompts-and-default-escaping.md) | Keep prompts in package files, and escape inserted text unless the code marks it as trusted. | |
| [ADR-0039](0039-offline-commands-inside-agent-package.md) | Keep the offline commands inside the installed package, apart from the request code. | |
| [ADR-0040](0040-local-mcp-proposals.md) | Offer search, account reads and ticket requests to a local MCP client, which can't approve them. | |
| [ADR-0041](0041-remove-unused-patch-first-commands.md) | Remove loop commands that read records which were never saved. | |
| [ADR-0042](0042-require-answer-support-to-close-paid-cases.md) | Close a paid improvement case only when the judge finds the answer supported. | |
| [ADR-0043](0043-park-coding-agent-loop-and-improve-prompts.md) | Stop running the coding-agent loop in CI, and build a loop that edits only the prompt files, with a person approving each prompt edit. | ADR-0044, the answer model; ADR-0048, the handoff check of a question a person judged |
| [ADR-0044](0044-answer-with-sonnet-5-5.md) | Answer with Anthropic Sonnet 5.5, and record the answer model in every saved answer. | ADR-0045, the reading before the draw |
| [ADR-0045](0045-hold-out-only-questions-the-judge-passes.md) | Hold out only questions the judge passes, and have a person check only the answers it fails. | |
| [ADR-0046](0046-request-log-carries-the-evidence.md) | With the text setting on, log the passages, look-up records, citations and confidence too. Give every log line a request id, the prompt version and the answer model. | |
| [ADR-0047](0047-review-on-a-local-page-and-save-choices-in-the-history.md) | Review the prompt loop's failures on a page served only to the person's own machine, and save each choice in the history file. | |
| [ADR-0048](0048-score-handoffs-against-a-persons-judgment.md) | In a retest, score the handoff of a frozen 53 eval question against a person's judgment, where one exists. | |

A new record starts from [the template](0000-adr-template.md) and follows
[the writing guide](../../dev/skills/write-adr.md).
