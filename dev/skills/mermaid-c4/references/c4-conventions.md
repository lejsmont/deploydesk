# C4, written as a flowchart

## Why not the native syntax

Mermaid's `C4Context` family has no automatic layout. The documentation says
element position is controlled by the order statements are written, and that
layout statements will not be supported. It has been marked experimental for
years, with documented gaps in tags, links, legends and layout control.

In practice a native C4 diagram of any size needs per-relationship pixel nudges
(`$offsetX="-135"`) and comments recording how the current renderer wraps rows.
That is manual layout stored in a text file. It breaks on upgrade, and it is
exactly the work a layout engine exists to do.

`flowchart` gives you dagre's layout and edge routing, working `classDef`
styling, nested `subgraph` boundaries, and a syntax that is not experimental.
C4 is a *modelling* discipline; it does not require Mermaid's C4 renderer.

## The mapping

| C4 | flowchart |
|---|---|
| `Person(id, name, desc)` | `id(["<b>name</b><br><i>[Person]</i><br>desc"])` + `class id person` |
| `System(id, ...)` — the one in focus | `id["…<i>[Software system]</i>…"]` + `class id focus` |
| `System_Ext(id, ...)` | `id[["…<i>[External system]</i>…"]]` + `class id external` |
| `Container(id, name, tech, desc)` | `id["<b>name</b><br><i>[tech]</i><br>desc"]` + `class id container` |
| `ContainerDb` / `ComponentDb` | `id[("…")]` + `class id datastore` |
| `Component(id, ...)` | same as `Container`, `class id container` |
| `System_Boundary` / `Container_Boundary` | `subgraph b ["name"] … end` + `style b fill:none,…` |
| `Rel(a, b, "what", "how")` | `a -- "what<br><i>[how]</i>" --> b` |
| `Rel_Back` / dashed | `a -. "what" .-> b` |

Shape carries meaning independently of colour, which is what keeps the diagram
legible in greyscale and for colourblind readers.

## The levels

**Level 1 — system context.** Who uses the system, and what it depends on. No
internals whatsoever. If a reader cannot tell from this diagram who is
accountable for what, the diagram has failed. Typically 4–8 elements.

**Level 2 — containers.** The separately deployable or runnable things: a
service, a database, a single-page app, a scheduled job. Each gets its
technology. Not classes, not modules. Typically 5–10 elements.

**Level 3 — components.** The major parts inside *one* container from Level 2.
Draw this for the container that matters and skip it for the rest.

**Level 4 — code.** Almost never worth drawing. Generate it if you must.

Two well-made levels beat four thin ones. Draw a level because a reader needs it.

## Component diagrams show dependency, not sequence

The most common modelling error, and the one that produces unroutable layouts.
A component diagram answers *what uses what*. The moment you draw "the checker
sends it back to the graph", you have written a cycle, and the layout engine
must route an edge backwards across the whole diagram — which is what creates
crossings that no amount of reordering will fix.

Behaviour belongs in a sequence diagram or a state diagram. Keeping the
component diagram a dependency graph usually makes it planar for free.

## Sizing

Twelve elements is the ceiling this skill enforces, and eight is a better
target. A diagram past a dozen boxes stops being read and starts being skimmed.
When you exceed it, the answer is another level or another diagram — never a
smaller font.

## Boundaries

Use a `subgraph` for a deployment boundary (a cloud account, a cluster, a
container) or a trust boundary. Do not use one merely to group things that feel
related; an unnecessary boundary constrains the layout engine and buys nothing.

Nested boundaries are supported but are dagre's weakest area. Two levels of
nesting is the practical limit, and `direction` inside a `subgraph` is ignored
whenever an edge crosses that subgraph's boundary — which is almost always.
