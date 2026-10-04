# The palette, and why these colours

## The problem it fixes

GitHub, like most sites that draw Mermaid, follows the reader's light or dark
setting and recolours the diagram to match. That works until you colour anything
yourself. The colours you set in a class (`classDef`) stay exactly as written,
while lines, label backgrounds and uncoloured boxes switch with the page.

Colour a boundary pale and view it on a dark page: the panel stays light while
its label switches to the dark theme's white text, so the label disappears. If an
arrow's label lands on that panel, GitHub's dark label background sits on it as a
black box. The pictures at the top of the [README](../README.md) show the first of
these: the "Cloud" panel stays white and its label is gone.

There are two ways out. Colour *nothing*, and give up colour-coding the kinds of
box. Or colour *in a way that cannot clash*. This palette is the second.

## How it is built

- **Box fills are dark and solid.** The text's contrast then depends on the fill
  alone, so it is the same in both modes. A dark fill also stands out from a
  white page.
- **Text is always white.** One value, never in doubt.
- **Borders are light tints.** On a dark page a dark fill comes close to the
  background colour; the light border is what keeps the box's outline visible.
- **Boundaries have `fill:none`.** The page shows through, so a boundary is never
  a pale panel under dark labels. Its label takes GitHub's colours and switches
  with the page.
- **No fixed `theme`.** Leaving the theme unset lets GitHub keep switching lines
  and label backgrounds, which are exactly the parts you are not colouring.

## The colours

The colours are darkened versions of the Okabe–Ito palette, a set designed to
stay distinct for colour-blind readers and recommended in *Nature Methods*. Each
was found by trying candidates against the five tests below at once.

Contrast is a ratio from 1:1 (no difference) to 21:1 (black on white). WCAG, the
common web accessibility standard, asks for at least 4.5:1 between normal-size
text and its background.

| Class | Fill | Border | White text on fill | Fill on a white page | Fill on a dark page (`#0d1117`) |
|---|---|---|---:|---:|---:|
| `person` | `#256B3E` | `#6EE7B7` | 6.46:1 | 6.46:1 | 2.93:1 |
| `focus` | `#124E8C` | `#7DD3FC` | 8.42:1 | 8.42:1 | 2.25:1 |
| `container` | `#2073B0` | `#BAE6FD` | 5.07:1 | 5.07:1 | 3.73:1 |
| `datastore` | `#A16207` | `#FCD34D` | 4.92:1 | 4.92:1 | 3.84:1 |
| `external` | `#7C3AED` | `#DDD6FE` | 5.70:1 | 5.70:1 | 3.32:1 |
| boundary | `none` | `#6E7781` | — | 4.55:1 | 4.16:1 |

Every white-on-fill ratio meets the 4.5:1 minimum.

## The tests every colour must pass

`auditColours()` in [tools/palette.mjs](../tools/palette.mjs) runs these on every
class the checker finds, so a project that picks its own colours is held to the
same bar rather than let off.

| Test | Pass mark | What it prevents |
|---|---:|---|
| text on fill | 4.5:1 | labels nobody can read |
| fill on a white page | 2.0:1 | boxes washing out in light mode |
| fill on `#0d1117` | 2.0:1 | boxes disappearing in dark mode |
| border on `#0d1117` | 3.0:1 | a dark box with no visible outline on a dark page |
| difference between any two fills under simulated colour blindness | 60 | two kinds of box that look the same |

The last test simulates the three kinds of colour blindness that remove one type
of colour receptor (deuteranopia, protanopia and tritanopia) and scores how far
apart two colours still look. 60 is the smallest gap allowed.

## Why only five kinds of box

The colour-blindness test is what limits the count, and it bites earlier than you
might expect. About one man in twelve has some form of colour blindness. An
earlier six-colour palette had slate grey and plum; under simulated protanopia
they came out at a difference of **17**, so for those readers they were the same
colour.

The fix was not a different purple. It was removing that kind of box: the sixth
colour had meant "offline / not deployed", which describes a box rather than
naming a kind of box. It became a dashed border. The five colours left are at
least 82 apart under all three simulations.

The general rule: when you want a sixth colour, you almost always want a second
way of showing a difference. Shape and dashed lines cost nothing, and unlike any
colour they survive printing in black and white.

## Using your own colours

That is fine, as long as they pass. `tools/verify.mjs` tests whatever colours it
finds in a diagram's classes. To test a colour before using it:

```js
// Run from the skill's folder, for example with: node --input-type=module -e '...'
import { auditColours, worstCvdSeparation } from './tools/palette.mjs';
// An empty list means the colours pass the four tests above that look at one colour
console.log(auditColours({ fill: '#8A5A00', stroke: '#FCD34D', color: '#ffffff' }));
// How far apart two fills stay under simulated colour blindness; 60 or more passes
console.log(worstCvdSeparation('#8A5A00', '#5A6472'));
```
