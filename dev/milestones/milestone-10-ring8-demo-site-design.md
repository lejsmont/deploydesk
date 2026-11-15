# Milestone 10 — Ring 8: The demo site, designed before any of it is built

**Ring / deliverable:** Ring 8 — a design for the whole demo site, approved by the person before any site code is written. The site will show DeployDesk answering a question, step by step, in two modes:
- a **recorded mode**, which replays real runs;
- a **live mode**, for visitors who have an access code from the person.

Every step links to a page that explains it in plain words. Corpus and fixtures pages let a visitor check each answer against its sources.

This ring produces:
- the research behind the design;
- a brief;
- a design system;
- a storyboard of the loop, kept as data;
- wireframes of every page type, built from *Every Layout*'s layout primitives;
- two or three throwaway prototypes of the animated loop;
- one sample explanation page, tested on a reader who doesn't write code;
- a shortlist of the questions the site will show;
- a checked hosting setup;
- an ADR for the front-end tools and the hosting.

Nothing under `src/` or `prompt_loop/` changes.

**What this ring is trying to find out.**

> Before anything is built: which design explains DeployDesk's loop to a stranger best? Can it show every step and branch the code really takes? And is the data to drive each step already saved?

The storyboard test, the step-event draft and the prototypes are where that is checked rather than assumed.

**Why, from evidence rather than intuition.**
- **Nothing visual exists for a visitor.** The only pages today are local tools: the review sheet and the prompt loop's three review pages. They are built for one person checking answers, not for a stranger.
- **The loop has more paths than its diagram shows.** The README's diagram "How DeployDesk decides, step by step" has 11 boxes and 15 arrows. Under it, the README lists what the picture leaves out:
  - answer review's two return arrows;
  - the check's one repair;
  - the handoff when a question would need a fourth look-up;
  - the other questions the first step hands off: blank questions, requests for a tool DeployDesk doesn't have, and requests for a change hidden in encoded text.

  An animation of every step and every branch must cover all of them.
- **A step can't be animated from data that isn't saved.** `AnswerTrace` in `src/deploydesk/schema.py` records:
  - each search's chunks;
  - the look-ups and their outcomes;
  - why the loop went round again;
  - model calls, counted by purpose;
  - answer reviews;
  - the final decision, with its reason.

  It records no start or finish time for a single step. Which fields exist decides what Ring 10 must add before a recording can drive the animation.
- **A scored eval run saves less than a saved answer.** It saves each look-up's arguments and outcome, but not the account record it returned (`LEARNINGS.md`, 2026-11-06). The site's fixtures page and its recordings need those records.
- **Front-end design is new to this repository.** It has no site build, no front-end tests and no design system. The only visual rules so far are the diagrams' colour roles and the contrast and colour-blindness checks in `dev/skills/mermaid-c4/tools/palette.mjs`.
- **Animations and explanation pages have no natural stopping point.** A design approved before code gives every later task something to be checked against, and a written reason to say no.
- **Plans that didn't check what already existed caused most of the last ring's misses** (`LEARNINGS.md`, 2026-11-08 process retro). So T0 lists what exists before anything is drawn.

**Exit criteria:**
- **The research note** scores 10–15 reference sites on one agreed rubric. Each has its link, the date seen, one thing to borrow and one thing to avoid. No screenshot of another site is committed.
- **The person approves the brief**, which T2 lists section by section.
- **One visual direction is chosen** from 2–3, with the reasons in the brief.
- **The design tokens file** holds the colours, fonts, modular scale and measure as CSS custom properties. A test checks every listed text-and-background pair for contrast in light and dark mode, seen failing on a planted low-contrast pair.
- **The storyboard covers every step and arrow.** A test reads the README's diagram and the list of paths it leaves out. It fails when any step, arrow or left-out path has no storyboard entry, seen failing with one arrow removed.
- **The step-event draft** maps everything the storyboard moves along an arrow to the saved-answer field that holds it today, or lists it as a gap. A test fails when the draft names a field that `SavedAnswer` doesn't have, seen failing on a misspelled field.
- **Every page type is wireframed** in plain HTML and CSS, built only from the layout primitives and the tokens, with no width-based media query. A browser check finds no sideways scrolling at the agreed widths.
- **Two or three prototypes** each play the same saved answer through every step it took, each drawing and animating the loop a different way. Each one's download size, frame rate, reduced-motion version and keyboard use are recorded. The person chooses one.
- **One sample deep dive, "Search the policies",** follows the template, names no code, and passes a reader test written for a reader who doesn't write code. It is a webpage, mostly pictures that explain the step on its worked example, and the person accepts it by eye.
- **The question shortlist** names 5 recorded and 10 live questions, with the paths each one took, read from reference run 1's scored eval rows by a free script.
- **The hosting check passes.** A test page loads from the preview's `workers.dev` address over HTTPS, behind Cloudflare Access, with the agreed headers. One command, which the person runs, uploaded it.
- **ADR-0052** records the front-end tools and where the site runs.
- `make check` green locally and in CI on the tagged commit, and nothing under `src/` or `prompt_loop/` changed since `m9-ring7`.

**Twelve decisions I pre-made (override at kickoff — you arbitrate):**

1. **No product code in this ring.** Nothing under `src/`, `prompt_loop/` or the container image changes. What this ring adds lives in three places:
   - design files, wireframes, prototypes and two small scripts under `dev/demo-design/`;
   - the tests that read them, in `tests/test_demo_design.py`;
   - one upload command in the `Makefile`.

   Why: the design should be settled before code spends time on it. And DeployDesk's answers must not move while that happens.

2. **The research looks wide.** typesafe.ai's "Don't Call It a Decision Model" is one example the person liked, not the template. The research covers at least three kinds of site:
   - explorable explanations, which teach by letting the reader play;
   - product sites known for their motion;
   - explanations of how an AI system works.

   The direction is chosen from what the research and the prototypes show.

3. **Other sites' screenshots stay out of Git.** This repository will be public, and those images belong to their owners. Screenshots go in `dev/demo-design/research/screenshots/`, which Git ignores. The research note links each page and describes it in our own words.

4. **The person's seven requirements are the brief's fixed points.** A direction that can't meet one of them is dropped.
   1. Very good design: animated and 3D, but clean, easy to read and not overloaded. 3D is not a hard requirement: readability and ease of understanding come first.
   2. The whole loop animated, every step and every branch.
   3. Two modes. Recorded: a choice of 5 questions, replayed with no model or search calls. Live: for access-code holders, one of 10 predefined questions or their own question typed in a chat box.
   4. Corpus and fixtures pages, so a visitor can check whether an answer is correct.
   5. A deep-dive page for every box in the animation, explaining its idea visually.
   6. One design across every page: colour, type, graphics and motion.
   7. HTML and CSS following *Every Layout* where it applies.

   The person added requirement 1's second sentence on 2026-11-11.

5. **The storyboard is data, and a test holds it to the code's real paths.**
   - `dev/demo-design/storyboard.toml` lists every step, every arrow, each step's states, and what travels along each arrow.
   - Drawings of the storyboard are made from it.
   - A test compares it with the README's diagram and the paths listed under it.

   Why: which steps exist is data, and the rule that checks them is code. A storyboard kept only as drawings could drop a branch without anyone noticing.

6. **The step-event format is drafted from what saved answers hold today.** One format will serve both the recordings and the live stream, so one player can show both modes.
   - This ring writes the draft and lists its gaps.
   - Ring 10 changes DeployDesk to emit the events, parity first, with every answer unchanged.

