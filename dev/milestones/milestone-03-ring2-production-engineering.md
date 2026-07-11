# Milestone 03 — Ring 2: Production engineering + deploy

**Ring / deliverable:** Ring 2 — the Ring 1 grounded agent, unchanged in behavior, running on a **served vector store (Postgres + pgvector)** over a corpus large enough for retrieval metrics to be valid, behind a **thin HTTP service**, **containerized**, and **deployed to GCP Cloud Run**.
**Exit criteria:**
- Retrieval runs on **served pgvector** with **no eval regression** vs. Chroma, over a corpus large enough that retrieval metrics are actually valid (`k < corpus_chunks`).
- The agent is **reachable over HTTP, containerized, and deployed to Cloud Run**, config via env vars only, with **p50 latency + cost/run captured**.
- **Fail-closed bounded autonomy still holds over the HTTP surface** — asserted by a test that a write/refund intent escalates via the API.

**Two decisions I pre-made (override at kickoff if you disagree — you arbitrate):**
1. **Extract a store seam first, then migrate behind it, holding embeddings constant.** `retrieve()` calls Chroma inline today, so the swap can't just target an adapter — the adapter doesn't exist. Ring 2 first extracts a `VectorStore` seam (T2a, behavior-preserving), then adds the pgvector impl behind it (T2b). The seam sits at the **embedding boundary**: `retrieve()` embeds the query and hands the vector to the store, so both stores receive the identical embedding and a store swap *cannot* change embeddings. Any metric delta is therefore attributable to the store alone; a real embedding-model upgrade, if wanted, is a **separate, separately-evaluated** step — never coupled into the migration diff.
2. **Introduce a thin FastAPI surface, not LangGraph.** Cloud Run needs an HTTP server + health check, so FastAPI earns its place now. There is still no branching, so orchestration does **not** — the single-pass loop stays; LangGraph waits for Ring 3 where write-paths and tool-chaining make branching real. The route is transport over the *same* `answer_query`, so the fail-closed escalation check keeps running below it.

> Read `AGENTS.md` + this file in the implementer. One box = one session; split anything too big at kickoff. Do **T0 first** — every retrieval number in the repo is hollow until it lands.

---

## Tasks

