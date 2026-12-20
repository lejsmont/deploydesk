# The demo site's brief

The demo site will show strangers how DeployDesk answers a billing question. Before anyone designs
or builds it, this brief says what the site must do, for whom, and what it must never show. Every
later design file is checked against it: the visual directions, the storyboard of the loop, the
wireframes and the prototypes.

**Status: approved.** Claude Code wrote it on 2026-11-11, and Codex reviewed its wording. Claude
Code brought it up to date on 2026-12-01, with the decisions made since, and on 2026-12-02,
after the proofread of "How DeployDesk is tested". The same day it added "How DeployDesk is
built" to the site map, with the person's approval. On 2026-12-03, after that page's proofread,
it rewrote the page's row in the site map, with the person's approval. On 2026-12-04 it added
"Limits and cost" to the site map, with the person's approval. On 2026-12-05, after that page's
statement check, it rewrote three phrases in the page's row, with the person's approval. On
2026-12-08, after F2's statement check, it rewrote that row's list of limits, the meaning of
"decline", and the list of ways that code hands a question off, with the person's approval. On
2026-12-16, after live mode was built, it rewrote the live-mode row of the site map, the row of
"How DeployDesk is built" and the home page's "Choose a recorded scenario", with the person's
approval. On 2026-12-20, after T12's measured runs, it added live runs to the row of "Limits and
cost", with the person's approval.

- Approved by the person on: 2026-12-20. First approved on 2026-11-11.

## What the site is for

DeployDesk helps a software company's support team answer billing questions. A **support agent**
gives it a customer's question. DeployDesk searches the company's policies and looks up the
customer's account. Then it writes an answer that cites its sources, or it hands the question off.
To **hand off** a question, DeployDesk says that a **billing specialist** must answer it, and why.

The site shows how that works, on real examples:

- **the whole loop**, step by step, on example questions. The loop is the set of steps DeployDesk
  takes to answer one question, and the paths between them;
- **a deep dive into each step**: a page that explains one step's mechanism in plain words, with
  its own example;
- **a deep dive into the prompt loop**, the process that may edit only DeployDesk's prompt files,
  with a person deciding at three points. DeployDesk's prompt files are the written instructions
  its language models read. Each change the prompt loop suggests is a **prompt edit**: one exact
  change to one of those files. The prompt loop isn't a step in answering a question, so the
  animation leaves it out. The person decided this on 2026-11-11.

The site tells one tradeoff: answer review, which failed a rule agreed before its paid runs, and
is off by default. The deep dive "Review, if switched on" shows the measured result. "How
DeployDesk is tested" says it in a few sentences, and links there.

Every other page shows how DeployDesk works, not what went wrong while it was built. On 2026-11-11
the person decided that the site would tell no such stories. On 2026-11-15 they decided to tell a
failure and a tradeoff, and the kickoff of 2026-11-22 chose them. On 2026-12-02 the person took
the failure out: the retest that caught `change-0002` breaking a held-out question. Told in full,
it repeated the prompt loop's page and confused the reader.

## The seven requirements

The person set these, and a design that can't meet one of them is dropped. They are quoted as the
milestone guide lists them:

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

- **recorded mode:** the site replays a run DeployDesk already made, so it costs nothing and works
  for everyone;
- **live mode:** DeployDesk answers while the visitor watches. It needs an access code from the
  person, because each question costs money;
- **corpus and fixtures:** the policy documents DeployDesk searches, and its sample account
  records;
- ***Every Layout*:** a book of CSS layout patterns that fit any screen width without rules for
  particular widths.

## Who visits, and what each needs

1. **Someone with 90 seconds**, such as a recruiter looking at a portfolio.
   - Needs: what DeployDesk does, in one line, and one question answered from start to finish.
   - Must not need: to read a paragraph, or to know what a language model does inside.