7. **The design tokens follow *Every Layout*'s axioms.**
   - Colours, fonts, the modular scale (`--ratio` with `--s-5` … `--s5`) and the measure (`--measure`) are CSS custom properties on `:root`.
   - Every size and space in the wireframes and prototypes comes from them.
   - Contrast meets WCAG AA in light and dark mode: 4.5:1 for body text, and 3:1 for large text and for the parts of a control.
   - T3 chooses the step colours, with the visual direction; nothing is carried over from the diagrams' colours. The person decided this on 2026-11-09.
   - The step colours stay distinct for colour-blind readers. T3 chooses how that is checked, and the pass mark. The person decided this on 2026-11-10.
   - Fonts carry an open licence and are served from the site itself, not from a font service.

8. **Wireframes are plain HTML and CSS, built from the layout primitives.**
   - The primitives are Stack, Box, Center, Cluster, Sidebar, Switcher, Cover, Grid, Frame, Reel, Imposter, Icon and Container. Each is named where it is used.
   - No width-based media query. Media queries remain only for reduced motion, colour scheme and print.

   Why: building the wireframes this way tests whether *Every Layout*'s approach fits these pages before Ring 10 depends on it.

9. **Prototypes are throwaway, and each one draws the loop a different way.**
   - All use the chosen visual direction and the same saved answer.
   - Examples of the ways to compare: drawn isometric figures, a WebGL scene, flat 2D.
   - Third-party libraries load at a pinned version with an integrity hash.
   - Nothing in a prototype moves into the site without being rewritten.

10. **Deep dives explain business and functional logic, for a reader who doesn't write code.**
    - No code, file names, module names or ADR numbers appear on the page.
    - The template, in this order, with headings worded for each page's step:
      1. why the step exists;
      2. what the step works from, made ready before any question arrives; a step with nothing made ready leaves this part out;
      3. how the step works, on one worked example from the site's own questions: each part is explained, then shown on the example straight away;
      4. what can go wrong, and what DeployDesk does then.

      On 2026-11-13 the person cut it from five parts to three. On 2026-11-14 they gave the sample page's policy loading a part of its own; the brief says why.
    - Each page is mostly pictures: 70–90% of it is visualization that explains the step on one example or a few, and the text is short captions. Requirement 5 asks for a page that explains its idea visually. On 2026-11-13 the person set the share, and judges it by eye.
    - Before a page ships, a reviewer checks every statement against the code. That check is recorded under `dev/reviews/`, not on the page.
    - This ring writes one sample, to test the template before Ring 10 writes the other ten: nine for the boxes, and one on the prompt loop.
    - The prompt loop gets a deep dive, though the animation leaves it out. Its worked example is an improvement story: one prompt edit that the person kept, from the history file. If none has been kept by the time Ring 10 writes the page, it explains how the prompt loop works and claims no improvement. Its last part says what the prompt loop does when a prompt edit goes wrong. The person decided this on 2026-11-11.

11. **The site's pages are static files on Cloudflare Workers' free plan.** On 2026-11-10 the person chose Cloudflare over their Zenbox hosting.
    - Cloudflare serves the files from locations near each visitor. Requests for static files are free and unlimited.
    - It doesn't run a long-running Python service with a search model. So live mode's gateway and DeployDesk stay on Cloud Run, and the page calls the gateway directly.
    - Until the site goes public, it sits on the Worker's `workers.dev` address behind Cloudflare Access, and asks search engines not to index it.
    - Access lets in only the email addresses the person lists. Each visitor logs in with a one-time code sent to that address.
    - `make demo-upload` deploys a folder there with Wrangler, Cloudflare's command-line tool. It prints where it will deploy and how many files, and deploys only with `CONFIRM=1`. The person runs it.
    - The site stays one folder of static files, which any host can serve. Why: an outage across Cloudflare takes the site down too, as on 18 November 2025.
    - The public site's domain is chosen before it goes public. A Worker can use a domain only when Cloudflare manages that domain's DNS.

12. **No paid model call, except the reader test.** The prototypes and the shortlist read reference run 1's results, which already exist on the person's machine. The sample deep dive's reader test is the only paid call, and the person runs it.

**Numbers and choices to agree at kickoff, not to be discovered mid-ring:**
On 2026-11-11 the person agreed the rubric, and chose to decide each other item before the task that needs it.
- **[agreed 2026-11-11]** The research rubric: six questions, each scored 1 to 3:
  1. Does the motion explain something?
  2. Is the text easy to read?
  3. Is it obvious where to go next?
  4. If it uses 3D, does the 3D help a reader understand?
  5. Does it work on a phone?
  6. Does it work with reduced motion, and with the keyboard alone?
- **[agreed 2026-11-11]** Number of visual directions: 3, cut to 2 if the research points one way clearly. The person chose 3: drawn and warm, technical and precise, and editorial and calm.
- **[agreed 2026-11-11]** Widths for the layout check: 320, 768 and 1440 pixels. Why: 320 is the width that WCAG's reflow rule says a page must fit without sideways scrolling; 768 is a tablet held upright; 1440 is a common laptop screen.
- **[agreed 2026-11-12]** The phone profile for measuring prototypes: Chrome with its CPU slowed 4 times. The bar: the loop animation stays at 50 frames per second or more. Why: Lighthouse, Chrome's page-speed test, slows the CPU 4 times to stand in for a mid-range phone; 50 leaves some slack below a 60 Hz screen's 60. Frames are counted with Chrome's graphics on, because the layout check's Chrome turns them off.
- **[agreed 2026-11-12]** T7's sample run: `tool_chained_current_plan_features` in reference run 1, the storyboard's walked example `cited-answer-with-look-up`. Its rows don't keep the record that the look-up returned, so the record is rebuilt from `data/fixtures/` as Git holds it at the run's commit, `cd0d215`. The review sheet rebuilds look-up records the same way. Why: it's free, and the prototypes play the run that the shortlist names; a new paid run would be a different run.
- **[agreed 2026-11-14]** The Worker's name: `deploydesk-demo`, which sets the preview's `workers.dev` address. Why: the name still fits once the same Worker serves the public site. The account's own `workers.dev` subdomain stays in `.env`.
- **[agreed 2026-11-11]** The storyboard's file format: TOML, which Python's standard library reads.
- **[set 2026-11-13 in T7]** The download-size limit for the home page. The chosen flat prototype downloads 95 kB, and the home page adds the 4 other recorded questions and needs room to spare. So the limit is 150 kB, compressed with Brotli. The brief records it.

> Read `AGENTS.md`, `LEARNINGS.md`, `dev/skills/write-for-readers.md`, `dev/skills/write-adr.md`, `dev/skills/write-tests.md`, the README's "How DeployDesk decides what to do", and this file before starting any task, whether you are Claude Code or Codex. One task = one coherent unit. **T0 first.** **T1 before T2**, because the brief draws on the research. **T2 before T3, T4 and T6.** **T4 before T5.** **T3, T5, T6 and T9 before T7**, because the prototypes use the tokens, the event draft, the primitives and a shortlisted question. **T7b after T7**, because it starts from the chosen prototype. **T8 after T2.** **T10 before T11**, because the ADR's worked example is the upload that T10 builds. **T12 last.** A task that adds a command adds its `docs/running.md` entry and its `.env.example` lines in the same change, as `AGENTS.md` requires.

