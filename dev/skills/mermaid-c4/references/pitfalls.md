# Pitfalls, each one seen in a real diagram

Every mistake below happened in a real diagram. Each shows the version that works
(✓) next to the one that fails (✗), with the error Mermaid printed where it
printed one.

## Mistakes that stop Mermaid drawing the diagram

**A reserved word as a box id.** Mermaid reads these words as instructions, so a
box cannot be named with one: `graph`, `end`, `subgraph`, `class`, `classDef`,
`style`, `linkStyle`, `click`, `direction`, `flowchart`, `o`, `x`, `default`.

```
answerFlow["Answer graph"]     ✓
graph["Answer graph"]          ✗  Expecting 'SEMI', 'NEWLINE', … got 'GRAPH'
```

The label may say "graph"; only the id may not.

**A brace inside a label.** This comes up when documenting a web address with a
placeholder in it.

```
routes -- "POST /proposals/../approve" --> writes    ✓
routes -- "POST /proposals/{id}/approve" --> writes  ✗
```

**A labelled dotted arrow written like a solid one.**

```
agent -. "Searches, when selected" .-> store    ✓
agent -- "Searches, when selected" -.-> store   ✗  Lexical error … Unrecognized text
```

The two halves must match: a solid arrow is `-- "text" -->`, a dotted one is
`-. "text" .->`. Mixing them fails.

## Diagrams that draw, but read badly

**Long arrow labels.** Arrow labels wrap at a narrower width than box labels, and
the `flowchart.wrappingWidth` setting widens only box labels. An arrow-label line
longer than about 30 characters is re-wrapped and your `<br>` breaks are thrown
away, giving text like `Asks a question, gets a / cited / answer or a refusal`.
Keep arrow-label lines to 30 characters and box-label lines to 40.

**A box without a class.** It gets GitHub's default colours, pale in light mode
and dark in dark mode, so it looks out of place next to your coloured boxes in
one of the two.

**A boundary with a fill.** `style gcp fill:#f8fafc` stays near-white when the page
turns dark, and GitHub's dark label backgrounds then sit on it as black boxes.
This is the most common reason a diagram "looks fine for me" and terrible for a
colleague. Use `fill:none`.

**A fixed theme.** `%%{init: {"theme": "dark"}}%%` stops GitHub switching the
diagram between light and dark, so it is wrong for every reader using the other
mode.

## Layout fixes that do not work

**`direction` inside a boundary is ignored** whenever an arrow crosses that
boundary's edge. Seen directly: changing a nested boundary from `direction TB`
to `direction LR` produced exactly the same layout, byte for byte.

**ELK looks right on your machine and fails where it matters.** ELK is a second
layout engine for Mermaid, shipped as a separate package that each site has to
add. GitHub does not include it, so a diagram that looks good in your editor
falls back to Mermaid's default layout, or does not draw at all, on the page a
reviewer opens.

**Reordering only moves the problem.** If swapping two declarations moves a
"line through a box" failure from one box to its neighbour, the problem is not
the layout. See "When the check keeps failing" in [SKILL.md](../SKILL.md).

## Two failures that turned out to be modelling mistakes

**A line running through a data store.** A container diagram showed two
alternative back-ends for storing search data as separate boxes inside a Cloud
SQL boundary. The line to the far one passed straight through the near one.
Reordering the declarations moved the problem to the other box. Changing the
boundary's `direction` did nothing. Removing the nested boundary produced three
failures instead of one.

The fix was in the model, not the layout. At Level 2 the two back-ends do one
job: a store of policy text, whose technology line names both. Which one is
deployed is a deployment question, and deployment gets its own diagram. One box,
no failures.

**A crossing in a component diagram.** The retry path (model client to answer
check, then back to the graph) was drawn as a sequence of events. That loop forced
an arrow backwards across the diagram, where it crossed the outgoing call to the
model provider. Redrawing it as dependency (the graph *uses* the answer check)
turned the diagram into a tree and removed the crossing. The retry behaviour moved
to a state diagram, which is where the order of events belongs.

Both have the same shape: the checker found something real, and the real thing
was a mistake in what the diagram showed, not in how it was drawn.

## Sequence diagrams

**A participant id that is a sequence keyword.** `loop`, `alt`, `else`, `opt`,
`par`, `and`, `critical`, `break`, `rect`, `end`, `note`, `over`, `activate`,
`deactivate`, `box`, `create`, `destroy`. Upper or lower case makes no
difference, so `Loop` fails too.

```
participant LoopJudge as loop judge    ✓
participant Loop as loop judge         ✗  Expecting … got 'loop'
```

The name after `as` may contain the word; only the id may not.

**A bare semicolon in a message.** Mermaid reads `;` as the end of a statement,
and the diagram fails to draw with nothing on the page to say why. Write `#59;`
for a semicolon.

```
A->>B: writes a #59; then reads    ✓
A->>B: writes a; then reads        ✗
```

## Diagrams a program draws

Some diagrams are produced by code, for example a library that exports its
workflow graph with a `draw_mermaid()` call. You cannot rearrange them; their
layout is whatever the program produced. Rather than deleting the check, add a
comment line inside the diagram naming the rules it cannot pass:

```
%% mermaid-c4: allow CROSSING, EDGE-THROUGH-NODE, NO-CLASS
```

The checker still counts the findings it skipped, so the exception stays
visible. Name as few rules as the diagram needs: a generated diagram still has to
draw, and its colours still have to be readable.