2. **An engineer with 10 minutes.**
   - Needs: the real data at each step, in the step panel beside the loop: the chunks the search
     found, each account look-up and what it returned, and why the loop went round again. A
     **chunk** is one piece of a policy document.
   - Needs: a way to check an answer against its sources, on the corpus and fixtures pages.
   - Needs: the deep dives, for the mechanism behind each step.
   - Needs: a link to the repository, for the code itself. The repository is private, so the site
     has no such link yet. The kickoff of 2026-11-22 agreed this.
3. **Someone who doesn't write code**, who reads the deep dives.
   - Needs: each step explained in plain words, on a worked example.
   - Must not meet: code, file names, module names or decision-record numbers.

## The first 90 seconds

The person agreed this order on 2026-11-11. What a visitor sees, in order:

1. **One line saying what DeployDesk does:** "DeployDesk is an AI agentic loop that answers
   billing questions for a fictional company's support team, from the customer's account and the
   company's policies."
2. **The loop playing one recorded question.** The visitor sets the pace:
   - Play moves the loop on by itself, one step at a time, and Pause stops it;
   - Back and Continue move it by one step;
   - a choice of speed sets how fast Play moves it: 0.5×, 1×, 2× or 4×;
   - a progress bar shows how far through the question it is;
   - each step lights up as it runs, and each arrow shows what travels along it: the question, the
     chunks found, the look-up's record, the draft, or the check's verdict;
   - the step panel beside the loop shows what the step on screen found, such as the chunks or the
     account record.
3. **The answer, with its sources.** The answer's citations point to the chunks it used, and to
   the account record it read.
4. **A choice of where to go next:**
   - "Choose a recorded scenario": the other recorded questions. The switch between recorded and
     live mode leads to live mode's questions;
   - "How does this step work?", in the step panel: the deep dive for the step on screen.

With reduced motion on, the steps still change one by one, but nothing slides or fades. Reduced
motion is a browser setting that asks sites to limit animation.

## The boxes in the animation

The boxes are the 11 steps in the README's diagram "How DeployDesk decides, step by step":

1. Read the question;
2. Plan the next step;
3. Look up the account;
4. Search the policies;
5. Write a draft;
6. Check the result;
7. Review, if switched on;
8. Answer, or a handoff that the draft wrote;
9. Decline;
10. Hand off;
11. Hand off, with a ticket request.

Three of them need a gloss:

- **answer review**, box 7: the optional step where a second language model, the answer-review
  model, reads each draft before it goes out;
- **decline**, box 9: DeployDesk says it can't answer, and why. For example, it found no policy
  evidence, couldn't read the account record, got no readable reply from the answer model, or
  ran out of time or tries;
- **ticket request**, box 11: a request to create a ticket, saved until a billing specialist
  decides.

The site has 10 deep dives for the boxes. The sample came first, "Search the policies", and Ring 10
built the other nine. The two handoff boxes, 10 and 11, share one deep dive, "Hand off", so the 11
boxes need 10 pages. It explains each way that code hands a question off, as the README lists them:

- a request for a change that DeployDesk recognizes: it saves a ticket request, which a billing
  specialist approves or rejects, and hands the question off at once;
- a question that asks for a tool DeployDesk doesn't have, or a request for a change hidden in
  encoded text, which the first step hands off at once.

Every other way that code ends a question is a decline, and "Decline" explains each one.

The prompt loop's deep dive is one more, so the site has 11 deep dives in all.

## The site map