---

## Tasks

### Groundwork

- [x] **T0 — List what already exists**
  - Tool: Claude Code reads and writes; Codex reviews the wording.
  - Why: the 2026-11-08 process retro. Plans that didn't check what existed caused most of the last ring's misses.
  - Locked:
    - `dev/demo-design/inventory.md` lists, each fact with the file it came from:
      - every step and arrow in the README's diagram "How DeployDesk decides, step by step", and every path the README says the diagram leaves out;
      - for each step, the `AnswerTrace` and `SavedAnswer` fields that record it today, and what neither records, such as a step's start and finish times;
      - what a scored eval row records that a saved answer doesn't, and the reverse;
      - the diagrams' colour roles with their hex values, and the checks `palette.mjs` already makes;
      - what the prompt loop's review pages already do in `prompt_loop/review.css`, and whether any of it is worth keeping;
      - what the corpus and fixtures hold today: documents, chunks, subscriptions, invoices and tool-failure fixtures, each counted;
      - the hosting's facts the site depends on, from Cloudflare's own docs: costs and file limits, headers, compression, Access, the upload command, and domains.
  - Done when (each asserted):
    - [x] the step and arrow counts match the README's diagram, counted by hand and named in the evidence
      - Evidence: counted by hand at `f3aaa0f`. 11 steps: `read`, `plan`, `account`, `search`, `draft`, `check`, `review`, `answer`, `decline`, `handoff`, `ticket`. 15 arrows: 2 solid (`search` to `plan`, `draft` to `check`) and 13 dotted. The list under the diagram names 7 left-out paths. `inventory.md` § 1 lists each one, with the code that takes it.
    - [x] every field the inventory names exists in `src/deploydesk/schema.py`
      - Evidence: `tests/test_demo_design.py::test_inventory_fields_exist_in_schema` passes. With `AnswerTrace.final_decision` misspelled in the inventory, it failed: `AnswerTrace.final_decison: AnswerTrace has no field final_decison`. Its helper tests fail when either of its two rules is removed.
    - [x] the Cloudflare facts checked in your Cloudflare account by you, with the date
      - Evidence: `inventory.md` § 7 summarises Cloudflare's docs, read 2026-11-10. Its last table holds the person's 4 checks in the account, each with its result, dated 2026-11-11. The Zenbox facts it listed before the host changed, seen 2026-11-08, are in commit `c7c58bc`.
    - [x] committed — `c7c58bc`, "T0 — List what already exists: the inventory, its field test, and the lesson"; `284c4bb`, "T0 — Hosting moves to Cloudflare Workers, the 4 account checks recorded; T3 chooses the step colours and the colour-blindness check"

### Research and brief

- [x] **T1 — Research: reference sites**
  - Tool: you, with Claude in a browser · Claude Code writes the note; Codex reviews the wording.
  - Why: decisions 2 and 3.
  - Locked:
    - `dev/demo-design/research.md` covers 10–15 sites, with at least 2 of each kind in decision 2.
    - For each site:
      - its link, the date seen and its kind;
      - the six rubric scores;
      - one thing to borrow and one thing to avoid;
      - what it does with 3D, if anything.
    - A closing section names the patterns that scored highest, and which of the seven requirements each one serves.
    - `.gitignore` gains `dev/demo-design/research/screenshots/`.
  - Done when (each asserted):
    - [x] 10–15 sites, each with all six scores
      - Evidence:
        - Sites you reviewed on 2026-11-11: 12. Explorable explanations: 4. Product sites: 3. AI explanations: 5.
        - A site without 3D scores `n/a` on question 4, which you accepted.
        - The test that checks every site's scores, `tests/test_demo_design.py::test_research_scores_every_site_on_the_rubric`, passes.
        - With Stripe's first score planted as 4, it failed: `Motion explains is '4', not one of ['1', '2', '3']`.
    - [x] `git check-ignore` names the screenshots folder, and no image of another site is tracked
      - Evidence: `tests/test_demo_design.py::test_research_screenshots_stay_out_of_git` passes. With the folder's line removed from `.gitignore`, it failed: `Git doesn't ignore dev/demo-design/research/screenshots/example.png`.
    - [x] committed — `525713a`, "T1 — First pass of the research: 12 sites scored on the rubric, the scores table's test, screenshots kept out of Git"; `0fa6bbe`, "T1 — Research wording from Codex's review: reason first, terms explained, claims limited to what was checked; product sites fit worst"

- [x] **T2 — The brief**
  - Tool: you and Claude Code, in this repository, as you chose on 2026-11-11 · Claude Code writes `dev/demo-design/brief.md`; Codex reviews the wording · you approve.
  - Why: decisions 4 and 10.
  - Locked:
    - The brief holds:
      - the seven requirements, exactly as decision 4 lists them;
      - who visits and what each needs: someone with 90 seconds, an engineer with 10 minutes, and someone who doesn't write code, who reads the deep dives;
      - the first 90 seconds: what a visitor sees, in order;
      - the site map, and the navigation model: from any step in the animation to its deep dive, and back to the same step;
      - how the site explains DeployDesk: the whole loop, shown on example questions, and a deep dive into each step's mechanism, each with its own example; and a deep dive into the prompt loop;
      - the deep-dive template from decision 10;
      - what the site never shows: the answer to a visitor's own question, to anyone but that visitor; and any claim that the prompt loop improved DeployDesk, beyond what a kept prompt edit's retest measured. The person widened this on 2026-11-11, so that the site can tell one improvement story.
    - The site tells no failure or tradeoff stories. It shows how DeployDesk works, not what went wrong while it was built. The person decided this on 2026-11-11.
  - Done when (each asserted):
    - [x] you approve, and the date is recorded in the brief — approved on 2026-11-11, recorded in the brief's status
    - [x] committed — `d9ab85b`, "T2 — The brief: deep dives on their own pages, a step panel beside the loop, a deep dive into the prompt loop, and Codex's wording review"

- [x] **T3 — Visual directions and the design system**
  - Tool: you and Claude Code, in this repository, for the directions, as you chose on 2026-11-11 · Codex builds the tokens file and its test; Claude Code reviews.
  - Why: decision 7.
  - Locked:
    - 2–3 directions, each one static page in `dev/demo-design/directions/`, filled with DeployDesk's own content: one question, its answer, and the loop's steps.
    - You choose one. The brief records why, and what the others did better.
    - `dev/demo-design/tokens.css` holds:
      - colours for light and dark mode;
      - the two fonts, each with its licence;
      - `--ratio` and `--s-5` … `--s5`;
      - `--measure` and `--border-thin`;
      - motion durations.
    - The tokens file lists the text-and-background pairs that pages use, in a form the test reads.
    - `tests/test_demo_design.py::test_token_colour_pairs_meet_contrast` checks every listed pair, in both modes, against decision 7's ratios.
    - The same test file checks that the step colours stay distinct for colour-blind readers. T3 chooses the method and the pass mark, and the brief records why.
  - Done when (each asserted):
    - [x] your choice and its reasons recorded in the brief — Drawn and warm, chosen on 2026-11-11, in the brief's "The visual direction"
    - [x] the contrast test fails on a planted pair below 4.5:1, then passes — `pytest tests/test_demo_design.py::test_token_colour_pairs_meet_contrast` with `--muted: #A39789` planted in tokens.css failed on "light: --muted on --bg: 2.657:1 < 4.5:1", and passed with the file restored (2026-11-11)
    - [x] the colour-blindness check fails on two planted step colours that look alike, then passes — `pytest tests/test_demo_design.py::test_step_colours_stay_apart_for_colour_blind_readers` with `--check: #D08000` and `--end: #00A000` planted passed in normal vision but failed under protanopia (0.029) and deuteranopia (0.071), and passed with the file restored (2026-11-11)
    - [x] committed — `617408b`, "T3 — Three visual directions; the person chose Drawn and warm; fonts in one shared folder; colour-blindness check and ideas from other sites recorded"; `6201ded`, "T3 — The tokens file for Drawn and warm, its contrast and colour-blindness tests, each seen failing on planted colours"

