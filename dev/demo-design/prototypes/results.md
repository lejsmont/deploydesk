# The loop prototypes: what each one does better

The demo site will show DeployDesk's loop: the steps it takes to answer a question, lighting up in
turn as one recorded question moves through them. Three prototypes draw that loop in three ways,
so that the person can choose one way for the site:

- `flat/`: flat, in SVG;
- `isometric/`: as paper blocks on a plane seen from above;
- `webgl/`: as paper blocks in a 3D scene, drawn with WebGL by the three.js library.

All three play the same recorded question, `sample-run.json`. It is the question
`tool_chained_current_plan_features`, as DeployDesk answered it in reference run 1. The reference
runs are 3 recorded `make eval-live` runs of the frozen 53 eval questions, kept to compare
DeployDesk's scores before and after a change. In this run, DeployDesk looked up an account,
searched the policies and gave an answer with 2 citations. The run searched 12 policy documents.
DeployDesk used its prompt files from before `change-0003`, the first prompt improvement edit
that was approved and kept.
[The reference run's summary](../../../evals/reports/2026-11-05-reference-run.md) brings its 3
runs together.

The prototypes share one shape of the loop, one player and one step panel, so only the drawing
differs. They are throwaway: the site rewrites the chosen one. Test option 12 in
`docs/running.md` shows how to open them and how to measure them.

## How they were measured

- **When and where:** on 2026-11-13, with `make demo-prototype-measure`, on an Apple M2 Pro. Chrome
  came from Puppeteer 25.12.0. It ran headless, with the graphics card: the WebGL renderer was
  ANGLE Metal.
- **Download:** every file a page loads at 1440 × 900 pixels. CSS, JavaScript and JSON files count
  after compression with Brotli at quality 11, or with gzip at level 9. The other files count at
  their stored size:
  - the two fonts, which make up 71 kB of every prototype's download;
  - the HTML page, about 2.5 kB more than compressed. The script picks out text files by name,
    and the page's address ends in `/`.
- **Frame rate:** on the phone profile. The kickoff agreed two parts of it: Chrome's CPU slowed 4
  times, and a bar of 50 frames a second. The screen, 320 × 640 pixels at 2 device pixels per CSS
  pixel, was picked. Chrome plays the whole question, and the script counts the frames in each
  second. It counts the times the page's code got to draw. It doesn't check that each frame then
  reached the screen.
- **Three runs:** Codex ran the command twice and Claude Code once, on the same computer, with the
  same prototypes. The frame rates below cover all three runs. The download sizes come from the
  last run, on the files as committed. Between the runs, only comments changed, and three unused
  settings were removed.

## Results

| | Flat | Isometric | WebGL |
| --- | --- | --- | --- |
| Download, Brotli | 95.0 kB | 95.6 kB | 236.3 kB |
| Download, gzip | 98.9 kB | 99.5 kB | 271.8 kB |
| From other sites, Brotli | none | none | 135.3 kB, all three.js |
| Frames in the slowest second | 59 to 60 | 52 to 60 | 56 to 59 |
| Frames a second, on average | 60 | 59 to 60 | 59 to 60 |
| Reduced motion | Passes | Passes | Passes |
| Keyboard | Passes | Passes | Passes |
| Arrows lit in the storyboard's order | All 9 | All 9 | All 9 |
| Loop height at 320, 768 and 1440 px | 720, 720 and 744 px | 733, 714 and 753 px | 733, 806 and 833 px |
| Arrow tags beside their arrow at 320 px | 1 | 1 | 0 |
| Arrow tags beside their arrow at 768 and 1440 px | 5 | 5 | 5 |

What the pass marks mean:

- **Reduced motion:** with it on, two screenshots of the loop 0.5 seconds apart match, at every
  one of the 10 steps.
- **Keyboard:** the Tab key reaches all 11 steps and the Play, Back and Continue buttons. Each shows
  a focus ring: an outline at least 2 pixels thick, or a box shadow. Enter on Continue moves one
  step on.
- **Arrow tags:** a tag names what travels along the current arrow, such as `plan=Growth`. A tag
  that doesn't fit beside its arrow shows in the caption below the loop instead.

All three pass every check, and all three reach the frame-rate bar.

## What each one does better

### Flat

- It looks most like the chosen direction: drawn boxes, offset shadows and dotted paper.
- It needs the least code: only the drawing code all three share, about 8 kB compressed.
- Its frame rate is the steadiest: 59 or 60 frames in its slowest second, in every run.
- It is the easiest to rebuild in the way *Every Layout* lays out a page. *Every Layout* is the
  book of CSS layout patterns that the brief asks the site to follow. The last section explains
  how.

### Isometric

- Its boxes read as paper blocks with visible sides. That costs about 0.5 kB more than flat, and
  no library from another site.
- It turns only 2°, and 0.25° on a phone. At the 25° tried first, 14-pixel names crossed the edges
  of their tilted faces. So it reads as blocks seen from above, not as an isometric view.
- Its slowest second fell to 52 frames in one run, the closest of the three to the bar.
- Keeping names upright on tilted faces takes the most code. *Every Layout*'s way doesn't suit it:
  tilting an HTML box slants its text.

### WebGL

- It is the only one with real light and soft shadows, and with a camera that moves towards the
  running step.
- The camera moves only a little, though: 16% of the way to a point between the running step and
  the arrow into it. Its narrow 6° lens shows little perspective. So the scene looks much like the
  isometric one.
- With Brotli, it downloads about 2.5 times as much as the others. three.js alone is 135 kB.
- It draws the scene again on every frame, even when nothing changes. On a phone, that uses
  battery.
- Its names are already HTML laid over the canvas, as *Every Layout*'s way would have them.
- At 320 px, three names touch the drawn outline of their box: "Look up the account", "Search the
  policies" and "Decline".

## What none of them does yet

- **Tags on the line.** The storyboard puts the tag on the current arrow. At 768 and 1440 px, 5 of
  the 9 tags fit there. The 4 on the arrows between Plan and the look-up or the search don't fit:
  those arrows are short, and their tags long. On a phone, at most 1 fits. The site must choose
  between shorter tags and the caption as the rule on phones.
- **One phone screen.** On a 320 × 640 phone the loop is 720 to 733 px tall, so a visitor scrolls
  to see all of it. On 2026-11-13 the person accepted this: readability comes first. Every name
  stays at 14 px, inside its box.
- **A hand-drawn edge.** Each outline's corners move by less than a pixel, so the boxes look ruled
  rather than drawn. The direction page's edges are visibly rough.
- **Arrows clear of the dots.** The paper's dots and an arrow the question hasn't taken share one
  colour, `--line-soft`, and both are dotted. On 2026-11-13 the person found those arrows hard to
  read against the dots. The site draws the loop on plain paper.

## How the site should build the chosen one

*Every Layout*'s patterns, such as Stack and Cluster, place boxes as they flow down a page. None of
them joins boxes with arrows. So the site should split the loop in two:

- the boxes in HTML, arranged with *Every Layout*'s patterns: a Stack for the rows, a Switcher for
  each row of three boxes, and a Center for each box on its own;
- the arrows on an SVG layer over them, drawn from where each box lands, and drawn again when a
  box moves.

The browser then wraps the names, and the boxes grow when a reader enlarges the text. Names can be
selected, zoomed and translated like any page text. No table of hand-set positions is needed. The
cost is that every arrow must be routed again after the boxes move. This suits the flat and WebGL
prototypes, and suits the isometric one badly.

## The choice

The person chose the flat prototype on 2026-11-13, because it looks the best of the three. The
brief records the choice, the home page's download-size limit and the frame-rate bar, under
"Recorded here later".
