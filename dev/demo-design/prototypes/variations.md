# Four more looks for the flat loop

On 2026-11-13 the person chose the flat prototype, drawn on plain paper with no dots behind the
loop. `results.md` compares it with the other two prototypes. Before the site is built, the person
wanted to see a few more looks for it: other colours, fonts, box shapes and arrow shapes. So
Fable 5.2 built four variations of flat:

- `flat-keycap/`: keycaps;
- `flat-sketch/`: a pencil sketch;
- `flat-transit/`: a transit map;
- `flat-receipt/`: till receipts.

Each keeps flat's loop: the same steps in the same places, joined by the same routes. Each plays
the same recorded question with the shared player, on plain paper. Like the prototypes, they are
throwaway: the site rewrites the chosen look.

The person compared all four, and this record describes all four. The pencil sketch is not in the
repository, though, at the person's choice: its font's licence names an email address. So only
three folders are kept. Test option 12 in `docs/running.md` shows how to open them and how to
measure them.

## How the variations are built

`flat-looks.js` draws what the variations share. It places the loop, writes the names and the arrow
tags, and leaves the measurements that `make demo-prototype-measure` reads. Each variation's
folder holds only what makes it different:

- `draw.js`: the shapes of one box and of one arrow;
- `tokens.css`: its colours and fonts, which replace those in `dev/demo-design/tokens.css`;
- `look.css`: its line widths, dashes and animations, coloured only with its tokens.

`flat/`, the shared drawing code and the player are unchanged. So flat's own page still has the
dotted paper.

## How they were measured

- **Checks and measurements:** as in `results.md`, on 2026-11-13, with
  `make demo-prototype-measure`, on an Apple M2 Pro, in Chrome from Puppeteer 25.12.0. Fable 5.2
  ran the command, and so did Claude Code, before and after the last fixes. Those removed the
  links to Sketchbook and fixed Transit map's middle dot. The frame rates below cover all these
  runs. The download sizes come from Claude Code's last run, except Sketchbook's, which come
  from the run before it.
- **Colours:** `make check` runs on each variation's `tokens.css` the same tests it runs on
  `tokens.css`. Every listed pair of colours must meet its contrast ratio, in light and dark
  mode. A variation must list every pair that `tokens.css` lists, and may add its own. The four
  step colours must stay at least 0.12 apart in OKLab, a colour space where equal distances look
  about equally different. That holds in normal vision and in a simulation of each of the three
  common kinds of colour blindness. The brief's "Telling the step colours apart" explains the
  0.12 mark.
- **By eye:** Claude Code looked at each variation at 320 and 1440 pixels wide, in light and dark
  mode, at step 7 and at the last step. Step 7 shows boxes waiting, running and done, and arrows
  in all three states. The last step also shows a skipped box.

## Results

| | Flat | Keycaps | Sketchbook | Transit map | Receipts |
| --- | --- | --- | --- | --- | --- |
| Download, Brotli | 95.1 kB | 49.6 kB | 88.0 kB | 65.5 kB | 98.4 kB |
| Download, gzip | 99.0 kB | 54.5 kB | 93.0 kB | 70.5 kB | 103.3 kB |
| Fonts in the download | 70.6 kB, 2 files | 18.9 kB, 1 file | 56.1 kB, 2 files | 34.5 kB, 2 files | 67.3 kB, 3 files |
| Frames in the slowest second | 60 | 60 | 60 | 60 | 60 |
| Closest two step colours, at least 0.12 | 0.122 | 0.136 | 0.127 | 0.135 | 0.124 |
| Loop height at 320, 768 and 1440 px | 720, 720 and 744 px | 720, 720 and 721 px | 720, 720 and 721 px | 720, 720 and 743 px | 720, 720 and 721 px |
| Closest two boxes at 320 px | 36.7 px | 38.2 px | 39.4 px | 36.7 px | 39.7 px |
| Shortest visible arrow at 320 px, at least 28 px | 30.9 px | 31.7 px | 32.3 px | 30.9 px | 32.4 px |
| Arrow tags beside their arrow at 320 px | 1 | 1 | 1 | 1 | 1 |
| Arrow tags beside their arrow at 768 and 1440 px | 5 | 5 | 5 | 5 | 5 |
| Reduced motion, keyboard, arrows lit in order | Pass | Pass | Pass | Pass | Pass |

- **Flat's column** comes from Claude Code's run alone. `results.md` has its three earlier runs,
  in which its slowest second held 59 or 60 frames.
- **The fonts** are counted as stored, since they are compressed already. Flat loads Fraunces and
  Atkinson Hyperlegible Next. Sketchbook keeps Atkinson Hyperlegible Next for its body text, and
  adds Kalam.
- **Closest two step colours** is the smallest distance in OKLab between two of the four step
  colours. It is taken over light and dark mode, normal vision and the three simulations.

All four variations pass every check, reach the frame-rate bar in both runs, and stay under the
home page's limit of 150 kB with Brotli. The heaviest, Receipts, leaves 51.6 kB to spare.

## What each one changes, and what it does better

In every look, the arrow tags, the caption below the loop and the values in the panel's fact
lists use a monospace font: the computer's own, as in flat, except in Receipts.

### Keycaps

- **Boxes:** each step is a key with rounded corners, sitting on a base of its step colour. The
  base shows as a lip below the key. The running key fills with its step colour, and is pressed
  down and let go while its base stays still. A done key gets a thick ring of its step colour,
  edged in ink.
- **Arrows:** a string of beads while the question hasn't taken it, and a solid cord once it
  has. On the current arrow, larger beads of the running step's colour roll along an ink cord.
  The bends are rounded.
- **Fonts:** Familjen Grotesk, in one variable font file, for the headings, the step names and
  the body text.