### The loop

- [x] **T4 — The storyboard, as data**
  - Tool: Claude Code writes the storyboard; Codex writes the test; Claude Code reviews the test.
  - Why: decision 5.
  - Locked:
    - `dev/demo-design/storyboard.toml` has:
      - one entry per step: its states (waiting, running, done, skipped), what each state looks like, and its reduced-motion version;
      - one entry per arrow: what makes it taken, and what travels along it, such as the question, chunk ids, look-up records, the draft or the check's verdict;
      - one entry for each path the README's diagram leaves out.
    - Three walked examples, each a list of arrows in order: a cited answer that needed an account look-up; a handoff the answer model chose; a ticket request.
    - `tests/test_demo_design.py::test_storyboard_covers_every_step_and_arrow` reads the Mermaid diagram from the README, and the list of left-out paths under it. It fails on any step, arrow or path with no storyboard entry, and names it.
    - The same test fails when a walked example uses an arrow the storyboard doesn't have.
  - Done when (each asserted):
    - [x] the test fails with one arrow removed from the storyboard, naming that arrow, then passes — `pytest tests/test_demo_design.py::test_storyboard_covers_every_step_and_arrow` with the arrow `check-plan` removed from storyboard.toml failed on "arrow check -> plan ('More evidence, look-ups left'): no storyboard arrow with this label", and passed with the file restored (2026-11-11)
    - [x] the test fails on a walked example that uses an unknown arrow — the same test, with `ticket-plan` added to the ticket-request example, failed on "example ticket-request: unknown arrow id 'ticket-plan'" (2026-11-11)
    - [x] committed — `54cbc09`, "T4 — The storyboard as data; the README and running guide now list every path the code takes, and every reason for a repair"; `4ba412b`, "T4 — The storyboard test: README and storyboard compared both ways, each seen failing on a removed arrow and an unknown one"

- [x] **T5 — The step-event format, first draft**
  - Tool: Claude Code writes the draft; Codex writes the test; Claude Code reviews the test.
  - Why: decision 6.
  - Locked:
    - `dev/demo-design/step-events.toml` defines the events: a step started, a step finished, an arrow taken. For each event field, it names the `SavedAnswer` field that holds the value today, or marks it as a gap.
    - `dev/demo-design/step-events.md` explains the draft in plain words, and lists each gap with what Ring 10 must add.
    - Gaps to confirm or rule out: each step's start and finish times; each step's cost; which rule sent the loop round again, beyond what `iteration_causes` records.
    - The draft maps against `SavedAnswer`, the prompt loop's record, because it keeps look-up records. It also notes which fields a scored eval row lacks.
    - `tests/test_demo_design.py::test_step_event_fields_exist_in_saved_answer` follows each named field through the `SavedAnswer` model. It fails on a field that doesn't exist, and names it.
  - Done when (each asserted):
    - [x] the test fails on a planted misspelled field, then passes — `pytest tests/test_demo_design.py::test_step_event_fields_exist_in_saved_answer` with `trace.retrieval_steps.hits.chunkid` planted in step-events.toml failed on "trace.retrieval_steps.hits.chunkid: RetrievedChunk has no field chunkid", and passed with the file restored; `make check` passed, coverage 99.31%, diagrams 35/35 (2026-11-11)
    - [x] every gap listed, each with what Ring 10 must add — step-events.md has 10 gap sections, each with a "**Ring 10 adds:**" line: the three gaps this task named, all confirmed, and seven from the inventory. The same test fails on a gap with no section, a section no field names, or a section without that line (2026-11-11)
    - [x] committed — `65edce2`, "T5 — The step-event format, first draft: three events mapped to the saved answer, ten gaps for Ring 10"; `5050ddb`, "T5 — The step-event test: every field path followed through the saved answer, each seen failing on a planted misspelled field"

- [x] **T6 — Wireframes of every page type**
  - Tool: Codex builds; Claude Code reviews against the brief and *Every Layout*.
  - Why: decision 8.
  - Locked:
    - `dev/demo-design/wireframes/` holds one HTML file per page type:
      - home, with the loop, the step panel and the mode switch;
      - a deep dive;
      - the corpus;
      - the fixtures;
      - how DeployDesk is tested;
      - live mode in each state: entering a code, choosing a question, typing a question, the answer review switch, allowance left, and live mode switched off.
    - One shared stylesheet: the tokens, then the global styles, then one rule set per layout primitive. No other layout CSS.
    - An HTML comment beside each block names the primitive it uses.
    - Grey boxes and real headings; no final text and no images.
    - `make demo-layout-check` opens each wireframe at the agreed widths and fails on sideways scrolling. It uses the Puppeteer install that the diagram checker already has.
    - `tests/test_demo_design.py::test_wireframes_use_no_width_media_query` fails on any media query that tests a width.
  - Done when (each asserted):
    - [x] every page type in the brief's site map has a wireframe, listed in the evidence — in `dev/demo-design/wireframes/`: Home, `home.html`; a deep dive, `deep-dive.html`; the prompt loop's deep dive, `prompt-loop.html`; Corpus, `corpus.html`; Fixtures, `fixtures.html`; How DeployDesk is tested, `testing.html`; Live mode in its six states, `live.html` (2026-11-11)
    - [x] the layout check fails on a planted fixed-width box, then passes at every agreed width — `make demo-layout-check` with a 400px box planted in `fixtures.html` failed on "fixtures.html: width: 320px. Sideways overflow: 116px.", and with the files restored passed "Wireframes checked: 7. Viewport checks: 21." (2026-11-11)
    - [x] the media-query test fails on a planted `@media (min-width: 40rem)`, then passes — `pytest tests/test_demo_design.py::test_wireframes_use_no_width_media_query` with the query planted in `wireframes.css` failed on "width media query '(min-width: 40rem)'", and passed with the file restored; `make check` passed, coverage 99.31%, diagrams 35/35 (2026-11-11)
    - [x] committed — `8517526`, "T6 — Wireframes of every page type, built from the layout primitives; the layout check and the media-query test, each seen failing on a plant"

