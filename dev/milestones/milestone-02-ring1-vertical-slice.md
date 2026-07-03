# Milestone 02 — Ring 1: Vertical slice + evals

**Ring / deliverable:** Ring 1 — grounded support agent over the DeployDesk corpus, with a bounded action space and an eval suite.
**Exit criteria:**
- Month 1: local agent answers over the (fictional) product docs with **traceable, cited outputs**.
- Month 2: **evals exist; core failure modes documented with numbers.**

**Two decisions I pre-made (override at kickoff if you disagree — you arbitrate):**
1. **Vector store = Chroma (local, persistent), not pgvector.** Zero infra, pure `pip`. Postgres/pgvector + Docker is deferred to **Ring 2**, where deploy already lands — standing it up now violates vertical-slice-first / no-premature-infra.
2. **Agent loop = framework-free Python, not LangGraph.** One `answer_query()` entrypoint you fully control and can eval cleanly. LangGraph earns its place when branching/state gets real (Ring 3–4). Keeping it framework-free now is the senior call for a slice you need to instrument and test.

> Read `AGENTS.md` + this file in the implementer. One box = one session; split anything too big at kickoff.

---

## Tasks

- [x] **T0 — Author the DeployDesk corpus + pin the action space (non-code, prerequisite)**
  - Tool: VS Code (you write this; don't outsource the domain to the LLM).
  - Steps: create the fictional B2B SaaS billing/subscription product's support corpus and freeze the discovery brief so every later task points at a fixed target.
    ```bash
    cd deploydesk
    mkdir -p data/corpus data/fixtures
    # Write 6–10 short markdown docs the agent will answer over, e.g.:
    #   plans-and-pricing.md  proration.md  refunds-policy.md  cancellation.md
    #   dunning-and-failed-payments.md  seats-and-upgrades.md  invoices.md
    # Keep them realistic and internally consistent — the refund + proration
    # rules are your deliberate "traps" for the eval set later.
    printf "# Discovery brief — DeployDesk support agent\n" > data/discovery-brief.md
    # In discovery-brief.md capture: who the agent serves, the bounded ACTION SPACE
    # (read-only lookups only in Ring 1; NO refunds/writes), and the escalation rule.
    ```
  - Done when: `data/corpus/` has the docs, `data/discovery-brief.md` defines the read-only action space + escalation rule; committed.

- [x] **T1 — Retrieval spine: ingest → chunk → embed → retrieve (+ test)**
  - Tool: implementer + VS Code.
  - Steps: build the RAG backbone against Chroma; assert retrieval quality with a real test, not "it runs."
    ```bash
    python -m venv .venv && source .venv/bin/activate
    pip install chromadb pydantic pytest
    pip install anthropic            # or your chosen LLM SDK; keep the client behind one module
    # src/ingest.py    -> load data/corpus/*.md, chunk, embed, persist to ./.chroma
    # src/retrieve.py  -> retrieve(query, k) -> list[Chunk(doc_id, chunk_id, text, score)]
    # tests/test_retrieve.py -> a known refund question returns a chunk from refunds-policy.md
    pytest -q
    ```
  - Done when: ingest persists; `retrieve()` returns ranked chunks with source ids; the retrieval test passes; committed.

- [ ] **T2 — Structured answer + grounded generation (the traceability win)**
  - Tool: implementer + VS Code.
  - Steps: define a typed answer and force the model to answer *only* from retrieved context, cite it, and escalate when unsupported.
    ```python
    # src/schema.py  (Pydantic)
    #   Answer(text, citations: list[Citation(doc_id, chunk_id)],
    #          confidence: float, needs_escalation: bool)
    # src/answer.py  -> answer_query(question) that retrieves, prompts with context,
    #   and returns a validated Answer. Prompt rule: "Use ONLY the provided context;
    #   if it doesn't cover the question, set needs_escalation=true and do not guess."
    ```
    Tests (`tests/test_answer.py`):
    - an in-corpus question returns a non-empty `citations` list pointing at the right doc;
    - an out-of-scope question sets `needs_escalation=true` and invents no policy.
  - Done when: answers are schema-valid and cite real chunk ids; the two tests pass; committed. *(This is the "traceable outputs" exit criterion and the antidote to the hallucinated-refund-policy failure.)*

- [ ] **T3 — Bounded tool calling (read-only action space)**
  - Tool: implementer + VS Code.
  - Steps: add fixture-backed lookups and enforce bounded autonomy — reads allowed, state-changing actions escalated, never executed.
    ```python
    # data/fixtures/subscriptions.json, invoices.json  (a few fake customers)
    # src/tools.py  -> get_subscription(customer_id), get_invoice(invoice_id)  # READ-ONLY
    #   Maintain an explicit ALLOWLIST; anything resembling a write/refund -> escalate.
    # Wire tool selection into answer_query().
    ```
    Tests: a question needing account data calls the correct tool; a request to *issue a refund* returns `needs_escalation=true` and performs no action.
  - Done when: tools resolve from fixtures, the allowlist holds, the refund-attempt escalates; tests pass; committed.

- [ ] **T4 — Assemble the loop + a thin CLI (proto-observability)**
  - Tool: implementer + VS Code.
  - Steps: one clean entrypoint + a CLI, and log the trace (retrieved chunk ids, any tool calls, final decision). Full Langfuse observability is a later ring — structured logs are enough here.
    ```bash
    # src/cli.py -> `python -m src.cli "How does proration work on an upgrade?"`
    #   prints the answer, its citations, and a compact trace line.
    python -m src.cli "Can I get a refund after 40 days?"
    ```
  - Done when: end-to-end CLI answers a support question with citations and a readable trace; committed.

- [ ] **T5 — Eval dataset + harness (reuse the `eval-runner` skill)**
  - Tool: implementer + `eval-runner` skill from Ring 0.
  - Steps: build a small labeled set and score it. Cover four buckets so the numbers mean something:
    - answerable-in-corpus, out-of-scope→escalate, needs-tool, adversarial (refund/proration traps).
    ```bash
    # data/evals/cases.jsonl  -> ~25–40 {question, expected_docs, expects_escalation, expects_tool}
    # src/eval.py -> metrics: retrieval hit-rate, answer groundedness,
    #   escalation precision/recall, hallucination rate.
    python -m src.eval --report
    ```
  - Done when: the harness runs over all cases and emits a metrics table; committed with the eval set.

- [ ] **T6 — Document failure modes with numbers + close**
  - Tool: VS Code (+ implementer for the write-up).
  - Steps: run evals, put the results table in `README.md`, and write the top 2–3 failure modes **with numbers** (e.g., "refund-policy trap: N% hallucination at baseline; escalation recall M%"). This is the Month-2 exit criterion.
    ```bash
    git add -A && git commit -m "ring1: eval report + failure-mode write-up"
    git tag -a m2-ring1 -m "Ring 1 complete: grounded slice + evals + numbers"
    ```
  - Done when: README shows the metrics table + failure modes with numbers; tagged `m2-ring1`.

---

## Learnings (append as you go → copy durable ones to LEARNINGS.md)
- 2026-07-01: Treat Ring 1 corpus policy as a tested fixture: a small pytest
  contract around required docs and read-only escalation scope prevents later
  retrieval/eval work from drifting off the fixed target.
- 2026-07-03: Keep Ring 1 retrieval deterministic: use Chroma persistence with
  local hash embeddings plus lexical reranking so tests do not depend on
  downloading an embedding model.
- 2026-__-__: …

## Close checklist
- [ ] All tasks checked
- [ ] Exit criteria met (cited outputs; evals exist; failure modes documented with numbers)
- [ ] Ring 1 findings + any stack decisions documented (Chroma; framework-free loop)
- [ ] Durable lessons in LEARNINGS.md
- [ ] Tagged `m2-ring1`
- [ ] Kick off **M3 · Ring 2** in a new planning chat (production engineering + deploy; pgvector migration lands here)
