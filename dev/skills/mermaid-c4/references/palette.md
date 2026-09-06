# The palette, and why these colours

## The failure this fixes

Hosts that render Mermaid — GitHub most importantly — detect light and dark mode
and theme the diagram accordingly. That works well until you style anything
yourself. Your `classDef` fills are fixed values; edge lines, edge-label
backgrounds and default node fills are not. Style the nodes with pale fills and
the result in dark mode is a diagram whose boxes came from the light theme and
whose edges came from the dark one. The visible symptom is dark edge-label
boxes stranded on a pale `subgraph` panel.

Two escapes exist. Style *nothing* and accept no colour coding, or style
*enough* that the mismatch cannot arise. This palette is the second.

## The construction

- **Fills are dark and opaque.** Text contrast is then a property of the fill
  alone, so it is identical in both modes. A dark fill also separates the shape
  from a light page.
- **Text is always white.** One value, never in question.
- **Strokes are light tints.** On a dark page the dark fill approaches the
  background; the stroke is what keeps the shape's outline.
- **Boundaries have `fill:none`.** The page shows through, so a boundary is
  never a pale rectangle under dark edge labels. Its own label text inherits
  the host theme and therefore adapts.
- **No pinned `theme`.** Leaving it unset keeps edges and edge labels adaptive,
  which is exactly the half you are not styling.

## The colours

Hues are darkened Okabe-Ito — the colourblind-safe palette recommended by
*Nature Methods* — chosen by searching candidates against four gates
simultaneously.

| Role | Fill | Stroke | White on fill | Fill on `#ffffff` | Fill on `#0d1117` |
|---|---|---|---:|---:|---:|
| `person` | `#256B3E` | `#6EE7B7` | 6.46:1 | 6.46:1 | 2.93:1 |
| `focus` | `#124E8C` | `#7DD3FC` | 8.42:1 | 8.42:1 | 2.25:1 |
| `container` | `#2073B0` | `#BAE6FD` | 5.07:1 | 5.07:1 | 3.73:1 |
| `datastore` | `#A16207` | `#FCD34D` | 4.92:1 | 4.92:1 | 3.84:1 |
| `external` | `#7C3AED` | `#DDD6FE` | 5.70:1 | 5.70:1 | 3.32:1 |
| boundary | `none` | `#6E7781` | — | 4.55:1 | 4.16:1 |

Every white-on-fill ratio clears WCAG AA (4.5:1) for normal text.

## The gates

Enforced by `auditColours()` in `tools/palette.mjs`, so a project that
substitutes its own colours is held to the same bar rather than exempted.

| Gate | Threshold | What it prevents |
|---|---:|---|
| text on fill | 4.5:1 | unreadable labels |
| fill on white page | 2.0:1 | shapes washing out in light mode |
| fill on `#0d1117` | 2.0:1 | shapes disappearing in dark mode |
| stroke on `#0d1117` | 3.0:1 | a dark fill with no outline on a dark page |
| pairwise CVD distance | 60 | two roles that a colourblind reader cannot tell apart |

## Why only five roles

The CVD gate is what limits the count, and it bites earlier than expected.
Roughly one man in twelve has some colour vision deficiency. Simulating
deuteranopia, protanopia and tritanopia over an earlier six-role palette found
slate grey and plum collapsing to a distance of **17** under protanopia — two
roles that were, for those readers, the same colour.

The fix was not a different purple. It was deleting the role: the sixth role had
been "offline / not deployed", which is a *modifier* rather than a category. It
became a dashed boundary. The current five have a worst-case separation of 82
across all three simulated deficiencies.

The general rule: when you want a sixth colour, you almost always want a second
channel. Shape and dash pattern are free, and they survive greyscale printing,
which no colour palette does.

## Substituting your own colours

Fine, provided they pass. `tools/verify.mjs` audits whatever `classDef` values
it finds. To check a candidate before writing it into a diagram:

```js
import { auditColours, worstCvdSeparation } from './tools/palette.mjs';
console.log(auditColours({ fill: '#8A5A00', stroke: '#FCD34D', color: '#ffffff' }));
console.log(worstCvdSeparation('#8A5A00', '#5A6472'));  // want >= 60
```
