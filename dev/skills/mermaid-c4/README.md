# mermaid-c4

An agent skill for architecture diagrams that stay readable in **both light and
dark mode**, and a deterministic check that proves it.

Works with Claude Code, Codex, Copilot, or any agent that reads the
[Agent Skills](https://github.com/anthropics/skills) format. Also useful on its
own as a CI gate.

## The problem

Two failures show up in almost every repo that has Mermaid diagrams.

**Diagrams break in dark mode.** Hosts like GitHub theme diagrams automatically,
but only the parts you did not style. Your `classDef` fills stay fixed while
edge lines and edge-label backgrounds flip with the page. Pale fills plus a dark
page gives you dark label boxes stranded on a pale panel.

**Mermaid's native C4 syntax has no layout engine.** The Mermaid docs say
element position depends on the order statements are written, and that layout
statements will not be supported. Real C4 diagrams written in it end up carrying
hand-tuned pixel offsets per relationship, which break on the next release.

## What this does

- **C4 as `flowchart`.** Keeps the modelling discipline, gains a real layout
  engine and working `classDef` styling.
- **A palette built from constraints, not taste.** Dark opaque fills, white
  text, light strokes, unfilled boundaries. Derived from Okabe-Ito hues and
  verified against WCAG contrast on both page colours plus simulated
  deuteranopia, protanopia and tritanopia.
- **A check that measures the rendered diagram.** It launches a browser, renders
  the diagram and computes real geometry — so it catches edges that cross,
  labels sitting on nodes, and edges tunnelling through boxes they do not touch.
  Plus source rules for colour contrast, C4 conventions and syntax that only
  fails at render time.

## Install

```bash
git clone https://github.com/<you>/mermaid-c4
bash mermaid-c4/setup.sh
```

Then copy the folder where your agent looks for skills:

```bash
cp -r mermaid-c4 .claude/skills/      # Claude Code
cp -r mermaid-c4 .agents/skills/      # Codex and others
cp -r mermaid-c4 .github/skills/      # Copilot
```

Needs Node 18+. `setup.sh` installs Chromium via Puppeteer, falling back to an
npm-hosted build when the usual download host is blocked — which it often is in
CI images and locked-down networks.

## Use

```bash
# check every diagram in a doc; reports per fenced block with line numbers
node tools/verify.mjs docs/ARCHITECTURE.md

# also write light and dark PNGs for visual review
node tools/verify.mjs --render .diagram-renders docs/*.md diagrams/*.mmd

# machine-readable, for an agent loop or CI
node tools/verify.mjs --json README.md
```

Exit code 0 when everything passes, 1 otherwise. Accepts `.mmd` files and `.md`
files, extracting every ```mermaid block separately.

Wiring into `make check` and GitHub Actions: see `ci/`.

## What gets checked

| | |
|---|---|
| **Renders at all** | catches reserved-word node ids, braces in labels, malformed dotted edges |
| **Geometry** | crossing edges, edge-label collisions, labels over nodes, edges through unrelated nodes |
| **Colour** | WCAG AA text-on-fill, visibility on `#ffffff` and `#0d1117`, stroke visible on dark, no pair collapsing for a colourblind reader |
| **Convention** | native C4 syntax, pinned themes, filled boundaries, inline node styles, unclassed nodes, over-long label lines, element count, missing stereotypes and edge labels |

Warnings (missing title or accessible description) report but do not fail.

## Two workflows

### Writing a new document

Ask the agent for the document. Because the skill is installed, it picks up the
conventions without being told; naming the level helps.

> Write `docs/design.md` describing this service. Include a C4 system context
> and a C4 container diagram. Verify both before you finish.

The skill makes the agent write → run the check → fix → repeat until the check
exits 0, then open the rendered light and dark pair and judge the result. You
review the diagrams, not the Mermaid source.

### Updating a document that already has diagrams

Measure first, so you know what you are changing and can tell an improvement
from a regression.

```bash
node tools/verify.mjs --render .before docs/design.md   # baseline
```

Then give the agent the scope. Keep it narrow — the check reports many kinds of
problem, and fixing them all at once produces a diff nobody can review:

> `docs/design.md` fails the diagram check. Fix only the COLOUR, COLOUR-CVD and
> BOUNDARY-FILL findings. Do not change any diagram's structure. Re-run the
> check and show me before and after.

Re-run into a second directory and compare the pairs:

```bash
node tools/verify.mjs --render .after docs/design.md
```

Work through the categories in this order — each is a bigger diff than the last:
render errors, then colour, then label lengths, then geometry, then structure.

### Diagrams a generator owns

When a diagram is emitted by code and you cannot hand-tune it, suppress the
rules it cannot satisfy with a comment inside the diagram:

```
%% mermaid-c4: allow CROSSING, EDGE-THROUGH-NODE
```

Suppressed findings are counted in the output, so an allow-list stays visible
rather than quietly hiding a problem.


## Testing the skill itself

```bash
node tests/selftest.mjs
```

Five fixtures: four that must each trigger a specific rule, one correct diagram
that must not be flagged at all. A checker that passes everything is worse than
no checker, so this asserts it discriminates rather than asserting it runs.

## The loop the skill imposes

The point is not the palette. It is that the agent cannot declare a diagram done
by looking at it. `SKILL.md` requires: write → verify → fix → repeat until exit
0 → then open both renders and judge whether the diagram makes its point.

It also tells the agent when to *stop* iterating. A geometry failure surviving
two reorderings is a modelling problem — usually a component diagram drawing
sequence instead of dependency, or a diagram carrying detail from the level
below. Both are documented with worked examples in `references/pitfalls.md`.

## Examples

`examples/` holds three verified levels of one system — context, containers,
components — all passing the check. They are drawn from a real project on
synthetic data, so they show the conventions under realistic load rather than
on a toy.

## Licence

MIT.