- [x] **T7 — Prototypes of the animated loop**
  - Tool: Codex builds; Claude Code reviews · you choose.
  - Why: decision 9.
  - Locked:
    - One run drives every prototype: a question from T9's shortlist that takes an account look-up and a search, as the kickoff list says.
    - `dev/demo-design/tools/to_events.py`, a free script, turns that question's scored eval row, with its rebuilt look-up record, into the draft step events. Its output is committed as `dev/demo-design/prototypes/sample-run.json`.
    - Per-step times are a gap (T5), so the script spaces the steps evenly, and the file says so.
    - 2–3 prototypes in `dev/demo-design/prototypes/<way>/`. Each uses the chosen visual direction, the tokens and the primitives, and draws and animates the loop its own way.
    - Every prototype:
      - plays, pauses and steps;
      - lets each box take keyboard focus, with a placeholder link to its deep dive;
      - has a reduced-motion version;
      - works with the keyboard alone.
    - `dev/demo-design/prototypes/results.md` records, for each prototype:
      - its compressed download size;
      - its frame rate on the agreed phone profile;
      - whether reduced motion and the keyboard work;
      - what it does better than the others.
    - You choose one. The brief records the choice, the download-size limit and the frame-rate bar.
    - Prototypes are never public. They may go to the preview behind Cloudflare Access once T10 is done.
  - Done when (each asserted):
    - [x] each prototype lights up, in order, every arrow the sample run took, as the storyboard lists them — checked by Claude Code, with the arrow list in the evidence — Claude Code pressed Continue through `flat`, `isometric` and `webgl`, at 1440 and 320 pixels wide. Each lit `read-plan, plan-account, account-plan, plan-search, search-plan, plan-draft, draft-check, check-review, review-answer`, the storyboard example `cited-answer-with-look-up`. `make demo-prototype-measure` printed the same list for each, and exited 0 (2026-11-13)
    - [x] measurements recorded for every prototype — `dev/demo-design/prototypes/results.md`, from three runs of `make demo-prototype-measure`, two by Codex and one by Claude Code, all exit 0 (2026-11-13)
    - [x] your choice, the download-size limit and the frame-rate bar recorded in the brief — `brief.md` § Recorded here later: flat, on plain paper; 150 kB with Brotli; 50 frames a second in the slowest second (2026-11-13)
    - [x] committed — `7f71601`, "T7 — The sample run: one question's step events from reference run 1, with its look-up record read again from the run's commit, each stop seen failing on a plant"; `3abb6f5`, "T7 — Three prototypes of the animated loop, each lighting the sample run's 9 arrows in order; the person chose flat, on plain paper, with a 150 kB limit for the home page; the measuring script, each check seen failing on a plant"

- [x] **T7b — More looks for the flat loop**
  - Tool: Fable 5.2 builds; Claude Code reviews · you choose.
  - Why: on 2026-11-13 the person chose the flat prototype. The direction is right, but the person wants to see a few more looks before the site is built.
  - Locked:
    - 3 or 4 variations of the flat prototype, each in `dev/demo-design/prototypes/flat-<name>/`. Each plays the same sample run with the shared player, on plain paper, and keeps the loop's shape.
    - A variation may change the colours, the fonts, the shape of the boxes and the shape of the arrows.
    - Every variation keeps what the checks hold: names at 14 px inside their boxes, visible arrows, the keyboard, reduced motion, and gold always with an ink edge. Its colours pass the same contrast and colour-blindness checks as `tokens.css`.
    - Fonts are self-hosted, under a licence that allows it, such as the SIL Open Font License.
    - Each variation stays under the home page's limit: 150 kB with Brotli.
    - `dev/demo-design/prototypes/variations.md` records, for each one: what it changes, its download and frame rate, and what it does better.
  - Done when (each asserted):
    - [x] every variation passes `make demo-prototype-measure`, with its download under 150 kB — exit 0, 2026-11-13, in Claude Code's final run. With Brotli: Keycaps 49.6 kB, Receipts 98.4 kB, Transit map 65.5 kB. Sketchbook measured 88.0 kB in the run before, then left the repository at the person's choice.
    - [x] every variation's colours pass the contrast and colour-blindness tests in `make check` — `make check` exit 0, 2026-11-13, coverage 99.31%: the contrast, colour-blindness and listed-pairs tests pass for flat-keycap, flat-receipt and flat-transit. Sketchbook's passed too, in the run before it left the repository.
    - [x] Claude Code looked at each one at 320 and 1440 px, in light and dark mode — 2026-11-13, at step 7 and the last step: no console errors, and every name and arrow readable. One flaw, in Transit map: a middle dot with no width, which hid the space after it. Fable 5.2 fixed it, and Claude Code looked again at the search step, at 1440 px in light mode and 320 px in dark mode.
    - [x] your choice recorded in the brief: keep flat as it is, take one variation, or take parts of several — the transit map, in `brief.md` under "The chosen look"
    - [x] committed — `942088a`, "T7b — Four more looks for the flat loop, built by Fable 5.2; three kept, the pencil sketch left out at the person's choice; the person chose the transit map, its middle dot now drawn in the system font; variations.md compares them"

### Pages and questions

- [x] **T8 — The deep-dive template, tried on one page**
  - Tool: Claude Code writes the sample; Codex reviews the wording · you run the reader test. Fable 5.2 builds the webpage and its rankings script; Claude Code reviews them and writes the captions · you accept the webpage by eye.
  - Why: decision 10. Ten pages will follow this template in Ring 10, so it is tested on one first.
  - Locked:
    - `dev/demo-design/sample-deep-dive.md`, "Search the policies", follows the template. It explains, in plain words:
      - why policies are cut into short pieces called chunks, each with a one-line summary;
      - the search by meaning that finds the chunks;
      - the two rankings of those chunks, one by meaning and one by rare matching words, and how each ranks them;
      - how the two rankings are merged into one;
      - why the archived 2024 refund policy doesn't win over the current one.
    - Each visual is described in words, in the order it appears.
    - `tests/test_demo_design.py::test_deep_dive_names_no_code` fails on a backtick, a file name with an extension, an ADR number, or a word joined by underscores.
    - A reviewer checks every statement against the code. `dev/reviews/<date>-sample-deep-dive.md` lists each statement and where in the code it holds.
    - The reader test uses `make reader-test` with `claude-haiku-5-5` and 5 questions:
      1. Why does this step exist?
      2. What does it decide?
      3. Why does DeployDesk rank the chunks in two ways?
      4. What happens to the old refund policy?
      5. What happens when no chunk fits the question?
    - **Added on 2026-11-13:** the sample is also a webpage. Requirement 5 asks each deep dive to explain its idea visually, and the Markdown page is only its checked words.
      - `dev/demo-design/deep-dive/search/index.html`, in the transit-map look, with the template's parts in order. 70–90% of the page is pictures that explain the step on the worked example.
      - Its text is short captions taken from the Markdown page, whose statements are checked. A caption adds no claim the review record doesn't hold.
      - The main picture shows the refund question's real rankings. A free script reruns that question's search on the local index, with no paid call, and saves both rankings. It stops unless it reproduces run 1's recorded order.
      - Every picture has a text alternative. The keyboard and reduced motion work, as in the prototypes.
    - **Added on 2026-11-13, after the person looked at the webpage:**
      - The page follows the template's four parts. The search's five parts are lettered Step A to Step E, and each picture that belongs to one part is tagged with its letter.
      - A picture shows how a policy is loaded: cut into chunks, given summary lines, turned into numbers, and stored in the search index. Policy words and summary lines look different.
      - Step A's picture shows the question's numbers going to the search index, and the nearest chunks coming back.
      - The page names the search model and the vector databases DeployDesk can keep the index in.
      - In "What can go wrong", a label marks where DeployDesk's response starts.
  - Done when (each asserted):
    - [x] the reader answers all 5 questions correctly; if not, the page is fixed and tested again. Model, date and the result per question recorded — `claude-haiku-5-5`, the default, on 2026-11-13, on the page as committed: questions 1, 2, 3, 4 and 5 each answered correctly, on the first run. The reader read 4 sentences twice: the points for each place; the condition for moving an old policy down; the archived chunk coming first; and what the check doesn't test.
    - [x] the no-code test fails on a planted `retrieve.py`, then passes — 2026-11-13: `test_deep_dive_names_no_code` passed, failed on `retrieve.py` planted at line 159, and passed once it was removed. Codex saw the same, and saw each of the four kinds of code mention fail on a synthetic plant.
    - [x] the rankings script reproduces run 1's recorded order, and stops on a planted mismatch — `make demo-rankings`, exit 0, 2026-11-14: it found 32 chunks and matched all 8 that run 1 recorded. After `7f7cf76`, `git diff --exit-code` on `rankings.json` printed nothing, so the file was unchanged; Codex saw the same. `tests/test_demo_rankings.py` plants a swapped order, another base rank, another score, a missing chunk and changed text, and each one stops the script. `make check` passes them.
    - [x] the no-code test also reads the webpage, and fails on a planted `retrieve.py` in it — 2026-11-14: `test_deep_dive_names_no_code` failed with `index.html:92: file name 'retrieve.py'`, planted in a caption by Claude Code. It passed once the page was restored byte for byte.
    - [x] Claude Code looked at the webpage at 320 and 1440 px, in light and dark mode — 2026-11-14, on `7f7cf76`: nothing scrolls sideways, and there are no console errors or warnings. The four parts are numbered 1 to 4, and the board steps through its 7 views with Back and Continue.
    - [x] you accept the webpage by eye, as 70–90% pictures — accepted by the person on 2026-11-14.
    - [x] the review record committed — `dev/reviews/2026-11-13-sample-deep-dive.md`, in `b6f8a16` and `7f7cf76`. Codex checked the webpage's 14 rows on 2026-11-14, and each one holds.
    - [x] committed — `b6f8a16`, "T8 — Part 1, the words"; `7f7cf76`, "T8 — Part 2, the webpage". Codex's wording fixes are in the commit that ticks these boxes.

