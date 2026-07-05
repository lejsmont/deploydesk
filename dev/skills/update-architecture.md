# Skill: update-architecture  (maintainer = implementer; enforced by reviewer)

Keep `docs/ARCHITECTURE.md` a true, ELI5 map of how the system fits together. Load
this skill only when the Definition of Done triggers it.

## When to load (the trigger)
The change does at least one of: adds / removes / renames a module; changes a
cross-module interaction; changes a public function's signature or contract.
If none of those changed, **skip** — do not touch the doc, do not record a no-op update.

## What the doc owns (and what it does not)
- **Owns:** a plain-English system summary, the module map, cross-module flows, the
  request lifecycle, and one worked example traced end to end.
- **Does NOT own:** per-function contracts. Those live in docstrings (single source of
  truth) — link to them, never restate them. A restated/stale contract is worse than none.
- Rule of thumb: if a single docstring could carry the fact, it belongs in the docstring.
  If the fact is a *flow between units*, it belongs here as a diagram + the example.

## Structure (keep this order; keep it short)
1. **What it does** — 2–4 sentences, ELI5. No jargon.
2. **System map** — one `mermaid` flowchart: modules + who-calls-whom.
3. **Module responsibilities** — one line each: what it owns / what it deliberately does not.
4. **Request lifecycle** — one `mermaid` sequence diagram for the canonical path, plus the
   escalation branch.
5. **Worked example** — one real input traced hop by hop, showing the data at each step.
6. **Reflects:** `<ring / git tag>` — one line, so a reader knows how current it is.

## Procedure
1. Diff the change against the doc: which of {system map, module responsibilities,
   lifecycle, worked example} is now wrong?
2. Update only those parts. Leave the rest byte-for-byte.
3. Regenerate any affected `mermaid` block and confirm it renders.
4. If a public contract changed: fix the **docstring** (source of truth); in this doc,
   update only the *flow/example*, not a prose restatement of the contract.
5. Commit the doc edit in the **same change** as the code, so they never diverge.

## Style bar
A new engineer follows it in ~5 minutes. Diagrams over paragraphs. One concrete example
beats three abstractions. Short sentences that name the data moving between units. Link to
code/docstrings instead of paraphrasing them.

---

## Template (copy this shape; the diagrams below are the Ring-1 seed)

```markdown
# DeployDesk — Architecture

## What it does
A support agent answers billing/subscription questions from a fixed doc corpus. It
retrieves the relevant docs, has a model compose an answer *only* from them with
citations, and escalates instead of guessing when the docs don't cover the question.

## System map
```mermaid
flowchart LR
  CLI[cli.py] --> AQ[answer_query]
  AQ --> R[retrieve]
  R --> VS[(Chroma vector store)]
  AQ --> LLM[LLMClient]
  AQ --> TOOLS[tools — read-only]
  TOOLS --> FX[(fixtures)]
  AQ --> ANS[Answer schema]
  AQ -. no support in corpus .-> ESC[needs_escalation]
```

## Module responsibilities
- `cli.py` — takes a question, prints the answer + citations + trace. Owns no logic.
- `retrieve` — turns a question into ranked corpus chunks. Owns retrieval only.
- `answer_query` — orchestrates retrieve → generate → (optional) tool → Answer. The seam.
- `LLMClient` — the one place the model is called. Injected, so tests can mock it.
- `tools` — read-only fixture lookups; never performs a state change (those escalate).
- `schema` — the typed Answer contract (text, citations, confidence, needs_escalation).

## Request lifecycle
```mermaid
sequenceDiagram
  actor User
  User->>cli.py: "Can I get a refund after 40 days?"
  cli.py->>answer_query: question
  answer_query->>retrieve: query
  retrieve->>Chroma: similarity search
  Chroma-->>retrieve: top-k chunks
  retrieve-->>answer_query: chunks (with ids)
  answer_query->>LLMClient: context + question
  LLMClient-->>answer_query: grounded text + cited chunk ids
  answer_query-->>cli.py: Answer(text, citations, confidence, needs_escalation)
```

## Worked example
Input: *"Can I get a refund after 40 days?"*
1. `retrieve` returns the top chunk from `refunds-policy.md` (14-day window) + a proration chunk.
2. `answer_query` builds a context block from those chunks and calls `LLMClient`.
3. The model answers from the context: refunds are limited to 14 days, so this request is
   outside policy — and cites the `refunds-policy` chunk id.
4. Because the corpus *does* cover it, `needs_escalation=false`; the answer + citation return.
   (If the question were about something absent from the corpus, step 3 sets escalation instead.)

## Reflects: m2-ring1
```
