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

## Readability rules (these are what keep it usable)
1. **Open with one overview, then zoom.** The first picture spans the whole system — every
   component, both ends of every human route, and the offline work beside the request path —
   grouped into named clusters, not drawn as one flat graph. It is the only map allowed to
   cross "while a user waits" and "when nobody is waiting"; say in one line under each later
   map which part of the overview it magnifies.
2. **Name every other map by *when* it runs, not by what it draws.** "Runtime map" next to
   "build/eval map" leaves the reader to infer the difference; "while a user waits" next to
   "when nobody is waiting" states it. The live map shows only what a request flows through
   (aim for ≤8 nodes) — push plumbing (config loaders, embedding helpers, thin shims) into a
   footnote or an offline map. **Every arrow carries a label.** A map whose arrows can't all
   be labelled is too big: split it.
3. **When the runtime path is a compiled graph, draw its topology as its own map.** Mirror it
   1:1 — every node, every real edge — generated from `compiled.get_graph().draw_mermaid()`;
   hand-drawing misses edges. Keep the error/short-circuit edges (an action routing straight
   to `validate`) and the convergence onto one decision node: those are exactly the branches a
   single-path scenario can't show. A loop *inside* a node (malformed-output repair under
   `max_parse_attempts`) is **not** a graph edge; it belongs in that node's docstring. Give
   every node an explicit `color:` as well as a `fill:` — the generator emits fill only, which
   is unreadable on a dark theme. Gloss each router key in one line beneath, not in the diagram.
4. **One sequence diagram per scenario — never one mega-diagram.** Each is a single linear
   path, **no nested alt/opt/alt**, and **no `;` inside a message** — mermaid reads a bare
   semicolon as end-of-statement and the whole block silently fails to render (encode a
   literal one as `#59;`). At most 6 participants *outside* the graph. When a scenario runs
   through the compiled graph, give each node it visits its own lifeline inside a `box`
   rather than `Graph->>Graph:` self-messages, or the reader can't see which node called
   what; those lifelines don't count against the 6, but each must be a real node id and the
   set must match the scenario's `**Graph path:**` line. A branch = its own scenario.
5. **One worked example per scenario, aligned 1:1** — same order, same names as the
   sequence diagrams. The prose and the diagram must reinforce each other, not diverge.
6. **ELI5 — enforced by vocabulary, not intent.** Short sentences that name the data moving
   between units. Apply the plain-language rules in [`write-readme.md`](write-readme.md) §
   Plain language — the banned-word list binds here too, and hardest in **What it does**,
   which is the only section most readers finish. Diagrams over paragraphs. A new engineer
   follows any single scenario in under a minute.
7. **Explanation first, reference last.** Front to back the reader meets the maps, then the
   graph and its *why*, then the scenarios. The per-module list is look-up material: it goes
   at the end, never between the maps and the scenarios.

## Choosing the scenario set
Pick the smallest set whose union touches every module — the live one in
`docs/ARCHITECTURE.md` is the worked example. Error paths are a required category, not an
extra: an answer the evidence can't support, and a request that stops for a person. Resist
scenarios that touch nothing new.

## Procedure
1. Diff the change against the doc: which map(s), scenario diagram(s), or example(s) is now
   wrong or missing a newly-touched module?
2. Update only those parts. Leave the rest byte-for-byte.
3. Regenerate any affected `mermaid` block and render it — a broken block fails silently,
   and `tests/test_architecture_doc.py` only gates the failure modes already seen.
4. If a public contract changed: fix the **docstring** (source of truth); here, update only
   the flow/example, not a prose restatement of the contract.
5. Verify every module still appears in at least one map or scenario (coverage check).
6. Commit the doc edit in the **same change** as the code, so they never diverge.

---

## Template (copy this shape)

`docs/ARCHITECTURE.md` is the live worked example — read it for the real thing. Section
order only; the rules above carry the content.

1. `# <System> — Architecture`, then `## What it does` — 2-4 plain sentences, then how to
   read the page.
2. the **overview** (rule 1) — every component in named clusters, plus a shape legend
   and a short list of what the picture is meant to give away.
3. the **live map** (rule 2), plus a prose footnote naming the plumbing left off it.
4. the **offline maps** (rule 2) — loading the documents; grading answers. Say plainly that
   the eval runner calls the same graph a live request calls: that is what the split is for.
5. the **graph section** (rule 3) — diagram, router glosses, then per node what it decides
   *and why it exists*. Say outright which steps are plain code rather than model calls;
   readers assume the opposite.
6. the **scenarios** (rules 4-5).
7. `## Module responsibilities` — one line each: what it owns, what it deliberately does not.
   End each with "Contracts: its docstrings." and link the path.
8. a closing **version section** — the git tag this doc matches, its date, one plain sentence
   on what that release added, and who keeps it true.