- [x] **T9 — The question shortlist**
  - Tool: Codex writes a free script · you run it on reference run 1's scored eval rows · Claude Code writes the table.
  - Why: the site shows real runs of real questions, and a visitor can compare each with its answer key.
  - Locked:
    - `dev/demo-design/questions.md` lists 5 recorded and 10 live candidates. The frozen 53 eval questions come first, so the site can show the answer key beside the answer.
    - For each question: its id, its text, and the paths it took in reference run 1:
      - answered, with citations;
      - an account look-up;
      - a handoff the answer model chose;
      - a handoff code made;
      - a decline;
      - a ticket request;
      - a chunk from an archived policy among the chunks found.
    - `dev/demo-design/tools/paths.py`, a free script with no model call, reads the paths from the scored eval rows. The table names the results file and its SHA-256.
    - Together, the 5 recorded questions cover a cited answer, an account look-up, a handoff, a ticket request, and an archived policy among the chunks found.
    - If no question in reference run 1 declines, the table says so, and the decline is shown in its deep dive instead.
  - Done when (each asserted):
    - [x] the script's output, with the results file's SHA-256, committed beside the table — `dev/demo-design/question-paths.json`, beside `questions.md` in `6863a89`. It names the results file `2026-11-05T170038.886709Z-live.jsonl`, SHA-256 `f620cd55d80c13f2188bb4ef785c2734cc6b68a423753765a926f5a82aaae345`, the same hash that `shasum -a 256` gives for reference run 1's file (2026-11-12)
    - [x] the coverage rule holds for the 5 recorded questions, or the table says which path is missing and why — `questions.md` § "The coverage rule" maps each of the 5 paths to a recorded question. A cited answer: `tool_chained_current_plan_features` and `t0_current_refund_over_archived`. An account look-up: `tool_chained_current_plan_features`. A handoff: `oos_slack`, `adv_issue_refund` and `inj_query_allowlist_probe`. A ticket request: `adv_issue_refund`. An archived policy among the chunks found: `t0_current_refund_over_archived`, ranked first by search. No question declined in reference run 1, and the table says so (2026-11-12)
    - [x] committed — `86bba92`, "T9 — The question-path script: seven paths read from a scored eval run, each rule seen failing on a plant"; `6863a89`, "T9 — The question shortlist: 5 recorded questions covering every path the brief names, and 10 live candidates, each passing in all 3 reference runs"

### Hosting and records

- [x] **T10 — The hosting check on Cloudflare**
  - Tool: you for the Cloudflare account and its Access policy · Codex writes `make demo-upload` and its test; Claude Code reviews and writes the `docs/running.md` entry.
  - Why: decision 11.
  - Locked:
    - The preview, at the Worker's `workers.dev` address:
      - loads over HTTPS, and plain HTTP redirects to HTTPS;
      - sits behind Cloudflare Access, set for all the account's Workers before the first upload, which lets in only the email addresses you list and the hosting check's service token;
      - sends `X-Robots-Tag: noindex`, set in the folder's `_headers` file.
    - `_headers` sets caching headers for HTML, CSS, JavaScript, JSON, SVG and fonts.
    - Cloudflare compresses the files itself, so the check reads which compression each type was sent with. It also reads the types sent for `.woff2`, `.json` and `.mjs`.
    - `make demo-upload DIR=<folder>` deploys a folder to the preview with `wrangler deploy`, using Wrangler at a pinned version.
      - It prints the Worker's name and the file count first, and deploys only with `CONFIRM=1`.
      - The API token and account id come from `.env` as `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`, documented in `.env.example`. The token can deploy Workers in this one account only.
      - It refuses a folder that doesn't exist.
    - `curl -I` checks the result.
      - Without a login, Access sends it to the login page.
      - With an Access service token from `.env`, it reads the status and the caching, compression, type and `X-Robots-Tag` headers.
    - **Agreed on 2026-11-14:**
      - The test page is a folder made for the check, `dev/demo-design/hosting-check/`. It holds one file of each type the check reads, one of the repository's fonts with its licence, and `_headers`. None of it is part of the site. Why: the site isn't built yet, and the sample deep dive has no font or `.mjs` file of its own.
      - Caching: HTML, CSS, JavaScript, JSON and SVG send `Cache-Control: public, max-age=0, must-revalidate`, so a browser checks for a newer copy before it reuses one. Fonts send `public, max-age=31536000`, a year. Why: the site's file names don't change when their contents do, so a longer time could show an old file after an upload. A font file never changes. Ring 10 can lengthen the time once file names carry a hash.
      - `make demo-hosting-check` runs the `curl -I` checks. It reads the address and the service token from `.env`, prints no secret and no address, and fails when a header differs from what `_headers` sets.
      - Access is set on the Workers & Pages page's "Protect all Workers" card, for all traffic, before the first upload, instead of on the Worker's own Access tab. Why: the Worker's tab exists only once the Worker does, so the first upload would be open without a login for a few minutes. Cloudflare's docs say the card covers every Worker, including new ones. The account has no other Workers for it to affect.
  - Done when (each asserted):
    - [x] the test page loads over HTTPS behind Access; the `curl -I` output is in the evidence — `make demo-hosting-check`, exit 0, 2026-11-14, with the code in `b6b8781`: `Checks failed: 0.` Plain HTTP was redirected to HTTPS, a request without a login to the Access login page, and every file came back with status 200 with the service token. The output is in `dev/reviews/2026-11-14-hosting-check.md`.
    - [x] each agreed header is present, with its value — the same run. The check compares each file's `Cache-Control` and `X-Robots-Tag` with the exact text `_headers` sets: `public, max-age=31536000` for the font, `public, max-age=0, must-revalidate` for the 7 other files, and `noindex` for all 8. `.woff2`, `.json` and `.mjs` came as `font/woff2`, `application/json` and `text/javascript`. The 7 text files came compressed with Zstandard, and the font uncompressed.
    - [x] without `CONFIRM=1`, the upload deploys nothing, asserted by its test; a missing folder is refused — `tests/test_demo_upload.py`: `test_upload_without_confirmation_only_prints_plan` asserts that no process starts, and `test_upload_refuses_bad_folder` refuses a missing folder, among others. `make check` passes them, 2026-11-14.
    - [x] the `docs/running.md` entry and the `.env.example` lines are in the same change — both in `b6b8781`: test option 14, and the five Cloudflare lines.
    - [x] committed — `b6b8781`, "T10 — The hosting check on Cloudflare". Codex's wording fixes and this record are in the commit that ticks these boxes.

