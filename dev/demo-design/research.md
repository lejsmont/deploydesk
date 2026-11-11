# Reference sites for the demo site

Before the brief is written, this note looks at 12 sites that explain something with motion,
drawings or 3D. Each one is scored on the rubric agreed on 2026-11-11, with one thing to borrow and
one to avoid. The brief and the visual directions draw on what scored highest.

**Status: Claude Code's first pass, waiting for the person.** Claude Code measured each site on
2026-11-11 and proposed the scores, the borrow and the avoid. The person checks each one, changes
any they disagree with, and adds sites they like. The brief uses the person's version.

## How each site was checked

Each site was opened in an automated Chrome, at 1440 by 900 pixels and at a phone's 390 by 844.

- **Motion:** two screenshots 2 seconds apart, at the top and at up to two figures. Pixels that
  changed between them mean something moved. The same pair was taken again with the browser asking
  for reduced motion.
- **Keyboard:** Tab pressed 6 times, recording which element took focus and whether it showed an
  outline.
- **Text:** the size, line height and width of the first long paragraph. Characters a line are
  estimated as the width divided by half the font size.
- **Phone:** whether the page is wider than the screen, which forces sideways scrolling.

The scores for motion, text and 3D come from those screenshots, not from playing every
interaction. A reason that says "not tried" marks an interaction nobody played. Screenshots are in
`dev/demo-design/research/screenshots/`, which Git ignores: they belong to each site's owner.

## The rubric

Each question is scored **1** (no, or it gets in the way), **2** (partly) or **3** (yes, clearly).

1. **Motion explains:** does the motion explain something?
2. **Text reads:** is the text easy to read?
3. **Next step:** is it obvious where to go next?
4. **3D helps:** if it uses 3D, does the 3D help a reader understand? A site without 3D reads
   `n/a`. T1 asks for all six scores, so the person decides whether `n/a` stands.
5. **Phone:** does it work on a phone?
6. **Reduced motion and keyboard:** does it work with reduced motion, and with the keyboard alone?

## Scores

The three kinds come from decision 2 in the milestone guide.

