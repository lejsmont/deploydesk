# Reference sites for the demo site

The demo site will show, step by step, how DeployDesk answers a billing question. Before it is
designed, this note studies how 12 other sites explain a process with motion, drawings or 3D.

Each site is scored on a rubric of six questions, which the person running this project agreed on
2026-11-11. Each site also has one thing to borrow and one to avoid. What scored highest feeds two
later steps:

- the brief: the document the person approves, which says what the site must do;
- the visual directions: two or three trial designs, from which the person picks one.

**Status: reviewed on 2026-11-11.** Claude Code measured each site that day. It proposed the
scores, and what to borrow and avoid. The person then visited the sites and agreed with every
score.

## How each site was checked

Claude Code opened each site in an automated Chrome, at 1440 by 900 pixels, and at a phone's 390 by
844.

- **Motion:** Claude Code took two screenshots 2 seconds apart, at the top and at up to two
  figures. Pixels that changed between them mean something moved. It took the pair again with
  reduced motion on: a browser setting that asks sites to limit animation.
- **Keyboard:** Claude Code pressed Tab 6 times. Each press moves the focus, which marks the element
  that receives keyboard input. It recorded which element took focus, and whether it showed an
  outline.
- **Text:** Claude Code measured the first long paragraph: its font size, line height and width.
  Line height is the distance from one line to the next, as a multiple of the font size. Characters
  a line are estimated as the width divided by half the font size.
- **Phone:** Claude Code checked whether the page is wider than the screen, which forces sideways
  scrolling.

The scores for motion, text and 3D come from those screenshots, not from playing every
interaction. A reason that says "not tried" marks an interaction that Claude Code didn't play. The
screenshots are in `dev/demo-design/research/screenshots/`, a folder Git ignores, because they
belong to each site's owner.

## The rubric

Each question has three scores:

- **1:** no, or it gets in the way;
- **2:** partly;
- **3:** yes, clearly.

1. **Motion explains:** does the motion explain something?
2. **Text reads:** is the text easy to read?
3. **Next step:** is it obvious where to go next?
4. **3D helps:** if it uses 3D, does the 3D help a reader understand? A site without 3D reads
   `n/a`, which the person accepted on 2026-11-11 as that site's score.
5. **Phone:** does it work on a phone?
6. **Reduced motion and keyboard:** does it work with reduced motion, and with the keyboard alone?

## Scores

Each site is one of three kinds:

- **explorable explanation:** an article that teaches by letting the reader change a diagram or
  make a choice;
- **product site:** a company's page about its own product;
- **AI explanation:** a page that explains how an AI system works.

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

- **Motion explains (3):** the models checked move the part the text describes.
- **Text reads (3):** 19 px text, 1.6 line height, about 73 characters a line.
- **Next step (2):** one long page, with no sign of how far through it you are.
- **3D helps (3):** the text invites the reader to drag the watch to turn it, and to move a slider
  to see inside.
- **Phone (3):** no sideways scrolling, and about 35 characters a line.
- **Reduced motion and keyboard (2):** the models checked keep moving with reduced motion on. The
  first model has a pause button. The links checked show the browser's focus outline.
- **Borrow:** a pause button and a slider under a moving figure, so the reader sets the pace. A
  slider that opens the object to show its inside.
- **Avoid:** about 8,100 words on one page; motion that ignores the reduced-motion setting.
- **3D:** 93 drawing areas that use WebGL, the browser's way of drawing 3D.

### The Evolution of Trust, by Nicky Case

A game about when people trust each other. In each round, the reader chooses to cheat or to
cooperate with another player, drawn as a simple line character. The game runs in chapters.

- **Motion explains (3):** the reader chooses to cheat or cooperate, and the scene then acts out
  what happens. Not tried past the first choice.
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

An article about how a game finds a route across a map. Its diagrams show a maze and a river, with
blue dots for the places a route can pass through.

- **Motion explains (3):** nothing moves on its own. Some phrases in the text are buttons, such as
  "this other one", next to the diagram they mention. Pressing them, and dragging on the maps, were
  not tried.
