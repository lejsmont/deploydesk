# DeployDesk - Architecture

## What it does
DeployDesk answers billing and subscription support questions for a fictional B2B SaaS.
It searches a fixed support corpus, adds any allowed read-only account facts, asks the model
to answer only from that context, and returns citations plus a compact trace. If the request
needs a write action or cannot be grounded, it escalates instead of guessing.

## System map
```mermaid
flowchart LR
  User[User] --> CLI[deploydesk/cli.py]
  CLI --> Config[config.py local runtime config]
  CLI --> Loop[answer_with_trace]
  CLI -. offline smoke path .-> Baseline[baseline_extract]
  Loop --> Gate[write-intent gate]
  Gate -. write/refund request .-> Escalation[needs_escalation]
  Gate --> Retrieve[retrieve.py]
  Retrieve --> Config
  Retrieve --> Chroma[(local Chroma store)]
  Ingest[ingest.py] --> Chroma
  Ingest --> Config
  Ingest --> Embed[embeddings.py]
  Retrieve --> Embed
  Loop --> Tools[tools.py read-only lookups]
  Tools --> Fixtures[(data/fixtures)]
  Loop --> LLM[llm.py LLMClient]
  LLM --> Config
  LLM --> Schema[schema.py AnswerRun]
  Baseline --> Schema
  Loop --> Schema
  Schema --> CLI
  Eval[eval.py] --> Dataset[(evals/datasets)]
  Eval --> Loop
  Eval --> Baseline
  Eval --> Reports[(evals/reports)]
```

## Module responsibilities
- [`src/deploydesk/cli.py`](../src/deploydesk/cli.py) - owns argument parsing and terminal rendering; answer behavior stays in the loop.
- [`src/deploydesk/config.py`](../src/deploydesk/config.py) - owns local runtime configuration helpers: optional `.env` loading and Chroma telemetry-log suppression.
- [`src/deploydesk/answer.py`](../src/deploydesk/answer.py) - owns the Ring 1 support loop and the labeled extractor baseline; per-function contracts live in its docstrings.
- [`src/deploydesk/retrieve.py`](../src/deploydesk/retrieve.py) - owns ranked corpus retrieval from the local Chroma collection.
- [`src/deploydesk/ingest.py`](../src/deploydesk/ingest.py) - owns corpus loading, chunking, embedding, and Chroma persistence for local runs.
- [`src/deploydesk/embeddings.py`](../src/deploydesk/embeddings.py) - owns deterministic local embeddings and tokenization shared by ingest, retrieval, and the baseline.
- [`src/deploydesk/tools.py`](../src/deploydesk/tools.py) - owns the read-only tool allowlist and synthetic fixture lookups; state changes are outside Ring 1.
- [`src/deploydesk/llm.py`](../src/deploydesk/llm.py) - owns the model boundary behind `LLMClient`, so tests can inject a mock.
- [`src/deploydesk/schema.py`](../src/deploydesk/schema.py) - owns typed answer, citation, and trace models consumed by CLI and later evals.
- [`src/cli.py`](../src/cli.py) - keeps the milestone's `python -m src.cli` command pointed at the package CLI.
- [`src/deploydesk/eval.py`](../src/deploydesk/eval.py) - owns Ring 1 JSONL eval loading, deterministic grading, baseline comparison, and Markdown report output.
- [`src/eval.py`](../src/eval.py) - keeps the milestone's `python -m src.eval --report` command pointed at the package eval runner.

## Request lifecycle
```mermaid
sequenceDiagram
  actor User
  participant CLI as deploydesk/cli.py
  participant Config as config.py
  participant Loop as answer_with_trace
  participant Tools as tools.py
  participant Retrieve as retrieve.py
  participant Chroma as Chroma
  participant LLM as LLMClient
  participant Schema as AnswerRun

  User->>CLI: "Can I get a refund after 40 days on a renewal?"
  CLI->>Config: load optional local .env
  CLI->>Loop: question
  alt request asks for a write/refund action
    Loop-->>Schema: escalation answer, no citations
  else read-only support question
    Loop->>Retrieve: query + k
    Retrieve->>Config: suppress Chroma telemetry logger
    Retrieve->>Chroma: similarity search
    Chroma-->>Retrieve: ranked chunk documents + metadata
    Retrieve-->>Loop: chunks with doc_id and chunk_id
    opt explicit fixture id in question
      Loop->>Tools: collect read-only account facts
      Tools-->>Loop: fixture-backed tool results
    end
    Loop->>LLM: instructions + chunks + tool results + question
    LLM->>Config: load optional local .env
    alt model output validates against retrieved citations
      LLM-->>Loop: grounded JSON answer
      Loop-->>Schema: answered AnswerRun
    else context missing, model error, or invalid citations
      Loop-->>Schema: escalation AnswerRun
    end
  end
  Schema-->>CLI: answer + citations + trace
  CLI-->>User: rendered response
```

## Worked example
Input: *"Can I get a refund after 40 days on a renewal?"*

1. `cli.py` receives the question, asks `config.py` to load optional local `.env` values, and calls `answer_with_trace`.
2. `answer_with_trace` checks the read-only boundary. This is an informational policy question, so it continues.
3. `retrieve.py` suppresses Chroma telemetry noise, searches Chroma, and returns refund-policy chunks such as `refunds-policy.md::chunk-0`, with source ids attached.
4. `tools.py` is skipped because the question has no explicit customer or invoice fixture id.
5. `answer_with_trace` sends the question, retrieved chunks, and empty tool-results block to `LLMClient`; the LLM boundary also loads local `.env` values before reading API credentials.
6. The model answers from the refund policy context: renewals are not refundable after the captured renewal charge, and it cites the refund-policy chunk id.
7. `schema.py` validates the answer and trace, then `cli.py` prints the answer, citations, and trace line.

If the input were *"Please issue a refund for customer cus_acme"*, the write-intent gate would return `needs_escalation` before retrieval, tools, or the model run.

## Reflects: m2-ring1 (in progress)