| Site | Kind | Seen | Motion explains | Text reads | Next step | 3D helps | Phone | Reduced motion and keyboard |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [Mechanical Watch](https://ciechanow.ski/mechanical-watch/) | explorable explanation | 2026-11-11 | 3 | 3 | 2 | 3 | 3 | 2 |
| [The Evolution of Trust](https://ncase.me/trust/) | explorable explanation | 2026-11-11 | 3 | 2 | 3 | n/a | 2 | 1 |
| [Introduction to A*](https://www.redblobgames.com/pathfinding/a-star/introduction.html) | explorable explanation | 2026-11-11 | 3 | 3 | 2 | n/a | 2 | 2 |
| [Why Momentum Really Works](https://distill.pub/2017/momentum/) | explorable explanation | 2026-11-11 | 3 | 3 | 2 | n/a | 1 | 2 |
| [Stripe](https://stripe.com/) | product site | 2026-11-11 | 2 | 3 | 3 | n/a | 3 | 3 |
| [Linear](https://linear.app/) | product site | 2026-11-11 | 1 | 2 | 3 | 1 | 3 | 3 |
| [AirPods Pro](https://www.apple.com/airpods-pro/) | product site | 2026-11-11 | 2 | 3 | 3 | n/a | 3 | 3 |
| [Don't Call It A Decision Model](https://typesafe.ai/blog/dont-call-it-a-decision-model) | AI explanation | 2026-11-11 | 3 | 2 | 2 | 3 | 3 | 3 |
| [Transformer Explainer](https://poloclub.github.io/transformer-explainer/) | AI explanation | 2026-11-11 | 2 | 2 | 3 | 3 | 1 | 2 |
| [LLM Visualization](https://bbycroft.net/llm) | AI explanation | 2026-11-11 | 3 | 2 | 3 | 2 | 2 | 2 |
| [Generative AI exists because of the transformer](https://ig.ft.com/generative-ai/) | AI explanation | 2026-11-11 | 3 | 3 | 3 | n/a | 2 | 2 |
| [Do Machine Learning Models Memorize or Generalize?](https://pair.withgoogle.com/explorables/grokking/) | AI explanation | 2026-11-11 | 2 | 2 | 2 | n/a | 1 | 2 |

## Explorable explanations

### Mechanical Watch, by Bartosz Ciechanowski

A long article that takes a mechanical watch apart, part by part, with a 3D model in every
section.

- **Motion explains (3):** every model moves the part the text is describing.
- **Text reads (3):** 19 px text, 1.6 line height, about 73 characters a line.
- **Next step (2):** one long page, with no sign of how far through it you are.
- **3D helps (3):** you can turn the watch to any angle, and a slider cuts it open to show the
  inside.
- **Phone (3):** no sideways scrolling, and about 35 characters a line.
- **Reduced motion and keyboard (2):** the models keep moving with reduced motion on, but each has
  a pause button. Links show the browser's focus outline.
- **Borrow:** a pause button and a slider on every moving figure, so the reader sets the pace. The
  slider that opens the object up to show its inside.
- **Avoid:** about 8,100 words on one page; motion that ignores the reduced-motion setting.
- **3D:** 93 WebGL canvases, each a model the reader can turn.

### The Evolution of Trust, by Nicky Case

A game about game theory. The reader plays rounds against other characters, chapter by chapter.

- **Motion explains (3):** the reader chooses to cheat or cooperate, and the scene acts out what
  happens. Not tried past the first choice.
- **Text reads (2):** short lines in a hand-drawn font, centred.
- **Next step (3):** a row of chapter dots at the bottom shows where you are.
- **3D helps:** n/a.
- **Phone (2):** no sideways scrolling, but the title is cut off at the edges.
- **Reduced motion and keyboard (1):** the opening keeps moving with reduced motion on. Play and
  the choice buttons are plain `div` elements, which the keyboard can't reach.
- **Borrow:** the reader makes a choice and then sees its result. Chapter dots that show progress.
- **Avoid:** controls the keyboard can't reach.
- **3D:** none; flat line drawings.

### Introduction to A*, by Red Blob Games

An explanation of how a path-finding method searches a map, with diagrams the reader changes.

- **Motion explains (3):** nothing moves on its own. Buttons inside sentences change the diagram
  beside them, such as "this other one". Dragging on the maps was not tried.
- **Text reads (3):** 20 px text, 1.5 line height, about 66 characters a line.
- **Next step (2):** one long page.
- **3D helps:** n/a.
- **Phone (2):** no sideways scrolling, but the text drops to 14 px.
- **Reduced motion and keyboard (2):** nothing moves unless the reader asks. The 20 buttons and 5
  sliders are real controls the keyboard reaches. Dragging the map markers needs a mouse.
- **Borrow:** a button inside a sentence that changes the diagram next to it.
- **Avoid:** text that shrinks on a phone.
- **3D:** none.

### Why Momentum Really Works, Distill

A research article about an optimisation method, opened by a figure with two sliders.

- **Motion explains (3):** the figure at the top is the article's argument: the path redraws as a
  slider moves. Not tried.
- **Text reads (3):** 20 px Georgia, 1.55 line height, about 65 characters a line.
- **Next step (2):** one long page, about 10,600 words.
- **3D helps:** n/a.
- **Phone (1):** the page is 1,098 pixels wide on a 375-pixel screen, so it scrolls sideways.
- **Reduced motion and keyboard (2):** nothing moves on its own. The sliders aren't controls the
  keyboard can reach.
- **Borrow:** opening with the one figure that carries the whole idea.
- **Avoid:** figures wider than a phone; sliders that need a mouse.
- **3D:** none.

## Product sites known for their motion

### Stripe

The home page of a payments company.

- **Motion explains (2):** the colour ribbon at the top only decorates. Lower down, the product
  cards play small changes to realistic screens.
- **Text reads (3):** large text with enough contrast.
- **Next step (3):** two clear buttons at the top, and a card for each product.
- **3D helps:** n/a; the ribbon only looks three-dimensional.
- **Phone (3):** no sideways scrolling.
- **Reduced motion and keyboard (3):** with reduced motion on, the ribbon and cards stop. Every
  focused element shows a 3-pixel outline.
- **Borrow:** realistic product screens, a checkout and a billing meter, as the illustrations. Motion
  that stops completely under reduced motion.
- **Avoid:** a large moving decoration that explains nothing.
- **3D:** none.

### Linear

The home page of a tool for planning software work.

- **Motion explains (1):** almost nothing moved between frames. What motion there is fades
  sections in.
- **Text reads (2):** small grey text on a near-black page.
- **Next step (3):** a clear menu and sign-up button.
- **3D helps (1):** the isometric line drawings are decoration, and explain nothing.
- **Phone (3):** no sideways scrolling.
- **Reduced motion and keyboard (3):** its stylesheets hold 98 reduced-motion rules. The first Tab
  reaches a "Skip to content" link, and focus shows an outline.
- **Borrow:** the product's real screen, with an activity list of who did what, people and
  software side by side. It is close to a list of DeployDesk's steps for one question.
- **Avoid:** low-contrast grey text; drawings that only decorate.
- **3D:** isometric line drawings.

### AirPods Pro, Apple

A product page built from full-width videos and short blocks of text.

- **Motion explains (2):** the videos show the product in use. They set a mood more than they
  explain.
- **Text reads (3):** short blocks, 17 px, about 40 characters a line.
- **Next step (3):** a menu that stays at the top: Overview, Hearing Health, Tech Specs, Compare,
  Buy.
- **3D helps:** n/a; product videos, no 3D model seen.
- **Phone (3):** no sideways scrolling.
- **Reduced motion and keyboard (3):** with reduced motion on, nothing moved between frames. The
  carousel has a pause button, and focus shows a 2-pixel outline.
- **Borrow:** a menu that stays in view, so the next step is always one click away.
- **Avoid:** 16 videos on one page.
- **3D:** none seen.

## How an AI system works

### Don't Call It A Decision Model, TypeSafe AI

An article about where a model's judgment ends and plain rules take over, using a customer
service example: fraud, refunds, a handoff to a person.

- **Motion explains (3):** the drawings of a chip move, then its cap comes off to show the rules
  inside. Two of the three figures checked moved between frames.
- **Text reads (2):** the text has strong contrast, but its line height is tight (1.1) and lines
  run to about 94 characters on a desktop.
- **Next step (2):** one long page.
- **3D helps (3):** the isometric chip has an outside and an inside. Its pins are the inputs and
  the exits, and opening it shows the rules that connect them.
- **Phone (3):** no sideways scrolling, and about 39 characters a line.
- **Reduced motion and keyboard (3):** with reduced motion on, the figures stood still. Each figure
  has a pause button, and focus shows the browser's outline.
- **Borrow:** a running example from customer service, close to DeployDesk's own. A box that opens
  to show what's inside. One bright accent colour for key words.
- **Avoid:** tight line spacing in long lines of text.
- **3D:** isometric line drawings that open up.

### Transformer Explainer, Georgia Tech

Runs a small language model in the browser and draws the reader's own text flowing through it.

- **Motion explains (2):** nothing moves until the reader presses Generate. Not tried: the page
  first downloads a 600 MB model.
- **Text reads (2):** the guide's text reads well, but the diagram's labels are small.
- **Next step (3):** a 20-step guided tour sits beside the diagram, with arrows and a counter.
- **3D helps (3):** stacked cards show that 12 blocks and 12 attention heads repeat, without
  drawing all of them.
- **Phone (1):** the page is 1,300 pixels wide on a 375-pixel screen.
- **Reduced motion and keyboard (2):** nothing moves on its own. The keyboard reaches the controls,
  but focus shows no outline.
- **Borrow:** the reader's own text flows through the real model. A numbered tour beside the
  diagram.
- **Avoid:** a large download before the page works; sideways scrolling on a phone; focus with no
  outline.
- **3D:** stacked cards that suggest depth.

### LLM Visualization, by Brendan Bycroft

A walkthrough of a small language model: text on the left, a 3D model of the whole network on
the right.

- **Motion explains (3):** each step moves the view to the part the text describes. Only the first
  step was seen.
- **Text reads (2):** justified text in a narrow column.
- **Next step (3):** a Continue button, a chapter list, and a progress line down the side.
- **3D helps (2):** the model shows the real shape and size of every part, but its labels are too
  small to read without zooming.
- **Phone (2):** no sideways scrolling, but the 3D model is tiny above the text.
- **Reduced motion and keyboard (2):** nothing moves until the reader presses Space or Continue.
  One focused element shows no outline.
- **Borrow:** a walkthrough the reader paces, with chapters and a progress line, around one model.
- **Avoid:** labels too small to read.
- **3D:** one WebGL model of the whole network.

### Generative AI exists because of the transformer, Financial Times

A scrolling story: a caption card on one side, and on the other a graphic that changes at each
step.

- **Motion explains (3):** at each step the graphic changes to show what the caption says. Seen at
  two steps.
- **Text reads (3):** 20 px Georgia, 1.6 line height, about 68 characters a line.
- **Next step (3):** a progress bar in segments across the top.
- **3D helps:** n/a.
- **Phone (2):** the page is 15 pixels wider than the screen.
- **Reduced motion and keyboard (2):** the opening graphic kept moving with reduced motion on.
  Focus shows a 2-pixel outline.
- **Borrow:** the words in a caption are highlighted in the same colour as what they name in the
  graphic.
- **Avoid:** an opening animation that ignores reduced motion.
- **3D:** none.

### Do Machine Learning Models Memorize or Generalize?, Google PAIR

A long article on how a small model learns, with charts and interactive figures.

- **Motion explains (2):** the charts checked were still. The interactive figures further down were
  not tried.
- **Text reads (2):** 16 px text with lines of about 94 characters.
- **Next step (2):** one long page, about 11,100 words.
- **3D helps:** n/a.
- **Phone (1):** the page is 1,075 pixels wide on a 375-pixel screen.
- **Reduced motion and keyboard (2):** nothing moved on its own. Focus shows the browser's
  outline. The figures were not tried with the keyboard.
- **Borrow:** notes written on the chart itself, with words in the text coloured like the lines
  they name.
- **Avoid:** long lines of small text; figures wider than a phone.
- **3D:** none.

## What scored highest, and which requirement each serves

The requirements are the seven in decision 4 of the milestone guide.

1. **The reader sets the pace, and can see where they are.** LLM Visualization's Continue button
   and chapters, the trust game's chapter dots, the Financial Times' progress bar and Transformer
   Explainer's numbered tour. Serves requirement 2, the whole loop animated, and requirement 3, the
   recorded mode that replays a run.
2. **Text and graphic side by side, joined by colour.** The Financial Times' caption cards, PAIR's
   coloured words, Red Blob's buttons inside sentences. Serves requirement 1, clean and easy to
   read, and requirement 6, one design across every page.
3. **Open the box to show what's inside.** TypeSafe's chip losing its cap, and the watch's slider
   that cuts it open. Serves requirement 5, a deep dive for every box, and requirement 1's 3D that
   explains.
4. **Real data moving through.** Transformer Explainer runs the reader's own text, and Linear's
   activity list shows who did what. Serves requirement 3, live mode with the visitor's own
   question, and requirement 4, checking an answer against its sources.
5. **Motion that stops when asked.** Stripe, Apple and TypeSafe stand still under reduced motion,
   and give each moving thing a pause button. Serves requirement 1, not overloaded.
6. **Pages that reflow on a phone.** Red Blob, TypeSafe and the watch reflow; Distill, PAIR and
   Transformer Explainer have figures fixed wider than a phone. Serves requirement 7, *Every
   Layout*'s approach.

The product sites score high on polish but low on explaining. For this site, "Motion explains"
matters most, and the explorable explanations and AI explanations lead on it.