- **Colours:** blue plans, pink does the work, lime checks and red-orange ends. On light paper,
  pink and lime fall under 3:1, so each pink or lime line and fill has an ink edge.
- **Buttons and the panel** are keys too: each has a lip below it, and a button moves down when
  pressed.
- **What it does better:** it is the most playful. It also downloads the least, about half as
  much as flat, because one small font file is the only font it downloads.

### Sketchbook

- **Boxes:** each box is drawn twice in pencil. Its lines bow a little and run past the corners.
  It has a wavy stripe of its step colour, and a hatched pencil shadow on the paper. A done box
  is gone over in felt-tip: a thick line of its step colour on ink. The running box fills with
  its step colour, as in flat.
- **Arrows:** pencil dots while the question hasn't taken the arrow, and a pencil line once it
  has. The current arrow is felt-tip dashes of the running step's colour on ink. Every arrow has
  an open head of two strokes.
- **Fonts:** Kalam, a handwriting font, for the step names and headings. The body text keeps
  flat's Atkinson Hyperlegible Next.
- **Colours:** magenta plans, blue does the work, yellow checks and orange ends. On light paper,
  yellow and orange fall under 3:1, so each yellow or orange line and fill has an ink edge.
- **What it does better:** it has the hand-drawn edge that `results.md` lists under "What none
  of them does yet". It is the closest to the brief's chosen direction, "Drawn and warm", and
  the warmest of the four.

### Transit map

- **Boxes:** each step is a station sign with cut corners and a header band of its step colour.
  A done sign gets a thick outline of its step colour, edged in ink.
- **Arrows:** thick lines whose bends are cut at 45°. A line the question hasn't taken is two
  thin rails, as a map draws a line not yet open. Once taken, it is solid ink. The current line
  is the running step's colour inside an ink casing, with thin dashes running along its middle.
- **Fonts:** Overpass, in two weights, for the headings, the step names and the body text. Small
  headings are in capitals. The middle dot "·" comes from the computer's own font, as "What to
  know before choosing" explains.
- **Colours:** navy plans, blue does the work, amber checks and crimson ends. On light paper,
  amber falls under 3:1, so each amber line and fill has an ink edge.
- **What it does better:** it has the boldest lines, so the question's path stands out the most
  of the four. Its waiting lines read as "not open yet" without any dots.

### Receipts

- **Boxes:** each step is a till receipt with a torn, zigzag bottom edge, a header band of its
  step colour and a dashed tear line under the band. A second sheet lies under each receipt. A
  done receipt gets a thick outline of its step colour, edged in ink, and a rubber stamp: a
  tilted ring of its step colour with a tick.
- **Arrows:** fine lines with tight, rounded bends, each starting at a dot, with a slim head. A
  line the question hasn't taken is fine dashes, and a taken one is a fine ink line. The current
  line is thicker dashes of the running step's colour on ink.
- **Fonts:** Zilla Slab, a slab serif, in two weights, for the headings, the step names and the
  body text. IBM Plex Mono for the monospace text, and for the small headings, the step count
  and the colour key.
- **Colours:** teal plans, ink blue does the work, pink checks and red ends. On light paper, pink
  falls under 3:1, so each pink line and fill has an ink edge.
- **What it does better:** it suits the subject, billing. Its fine lines make it the calmest of
  the four. It downloads the most of the four, still well under the limit.

## Where they depart from the storyboard

`storyboard.toml` says how each state of a box and of an arrow looks. Every state is still there
in all four, but some are drawn differently:

- **The stripe:** Keycaps has none; its base carries the step colour instead. Sketchbook's is
  wavy. Transit map's is a header band, and Receipts' a header band over a dashed tear line.
- **A running box:** in Keycaps, the key moves down and back while its base stays still. In the
  storyboard, the whole box rises.
- **An arrow not yet taken:** Keycaps draws beads, Transit map two thin rails, and Receipts short
  dashes. In the storyboard, it is dotted.
- **The current arrow:** in Transit map, the line stays solid, and dashes run along its middle.
  In the storyboard, the line itself is dashed. Under reduced motion, all four draw it as a solid
  line, as the storyboard does.
- **A done box:** Receipts' tick sits in a stamp of the step colour, not in a plain badge.
- **The ink edge:** each look edges its own pale colours in ink, not flat's gold.

If the site takes one of these looks, the storyboard changes to match it.

## What to know before choosing

- **Flat's page doesn't link to the variations.** Each variation kept links to flat and to the
  other two. Test option 12 lists every address.
- **Transit map lost a space, now fixed.** In this Overpass file, the middle dot "·" takes up no
  width, so it was painted over the space after it. So "Variation of flat · Transit map" read
  "VARIATION OF FLAT ·TRANSIT MAP". The note under the loop and the search step's results in the
  panel had the same gap. `flat-transit/tokens.css` now leaves the dot out of Overpass, so the
  browser draws it in the computer's own font. That font differs from one computer to another,
  and the fix was checked on a Mac only.
- **The colour margins are all wider than flat's.** Every variation's closest two step colours
  are further apart than flat's 0.122. Receipts comes closest to the mark, at 0.124: teal and red
  in light mode, as a reader with deuteranopia sees them. Deuteranopia is a kind of red-green
  colour blindness.
- **Keycaps' buttons and the keyboard check.** The check counts a box shadow as a focus ring.
  Keycaps' buttons always have one, the key's lip, so for them the check can't fail. Claude Code
  checked by hand instead: reached with Tab, Continue shows an outline 2 px thick in the focus
  colour, outside its lip.

## The choice

The person chose the transit map on 2026-11-13, because it is the easiest of the four to read.
The brief records the choice under "The chosen look". Its missing space after a middle dot was
then fixed, as "What to know before choosing" describes.
