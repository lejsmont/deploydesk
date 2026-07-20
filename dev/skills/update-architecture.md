# Skill: update-architecture  (maintainer = implementer; enforced by reviewer)

Keep `docs/ARCHITECTURE.md` a true, ELI5 map of how the system fits together. Load
this skill only when the Definition of Done triggers it.

## When to load (the trigger)
The change does at least one of: adds / removes / renames a module; changes a
cross-module interaction; changes a public function's signature or contract.
If none of those changed, **skip** — do not touch the doc, do not record a no-op update.

## What the doc owns (and what it does not)
- **Owns:** a plain-English system summary, the module map(s), per-scenario flows, and
  one worked example per scenario.
- **Does NOT own:** per-function contracts. Those live in docstrings (single source of
  truth) — link to them, never restate them. A restated/stale contract is worse than none.
- Rule of thumb: if a single docstring could carry the fact, it belongs in the docstring.
  If the fact is a *flow between units*, it belongs here as a diagram + the example.

## Readability rules (these are what keep it usable)
1. **Split maps by altitude and audience.** One **runtime map** shows only the modules a
   request actually flows through (aim for ≤8 nodes). Push plumbing — config loaders,
   embedding helpers, thin CLI/eval shims — OUT of the runtime map into a footnote or the
   separate **build/eval map**. Never draw one graph with every module at once.
2. **When the runtime path is a compiled graph, draw its topology as its own map.** Mirror the  compiled graph 1:1 — every node, every real edge. Prefer generating it from `compiled.get_graph().draw_mermaid()` (it labels conditional edges with the router keys) and trimming `__start__`/`__end__`; hand-drawing misses edges. **Draw only real graph edges** — include error/short-circuit edges (an action routing straight to `validate`) and convergence onto one decision node, since those are exactly the branches the single-path scenario diagrams can't show together. A loop that lives *inside* a node (malformed-output repair under `max_parse_attempts`) is **not** a graph edge — keep it out of the topology; it belongs in that node's docstring. Give each router key a one-line human gloss in the prose beneath, not crammed into the diagram.
3. **One sequence diagram per scenario — never one mega-diagram.** Pick a *set* of
   scenarios chosen so that, together, they exercise every module. Each diagram is a single
   linear path, ≤6 participants, **no nested alt/opt/alt**. A branch = its own scenario.
4. **One worked example per scenario, aligned 1:1** — same order, same names as the
   sequence diagrams. The prose and the diagram must reinforce each other, not diverge.
5. **ELI5:** short sentences that name the data moving between units. Diagrams over
   paragraphs. A new engineer follows any single scenario in under a minute.

## Choosing the scenario set
List the modules, then pick the smallest set of scenarios whose union touches all of them.
For a support agent that typically means: (a) grounded happy path, (b) fail-closed
escalation on a write/refund request, (c) tool-augmented answer, (d) escalation on an
ungroundable / invalid-citation answer, plus one **developer flow** (ingest + eval). Add or
drop scenarios so coverage is complete — but resist adding scenarios that touch nothing new.

## Procedure
1. Diff the change against the doc: which map(s), scenario diagram(s), or example(s) is now
   wrong or missing a newly-touched module?
2. Update only those parts. Leave the rest byte-for-byte.
3. Regenerate any affected `mermaid` block and confirm it renders.
4. If a public contract changed: fix the **docstring** (source of truth); here, update only
   the flow/example, not a prose restatement of the contract.
5. Verify every module still appears in at least one map or scenario (coverage check).
6. Commit the doc edit in the **same change** as the code, so they never diverge.

---

## Template (copy this shape)

```markdown
# <System> — Architecture

## What it does
<2–4 plain sentences. No jargon.>

## Runtime map  (only what a request flows through — collapse plumbing)
```mermaid
flowchart LR
  User --> CLI
  CLI --> Loop[agent loop]
  Loop -. write/ungroundable .-> Escalate[escalate]
  Loop --> Retrieve --> Store[(vector store)]
  Loop --> Tools --> Fixtures[(fixtures)]
  Loop --> LLM
  Loop --> Answer[Answer + citations + trace]
%% plumbing (config load, embeddings, CLI/eval shims) omitted here — see Build/eval map
```

## Build / eval map  (offline, developer-facing)
```mermaid
flowchart LR
  Ingest --> Embeddings --> Store[(vector store)]
  Eval --> Loop[agent loop]
  Eval --> Baseline[extractor baseline]
  Eval --> Reports[(reports)]
```

## Module responsibilities
- `<module>` — <one line: what it owns / what it deliberately does not>. Contracts: its docstrings.
  <...one per module; link the path...>

## Scenarios
For each scenario: a short sequence diagram, then its worked example directly under it.

### S1 — Grounded answer (happy path)
```mermaid
sequenceDiagram
  actor User
  User->>CLI: question
  CLI->>Loop: question
  Loop->>Retrieve: query
  Retrieve->>Store: similarity search
  Store-->>Retrieve: top-k chunks
  Retrieve-->>Loop: chunks (ids)
  Loop->>LLM: context + question
  LLM-->>Loop: grounded answer + cited ids
  Loop-->>CLI: Answer
```
**Example:** *"<real question>"* → retrieves <doc> chunk → LLM answers only from it, cites the id → returns answered.

### S2 — Escalation on write intent (fail-closed before retrieval)
```mermaid
sequenceDiagram
  actor User
  User->>CLI: "issue a refund for cus_x"
  CLI->>Loop: question
  Loop-->>CLI: needs_escalation (no retrieval, no tools, no model)
```
**Example:** *"Please issue a refund for customer cus_acme"* → write-intent gate returns escalation before any retrieval or tool call.

### S3 — Tool-augmented answer
```mermaid
sequenceDiagram
  actor User
  User->>CLI: question with a fixture id
  CLI->>Loop: question
  Loop->>Tools: read-only lookup(id)
  Tools-->>Loop: fixture facts
  Loop->>LLM: context + tool facts + question
  LLM-->>Loop: grounded answer
  Loop-->>CLI: Answer
```
**Example:** *"<question naming an invoice/customer id>"* → tools return the fixture facts → LLM grounds the answer on chunks + facts.

### S4 — Escalation on ungroundable / invalid-citation
```mermaid
sequenceDiagram
  actor User
  User->>CLI: out-of-corpus question
  CLI->>Loop: question
  Loop->>Retrieve: query
  Retrieve-->>Loop: weak / no chunks
  Loop->>LLM: context + question
  LLM-->>Loop: answer fails citation validation
  Loop-->>CLI: needs_escalation
```
**Example:** *"<question the corpus doesn't cover>"* → retrieval returns nothing supporting → answer can't be grounded → escalates instead of guessing.

### S5 (developer) — Ingest + eval
```mermaid
sequenceDiagram
  participant Dev
  Dev->>Ingest: build corpus
  Ingest->>Embeddings: embed chunks
  Ingest->>Store: persist
  Dev->>Eval: run dataset
  Eval->>Loop: product path (mocked LLM)
  Eval->>Baseline: extractor baseline
  Eval->>Reports: metrics table
```
**Example:** offline run — ingest populates the store; eval scores JSONL cases through the mocked product path and the extractor baseline, writing the metrics report.

## Reflects: <ring / git tag>
```
