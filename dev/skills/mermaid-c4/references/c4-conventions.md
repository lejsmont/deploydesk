# C4, written as a flowchart

C4 is a way to draw software at a few zoom levels, each one showing the inside of
a single box from the level above. This page shows how to draw it with Mermaid's
ordinary `flowchart`, and why not with Mermaid's built-in C4 diagram types.

## The levels, shown

These are the three examples in [examples/](../examples/), all drawn by this
skill. Each picture follows your GitHub light or dark setting.

**Level 1, system context.** Who uses the system, and what it depends on. No
internals at all. If a reader cannot tell from this diagram who is responsible
for what, the diagram has failed. Usually 4 to 8 boxes.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../examples/renders/l1-context.mmd.dark.png">
  <img alt="Level 1: the people who use the system and the outside systems it depends on" src="../examples/renders/l1-context.mmd.light.png" width="640">
</picture>

**Level 2, containers.** The parts that run separately: a service, a database, a
single-page app, a scheduled job. Each gets its technology. Not classes, not
modules. Usually 5 to 10 boxes.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../examples/renders/l2-containers.mmd.dark.png">
  <img alt="Level 2: the separately running parts of the system and the technology of each" src="../examples/renders/l2-containers.mmd.light.png" width="640">
</picture>

**Level 3, components.** The main parts inside *one* container from Level 2. Draw
this for the container that matters and skip it for the rest.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../examples/renders/l3-components.mmd.dark.png">
  <img alt="Level 3: the main parts inside one container" src="../examples/renders/l3-components.mmd.light.png" width="640">
</picture>

**Level 4, code.** Classes and functions. Almost never worth drawing; generate it
from the code if you must.

Two good levels beat four thin ones. Draw a level because a reader needs it.

## Why not Mermaid's built-in C4 types

Mermaid has diagram types made for C4 (`C4Context`, `C4Container` and others),
but they do not lay the boxes out for you. Mermaid's documentation says each box's
position comes from the order the statements are written in, and that layout
statements will not be supported. The feature has been marked experimental for
years, with documented gaps in tags, links, legends and layout control.

In practice, a built-in C4 diagram of any size needs a hand-set pixel nudge on
each arrow (`$offsetX="-135"`), plus comments recording how the current version
of Mermaid wraps each row. That is manual layout stored in a text file. It breaks
when Mermaid is upgraded, and it is exactly the work a layout engine exists to do.

A `flowchart` gives you automatic layout and line routing (Mermaid's default
layout engine, dagre), colour classes that work, boundaries that can sit inside
each other, and a syntax that is not experimental. C4 is a way of *modelling*
software; it does not need Mermaid's C4 renderer.

## Each C4 element, written as a flowchart

The left column is Mermaid's built-in C4 syntax; the right column is the
flowchart you write instead.

| Built-in C4 | Flowchart |
|---|---|
| `Person(id, name, desc)` | `id(["<b>name</b><br><i>[Person]</i><br>desc"])` + `class id person` |
| `System(id, ...)`, the system in focus | `id["…<i>[Software system]</i>…"]` + `class id focus` |
| `System_Ext(id, ...)` | `id[["…<i>[External system]</i>…"]]` + `class id external` |
| `Container(id, name, tech, desc)` | `id["<b>name</b><br><i>[tech]</i><br>desc"]` + `class id container` |
| `ContainerDb` / `ComponentDb` | `id[("…")]` + `class id datastore` |
| `Component(id, ...)` | same as `Container`, with `class id container` |
| `System_Boundary` / `Container_Boundary` | `subgraph b ["name"] … end` + `style b fill:none,…` |
| `Rel(a, b, "what", "how")` | `a -- "what<br><i>[how]</i>" --> b` |
| `Rel_Back` / dashed | `a -. "what" .-> b` |

People, data stores and external systems also have their own shapes, so they
still stand out in black and white and for colour-blind readers. The system in
focus and the containers are both plain boxes; they differ by colour and by their
type line.

## Component diagrams show who uses what, not the order of events

This is the most common modelling mistake, and the one that produces layouts no
reordering can fix. A component diagram answers *what uses what*. As soon as you
draw "the checker sends it back to the graph", you have drawn a loop, and the
layout engine has to route an arrow backwards across the whole diagram. That
arrow is what crosses the others.

The order of events belongs in a sequence diagram or a state diagram. Keeping
the component diagram to "A uses B" usually removes the crossings by itself.

## Size

Twelve boxes is the most this skill allows in one diagram, and eight is a better
target. Past a dozen boxes, readers skim instead of reading. When you go over,
the answer is another level or another diagram, never a smaller font.

## Boundaries

Draw a boundary (`subgraph`) around things that are deployed together (a cloud
account, a cluster, a container) or around a trust boundary, where data passes
between parts with different permissions. Do not draw one just to group things
that feel related: an unnecessary boundary limits where the layout engine can put
boxes and gives the reader nothing.

Boundaries inside boundaries work, but this is where the layout engine is
weakest. Two levels of nesting is the practical limit, and `direction` set inside
a `subgraph` is ignored whenever an arrow crosses its edge, which is almost
always.
