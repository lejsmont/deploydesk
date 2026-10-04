---
name: mermaid-c4
description: Write C4 architecture diagrams (system context, containers, components) and other Mermaid diagrams that stay readable in both light and dark mode, then check them with a checker that draws each diagram in a browser and reports crossing lines, overlapping labels, low-contrast colours and colours that come out too close under simulated colour blindness. Use when adding or editing any diagram in a README, ARCHITECTURE doc or design note, when a diagram looks wrong on GitHub, or when someone asks for a C4 model of a codebase.
---

# Writing Mermaid diagrams that stay readable

A diagram should make one point, quickly. If a reader has to follow a line that
runs under another line, or squint at grey text on a grey box because they use
dark mode, the point is lost. This skill tells you how to draw diagrams that hold
up, then makes you **measure** whether they do instead of trusting how they look
to you.

Words used below:

- **Mermaid** turns text into diagrams. GitHub draws every ```` ```mermaid ````
  code block as a picture.
- **C4** draws software at a few zoom levels: the system and the people around
  it, the parts it is made of, and the pieces inside one part. See
  [C4 in one paragraph](#c4-in-one-paragraph).
- A **class** (`classDef` in Mermaid) is a named set of colours you give to boxes.
- A **boundary** (`subgraph` in Mermaid) is a labelled frame drawn around other
  boxes, for example "Cloud account".

## The two rules that matter most

**1. Never use Mermaid's built-in C4 diagram types.** `C4Context`,
`C4Container`, `C4Component`, `C4Dynamic` and `C4Deployment` do not lay the
boxes out for you: each box lands where the order of your text puts it. Mermaid's
own documentation says so, says layout statements will not be supported, and
still marks the feature as experimental. Diagrams written this way need a hand-set
pixel nudge for each arrow, and those nudges break with the next Mermaid release.

Write C4 as an ordinary `flowchart` instead. You keep everything C4 asks for
(levels, a type line on every box, a name, technology and description) and you
get Mermaid's automatic layout and working colour classes.
[references/c4-conventions.md](references/c4-conventions.md) shows how each C4
element is written.

**2. Dark fills, light borders, white text, and boundaries with no fill.**
When GitHub switches to dark mode, it recolours the parts of a diagram you left
alone (lines, label backgrounds, boundary labels) but keeps every colour you set
yourself. A boundary filled with a pale colour therefore stays pale on a dark
page, and GitHub's dark label backgrounds then sit on it as black boxes; its own
label can turn white on white and vanish.

So:

- dark, solid box fills carry the white text in both modes;
- light borders keep each box's outline visible on a dark page;
- `fill:none` on every boundary lets the page show through, so labels always sit
  on the page colour they were drawn for;
- **never set a `theme` in the init block** (the `%%{init: …}%%` line at the
  top of a diagram). A fixed theme stops GitHub from
  switching the parts you did not colour.

## The loop: do not skip step 3

```mermaid
---
title: The loop this skill follows
---
flowchart TD
  accDescr: Write the diagram and run the check, fixing what it reports until the check passes. Then look at the light and dark pictures. If the same layout problem comes back twice, or the pictures miss the point, rethink what the diagram shows and start again.
  write["Write or change<br>the diagram"]
  check["Run the check"]
  fix["Fix what the<br>check reports"]
  look["Look at the light<br>and dark pictures"]
  rethink["Rethink what<br>the diagram shows"]
  done(["Done"])
  write --> check
  check -- "Passes" --> look
  look -- "Makes its point" --> done
  look -- "Misses the point" --> rethink
  check -- "Problems found" --> fix
  fix -- "Try again" --> check
  fix -- "Same layout<br>problem twice" --> rethink
  rethink --> write