- [x] **T0 — Grow the DeployDesk corpus (eval-validity prerequisite; do first)**
  - Tool: VS Code (you own the domain; don't outsource corpus authoring to the LLM).
  - Why first: at `k ≥ corpus_chunks`, retrieval returns (nearly) everything, so retrieval/faithfulness numbers can't discriminate. The corpus must make each query's gold chunk a *proper subset* selected by retrieval before any metric means anything.
  - Steps: extend the existing fictional B2B SaaS billing/subscription corpus; stay public/synthetic; keep it internally consistent (the proration/refund/dunning traps must survive expansion).
    ```bash
    # data/corpus/*.md -> grow to a size where gold chunks are a small subset at the k in use.
    #   Add depth (edge cases, adjacent policies) rather than unrelated domains.
    # Keep data/data-sources.md (public-source log) current.
    ```
  - Done when: corpus chunk count comfortably exceeds retrieval `k`; each eval query has a known-correct chunk that is not trivially always-retrieved; committed.

- [x] **T1 — Expand the eval set + re-baseline on the larger corpus**
  - Tool: implementer + `eval-runner` skill.
  - Steps: grow the labeled set alongside the corpus so retrieval evals exercise *real* selection, and regenerate the extractor baseline row against the bigger corpus.
    ```bash
    # evals/datasets/ring1_cases.jsonl -> add cases whose gold chunks are a small subset;
    #   keep the four buckets (in-corpus / escalate / needs-tool / adversarial trap).
    # src/eval.py -> retrieval eval now asserts gold-chunk selection, not "something came back".
    python -m src.eval --report
    ```
  - Done when:
    - [x] retrieval eval asserts on gold-chunk selection over the expanded corpus
    - [x] extractor baseline row regenerated
    - [x] new reference numbers (retrieval hit-rate, groundedness, escalation P/R) recorded in `LEARNINGS.md`
    - [x] committed

- [x] **T1b — Repo tooling baseline: make the DoD enforceable (lint · type-check · documented test command)**
  - Tool: implementer + VS Code.
  - Why: AGENTS.md's Definition of Done requires "lint + type-check clean" on every change, but **no linter or type-checker is configured** — that gate is currently vacuous. And the pytest invocation is documented nowhere (not README, not pyproject), so "run the tests" is tribal knowledge. Stand these up **before** the code tasks (T2a onward) so every task below is actually gated. These are Ring 2 production-engineering must-haves (pytest, type hints, lint) landing at the front, where they pay off across the ring.
  - Design decision (locked): the tooling lives in the canonical command surfaces AGENTS.md already names — **pyproject / Makefile / README** — not in a tool-specific agent file (`CLAUDE.md`). One source of truth means Codex, Claude Code, and a human all read the same commands, and it honors the repo's own "commands come from pyproject / Makefile / README; don't invent them" rule. Python-native trio: **ruff** (lint) · **mypy** (type-check) · **pytest**. This resolves the DoD honestly — make the gate real rather than record that it's missing.
  - Steps:
    ```toml
    # pyproject.toml
    #   [tool.ruff]                -> lint rules + target-version (formatting optional)
    #   [tool.mypy]                -> type-check; pragmatic start (stricter on src/, lenient on tests/)
    #   [tool.pytest.ini_options]  -> testpaths=["tests"], addopts — this IS the documented invocation
    #   [project.optional-dependencies].dev -> ruff, mypy, pytest (pinned)
    ```
    ```make
    # Makefile — the named entry points AGENTS.md expects to exist
    #   test:      pytest -q
    #   lint:      ruff check .
    #   typecheck: mypy src
    #   check:     lint typecheck test     # the DoD gate as one command
    ```
    ```bash
    pip install -e ".[dev]"
    make check        # bring the CURRENT tree green (fix or explicitly ignore existing findings)
    # README.md -> "Running tests & checks" section: `make check` + the individual targets
    ```
  - Done when:
    - [x] ruff + mypy configured in `pyproject.toml`; `make lint` and `make typecheck` run and **pass on the current tree** (fix or explicitly `# noqa`/ignore pre-existing findings — don't leave the gate red)
    - [x] pytest invocation documented (`[tool.pytest.ini_options]` + Makefile `test` + README) — no more tribal knowledge
    - [x] `make check` runs lint + type-check + tests as the single DoD gate
    - [x] LEARNINGS.md notes the gate is now live (the DoD line is backed by real tooling)
    - [x] staged for commit (not committed per session request)
  
   [x] T2a — Extract the VectorStore seam (behavior-preserving refactor)
  - Tool: implementer + VS Code.
  - Why: `retrieve()` currently instantiates the Chroma client, queries the collection, and unpacks Chroma's result shape inline. There is nothing to swap pgvector *into* yet. This task creates the seam and moves the Chroma code behind it, changing **no behavior** — a clean diff whose whole job is that the eval numbers don't move.
  - Design decision (locked): the seam is a *candidate-retrieval* boundary, not a full-rerank boundary. `retrieve()` keeps the guards, the query embedding, the `k*4` over-fetch policy, the `_combined_score` lexical rerank, the top-k slice, and both log lines. The store only turns a query embedding into raw candidates.
  - Steps:
    ```python
    # src/retrieval/store.py -> the seam
    #   @dataclass Candidate: doc_id, chunk_id, text, distance
    #   class VectorStore(Protocol):
    #       def query(self, embedding: Sequence[float], n_results: int) -> list[Candidate]: ...
    #   Contract: empty store -> []; clamping n_results to what exists is the IMPL's concern
    #   (Chroma needs it — see the existing `min(candidate_count, stored_count)`; pgvector's LIMIT
    #   handles it for free). "Not ingested yet" -> raise a ValueError subclass so retrieve()'s
    #   documented `Raises: ValueError` contract is preserved.
    #
    # src/retrieval/chroma_store.py -> move the inline Chroma code here verbatim:
    #   PersistentClient + telemetry suppression; get_collection / InvalidCollectionException -> ValueError;
    #   count()+clamp; collection.query(...); _first_result_list unpacking -> list[Candidate].
    #
    # src/retrieve.py -> now store-agnostic:
    #   guards (blank query / k<=0 -> [] + retrieval_skipped log) stay ABOVE the store call;
    #   embed_text(query); candidate_count = max(k*4, k); store.query(embedding, candidate_count);
    #   _combined_score rerank + sort + [:k]; retrieval_completed log. No `import chromadb` here anymore.
    ```
    ```bash
    pytest -q   # the existing Ring 1 retrieval + eval suite must pass UNCHANGED (pure refactor)
    ```
  - Done when:
    - [x] Chroma logic lives behind `VectorStore`; `src/retrieve.py` no longer imports `chromadb`
    - [x] `retrieve()` signature, `Raises: ValueError` contract, and both log events (`retrieval_skipped` / `retrieval_completed`) are unchanged
    - [x] the existing eval + retrieval suite passes with **no metric delta** (this is the acceptance signal for a behavior-preserving refactor)
    - [x] ADR added: `docs/adr/0005-served-pgvector-store.md` (Context: Ring 1's local Chroma isn't served / not production-representative · Decision: serve retrieval from Postgres + pgvector behind a `VectorStore` seam · Alternatives: stay on Chroma (served mode), Qdrant/Weaviate, FAISS · Consequences: Postgres is one dependency to run; pgvector operator must match Chroma's squared-L2 metric — see T2b). Author it here, where the seam commits the repo to the migration; link it from ARCHITECTURE.md
    - [x] `docs/ARCHITECTURE.md` updated in-change (store seam added; retrieval flow now embed → `store.query` → rerank; links the ADR)
    - [x] staged for commit (not committed per session request)

- [x] **T2b — pgvector implementation behind the seam**
  - Tool: implementer + VS Code.
  - Design decision (locked): **Chroma's collection uses the default space.** `ingest_corpus` calls `get_or_create_collection(COLLECTION_NAME)` with no `metadata={"hnsw:space": ...}`, so the metric is Chroma's default **`l2`, which is *squared* L2**. The pgvector parity target is therefore L2: column opclass `vector_l2_ops`, distance operator `<->`. One catch to reconcile explicitly: pgvector's `<->` returns **Euclidean** L2 (not squared), so before the distance reaches `_combined_score` either square it to match Chroma's scale, **or** confirm `_combined_score` uses the distance only for monotonic ranking (squaring preserves order, so a pure ranking use is unaffected) — decide which, don't leave it implicit.
  - Design decision (locked): **mirror ingest idempotency.** `ingest_corpus` deletes and recreates the collection on re-ingest; the pgvector ingest path must be equally repeatable (truncate/replace the table) so `python -m src.ingest` is safe to re-run.
  - Steps:
    ```python
    # src/retrieval/pgvector_store.py -> VectorStore impl on Postgres + pgvector
    #   psycopg connection from DATABASE_URL; table (doc_id, chunk_id, text, embedding vector(N))
    #   index: USING hnsw (embedding vector_l2_ops)   # match Chroma default l2 space
    #   SELECT doc_id, chunk_id, text, embedding <-> %s AS distance
    #     # <-> = Euclidean L2; Chroma default l2 = SQUARED L2. Square here (distance*distance) to match
    #     # Chroma's scale, UNLESS _combined_score only ranks monotonically on distance — verify which.
    #   ORDER BY distance LIMIT n_results  -> list[Candidate]
    #
    # src/config.py  -> select store from VECTOR_STORE (chroma | pgvector); read DATABASE_URL
    # src/ingest.py  -> ingest into the configured store; SAME embed_texts() output (no re-embed change);
    #                   replace-on-reingest to mirror Chroma's delete_collection + recreate
    # docker-compose.yml -> local postgres w/ the pgvector image, for dev + tests
    ```
    ```bash
    pip install "psycopg[binary]" pgvector
    docker compose up -d db
    python -m src.ingest            # populate pgvector with the SAME embeddings as Chroma
    pytest -q                       # retrieval + eval suite parametrized over both stores
    ```
  - Done when:
    - [x] pgvector impl sits behind the same `VectorStore` protocol; store chosen via `VECTOR_STORE` env var
    - [x] on the identical corpus + hash embeddings, pgvector reproduces Chroma's ranking (parity test: same top-k chunk ids on a fixture query set) and the eval suite shows **no regression**
    - [x] uses `vector_l2_ops` / `<->` to match Chroma's default squared-L2 space, with the squared-vs-Euclidean scale reconciled (squared, or confirmed monotonic-only); the decision is recorded in `LEARNINGS.md`
    - [x] `python -m src.ingest` is re-runnable against pgvector (replace-on-reingest), matching Chroma's behavior
    - [x] local bring-up reproducible via `docker compose`; `DATABASE_URL` + `VECTOR_STORE` via env only
    - [x] `docs/ARCHITECTURE.md` updated in-change (pgvector impl + store selection)
    - [x] staged for commit (not committed per session request)

- [x] **T3 — Thin FastAPI surface: `POST /query` + `GET /health`**
  - Tool: implementer + VS Code.
  - Steps: wrap the existing loop; the route must reach `answer_query` (and therefore the fail-closed check) via the same path the CLI uses — no shortcut to retrieval/tools around the escalation gate.
    ```python
    # src/app.py -> FastAPI
    #   POST /query {question} -> answer_query(question, client=...) -> Answer (JSON)
    #   GET  /health          -> 200 when ready, 503 when degraded + store connectivity body
    ```
    ```bash
    pip install fastapi uvicorn
    uvicorn src.app:app --reload
    ```
    Test (`tests/test_app.py`): a refund-issue request over HTTP returns `needs_escalation=true` and performs no action; a normal question returns cited answers identical to the CLI.
  - Done when:
    - [x] `/query` returns schema-valid, cited answers matching the CLI for the same inputs
    - [x] `/health` reports readiness including store connectivity, with degraded readiness as HTTP 503
    - [x] fail-closed escalation asserted **over HTTP** by test
    - [x] ADR added: `docs/adr/0006-http-surface-fastapi.md` (Context: Cloud Run needs an HTTP server + health check; the loop is still single-pass, no branching · Decision: thin FastAPI wrapper over `answer_query`, orchestration framework deferred · Alternatives: adopt LangGraph now, Flask, a bare ASGI handler · Consequences: LangGraph lands in Ring 3 where write-paths/tool-chaining make branching real — this ADR is why one framework arrives and the other doesn't). Link it from ARCHITECTURE.md
    - [x] `docs/ARCHITECTURE.md` updated in-change (service module + request flow; links the ADR)
    - [x] staged for commit (not committed per session request)

- [x] **T4 — Containerize + env-var config (+ `.env.example`)**
  - Tool: implementer + VS Code.
  - Steps: one Dockerfile; all config from the environment; no secrets baked into the image. Consolidate the env surface introduced across the ring into a single documented `.env.example`.
    ```bash
    # Dockerfile     -> python:3.x-slim, install, run uvicorn on $PORT
    # .dockerignore  -> exclude .venv, .chroma, local .env, fixtures not needed at runtime
    # Config via env only: LLM_API_KEY, DATABASE_URL, VECTOR_STORE, RETRIEVE_K, PORT
    # .env.example   -> every var above with safe placeholders (NO real secrets); the single
    #                   source the README env table and `docker run --env-file` both derive from
    docker build -t deploydesk .
    docker run --env-file .env -p 8080:8080 deploydesk
    ```
  - Done when: `docker build` + `docker run` serves the API locally from env-only config; `.env.example` lists every var the app reads (placeholders only); no secret present in the image or source; committed.

- [x] **T5 — Structured request logging (proto-observability)**
  - Tool: implementer + VS Code.
  - Steps: one structured (JSON) log line per request; full Langfuse tracing stays a later ring.
    ```python
    # src/obs.py -> JSON logger; per request emit:
    #   {query, retrieved_chunk_ids, tool_calls, escalated, latency_ms}
    #   NO secrets / PII in logs.
    ```
  - Done when: each request emits one structured line with the trace fields; a test asserts the escalation decision and latency are logged; committed.

- [x] **T6 — Prepare the Cloud Run deploy (human runs it); then capture latency + cost**
  - Tool: implementer + VS Code (+ `gcloud`).
  - Boundary (locked): the implementer prepares and **locally verifies** the deploy, then stops. It does **not** run `gcloud run deploy` — that command publishes a public, billable resource and is human-run (see AGENTS.md guardrail). GCP (project, billing, Cloud SQL, secrets) is already provisioned; do not add setup steps.
  - Steps — implementer prepares:
    ```bash
    # 1. Prove the container serves LOCALLY against the real config surface:
    docker build -t deploydesk .
    docker run --env-file .env -p 8080:8080 deploydesk
    curl localhost:8080/health          # ready incl. store connectivity
    curl -X POST localhost:8080/query -d '{"question":"..."}'   # cited answer
    # 2. Write the exact deploy command into the README deploy section (NOT executed),
    #    with every flag filled in and a one-line note on what each does:
    #    gcloud run deploy deploydesk --source . \
    #      --project deploydesk --region europe-central2 --max-instances 1 \
    #      --add-cloudsql-instances deploydesk:europe-central2:deploydesk-pg \
    #                                               # the DATABASE_URL secret uses host=/cloudsql/...
    #      --set-env-vars VECTOR_STORE=pgvector,RETRIEVE_K=8,DEPLOYDESK_LLM_MODEL=claude-haiku-4-5-20251001 \
    #      --set-secrets DATABASE_URL=deploydesk-db-url:latest,LLM_API_KEY=deploydesk-llm-key:latest \
    #      --no-allow-unauthenticated               # private. Public access waits for auth + spend controls.
    ```
  - Then — human runs the deploy, and hands the results back:
    ```bash
    # Human reviews the prepared command (project? secrets? DB host shape matches the flag? private?) and runs it.
    # Then: hit the deployed /health and a live /query; record p50 latency + cost/run.
    ```
  - Done when (implementer):
    - [x] `docker build` + `docker run` serve `/health` and `/query` locally from env-only config; a refund/write intent still escalates over HTTP
    - [x] the exact `gcloud run deploy` command is written into the README deploy section, every flag resolved — DB-connection flag matches the secret's host shape and the DB ADR, `LLM_API_KEY` (not the legacy `ANTHROPIC_API_KEY`) is the mapped var, deploy is `--no-allow-unauthenticated` — and is **not executed**
    - [x] staged for commit (not committed per session request)
  - Done when (human-run, after deploy):
    - [x] deploy run by the human; deployed `/health` + a live `/query` return a cited answer
    - [x] **p50 latency + cost/run captured** and noted for the README results table

- [x] **T6b — Extract `src.ingest` as a first-class command (separate from eval)**
  - Tool: implementer + VS Code.
  - Why: `python -m src.eval` currently doubles as ingest ("refreshes the store before running cases"). T6's prod-population step is a *second, non-eval caller* of ingestion — the real build-then-extract trigger. Coupling "populate the store" with "run the test suite" is a smell: a deploy shouldn't seed prod by running evals. Extract the one shared ingest path; eval calls it, not the reverse.
  - Steps:
    ```python
    # src/ingest.py -> `python -m src.ingest`
    #   ingest_corpus into the CONFIGURED store (VECTOR_STORE: chroma | pgvector), replace-on-ingest.
    #   This is the SINGLE ingest implementation.
    # src/eval.py -> its "refresh store" step now CALLS this path (DRY) — do not keep a second copy.
    # Config from env (VECTOR_STORE, DATABASE_URL); optional --store / --database-url overrides.
    ```
    ```bash
    python -m src.ingest                                   # local chroma
    VECTOR_STORE=pgvector DATABASE_URL=... python -m src.ingest   # served pgvector
    pytest -q   # eval still green via the shared path
    ```
  - Done when:
    - [x] `python -m src.ingest` populates the configured store (chroma + pgvector), replace-on-ingest
    - [x] `eval` calls the shared ingest path — one implementation, no duplication (DRY)
    - [x] a test asserts ingest populates the store and replaces on re-run; `make check` green
    - [x] `docs/ARCHITECTURE.md` updated in-change (new ingest module + its callers)
    - [x] staged for commit (not committed per session request)

- [x] **T7 — README run path + migration numbers + close**
  - Tool: VS Code (+ implementer for the write-up).
  - Steps: make the repo runnable by a stranger, and close the three gaps this ring surfaced — stale intro, missing prod-population step, results table to fold in.
    ```bash
    # README.md, assembled as one coherent run path:
    #   1. Intro REWRITE: Ring 1 framing is stale — describe the Ring 2 end-state (served pgvector
    #      + deployed HTTP service on Cloud Run), not "Ring 1 local vertical slice".
    #   2. business-framed problem -> architecture pointer
    #   3. ≤3-command local run, now using the T6b command:
    #        docker compose up -d db  ->  python -m src.ingest  ->  serve / query
    #   4. env-var table (from .env.example)
    #   5. deploy section: the T6-prepared gcloud command + live URL once deployed, AND the
    #      PROD-POPULATION step that is currently missing — before the first /query, ingest into
    #      Cloud SQL through the Auth Proxy:
    #        cloud-sql-proxy deploydesk:europe-central2:deploydesk-pg   # terminal A
    #        VECTOR_STORE=pgvector DATABASE_URL='postgresql://postgres:<pw>@127.0.0.1:5432/deploydesk' \
    #          python -m src.ingest                                     # terminal B
    #      (use the `postgres` credentials, NOT the local-compose deploydesk:deploydesk.)
    #   6. results table: fold in the Ring 2 numbers (parity + p50 latency + cost/run)
    #   7. "Running tests & checks" already added in T1b; link, don't restate
    git add -A && git commit -m "ring2: pgvector + service + container + deploy + docs"
    git tag -a m3-ring2 -m "Ring 2 complete: served store + HTTP + container + Cloud Run"
    ```
  - Done when:
    - [x] intro reflects the Ring 2 end-state, not Ring 1
    - [x] local run path uses `python -m src.ingest` (not eval-as-ingest)
    - [x] deploy section documents the prod-population step (Cloud SQL Auth Proxy + `python -m src.ingest`, `postgres` creds)
    - [x] Ring 2 results table present (parity + latency + cost)
    - [x] a fresh engineer runs it in 10–15 min from the README; tagged `m3-ring2`

- [x] **T8 — Optional hardening (only if T0–T7 are done; never at their expense)**
  - Tool: implementer + VS Code.
  - Steps: pick up only with time to spare — don't let CI setup eat the ring.
    ```bash
    # CI: run `make check` on push (lint + type-check + tests — the gate T1b already established)
    # Basic rate limiting on /query
    # Basic auth in front of /query
    ```
  - Completed: GitHub Actions runs the canonical `make check` gate on push and pull requests;
    a repository test pins its Python version, dependency install, triggers, and gate command.
  - Deferred: rate limiting and application authentication stay for Ring 3 security/governance.
    The Cloud Run service remains private (`--no-allow-unauthenticated`) until those controls
    have a product-approved design, rather than adding partial request-path controls here.
  - Done when: attempted items are green in CI and tested; skipped items are explicitly left for
    a later ring, not half-built.

---

## Learnings (append as you go → copy durable ones to LEARNINGS.md)
- Carried from Ring 1: retrieval metrics are invalid when `k ≥ corpus_chunks`; the corpus must make gold chunks a real subset before any retrieval number counts. (Root cause of T0's ordering.)
- Carried from Ring 1: bounded autonomy is fail-closed and lives *below* the call interface; the new HTTP transport must inherit it, not re-implement it — the likeliest Ring 2 regression is a route that reaches retrieval/tools around the escalation gate.
- Carried from Ring 1: keep the deterministic extractor baseline row as a regression anchor across the corpus and store changes.
- Pre-committed for Ring 2: hold embeddings constant across the store swap so metric deltas are attributable to the store, not the embedding model.
- Found at Ring 2 kickoff: AGENTS.md's DoD promised "lint + type-check clean" with no tool behind it and no documented pytest command — a vacuous gate. Resolution: add ruff + mypy + pytest config in pyproject / Makefile / README (T1b) so the gate is real, rather than recording the gap in a tool file. Commands belong in the canonical surfaces, not `CLAUDE.md`.
- Pre-committed for Ring 2: `retrieve()` calls Chroma inline today, so extract the `VectorStore` seam (T2a) *before* adding pgvector (T2b). Put the seam at the embedding boundary — `retrieve()` embeds and passes the vector down — so both stores get the identical query embedding by construction.
- Watch for Ring 2: the Chroma collection is created via `get_or_create_collection` with no `hnsw:space`, so it's Chroma's default `l2` (**squared** L2). pgvector parity = `vector_l2_ops` / `<->`, but `<->` is Euclidean (non-squared) — square it to match Chroma's scale, or confirm `_combined_score` uses distance only for monotonic ranking. Parity-test top-k chunk ids, not just eval aggregates: an aggregate can stay flat while individual rankings move.
- 2026-07-11: the deploy command's Cloud SQL connector must match the `DATABASE_URL` host shape,
  secrets map to the application's primary configuration names, and Ring 2 stays private until an
  authentication gate and spend controls protect `/query`. ADR-0007 supersedes ADR-0005 for the
  Cloud SQL deployment connection; `gcloud run deploy` remains human-owned.
- 2026-07-11: CI invokes the existing `make check` gate rather than duplicating lint, type-check,
  and test commands. This keeps local and hosted quality expectations aligned while authentication
  and rate limiting remain an intentionally designed Ring 3 concern.

## Close checklist
- [ ] All tasks checked (T8 optional)
- [ ] Exit criteria met (pgvector parity on a valid corpus; HTTP + container + Cloud Run; fail-closed holds over HTTP)
- [ ] Ring 2 findings + stack decisions documented (pgvector behind the seam; embeddings held constant; thin FastAPI, no orchestration)
- [ ] `make check` (lint + type-check + tests) is green and documented — the DoD gate is real, not vacuous
- [ ] ADRs exist for the ring's eyebrow-raising picks (served pgvector store; thin FastAPI, orchestration deferred), linked from `docs/ARCHITECTURE.md`
- [ ] Durable lessons in LEARNINGS.md; migration + deploy numbers recorded
- [ ] Process retro (compound loop, step 5): classify this ring's reviewer misses / false-positives / implementer misses; for each recurring one apply the cheapest durable prevention (automate → fix the source → reviewer-check → log), upstream where possible, human-approved; prune any dead/false-firing check; record the reviewer-miss and false-positive counts
- [ ] Tagged `m3-ring2`
- [ ] `docs/ARCHITECTURE.md` reflects the ring's end-state (store adapter + service module + updated request flow)
- [ ] Kick off **M4 · Ring 3** in a new planning chat (security, governance + multi-step LangGraph orchestrator; write-path + audit land there)
