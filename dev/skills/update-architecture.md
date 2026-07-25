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
- **Does NOT own:** how to run or test the system — that's `README.md`. This doc explains how
  the parts fit together; the README explains how to operate them.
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
5. **ELI5 — enforced by vocabulary, not intent.** Short sentences that name the data moving
   between units. Apply the plain-language rules in [`write-readme.md`](write-readme.md) §
   Plain language — the banned-word list binds here too, and hardest in **What it does**,
   which is the only section most readers finish. Diagrams over paragraphs. A new engineer
   follows any single scenario in under a minute.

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

`docs/ARCHITECTURE.md` is the live worked example — read it for the real thing. Keep this
skeleton in sync only if the *shape* changes; never restate its content here.

- `# <System> — Architecture`
- `## What it does` — 2-4 plain sentences, no jargon. Hardest section to get right; rule 5
  binds hardest here.
- `## Runtime map` — mermaid flowchart, only what a request flows through, aim for ≤8 nodes.
  Note the omitted plumbing in prose directly beneath it.
- `## Agent graph` — when the runtime path is a compiled graph: mermaid generated from
  `compiled.get_graph().draw_mermaid()` and trimmed, mirroring it 1:1. One-line human gloss
  per router key in the prose beneath, not in the diagram.
- `## Build / eval map` — offline, developer-facing: ingest → embeddings → store; eval →
  product path / baseline → reports.
- `## Module responsibilities` — one line per module: what it owns, what it deliberately does
  not. End each with "Contracts: its docstrings." and link the path.
- `## Scenarios` — the smallest set whose union touches every module. For each: a sequence
  diagram (≤6 participants, one linear path, no nested alt/opt), then its worked example
  directly under it, aligned 1:1 with the diagram's order and names.
- `## Reflects: <ring / git tag>`
