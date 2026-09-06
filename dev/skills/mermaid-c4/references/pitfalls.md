# Pitfalls, each one observed

## Hard parse errors

**A reserved word as a node id.** `graph`, `end`, `subgraph`, `class`,
`classDef`, `style`, `linkStyle`, `click`, `direction`, `flowchart`, `o`, `x`,
`default`.

```
answerFlow["Answer graph"]     ✓
graph["Answer graph"]          ✗  Expecting 'SEMI', 'NEWLINE', … got 'GRAPH'
```

The label may say "graph" freely. Only the id is constrained.

**A brace inside a label.** Common when documenting a REST path.

```
routes -- "POST /proposals/../approve" --> writes    ✓
routes -- "POST /proposals/{id}/approve" --> writes  ✗
```

**A labelled dotted edge written in the solid form.**

```
agent -. "Searches, when selected" .-> store    ✓
agent -- "Searches, when selected" -.-> store   ✗  Lexical error … Unrecognized text
```

Note the asymmetry: solid edges take `-- "text" -->`, dotted take
`-. "text" .->`. Mixing the halves fails.

## Renders, but reads badly

**Edge labels wrap narrower than node labels.** Setting
`flowchart.wrappingWidth` widens node labels but not edge labels. An edge label
line past roughly 30 characters gets re-wrapped and your `<br>` breaks are
discarded, producing text like `Asks a question, gets a / cited / answer or a
refusal`. Keep edge-label lines to 30 characters, node-label lines to 40.

**An unclassed node.** It inherits the host theme's default fill, which is pale
in light mode and dark in dark mode, so it will look foreign next to your styled
nodes in one of the two.

**A boundary with a fill.** `style gcp fill:#f8fafc` stays near-white when the
page turns dark, and the host's dark edge-label backgrounds then sit on top of
it as black rectangles. This is the single most common cause of a diagram that
"looks fine for me" and terrible for a colleague. Use `fill:none`.

**A pinned theme.** `%%{init: {"theme": "dark"}}%%` switches off the host's
light/dark detection entirely, so the diagram is wrong for half your readers.

## Layout dead ends

**`direction` inside a `subgraph` is ignored** whenever an edge crosses that
subgraph's boundary. Observed directly: changing a nested boundary from
`direction TB` to `direction LR` produced a byte-identical layout.

**ELK renders locally and fails where it matters.** Mermaid's ELK layout is a
separate package that must be registered by the host. GitHub does not bundle
it, so a diagram that looks good in your editor will fall back to dagre — or
not render — on the page a reviewer opens.

**Reordering only moves the problem.** If swapping two declarations moves an
edge-through-node failure from one box to its neighbour, you are not looking at
a layout problem. See "When the check keeps failing" in `SKILL.md`.

## Two worked failures

**An edge tunnelling through a datastore.** A container diagram showed two
alternative vector-store backends as separate nodes in a Cloud SQL boundary. An
edge to the far one passed straight through the near one. Reordering the
declarations moved the tunnelling to the other node. Changing the boundary's
`direction` did nothing. Flattening the nesting produced three failures instead
of one.

The fix was modelling, not layout: at Level 2 the two backends are one
responsibility — a policy chunk store whose technology line names both. Which
backend is deployed is a *deployment* question, and deployment gets its own
diagram. One node, zero failures.

**A crossing in a component diagram.** The retry path — model client to answer
check and back to the graph — was drawn as sequence. That cycle forced an edge
backwards across the diagram, crossing the outbound call to the model provider.
Rewriting it as dependency (the graph *uses* the answer check) made the diagram
a tree and removed the crossing. The retry behaviour moved to a state diagram,
which is where behaviour belongs.

Both share a shape: the geometry check found something real, and the real thing
was a modelling error, not a rendering one.

## Sequence diagrams

**A participant id that is a sequence keyword.** `loop`, `alt`, `else`, `opt`,
`par`, `and`, `critical`, `break`, `rect`, `end`, `note`, `over`, `activate`,
`deactivate`, `box`, `create`, `destroy`. Matching is case-insensitive, so
`Loop` collides too.

```
participant LoopJudge as loop judge    ✓
participant Loop as loop judge         ✗  Expecting … got 'loop'
```

The `as` label may contain the word freely. Only the id is constrained.

**A bare semicolon in a message.** Mermaid reads `;` as end-of-statement, and
the block fails to render with nothing shown on the page to say why.

```
A->>B: writes a #59; then reads    ✓
A->>B: writes a; then reads        ✗
```

## Diagrams you did not write by hand

A generated diagram — a compiled graph topology emitted by a `draw_mermaid()`
call, say — cannot be hand-tuned, and its layout is whatever the generator
produced. Suppress the rules it cannot satisfy with a comment inside the
diagram rather than deleting the check:

```
%% mermaid-c4: allow CROSSING, EDGE-THROUGH-NODE, NO-CLASS
```

Suppressed findings are counted in the output, so the allow-list stays visible.
Keep it to the narrowest set that lets the diagram pass: a generated diagram
still has to render, and its colours still have to be readable.
