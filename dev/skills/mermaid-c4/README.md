Source: https://github.com/lejsmont/mermaid-c4, commit 8156ef0. Change it there first, then copy the files here.

# mermaid-c4

An agent skill and a checker for architecture diagrams that stay readable in
**both light and dark mode**.

**Mermaid** lets you write a diagram as text inside a Markdown file; GitHub,
GitLab and many editors then draw it as a picture. **C4** is a common way to draw
software architecture at a few zoom levels: the system and the people around it,
the parts it is made of, and the pieces inside one part.

This skill teaches an AI coding agent how to draw C4 diagrams in Mermaid that
stay readable, and gives it a checker that draws each diagram in a real browser
and reports what a person would otherwise have to spot by eye. It works with
Claude Code, Codex, Copilot, or any agent that reads the
[Agent Skills](https://github.com/anthropics/skills) format. The checker also
works on its own, for example as a step in the automated checks that run on
every push.

## The problem

Here is the same small diagram twice, once with colours picked by hand and once
with this skill's colours, on GitHub's light and dark pages:

| | Colours picked by hand | This skill's colours |
|---|---|---|
| **Light page** | ![Hand-picked colours on a light page: pale boxes, readable](examples/renders/bad-colours.mmd.light.png) | ![The skill's colours on a light page](examples/renders/dark-mode-fixed.mmd.light.png) |
| **Dark page** | ![Hand-picked colours on a dark page: the white "Cloud" panel glares and its label disappears](examples/renders/bad-colours.mmd.dark.png) | ![The skill's colours on a dark page, still readable](examples/renders/dark-mode-fixed.mmd.dark.png) |

On the light page both look fine. On the dark page the hand-picked version
breaks: the filled "Cloud" panel stays white and glares against the dark page,
and its label turns white on white and disappears. Nothing warns you, because the diagram
looks right in the mode you wrote it in.

**Why it happens.** When GitHub switches to dark mode, it recolours the parts of
a diagram you left alone, such as lines, label text and label backgrounds, but
keeps every colour you set yourself. Your light colours stay light while
GitHub's own parts switch to light-on-dark, and the two clash.

**A second problem: Mermaid's built-in C4 diagrams.** Mermaid has a special C4
diagram type, but it does not lay the boxes out for you: each box lands where
the order of your text puts it. Mermaid's own documentation says so, and still
marks the feature as experimental. Real diagrams come out tangled and need
hand-placed nudges, which can break with the next Mermaid release.

## What this does

- **Draws C4 with Mermaid's ordinary flowchart.** You keep C4's levels and
  labels, and you get Mermaid's automatic layout and its named colour sets
  (Mermaid calls them classes).
- **Uses one set of colours that works on both pages.** Boxes are dark with
  white text and a light border, and boundaries have no fill at all. Every
  colour was tested for contrast on a white and on a dark page, and every pair
  of colours for how far apart they stay under simulated colour blindness.
  [references/palette.md](references/palette.md) has the numbers.
- **Checks the drawn diagram, not just the text.** The checker opens each
  diagram in a headless Chrome (a browser with no window), measures where
  everything landed, and reports lines that cross, labels that sit on a box or
  on each other, and lines that pass through a box they do not connect to. It
  also reads the text for colours that are too faint, C4 labelling rules, and
  mistakes that stop Mermaid drawing the diagram at all.

## Install

You need Git and Node.js 22.12 or newer (`node --version` shows yours). The
checker runs on Node and drives a headless Chrome to draw the diagrams.

Run these commands from the root of the project that will use the skill. They
install it for Claude Code:

```bash
# Make a temporary folder for the download
skill_clone=$(mktemp -d)
# Download this repository into it
git clone https://github.com/lejsmont/mermaid-c4 "$skill_clone"
# Create the folder where Claude Code looks for skills
mkdir -p .claude/skills/mermaid-c4
# Copy the skill's files there, without the download's Git history
git -C "$skill_clone" archive HEAD | tar -x -C .claude/skills/mermaid-c4
# Install the checker's tools: Mermaid, Puppeteer (which drives the browser) and a headless Chrome
bash .claude/skills/mermaid-c4/setup.sh
# Delete the temporary download
rm -rf "$skill_clone"
```

For Codex, use `.agents/skills/mermaid-c4` instead of `.claude/skills/mermaid-c4`
in the `mkdir`, `git archive` and `bash` lines. For Copilot, use
`.github/skills/mermaid-c4`.

`setup.sh` first tries Puppeteer's own Chrome download. Some company networks and
CI machines block that download server; in that case it installs a Chromium
build from npm instead and prints the `CHROME_PATH` setting that points the
checker at it.

## Use

Your agent runs the checker itself while it works (see
[the loop](#the-loop-the-skill-imposes) below). You can also run it yourself,
from your project's root:

```bash
# Check every diagram in a document; problems are listed per diagram, with line numbers
node .claude/skills/mermaid-c4/tools/verify.mjs docs/ARCHITECTURE.md

# Also save a light and a dark picture of each diagram, to look at
node .claude/skills/mermaid-c4/tools/verify.mjs --render .diagram-renders docs/*.md

# Print the results as JSON, for an agent or a CI job to read
node .claude/skills/mermaid-c4/tools/verify.mjs --json README.md
```

The checker reads `.mmd` files, which hold one diagram each, and Markdown files,
where it checks every `mermaid` code block. It exits with 0 when every diagram
passes and 1 when any fails, so a CI job can use it as a gate.
[ci/](ci/) has a ready-made Makefile target and GitHub Actions workflow.

## What gets checked

| | What it catches | Rule names in the output |
|---|---|---|
| **Won't draw** | Mistakes that stop Mermaid drawing the diagram, such as a box named `end` or a `{` inside a label. In sequence diagrams, a bare `;` in a message or a participant named after a keyword. | Mermaid's own error, `RESERVED-ID`, `BRACE-IN-LABEL`, `DOTTED-EDGE-SYNTAX`, `SEMICOLON-IN-MESSAGE`, `RESERVED-PARTICIPANT` |
| **Layout** | Lines that cross, labels on top of each other or on a box, and lines that pass through a box they do not connect to. | `CROSSING`, `LABEL-COLLISION`, `LABEL-ON-NODE`, `EDGE-THROUGH-NODE` |
| **Colour** | Text too faint on its box, boxes that vanish on a white or a dark page, borders invisible on a dark page, and two colours that come out too close under simulated colour blindness. | `COLOUR`, `COLOUR-CVD` |
| **Conventions** | Mermaid's built-in C4 type, a theme forced on the diagram, filled boundaries, one-off box styles, boxes without a class, label lines that are too long, more than 12 boxes, and, in C4 diagrams, boxes without a type line or arrows without a label. | `C4-NATIVE`, `PINNED-THEME`, `BOUNDARY-FILL`, `INLINE-STYLE`, `NO-CLASS`, `LONG-LABEL-LINE`, `LONG-EDGE-LABEL`, `TOO-MANY-ELEMENTS`, `NO-STEREOTYPE`, `UNLABELLED-EDGE` |

A missing title or description is reported as a warning (`NO-TITLE`,
`NO-DESCRIPTION`) but does not fail the check. The description is what a screen
reader reads aloud.

## Two ways to use it with an agent

### Writing a new document

Ask the agent for the document. With the skill installed, it follows these
conventions without being told; saying which C4 levels you want helps:

> Write `docs/design.md` describing this service. Include a C4 system context
> diagram and a C4 container diagram. Verify both before you finish.

The agent then works through [the loop](#the-loop-the-skill-imposes) until the
check passes, and looks at both pictures before it says it is done. You review
the pictures, not the Mermaid text.

### Updating a document that already has diagrams

Measure first, so you can tell an improvement from a step backwards:

```bash
# Save pictures of the current diagrams as a baseline
node .claude/skills/mermaid-c4/tools/verify.mjs --render .before docs/design.md
```

Then give the agent a narrow task. The check can report many kinds of problem at
once, and fixing them all in one go gives you a change too large to review:

> `docs/design.md` fails the diagram check. Fix only the COLOUR, COLOUR-CVD and
> BOUNDARY-FILL findings. Do not change any diagram's structure. Re-run the
> check and show me before and after.

Save new pictures next to the baseline and compare each pair:

```bash
# Save pictures of the changed diagrams, to compare with .before
node .claude/skills/mermaid-c4/tools/verify.mjs --render .after docs/design.md
```

Fix one kind of problem at a time, in this order, because each step changes more
of the diagram than the one before: diagrams that won't draw, then colours, then
long labels, then layout, then structure.

### Diagrams drawn by a program

Some diagrams are not written by hand: a library or script generates them, for
example a tool that exports its workflow as Mermaid. You cannot move those
boxes, so some layout rules can never pass. Add a comment line inside the
diagram that names the rules to skip:

```text
%% mermaid-c4: allow CROSSING, EDGE-THROUGH-NODE
```

`CROSSING` means lines that cross; `EDGE-THROUGH-NODE` means a line passing
through a box it does not connect to. Any rule name from the table above works.
The checker still counts what it skipped, for example "2 suppressed by
allow-list", so the exception stays visible instead of hiding the problem.

## Checking the checker

A checker that approves everything is worse than none: it gives you confidence
it has not earned. So the skill has its own test. Run it from the skill's folder
(the root of this repository, or `.claude/skills/mermaid-c4` once installed):

```bash
# Run the checker's own tests
npm test
```

It runs the checker on five sample diagrams in [tests/fixtures/](tests/fixtures/):
four broken on purpose, each of which must be caught by the rules named for it,
and one correct one that must pass. It also checks that a
bad `--max-elements` value, or no file at all, stops with a usage message. A
passing run ends with `8/8 expectations met.`

If you change this README, also run `npm run test:readme`. It runs the commands
in the Install, Use, Updating and Checking sections, and the allow line, in a new,
empty project, the way a first-time user would. It does not rerun the failing
examples further down. CI runs it on every push.

## The loop the skill imposes

The colours are not the main point. The main point is that the agent may not
call a diagram finished just because its text looks right. `SKILL.md` makes it
follow this loop:

```mermaid
---
title: The loop the skill makes the agent follow
---
flowchart TD
  accDescr: The agent writes the diagram and runs the check, fixing what it reports until the check passes. Then it looks at the light and dark pictures. If the same layout problem comes back twice, or the pictures miss the point, it rethinks what the diagram shows and starts again.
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

1. **Write the diagram, then run the check.** Fix what it reports and run the
   check again, until it passes.
2. **Know when to stop fixing.** If the same layout problem comes back after
   two attempts at rearranging the boxes, the drawing is not the problem: the
   diagram is trying to show the wrong thing. Usually it shows steps in the
   order they happen where it should show which part depends on which, or it
   carries detail that belongs one zoom level down.
   [references/pitfalls.md](references/pitfalls.md) has worked examples of both.
3. **Then look.** A passing check means the diagram cleared the checker's colour
   and layout rules. It does not mean the diagram reads clearly or is right.

   So the agent opens the light and dark pictures and asks whether the diagram
   makes its point. If it does not, it rethinks the diagram and starts again.

The diagram above went through this loop itself. Its first version had three
lines running back to the top, and two rounds of reordering still left lines
crossing. Merging the two "start again" paths into one "Rethink" step fixed it.

## Examples

[examples/](examples/) holds three levels of one system, all passing the check:
the system in its context, its containers (the parts that run separately), and
the components inside one container. They draw DeployDesk, the author's
billing-support agent, using made-up data. `dark-mode-fixed.mmd` is the
corrected diagram from the pictures at the top. [examples/renders/](examples/renders/)
has a light and a dark picture of each.

## Worked example: what a failing check looks like

These are real results from running the checker on each broken sample, from the
root of this repository.

**Colours picked by hand.** This is the diagram from the pictures at the top.
The checker flags both pale fills, which barely differ from a white page (only
their borders keep them visible), and the filled boundary that hides the
"Cloud" label in dark mode.

```text
$ node tools/verify.mjs tests/fixtures/bad-colours.mmd
FAIL  bad-colours.mmd   (plain, 2 elements, 1 edges)
      tests/fixtures/bad-colours.mmd:11  [COLOUR] classDef pale: fill #dbeafe is 1.22:1 against a white page — the shape will wash out in light mode
          → Use a palette role from references/palette.md, or pick colours that clear the same gates.
      tests/fixtures/bad-colours.mmd:12  [COLOUR] classDef store: fill #fef3c7 is 1.11:1 against a white page — the shape will wash out in light mode
          → Use a palette role from references/palette.md, or pick colours that clear the same gates.
      tests/fixtures/bad-colours.mmd:15  [BOUNDARY-FILL] boundary "box" has a fill
          → A filled boundary keeps its light colour when the page turns dark, and the host's dark edge labels then land on top of it. That is the usual cause of black label boxes on a pale panel. Use `fill:none` and let the page show through.

0/1 diagrams pass.

```

**Two colours that come out too close under simulated colour blindness.** The
slate and plum fills score a difference of only 17, where 60 is the pass mark.

```text
$ node tools/verify.mjs tests/fixtures/bad-cvd.mmd
FAIL  bad-cvd.mmd   (plain, 2 elements, 1 edges)
      tests/fixtures/bad-cvd.mmd:10  [COLOUR-CVD] offline (#5A6472) and external (#7A4585) collapse to distance 17 for a colourblind reader
          → These two roles are indistinguishable for roughly one man in twelve. Either merge the roles, or move one of them onto a non-colour channel — a dashed boundary or a different shape.

0/1 diagrams pass.

```

**Mermaid's built-in C4 type.** The checker stops at the first line and asks
for a flowchart instead.

```text
$ node tools/verify.mjs tests/fixtures/bad-native-c4.mmd
FAIL  bad-native-c4.mmd   (plain, 3 elements, 0 edges)
      tests/fixtures/bad-native-c4.mmd:1  [C4-NATIVE] uses Mermaid's native C4 syntax
          → Mermaid's own docs say C4 has no automated layout — shape position depends on statement order, and it is still marked experimental. Rewrite as `flowchart` and carry the C4 meaning in classDef roles and [Stereotype] label lines. See references/c4-conventions.md.

0/1 diagrams pass.

```

**Mistakes that stop the drawing.** Mermaid's own error comes first, then the
three rules that explain it: a box named `graph`, a brace inside a label, and a
dotted arrow written in the wrong form.

```text
$ node tools/verify.mjs tests/fixtures/bad-syntax.mmd
FAIL  bad-syntax.mmd   (plain, 3 elements, 2 edges)
      does not render: Parse error on line 3:
...n the solid form.  graph["<b>Answer gra
----------------------^
Expecting 'SEMI', 'NEWLINE', 'SPACE', 'EOF', 'subgraph', 'end', 'acc_title', 'acc_descr', 'acc_descr_multiline_value', 'AMP', 'COLON', 'STYLE', 'LINKSTYLE', 'CLASSDEF', 'CLASS', 'CLICK', 'DOWN', 'DEFAULT', 'NUM', 'COMMA', 'NODE_STRING', 'BRKT', 'MINUS', 'MULT', 'UNICODE_TEXT', 'direction_tb', 'direction_bt', 'direction_rl', 'direction_lr', 'direction_td', got 'GRAPH'
      tests/fixtures/bad-syntax.mmd:6  [RESERVED-ID] "graph" is a Mermaid keyword and cannot be a node id
          → The diagram will not render at all — the parser reads it as the start of a statement. Rename it, e.g. "graphNode".
      tests/fixtures/bad-syntax.mmd:9  [BRACE-IN-LABEL] edge label contains a brace
          → A `{` or `}` inside a label is a lexical error.
      tests/fixtures/bad-syntax.mmd:10  [DOTTED-EDGE-SYNTAX] labelled dotted edge uses the solid-edge form
          → A dotted edge with a label must be written `A -. "text" .-> B`. Writing `A -- "text" -.-> B` is a lexical error.

0/1 diagrams pass.

```

## What the checker cannot tell you

A passing check means the diagram cleared the checker's rules for colour,
layout and syntax. It does not mean the diagram reads clearly or is right. The
checker cannot judge whether each box stands for the right thing, or whether an arrow
should show what depends on what or the order in which things happen.

Two layout limits are worth knowing. Pictures drawn on your machine may use a
layout engine (ELK) that GitHub does not include, so GitHub can lay the same
diagram out differently. And Mermaid can ignore a `direction` set inside a
boundary when an arrow crosses that boundary, so changing it may change nothing.
Look at both pictures, and read the diagram for its meaning.
[references/pitfalls.md](references/pitfalls.md) covers these cases.

## License

MIT. See [LICENSE](LICENSE).