| Page | What it holds |
| --- | --- |
| Home | The loop, the step panel beside it, the choice between recorded and live mode, and the question picker |
| A deep dive, one per box | One step's mechanism, on a page of its own, following the template below |
| The prompt loop's deep dive | How the prompt loop works, and one prompt edit that the person kept, following the same template. The menu leads to it |
| Corpus | Every policy document, cut into its chunks, so a visitor can find any chunk an answer cites |
| Fixtures | The sample account records: subscriptions, invoices, the ticket template and the records that make a look-up fail |
| How DeployDesk is tested | How DeployDesk's answers are checked: why they are tested, the frozen 53 eval questions and their answer keys, the reference run, and what none of these checks can show. In a few sentences each, with a link, it says that the prompt loop's retest uses the same questions, and tells the one tradeoff. Each figure names its date and its report, by the name of the report's file without its ending, and its answer model when one was used. The reports are in the private repository, so the page names them and doesn't link to them |
| How DeployDesk is built | Two pictures, each part with the technologies it uses: the parts inside the web service, and the parts that live mode adds, from the visitor's browser through the site's Worker and the gateway to the live service. A note on how the code is checked. For an engineer who will go on to read the code. The menu leads to it |
| Limits and cost | For a visitor who asks what one question costs, and what stops a runaway run. It shows the limits on one question, from `site/data/limits.json`: the time allowed, the wait for each try and the retries for each model call, the look-ups and revisions allowed, and the repairs for each draft. Each limit shows its setting and its default, or that the code sets it, and its setting's ceiling when it has one. For each recorded question, it counts the model calls by purpose, and gives the run's time and cost from the recording's own events and prices. Each line of prices names the model and the date of the recording. For answer review's time and cost on the question sets, it links to "Review, if switched on". For live mode, it lists each run measured on the deployed services, from `site/data/live-runs.json`: its question, whether answer review was on, its cost and what the gateway reserved for it, with its models' prices and their date. It says how the reservation keeps an access code's allowance and the month's ceiling, and that a run can cost more than its reservation. The menu leads to it, and so do the home page's player, "Review, if switched on" and "How DeployDesk is built" |
| Live mode, on the home page | The switch between recorded and live mode, shown only on the hosts that `site/data/live.json` lists. A form for the access code, and "Try again later" after too many wrong codes. Then the allowance left, the answer review switch, off at first, with a line that links to what was measured, the 10 predefined questions, and a box for a question of the visitor's own, with the notice about the logs above it. A run plays through the loop as its steps arrive, then shows its cost, the allowance left and its time. Each refusal, and each way a run can stop, has its own message. When live mode is switched off, the page says so and offers the recorded questions |

### How a visitor moves around

- Beside the loop, a step panel shows what the step on screen did with this question: the chunks
  found, the account record, or the check's verdict. Two sentences say what the step does. The
  panel changes as the loop moves on, and sits below the loop when the screen is narrow.
- A deep dive is a page of pictures with short captions, too long for a panel, and a phone has no
  room for two columns. So the step panel's link opens the step's deep dive on a page of its own. The
  person chose this on 2026-11-11.
- The deep dive's back link returns to the same question at the same step, not to the start.
- Wherever a chunk or an account record appears, it links to its place on the corpus or fixtures
  page. Each chunk and each record has its own address, so the link lands on it.
- A menu stays in view on every page, so the next step is always one click away.

## How the site explains DeployDesk

- **The loop, on example questions.** The 5 recorded questions were chosen in Ring 8, from real
  runs, and are listed in `dev/demo-design/questions.md`. Ring 10 recorded them again, on today's
  policy documents. On 2026-11-26 the person added a sixth to the question picker: a question
  recorded with answer review on. Together the 5 show:
  - an answer with citations;
  - an account look-up;
  - a handoff;
  - a ticket request;
  - an archived policy among the chunks found.
- **A deep dive per step, each with its own example.** Each example comes from the site's own
  questions, so a visitor can see the same step in the loop.
- **A deep dive into the prompt loop**, with an improvement story as its example: one prompt edit
  that the person kept. The person decided this on 2026-11-11.

The research note, `dev/demo-design/research.md`, found six patterns that explain well. The design
uses them:

1. The reader sets the pace, and can see where they are.
2. Text and graphic side by side, joined by colour.
3. Open a box to show what's inside.
4. Real data moving through.
5. Motion that stops when asked.
6. Pages that fit a phone's width.

## The deep-dive template

The person's requirement 5 asks each deep dive to explain its idea visually. So a deep dive is
mostly pictures: 70–90% of the page explains the step on one example or a few, and the text is
short captions. On 2026-11-13 the person set that share, and judges it by eye.

Every deep dive follows these parts, in this order. Each page words the headings for its own step.

1. why the step exists;
2. what the step works from, made ready before any question arrives, such as the policies the
   search reads. A step with nothing made ready leaves this part out;
