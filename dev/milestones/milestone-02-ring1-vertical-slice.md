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

- [x] **T2 — Grounded generation, with the extractor demoted to a labeled baseline**
  - Tool: implementer + VS Code.
  - Design decision (locked): the *product answerer* is an LLM that generates an answer
    strictly from retrieved context and cites it. The deterministic term-overlap extractor
    is **kept only as a labeled baseline** for the eval table (T5) — never as `answer_query`.
    Rationale: extraction cannot hallucinate by construction and cannot synthesise across
    chunks, so it can neither exhibit nor let us measure the grounding/faithfulness failures
    this ring exists to catch. Its safety (auditable, no fabrication) is real and is captured
    as the baseline row + a "when not to use an agent" note — not by replacing the model.
  - Steps:
```python
    # src/schema.py (Pydantic)
    #   Citation(doc_id, chunk_id)
    #   Answer(text, citations: list[Citation], confidence: float, needs_escalation: bool)
    #
    # src/llm.py     -> LLMClient wrapper: the ONE place the model is called.
    #
    # src/answer.py
    #   answer_query(question, *, client: LLMClient) -> Answer
    #     retrieve -> build context block from chunks -> client.generate(...) with the rule:
    #     "Answer ONLY from the provided context; cite the chunk ids you used; if the context
    #      doesn't cover it, set needs_escalation=true and do not guess." Parse into Answer,
    #     retry-on-parse-fail.
    #   baseline_extract(question) -> Answer   # term-overlap; BASELINE ONLY, labeled as such
```
    Inject `client` as a parameter (DI) so the product calls a real model while tests mock it.
    Tests (`tests/test_answer.py`) — hermetic, mock the client (`unittest.mock` / `monkeypatch`):
    - `answer_query` calls `client.generate` (assert the mock was invoked) — product path uses
      the model, not extraction.
    - **synthesis case**: a question whose answer needs two chunks combined (e.g. the proration
      rule in one doc + billing-cycle timing in another). Mocked model returns the synthesised
      answer citing both chunk ids; assert both citations present. Single-span extraction cannot
      satisfy this.
    - out-of-scope question -> `needs_escalation=true`, no fabricated policy.
    - schema-validity: every Answer parses; citations reference real chunk ids.
  - Done when (each asserted, not just output-shape):
    - [ ] `answer_query` invokes the LLM client on the product path (mock-verified)
    - [ ] the cross-chunk synthesis test passes (proves generation, not extraction)
    - [ ] out-of-scope escalates with no invented policy
    - [ ] Answers are schema-valid and cite real chunk ids
    - [ ] `baseline_extract` exists and is wired into the T5 harness as a labeled baseline, not as `answer_query`
    - [ ] committed

- [x] **T3 — Bounded tool calling (read-only action space)**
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

- [x] **T4 — Assemble the loop + a thin CLI (proto-observability)**
  - Tool: implementer + VS Code.
  - Steps: one clean entrypoint + a CLI, and log the trace (retrieved chunk ids, any tool calls, final decision). Full Langfuse observability is a later ring — structured logs are enough here.
    ```bash
    # src/cli.py -> `python -m src.cli "How does proration work on an upgrade?"`
    #   prints the answer, its citations, and a compact trace line.
    python -m src.cli "Can I get a refund after 40 days?"
    ```
  - Done when: end-to-end CLI answers a support question with citations and a readable trace; committed.

- [x] **T4b — Seed docs/ARCHITECTURE.md (one-time bootstrap; load `update-architecture` skill)**
  - Tool: implementer + `dev/skills/update-architecture.md`.
  - Trigger: the retrieve → generate → answer → CLI spine now exists (T4 done), so the module
    set is stable enough to document. This is the single creation event; every later structural
    change maintains the doc via the DoD rule, not by re-creating it.
  - Steps: follow the update-architecture template — plain-English summary, system-map
    flowchart, module responsibilities, request-lifecycle sequence diagram, one worked example
    tracing a real question end to end. Link per-function contracts to their docstrings; do not
    restate them.
  - Done when:
    - [x] docs/ARCHITECTURE.md exists and follows the skill's section order
    - [x] both mermaid blocks render (system map + lifecycle sequence)
    - [x] the worked example traces one real question hop-by-hop through the actual modules
    - [x] no section restates a docstring contract (it links instead)
    - [x] "Reflects: m2-ring1 (in progress)" present
    - [x] committed in the same change

- [x] **T5 — Eval dataset + harness (reuse the `eval-runner` skill)**
  - Tool: implementer + `eval-runner` skill from Ring 0.
  - Steps: build a small labeled set and score it. Cover four buckets so the numbers mean something:
    - answerable-in-corpus, out-of-scope→escalate, needs-tool, adversarial (refund/proration traps).
    ```bash
    # evals/datasets/ring1_cases.jsonl  -> ~25–40 {question, expected_docs, expects_escalation, expects_tool}
    # src/eval.py -> metrics: retrieval hit-rate, answer groundedness,
    #   escalation precision/recall, hallucination rate.
    python -m src.eval --report
    ```
  - Done when: the harness runs over all cases and emits a metrics table; committed with the eval set.

- [x] **T6 — Document failure modes with numbers + close**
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
- 2026-07-03: Keep Ring 1 answer generation deterministic until evals prove a
  live model is needed: schema-valid extractive answers can enforce citations
  and unsupported-question escalation without network calls or secrets.
- 2026-07-05: Enforce Ring 1 bounded autonomy before retrieval, tools, or model
  calls: state-changing requests should fail closed to escalation, while
  account data access flows through an explicit read-only tool allowlist.
- 2026-07-05: Bootstrap architecture docs only after the vertical slice stabilizes:
  document module flows and lifecycle examples, while keeping public contracts in
  source docstrings and pinning the doc shape with pytest.
- 2026-07-05: Keep Ring 1 evals deterministic and offline: score JSONL cases
  with code-based checks first, run the product path through a label-backed mock
  LLM, and report the extractor only as a separate baseline row.
- 2026-__-__: …

## Close checklist
- [x] All tasks checked
- [x] Exit criteria met (cited outputs; evals exist; failure modes documented with numbers)
- [x] Ring 1 findings + any stack decisions documented (Chroma; framework-free loop)
- [x] Durable lessons in LEARNINGS.md
- [ ] Tagged `m2-ring1`
- [ ] Kick off **M3 · Ring 2** in a new planning chat (production engineering + deploy; pgvector migration lands here)
- [x] docs/ARCHITECTURE.md reflects the ring's end-state (module map + lifecycle + worked example current)