- **Text reads (3):** 20 px text, 1.5 line height, about 66 characters a line.
- **Next step (2):** one long page.
- **3D helps:** n/a.
- **Phone (2):** no sideways scrolling, but the text drops to 14 px.
- **Reduced motion and keyboard (2):** nothing moves unless the reader asks. Its 20 buttons and 5
  sliders are standard HTML controls, which a keyboard can reach. The 6 Tab presses reached only
  the menu links. Dragging the start and end markers needs a mouse.
- **Borrow:** a button inside a sentence, next to the diagram it controls.
- **Avoid:** text that shrinks on a phone.
- **3D:** none.

### Why Momentum Really Works, Distill

An article about momentum, a way to speed up how a model finds its best settings during training.
It opens with a figure: an orange path zigzags towards the best point, with two sliders below.

- **Motion explains (3):** the opening figure ties the two sliders to the shape of the path. Moving
  the sliders was not tried.
- **Text reads (3):** 20 px Georgia, 1.55 line height, about 65 characters a line.
- **Next step (2):** one long page, about 10,600 words.
- **3D helps:** n/a.
- **Phone (1):** the page is 1,098 pixels wide on a 375-pixel screen, so it scrolls sideways.
- **Reduced motion and keyboard (2):** nothing moves on its own. The sliders aren't controls the
  keyboard can reach.
- **Borrow:** opening with one figure that shows the whole idea: the path the method takes to its
  goal.
- **Avoid:** figures wider than a phone; sliders that need a mouse.
- **3D:** none.

## Product sites known for their motion

### Stripe

The home page of a payments company.

- **Motion explains (2):** the colour ribbon at the top only decorates. Lower down, cards show
  realistic product screens, such as a checkout and a billing meter. Something in those cards moved
  between frames.
- **Text reads (3):** large text with enough contrast.
- **Next step (3):** two clear buttons at the top, and a card for each product.
- **3D helps:** n/a; the ribbon only looks three-dimensional.
- **Phone (3):** no sideways scrolling.
- **Reduced motion and keyboard (3):** with reduced motion on, the ribbon and cards stop. Every
  focused element shows a 3-pixel outline.
- **Borrow:** realistic product screens, such as a checkout and a billing meter, as the
  illustrations. Motion that stops completely with reduced motion on.
- **Avoid:** a large moving decoration that explains nothing.
- **3D:** none.

### Linear

The home page of a tool for planning software work.

- **Motion explains (1):** almost nothing moved between frames. What motion there is fades
  sections in.
- **Text reads (2):** small grey text on a near-black page.
- **Next step (3):** a clear menu and sign-up button.
- **3D helps (1):** the line drawings are isometric: drawn at an angle, so three sides of each box
  show. They decorate, and explain nothing.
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
- **Next step (3):** a menu that stays at the top, with five links from Overview to Buy.
- **3D helps:** n/a; product videos, no 3D model seen.
- **Phone (3):** no sideways scrolling.
- **Reduced motion and keyboard (3):** with reduced motion on, nothing moved between frames. The
  carousel has a pause button, and focus shows a 2-pixel outline.
- **Borrow:** a menu that stays in view, so the next step is always one click away.
- **Avoid:** 16 videos on one page.
- **3D:** none seen.

## How an AI system works

### Don't Call It A Decision Model, TypeSafe AI

An article about where a model's judgment ends and plain rules take over. Its examples come from
customer service:

* a report of fraud;
* a refund;
* a handoff to a person.

- **Motion explains (3):** the drawings of a chip move, then its cap comes off to show the rules
  inside. Two of the three figures checked moved between frames.
- **Text reads (2):** the text has strong contrast. But its line height is tight (1.1), and lines
  run to about 94 characters on a desktop.
- **Next step (2):** one long page.
- **3D helps (3):** the isometric chip has an outside and an inside. Its pins are the inputs and
  the exits, and opening it shows the rules that connect them.
- **Phone (3):** no sideways scrolling, and about 39 characters a line.
- **Reduced motion and keyboard (3):** with reduced motion on, the figures stood still. The two
  moving figures have pause buttons. Focus shows the browser's outline.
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
- **3D helps (3):** stacked cards show that parts of the model repeat 12 times, without drawing
  every copy.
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

- **Motion explains (3):** the first step moves the view to the part the text describes. Later
  steps were not checked.