```

1. **Model it.** Decide the level and list the boxes before writing any syntax.
   Twelve boxes is the most one diagram may hold; past that, split it.
2. **Write it.** Start from the [skeleton](#skeleton) below and use the palette
   exactly as given.
3. **Check it.** From the project root, run:
   ```
   # Check every diagram in one file and save a light and a dark picture of each
   node .claude/skills/mermaid-c4/tools/verify.mjs --render .diagram-renders path/to/file.md
   ```
   If you installed the skill under `.agents/skills` or `.github/skills`, use
   that folder instead. Inside this skill's own repository, the same command is
   `node tools/verify.mjs --render .diagram-renders path/to/file.md`. Fix every
   reported problem and run it again.
   **Repeat until it exits with 0.** The checker finds what you cannot see in the
   text: lines that cross, labels on top of boxes, lines passing through a box
   they do not connect to, two colours that come out too close under simulated
   colour blindness,
   and mistakes that stop Mermaid drawing the diagram.
4. **Look at it.** Open both pictures `--render` saved (light and dark). The
   checker cannot tell you whether the diagram makes its point. Ask: does the
   eye land on the most important box first? Is the reading order obvious? Could
   any label mean two things?

If the same layout problem survives two rounds of reordering, stop moving boxes.
A crossing that keeps coming back almost always means the diagram shows detail
from another level, or mixes the order of events into a diagram of parts. See
[When the check keeps failing](#when-the-check-keeps-failing).

## Skeleton

A Level 2 (containers) diagram with a person, a container, a data store and an
external system. The fifth class, `focus`, is for the one system a Level 1
diagram is about. The `%%` lines are comments; Mermaid ignores them.

```
---
title: <System> · C4 Level 2 — Containers
---
%%{init: {"flowchart": {"wrappingWidth": 320, "curve": "basis", "nodeSpacing": 50, "rankSpacing": 95}}}%%
flowchart LR
  accDescr: One sentence a screen reader can use instead of the picture.

  %% A person: rounded ends, and [Person] as the type line
  user(["<b>Role name</b><br><i>[Person]</i><br>What they do here.<br>What they cannot do."])

  %% A boundary around what runs together; it never gets a fill
  subgraph boundary ["Deployment or system boundary"]
    svc["<b>Thing</b><br><i>[Technology]</i><br>Its one responsibility,<br>in two short lines."]
    %% A data store: cylinder shape
    db[("<b>Store</b><br><i>[Technology]</i><br>What it holds.")]
  end

  %% Something outside your control: double-edged box
  ext[["<b>Outside system</b><br><i>[External system]</i><br>Why we depend on it."]]

  %% Every arrow says what flows and, in brackets, how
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

Five kinds of box, one colour each. Colour is scarce: a sixth colour is likely to
come out too close to one of the other five under simulated colour blindness,
and the checker will say so.

| Class | Fill | Border | Use it for |
|---|---|---|---|
| `person` | `#256B3E` | `#6EE7B7` | a human role, never software |
| `focus` | `#124E8C` | `#7DD3FC` | the system this diagram is about |
| `container` | `#2073B0` | `#BAE6FD` | something that runs on its own, or a component inside one |
| `datastore` | `#A16207` | `#FCD34D` | data that outlives a single request |
| `external` | `#7C3AED` | `#DDD6FE` | something outside your control or your deployment |

Text is always `#ffffff`. Boundaries always have `fill:none` and border `#6E7781`.

Need to show another difference? **Use shape or line style, not a sixth colour.**
A cylinder `[( )]` for a store, a double edge `[[ ]]` for an external system,
rounded ends `([ ])` for a person, and a dashed border all work without colour,
and they survive printing in black and white. "Not deployed", "optional" and
"planned" describe a box rather than name a kind of box; show them with
`stroke-dasharray` (a dashed border).

How the colours were chosen, with the contrast figures and the colour-blindness
maths: [references/palette.md](references/palette.md).

## When the check keeps failing

A layout problem that survives two rounds of reordering is a problem with what
the diagram shows, not with how it is drawn. The usual causes, most likely first:

- **The diagram mixes parts with the order of events.** A component diagram
  shows what *uses* what. As soon as you draw "then it goes back to the graph",
  you have drawn a loop, and the layout engine has to route a line backwards
  across the whole diagram. Move the order of events to a sequence or state
  diagram, and keep the component diagram to "A uses B".
- **The diagram shows detail from the level below.** Two alternative back-ends
  for the same job are one container at Level 2. Which one is deployed belongs on
  a deployment diagram. Merge them into one box.
- **Two boxes belong next to each other and are not.** The order you declare
  boxes in sets their order on the page. Move the declaration, not the arrow.

Two things that look like fixes and are not: setting `direction` inside a
`subgraph` is ignored whenever an arrow crosses that boundary; and Mermaid's ELK
layout engine is a separate package GitHub does not include, so a diagram that
uses it looks right on your machine and, on the page your reader opens, falls
back to the default layout or does not draw at all.

## Mistakes that stop the drawing

Mermaid refuses to draw a diagram with any of these, and the checker catches all
of them:

- **A reserved word as a box id.** `graph`, `end`, `class`, `style`, `subgraph`,
  `direction`, `o`, `x`, `default`. `graph["Answer graph"]` does not draw; the
  label may say "graph", only the id may not.
- **A brace in a label.** `POST /items/{id}` is an error. Write `/items/../`.
- **A labelled dotted arrow written like a solid one.** `A -- "text" -.-> B`
  fails. It must be `A -. "text" .-> B`.

And two that draw but read badly:

- **Long labels.** Arrow labels wrap at a narrower width than box labels. Keep
  each arrow-label line to 30 characters and each box-label line to 40, breaking
  lines with `<br>`. Past that, Mermaid re-wraps the text and ignores your breaks.
- **A box without a class** gets GitHub's default colours, so it will look out of
  place next to your coloured boxes in one of the two modes.

More, each with a before and after: [references/pitfalls.md](references/pitfalls.md).

## C4 in one paragraph

C4 draws software at four zoom levels, each one the inside of a single box from
the level above:

1. **Context:** who uses the system and what it depends on, with no internals.
2. **Containers:** the parts that run separately (a web app, an API service, a
   database, a scheduled job) and the technology of each.
3. **Components:** the main parts inside one container.
4. **Code:** classes and functions. You almost never draw this level.

Every box gets a name, a `[technology or type]` line, and one or two lines saying
what it does. Every arrow gets a label saying what flows along it and, where it
helps, `[how]`. An unlabelled arrow is an unanswered question.

Do not draw a level nobody asked for. Two good levels beat four thin ones.

## Improving an existing document

When asked to improve the diagrams in a repository:

1. **Measure first.** Run the checker across the documents, for example
   `node .claude/skills/mermaid-c4/tools/verify.mjs docs/*.md` from the project
   root. It reports each diagram with its line number. Keep this as the baseline
   before changing anything.
2. **Fix colours and drawing mistakes first.** They are mechanical and low-risk.
3. **Only then discuss restructuring.** Existing diagrams are often right and
   merely badly coloured; a palette fix may be the whole job.
4. **Look for a missing overview.** If a document has many detailed diagrams but
   no overview, what is usually missing is a Level 1 and Level 2 pair at the top,
   not a rewrite of what is there.

## Files

- `tools/verify.mjs`: the checker. Reads `.mmd` and `.md` files. `--json` prints
  results for a program to read, `--render DIR` saves light and dark pictures,
  and `--c4` / `--no-c4` turn the C4 rules on or off regardless of what the
  checker detects.
- `tools/palette.mjs`: the palette and the colour maths. Import it rather than
  copying the colour values elsewhere.
- `references/palette.md`: why these colours, with the numbers.
- `references/c4-conventions.md`: each C4 element written as a flowchart.
- `references/pitfalls.md`: every failure seen so far, with its fix.
- `examples/`: three checked levels of one system, with light and dark pictures.
- `tests/`: the checker's own tests and the README command test.
- `ci/`: a Makefile target and a GitHub Actions workflow to copy into a project.
