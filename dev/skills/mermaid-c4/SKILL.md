---
name: mermaid-c4
description: Write C4 architecture diagrams (system context, containers, components) and other Mermaid diagrams that stay readable in both light and dark mode, then prove it with a deterministic check for crossing edges, colliding labels and unreadable colours. Use when adding or editing any diagram in a README, ARCHITECTURE doc or design note, when a diagram renders badly on GitHub, or when someone asks for a C4 model of a codebase.
---

# Writing Mermaid diagrams that survive review

A diagram is an argument. If a reader has to trace a line under another line, or
squint at grey-on-grey because they use dark mode, the argument does not land.
This skill produces diagrams that hold up, and then **measures** whether they do
rather than trusting your eye.

## The two rules that matter most

**1. Never use Mermaid's native C4 syntax.** `C4Context`, `C4Container`,
`C4Component`, `C4Dynamic` and `C4Deployment` have no automatic layout — the
Mermaid docs state plainly that shape position depends on the order statements
are written, and that layout statements will not be supported. It is still
marked experimental. Diagrams written in it need hand-tuned pixel offsets per
relationship, which break on the next Mermaid release.

Write C4 as a `flowchart` instead. You keep C4's discipline — levels,
stereotypes, name/technology/description — and gain a real layout engine and
working `classDef` styling. `references/c4-conventions.md` has the mapping.

**2. Dark fills, light strokes, white text, and boundaries with no fill.**
Hosts like GitHub auto-theme diagrams, but only the parts you did not style
yourself. Your `classDef` fills stay put while edge lines and edge-label
backgrounds flip with the page. Pale fills plus a dark page produces the
classic failure: dark edge-label boxes stranded on a pale panel.

So: opaque dark fills carry the text contrast, light strokes rescue the shape on
a dark page, and `fill:none` on every `subgraph` lets the page show through so
edge labels always land on matching background. **Do not pin a `theme` in the
init block** — that switches off the host's light/dark detection.

## The loop — do not skip the middle

Producing a diagram is four steps, and the third is not optional.

1. **Model it.** Decide the level and list the elements before writing syntax.
   Twelve elements is the ceiling; past that, split the diagram.
2. **Write it.** Copy the skeleton below. Use the palette verbatim.
3. **Verify it.** Run:
   ```
   node tools/verify.mjs --render .diagram-renders path/to/file.md
   ```
   Fix every reported error and run again. **Repeat until it exits 0.** The tool
   reports things you cannot see in source: edges that cross, labels that sit on
   top of nodes, edges tunnelling through a box they do not connect to, colour
   pairs that collapse for a colourblind reader, and syntax that only fails at
   render time.
4. **Look at it.** Open both PNGs from `--render`. The check cannot tell you
   whether the diagram makes its point. Ask: does the eye land on the important
   box first? Is the reading order obvious? Is any label ambiguous?

If you have made three attempts at the same geometry failure, stop moving boxes.
A persistent crossing almost always means the diagram is carrying detail from
another level or another kind of view — see "When the check keeps failing".

## Skeleton

```
---
title: <System> · C4 Level 2 — Containers
---
%%{init: {"flowchart": {"wrappingWidth": 320, "curve": "basis", "nodeSpacing": 50, "rankSpacing": 95}}}%%
flowchart LR
  accDescr: One sentence a screen reader can use instead of the picture.

  user(["<b>Role name</b><br><i>[Person]</i><br>What they do here.<br>What they cannot do."])

  subgraph boundary ["Deployment or system boundary"]
    svc["<b>Thing</b><br><i>[Technology]</i><br>Its one responsibility,<br>in two short lines."]
    db[("<b>Store</b><br><i>[Technology]</i><br>What it holds.")]
  end

  ext[["<b>Outside system</b><br><i>[External system]</i><br>Why we depend on it."]]

  user -- "What flows<br><i>[how]</i>" --> svc
  svc -- "Reads chunks" --> db
  svc -- "One call per answer<br><i>[SDK]</i>" --> ext

  classDef person    fill:#256B3E,stroke:#6EE7B7,stroke-width:2px,color:#ffffff
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  classDef datastore fill:#A16207,stroke:#FCD34D,stroke-width:2px,color:#ffffff
  classDef external  fill:#7C3AED,stroke:#DDD6FE,stroke-width:2px,color:#ffffff
  class user person
  class svc container
  class db datastore
  class ext external
  style boundary fill:none,stroke:#6E7781,stroke-width:1px,stroke-dasharray:6 4
```

## The palette