- **Text reads (2):** a narrow column of text, stretched to line up at both edges.
- **Next step (3):** a Continue button, a chapter list, and a progress line down the side.
- **3D helps (2):** the 3D model draws every part of the network as blocks and grids. Its labels
  are too small to read without zooming.
- **Phone (2):** no sideways scrolling, but the 3D model is tiny above the text.
- **Reduced motion and keyboard (2):** nothing moves until the reader presses Space or Continue.
  One focused element shows no outline.
- **Borrow:** a walkthrough the reader paces, with chapters and a progress line, around one model.
- **Avoid:** labels too small to read.
- **3D:** one WebGL model of the whole network.

### Generative AI exists because of the transformer, Financial Times

A scrolling story about how language models work. A caption card sits on the left. On the right, a
graphic changes as the reader scrolls.

- **Motion explains (3):** at the two steps checked, the graphic showed what the caption
  described.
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

A long article about when a model stops memorising its training examples and starts handling new
ones. Its opening chart has two lines. The purple line, for the training examples, jumps to 100%
early. The green line, for new examples, stays low and then rises sharply.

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

The person set seven requirements for the demo site. They are quoted here as the milestone guide
lists them:

1. Very good design: animated and 3D, but clean, easy to read and not overloaded. 3D is not a hard
   requirement: readability and ease of understanding come first.
2. The whole loop animated, every step and every branch.
3. Two modes. Recorded: a choice of 5 questions, replayed with no model or search calls. Live: for
   access-code holders, one of 10 predefined questions or their own question typed in a chat box.
4. Corpus and fixtures pages, so a visitor can check whether an answer is correct.
5. A deep-dive page for every box in the animation, explaining its idea visually.
6. One design across every page: colour, type, graphics and motion.
7. HTML and CSS following *Every Layout* where it applies.

Some words in them need a gloss:

- **the loop:** the steps DeployDesk takes to answer one question;
- **corpus and fixtures:** the policy documents DeployDesk searches, and its sample account
  records;
- ***Every Layout*:** a book of CSS layout patterns that fit any screen width without rules for
  particular widths.

The patterns that scored highest:

1. **The reader sets the pace, and can see where they are.** Serves requirement 2, the whole loop
   animated, and requirement 3, the recorded mode that replays a run. Examples:
   - LLM Visualization: a Continue button and chapters;
   - The Evolution of Trust: chapter dots;
   - Financial Times: a progress bar;
   - Transformer Explainer: a numbered tour.
2. **Text and graphic side by side, joined by colour.** Serves requirement 1, clean and easy to
   read, and requirement 6, one design across every page. Examples:
   - Financial Times: caption cards beside the graphic;
   - PAIR: words coloured like the chart lines they name;
   - Red Blob: buttons inside sentences.
3. **Open the box to show what's inside.** TypeSafe's chip loses its cap, and the watch has a
   slider that cuts it open. Serves requirement 5, a deep dive for every box, and requirement 1's
   3D.
4. **Real data moving through.** Transformer Explainer runs the reader's own text, and Linear's
   activity list shows who did what. Serves requirement 3, live mode with the visitor's own
   question, and requirement 4, checking an answer against its sources.
5. **Motion that stops when asked.** Serves requirement 1, not overloaded. With reduced motion on,
   the motion checked stopped on these sites:
   - Stripe;
   - Apple;
   - TypeSafe.

   Apple's carousel and TypeSafe's moving figures also have pause buttons.
6. **Pages that fit a phone's width.** Serves requirement 7, *Every Layout*'s approach. The phone
   check found no sideways scrolling on these sites:
   - Red Blob;
   - TypeSafe;
   - the watch.

   These pages were wider than the phone's screen:
   - Distill;
   - PAIR;
   - Transformer Explainer.

**The product sites fit this demo worst.** The person judged this on 2026-11-11. They score well
on next steps, phones and reduced motion. But their motion sets a mood instead of explaining a
step. For this site, "Motion explains" matters most, and the explorable explanations and AI
explanations lead on it.

Three habits are still worth copying from the product sites:

- stopping all motion when reduced motion is on;
- a clear outline on the element that has focus;
- a menu that stays in view.