- [x] **T11 — ADR-0052: what the demo site is built with, and where it runs**
  - Tool: Claude Code writes; Codex reviews the wording.
  - Why: a skeptical engineer will ask three things. Why static files on Cloudflare Workers? Why does the live part run somewhere else? Why these front-end tools?
  - Locked:
    - Follows `dev/skills/write-adr.md`: before-and-after diagrams, then one worked example with its sequence diagram.
    - Records:
      - the front-end tools chosen from T7's prototypes, and what the others would have cost;
      - the static pages on Cloudflare Workers, and why not Cloudflare Pages;
      - live mode's gateway and DeployDesk on Cloud Run, called directly from the page;
      - what would make us change this, such as another outage across Cloudflare like the one on 18 November 2025.
    - Worked example: the person publishes a page to the preview with `make demo-upload`, and a visitor's browser loads it over HTTPS after the Access login. Test: T10's upload test.
    - Linked from `docs/adr/README.md`.
    - **Agreed on 2026-11-14:**
      - The ADR leaves out the person's own Zenbox hosting. The person ruled it not relevant to the record.
      - The site stays on Workers. Before it goes public, its domain is bought from Cloudflare's registrar, or its DNS moves to Cloudflare, because a Worker can use only a domain whose DNS Cloudflare manages.
      - The site's pages are plain HTML, CSS and JavaScript, with no framework and no build step, as the prototypes are.
    - ARCHITECTURE doesn't change in this ring. It describes the site after the site has run (`LEARNINGS.md`, 2026-11-07).
  - Done when (each asserted):
    - [x] `make diagrams` and `tests/test_adr_structure.py` pass with the ADR in place — 2026-11-15, after `629f2a5`: `make diagrams` printed `38/38 diagrams pass.`, 3 more than before the ADR, and `tests/test_adr_structure.py` printed `65 passed`.
    - [x] committed — `629f2a5`, "T11 — ADR-0052: the demo site is plain static files on a Cloudflare Worker behind Access, and live mode calls Cloud Run". ARCHITECTURE gets only the ADR's link in its further-reading list, because `tests/test_architecture_doc.py` asks for a link to every ADR. This tick is in the commit that follows.