Five roles. Colour is a scarce channel — a sixth role will collide with an
existing one for a colourblind reader, and the check will say so.

| Role | Fill | Stroke | Use for |
|---|---|---|---|
| `person` | `#256B3E` | `#6EE7B7` | a human role — an actor, never software |
| `focus` | `#124E8C` | `#7DD3FC` | the system this diagram is about |
| `container` | `#2073B0` | `#BAE6FD` | a deployable unit, or a component inside one |
| `datastore` | `#A16207` | `#FCD34D` | state that outlives a request |
| `external` | `#7C3AED` | `#DDD6FE` | outside your control or your deployment |

Text is always `#ffffff`. Boundary stroke is always `#6E7781` with `fill:none`.

Need a further distinction? **Use a non-colour channel.** Shape (`[( )]` for a
store, `[[ ]]` for external, `([ ])` for a person) and a dashed boundary are
free and survive greyscale printing. "Not deployed", "optional", "planned" are
all modifiers — express them with `stroke-dasharray`, not a sixth hue.

Derivation, contrast figures and the colourblindness maths: `references/palette.md`.

## When the check keeps failing

A geometry failure that survives two reorderings is a modelling problem, not a
layout problem. In order of likelihood:

- **The diagram mixes structure with sequence.** Component diagrams show what
  *uses* what. The moment you draw "then it goes back to the graph", you have
  created a cycle the layout engine must route around. Move behaviour to a
  sequence or state diagram and keep the component diagram a dependency graph.
- **The diagram is carrying detail from the level below.** Two alternative
  backends for the same responsibility are one container at Level 2 and two
  nodes on a deployment diagram. Collapse them.
- **Two elements want to be adjacent and are not.** Declaration order sets rank
  order. Move the declaration, not the edge.

Things that will *not* help, and are known dead ends: `direction` inside a
`subgraph` is ignored when any edge crosses that subgraph's boundary; the ELK
layout engine is a separate package that GitHub does not bundle, so it renders
locally and fails in the place that matters.

## Syntax that fails at render time

Each of these is a hard parse error, and the check catches all of them:

- **Reserved words as node ids.** `graph`, `end`, `class`, `style`, `subgraph`,
  `direction`, `o`, `x`, `default`. `graph["Answer graph"]` does not render.
- **Braces in a label.** `POST /items/{id}` is a lexical error. Write `/items/../`.
- **A labelled dotted edge in the solid form.** `A -- "text" -.-> B` is invalid.
  It must be `A -. "text" .-> B`.

And two things that render but read badly:

- **Edge labels wrap at a narrower width than node labels.** Keep edge-label
  lines to 30 characters and node-label lines to 40, splitting with `<br>`.
  Past that, Mermaid re-wraps and discards your line breaks.
- **An unclassed node** inherits the host theme's fill and will look foreign in
  one of the two colour modes.

More, with reproductions: `references/pitfalls.md`.

## C4 in one paragraph

Four zoom levels, each the inside of one box from the level above. **Level 1,
context**: who uses the system and what it depends on — no internals. **Level 2,
containers**: the separately deployable or runnable things and the technology of
each. **Level 3, components**: the major parts inside one container. **Level 4**
is the code, and you almost never draw it. Every element gets a name, a
`[technology or type]`, and one or two lines of description. Every arrow gets a
label saying what flows, and where it helps, `[how]`. An unlabelled arrow is an
unanswered question.

Do not draw a level nobody asked for. Two good levels beat four thin ones.

## Applying this to an existing document

When asked to improve diagrams in a repo:

1. Run the check across the document first — `node tools/verify.mjs docs/*.md`.
   It reports per fenced block with line numbers. Establish the baseline before
   changing anything.
2. Fix colour and syntax failures first. Those are mechanical and low-risk.
3. Only then discuss restructuring. Existing diagrams are often correct and
   merely mis-styled; a palette fix may be the whole job.
4. If the document has many detailed diagrams but no overview, the gap is
   usually a Level 1 and Level 2 pair at the top, not a rewrite of what exists.

## Files

- `tools/verify.mjs` — the check. Reads `.mmd` and `.md`; `--json` for machine
  output, `--render DIR` for light and dark PNGs, `--c4`/`--no-c4` to force the
  convention rules on or off.
- `tools/palette.mjs` — palette and colour maths. Import it rather than
  hardcoding hex values elsewhere.
- `references/palette.md` — why these colours, with the numbers.
- `references/c4-conventions.md` — C4 mapped onto flowchart syntax.
- `references/pitfalls.md` — every failure seen, with the fix.
- `examples/` — three verified levels of one system.