3. how the step works, on one worked example from the site's own questions: each part is
   explained, then shown on the example straight away;
4. what can go wrong, and what DeployDesk does then.

On 2026-11-13 the person cut the template from five parts to three, after looking at the sample
page. Its everyday comparison said nothing the pictures didn't. And its worked example walked
through the same parts a second time. On 2026-11-14 the person gave the sample page's policy
loading a part of its own, and worded its headings for the search step.

The last part describes how the step behaves at its edges, such as a handoff when no policy fits.
It isn't a story about the project.

The prompt loop's deep dive follows the same parts, with two differences:

- its worked example follows one prompt edit that the person kept, from its suggestion to the
  person's decision. The example comes from the history file, `prompt_loop/data/history.jsonl`,
  which keeps every change to DeployDesk's prompt files;
- its last part says what can go wrong with a prompt edit, and what the prompt loop does then.

Before a person keeps or rejects a prompt edit, a **retest** asks DeployDesk the same questions
with and without it. Three rules turn the results into a verdict.

The history file holds three prompt edits. The person rejected the first two after their retests.
On 2026-11-11 the person said they would have kept the second, but the decision page then offered
only reject. Now, when a prompt edit fails the retest's rules or gets no verdict, the person may
still keep it, after confirming a warning and writing a reason. A prompt edit that fails the
repository's own checks can still only be rejected.

The third, `change-0003`, is the page's worked example. A pass of the prompt loop suggested it on
2026-11-15. Its retest's verdict was "failed", because one of the frozen 53 eval questions started
failing. The person kept it the same day, after confirming the warning and writing a reason.

The page reports the kept prompt edit's whole retest: the questions it fixed, and any question
that started failing. The person decided this on 2026-11-11.

Rules for every deep dive:

- No code, file names, module names or decision-record numbers appear on the page.
- Before a page goes out, a reviewer checks every statement against the code, and gives each
  number's value on today's data, where a run measured it. That check is recorded under `dev/reviews/`, not on the page.

On 2026-11-30 the person ordered the prompt loop's page differently from the steps' pages. It
first says why the prompt loop exists, then which prompts DeployDesk uses, where and what for.
Next it explains how the prompt loop works, with the three groups of questions a retest asks.
Only then does it show the steps on the worked example. The template's part 3 holds those last
two, as two sections.

Rule for every page of the site, set by the person on 2026-11-30:

- Text that lists two or more items gives them as bullet points.

## What the site never shows

- The answer to a visitor's own question, to anyone but that visitor.
- Any claim that the prompt loop improved DeployDesk, beyond what a kept prompt edit's retest
  measured.
- Stories of failures or tradeoffs from building DeployDesk, apart from the one tradeoff, answer
  review, and the kept prompt edit's retest on the prompt loop's deep dive.

## The visual direction

The person chose **Drawn and warm** on 2026-11-11, from three directions. Each direction is one page
in `dev/demo-design/directions/`, showing the same question, answer and steps.

Why the person chose it:

- it stands out from the other two, and catches the eye;
- the running step moves, and an animated arrow leads to it, so a visitor sees at once where the
  question is.

With reduced motion on, nothing moves. The running step is still the only filled box, and the arrow
into it is the only coloured one, so a visitor still sees where the question is.

What the other two directions did better:

- **Technical and precise:** a fixed-width font for data, such as chunk ids and `plan=Growth`, which
  sets the data apart from the prose; and a frame that groups the loop with its controls.
- **Editorial and calm:** the long text reads best, in a serif at 19 px with generous line spacing;
  and a coloured rule ties the step panel to its step's colour.

### Ideas taken from other sites

The page takes two ideas from the research, and nothing else:

- a drawn look, from [The Evolution of Trust](https://ncase.me/trust/) by Nicky Case;
- one bright colour that marks key words, from TypeSafe's
  [Don't Call It A Decision Model](https://typesafe.ai/blog/dont-call-it-a-decision-model).

Claude Code wrote the page's code, and its words come from DeployDesk itself. On 2026-11-11
Claude Code compared the page with both sites. It shares no code, image, text, font or colours with
either of them:

- TypeSafe's page uses a grey-green background, the Die Grotesk typeface, a black chip drawn in 3D,
  and blocks of magenta behind key words;
- The Evolution of Trust uses a white page, the FuturaHandwritten typeface, and drawn characters;
- this page uses warm paper, Fraunces and Atkinson Hyperlegible Next, four step colours, and a
  yellow band under key words.

The loop it draws is DeployDesk's own. The README's diagram of its steps was first committed on
2026-10-08, before the research looked at either site.

### Telling the step colours apart

How the tests check that colour-blind readers can tell the four step colours apart, and the pass
mark, as the person agreed on 2026-11-11:

- each step colour is simulated for the three common kinds of colour blindness, at full strength,
  with the model of Machado, Oliveira and Fernandes (2009);
- the distance between two colours is measured in OKLab, a colour space where equal distances look
  about equally different;
- every pair of step colours stays at least 0.12 apart, in normal vision and in each simulation, in
  light and dark mode.

Why 0.12: the first colours tried had pairs as close as 0.02 to 0.05 in simulation, such as an
orange and a green under red–green colour blindness. Colour-blind readers are known to confuse such
pairs. A pass mark of 0.12 leaves more than twice that distance, and all three directions reached it
in both modes while keeping their hues.

## Recorded here later

### The chosen prototype

Three prototypes of the animated loop, in `dev/demo-design/prototypes/`, all play the same
recorded question. `results.md` in that folder compares them. The flat one looks the best of the
three. It also measured the steadiest frame rate, and the smallest download, though only 0.5 kB
below the isometric one. So on 2026-11-13 the person chose **the flat prototype**. The site
rewrites it; none of its code moves into the site as it is.

The paper's dots and an arrow the question hasn't taken share one colour, `--line-soft`, and both
are dotted. Against the dots, the person found those arrows hard to read. So **the loop sits on
plain paper, with no dots behind it.**

### The chosen look

The person then wanted to see a few more looks for the flat loop before the site is built. Four
variations of it tried other colours, fonts, box shapes and arrow shapes. `variations.md` in the
prototypes folder compares them, and three are kept in its `flat-<name>/` folders. Of the four,
the transit map is the easiest to read: its lines are the boldest, so the question's path stands
out the most. So on 2026-11-13 the person chose **the transit-map look, in `flat-transit/`**:

- each step is a station sign with cut corners, under a header band of its step colour;
- each arrow is a thick line whose bends are cut at 45°. A line the question hasn't taken is two
  thin rails; a taken line is solid ink; the current line is the running step's colour inside an
  ink casing;
- the main font is Overpass, under the SIL Open Font License, for the headings, the step names
  and the body text.

The loop stays as flat draws it, on plain paper. The transit-map look differs from
`storyboard.toml` in three places: the stripe, the arrow not yet taken and the current arrow.
`variations.md` lists them, and the storyboard changes to match when the site is built. The transit map
downloads 65.5 kB with Brotli, 29.6 kB less than flat, so the home page's limit leaves more to
spare.

### The home page's download-size limit

A limit keeps the first page quick to load on a phone. A change that pushes the page over it
fails the check, so the page only grows when someone decides it should.

The flat prototype downloads 95 kB, and 71 kB of that is the two fonts. The home page adds the 4
other recorded questions, about 4 kB each, and needs some room to spare. So on 2026-11-13 the
person agreed **a limit of 150 kB, compressed with Brotli**, which leaves about 40 kB. The site is
checked against it when it is built.

### The frame-rate bar

Lighthouse, Chrome's page-speed test, slows the CPU 4 times to stand in for a mid-range phone. A
60 Hz screen shows 60 frames a second, and 50 leaves some slack below that. So at the kickoff, on
2026-11-12, the person agreed that **the loop's animation stays at 50 frames a second or more, in
its slowest second, with Chrome's CPU slowed 4 times.** The flat prototype measured 59 or 60 frames
in its slowest second, in each of three runs.