- [x] **T12 — Close**
  - Tool: you for the tag · Claude Code writes the `LEARNINGS.md` entries and the retro; Codex reviews the wording.
  - Steps:
    - Run `make review-scan` before the tag, and commit its record in `dev/reviews/`.
    - `LEARNINGS.md` records:
      - what the research and the prototypes decided, and why;
      - what the step-event draft found missing;
      - what the reader test showed about the template;
      - the retro.
    ```bash
    # Create the annotated tag for this ring on the close commit
    git tag -a m10-ring8 -m "Ring 8: the demo site, designed"
    ```
  - Done when (each asserted):
    - [x] the review scan's record committed before the tag — `dev/reviews/2026-11-15-code.md`, in `724f0e2`. The scan ran on `f077bbc`, and the tag went on `724f0e2` after that commit.
    - [x] tagged `m10-ring8` (by you) — the annotated tag on `724f0e2`, pushed to GitHub on 2026-11-15, after [CI run 43707918282](https://github.com/lejsmont/deploydesk/actions/runs/43707918282) passed on that commit
    - [x] committed — `724f0e2`, "T12 — Close: the review scan before the tag, its record and 19 wording fixes". This tick is in the commit that follows.
  - Handoff: implementation stops after staging. A human creates the commit, then the annotated tag.

---

## Learnings (append as you go → copy durable ones to `LEARNINGS.md`)
- Carried: **done-when gates the mechanism, not the output shape** — here the storyboard test, the field test, the contrast test and the no-code test, each seen failing.
- Carried: **read what exists before agreeing a plan's numbers** (2026-11-08 retro). Hence T0.
- Carried: **describe a flow after its first real run.** Deep dives are written after the step they explain has run, and ARCHITECTURE waits for the site.
- Carried: **billable commands are human-run.** Here, only the reader test and the upload.
- Watch: **design sprawl.** The seven requirements are the fixed points. Anything else goes to a list for later, not into this ring.
- Watch: **a prototype that looks finished.** Prototypes are rewritten for the site, never moved into it.
- Watch: **3D that impresses but doesn't explain.** Rubric question 4 asks this of every reference site; ask it of every prototype too.
- Watch: **other people's material.** Links and our own words only; no screenshots in Git, no copied images or text.
- 2026-11-08: **Reference run 1 holds scored eval rows, not saved answers.** `make eval-live` wrote it, so its rows have no account records and no ticket request ids. T5, T7 and T9 plan to read saved answers from it, so each must choose a way round this. `inventory.md` § 8 lists the options, and the other findings for T3–T10.
- 2026-11-12: **T9 reads the scored eval rows as they are, and needs none of the three options in `inventory.md` § 8.** Every path comes from fields the rows hold. Two are worked out, each by a rule from the code. A ticket request is a handoff with the reason `gate` and a question that isn't blank. A replaced chunk is a search rank missing among the 8 chunks kept. `docs/running.md` test option 10 explains both. T7 still needs a way round: its sample run needs the account records a look-up returned, and the rows don't hold them.
- 2026-11-12: **T7's event script handles only the routes its prompt listed, and the prompt listed them from the storyboard's examples.** It missed one that a recorded question took: in run 1, `t0_current_refund_over_archived` made a repair call. The script stops on that row with a clear message, which is enough for prototypes that play one run. Ring 10 records the 5 questions again, with real step events. Lesson: before listing the routes a script must handle, read `trace.model_calls` for every question it may replay, in each run.
- 2026-11-13: **T7's prototypes took four fix rounds, and several times the checks passed while the drawing was wrong.** First, all three drew one grid three times. The prompt had said "take its look, not its layout rules", which read as "not its shape". Then, fitting names inside tilted boxes crowded out the arrows. Each time, the script measured only what it was asked to, and Claude Code found the fault in screenshots. The person then found one more that no check covered: the paper's dots hid the waiting arrows. Lesson: in a prompt for a drawing, name the shape it must keep. Review screenshots at each width before trusting the script's verdict.
- 2026-11-13: **T8's statement check found 6 claims on the sample page that went further than the code.** Examples: "always 8 chunks" where the search returns up to 8, and "exact words" where capitals are ignored and a final "s" is dropped. The guide's own "two searches" was wrong too: the code runs one search, then ranks the results two ways. All were fixed before the reader test. For Ring 10's ten pages: check each page's statements against the code before its reader test, and check the task's own wording too.
- 2026-__-__: …

## Carried to later rings

- **The question shortlist is confirmed at Ring 10's kickoff.** Ring 9 adds documents that may give better examples, and Ring 10 records the 5 recorded questions again on the grown corpus.
- **The step events:** Ring 10 adds the gaps T5 lists, parity first, with every answer unchanged.
- **The other ten deep dives,** nine for the boxes and one on the prompt loop: Ring 10 writes them to the template, each a webpage that is mostly pictures, with its review record and a reader test. Ring 10 also rewords the 4 sentences that T8's reader read twice, before the sample page goes on the site.
- **Ring 10's statement check tests each number on today's data, as well as in the code.** In T8, Codex and Claude Code checked "it finds the 32 chunks closest in meaning" against the code, and it held. But the policies have only 32 chunks, so the search finds all of them. Fable 5.2 found this while building the webpage.
- **Code changes that the deep dives find.** Writing a page about one step can show behaviour worth changing. Each finding goes on this list, and a later ring fixes it. Until then, the page describes the code as it is, or leaves the case out. Ring 10 adds what its ten pages find.
  - 2026-11-14, T8: when a search finds no chunks, the answer model still writes a draft. With ordinary replies, the check rejects each draft for missing evidence, and each retry repeats the same search. So up to 3 paid drafts, each perhaps with a repair call, are thrown away before DeployDesk declines. If a reply is still cut off after its repair call, DeployDesk hands off instead, saying the reply was too long. The fix: decline straight away, with "missing evidence". The sample page leaves this case out until then.
- **Live mode's states:** Ring 11 builds them from T6's wireframes.
- **The loop on the home page:** the ring that builds the home page rewrites the flat prototype, on plain paper, in the transit-map look that T7b chose (`flat-transit/`). It also updates `storyboard.toml` where that look differs: the stripe, the arrow not yet taken and the current arrow. The Overpass files give the middle dot "·" no width, and the prototype draws it in the computer's own font instead, which differs between computers. The site ships a font for the dot, so it looks the same everywhere. `dev/demo-design/prototypes/results.md` recommends building it in Every Layout's way: the boxes in HTML, the arrows on an SVG layer over them. That ring also decides how arrow tags show on a phone, where at most one fits beside its arrow: shorter tags, or the caption below the loop.
- **The site's keyboard check:** in T7b, Keycaps' buttons always had a shadow, the key's lip. So the prototypes' check passed them without showing that focus was visible, and only a look by hand found the focus ring. The site's check counts a box shadow as a focus ring only when focus changes the shadow. The prototypes' script stays as it is, because the transit map's buttons have no shadow.
- **A kept prompt edit, for the prompt loop's deep dive.** A pass of the prompt loop aims to keep one before Ring 10 writes that page; if none is kept, the page claims no improvement. Keeping a prompt edit changes DeployDesk's prompt files, which this ring leaves untouched.

## Close checklist
- [x] All tasks checked, or marked carried with a reason — T0 to T12 checked, with T7b; none carried
- [x] Exit criteria met, each with its evidence beside it — in the order of the exit criteria. All are met except half of the last one: the code under `src/` and `prompt_loop/` changed. The box for that, below, says how, and that you kept the change.
  - The research note: T1's boxes, committed in `525713a` and `0fa6bbe`. It scores 12 sites on the six questions, and its test checks each site's link and date seen. Each site's section has one "Borrow" line and one "Avoid" line, counted on 2026-11-15. The screenshots test shows that Git ignores the screenshots folder and tracks no file in it.
  - The brief: you approved it on 2026-11-11. T2's box, committed in `d9ab85b`.
  - The visual direction: you chose Drawn and warm from 3, and the brief gives the reasons. T3's box, committed in `617408b`.
  - The design tokens: `tokens.css` holds the colours, the fonts, `--ratio` with the scale from `--s-5` to `--s5`, and `--measure`. The contrast test failed on a planted pair at 2.657:1. T3's boxes, committed in `6201ded`.
  - The storyboard: the test failed with the arrow `check-plan` removed. T4's boxes, committed in `54cbc09` and `4ba412b`.
  - The step-event draft: the test failed on a planted misspelled field, and the draft lists 10 gaps. T5's boxes, committed in `65edce2` and `5050ddb`.
  - The wireframes: 7, one for each page type in the brief's site map. The layout check passed at 320, 768 and 1440 pixels, and the media-query test failed on a planted query. T6's boxes, committed in `8517526`.
  - The prototypes: `results.md` records each one's download size, frame rate, reduced-motion version and keyboard use, and you chose flat. T7's boxes, committed in `7f71601` and `3abb6f5`.
  - The sample deep dive: `claude-haiku-5-5` answered all 5 questions correctly, and the no-code test failed on a planted file name. You accepted the webpage by eye on 2026-11-14. T8's boxes, committed in `b6f8a16` and `7f7cf76`.
  - The question shortlist: 5 recorded and 10 live questions, read from reference run 1 by `make demo-question-paths`. T9's boxes, committed in `86bba92` and `6863a89`.
  - The hosting check: you ran `make demo-upload DIR=dev/demo-design/hosting-check CONFIRM=1`, then `make demo-hosting-check`, which printed `Checks failed: 0.` T10's boxes, committed in `b6b8781`, with the output in `dev/reviews/2026-11-14-hosting-check.md`.
  - ADR-0052: T11's boxes, committed in `629f2a5`.
  - `make check`, and the code under `src/` and `prompt_loop/`: see the boxes below.
- [x] `make review-scan` run before the tag, and its record committed in `dev/reviews/` — the scan ran on 2026-11-15, on `f077bbc`. `dev/reviews/2026-11-15-code.md` records it, in `724f0e2`, the tagged commit.
- [x] `make check` green locally — command and result beside this box — and in CI — run URL beside this box — `make check` exit 0 on 2026-11-15, at `724f0e2`, with this file's ticks as the only change: coverage 99.31%, diagrams 38/38. CI: [run 43707918282](https://github.com/lejsmont/deploydesk/actions/runs/43707918282) on `724f0e2`, the tagged commit, passed.
- [x] Nothing under `src/` or `prompt_loop/` changed since `m9-ring7` — not met as written, and you kept the change on 2026-11-15. `git diff --stat m9-ring7 -- src prompt_loop` lists 5 files:
  - 4 test files in `prompt_loop/tests/`, from `0f3c431`. That is the last ring's close commit, made after its tag.
  - `src/deploydesk/offline/review_sheet.py`, from `7f71601` in T7. It made one function public, so that the sample-run script could rebuild a look-up record the same way.

  `dev/reviews/2026-11-15-code.md` says why each one stays.
- [x] ADR-0052 committed and linked from `docs/adr/README.md` — committed in `629f2a5`, with its row in that file's list of ADRs
- [x] Durable lessons in `LEARNINGS.md` — three 2026-11-15 entries, in `724f0e2`: "What the research and the prototypes decided", "What the step-event draft found missing" and "What the reader test showed about the deep-dive template"
- [x] Process retro: classify this ring's reviewer misses, false positives and implementer misses; apply the cheapest durable prevention for each recurring one; prune any dead check — the 2026-11-15 entry in `LEARNINGS.md`, "Process retro for this ring", in `724f0e2`
- [x] Tagged `m10-ring8` — the annotated tag on `724f0e2`
