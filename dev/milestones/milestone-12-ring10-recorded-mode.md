# Milestone 12 — Ring 10: The demo site in recorded mode, on its own domain

**Ring / deliverable:** Ring 10 — the demo site's recorded mode, built to the design the person
approved, and served from a domain of its own.

The demo site shows a stranger how DeployDesk answers a billing question. In **recorded mode**, a
visitor picks one of 5 questions, and the page replays a run that DeployDesk already made. The
page calls no language model and makes no search, so it costs nothing and works for every
visitor. Live mode, where DeployDesk answers while the visitor watches, comes in a later ring.

This ring produces:
- **the domain.** The person buys it at the start, from Cloudflare's registrar. It is attached to
  `deploydesk-demo`, the Cloudflare Worker that sends the site's files. Every later upload lands
  on it;
- **step events.** DeployDesk reports each step as it happens: a step started, a step finished,
  an arrow taken. Recorded mode replays these events, and live mode will receive them later;
- **the fix for an empty search.** When a search finds no chunks, DeployDesk declines straight
  away, instead of paying for drafts that its check rejects;
- **the recordings.** Each is one real run of one question, saved once from a clean, committed
  tree, with the events it sent;
- **`make demo-data`,** one command that writes the site's data files: the policy documents and
  their chunks, the account records, the shown questions' answer keys, and the recordings;
- **the site:**
  - the home page, with the animated loop and its step panel;
  - the corpus and fixtures pages, where a visitor checks an answer against its sources;
  - ten deep dives for the loop's steps: nine new ones, and the sample page from the design work;
  - the prompt loop's deep dive;
  - the page "How DeployDesk is tested";
  - a limits-and-cost page, as an extra that is built last and cut first;
- **browser tests** that run in `make check`, with no paid call;
- **the fixes that the pages found,** F1 to F13, before readers try the site;
- **a review of the site's pages,** after which the login in front of the site comes off;
- **ADRs:** ADR-0055 on the step events, ADR-0056 on the empty search, ADR-0057 on searching once,
  one for each fix that needs one, and one on the domain.

What this ring leaves alone:
- DeployDesk's prompt files, apart from F1's change to `answer_repair.txt` and the line that F12 adds
  to each of the other three. (Corrected at the close, on 2026-12-12: this named F1 only);
- the policy documents, the account records and the summary lines;
- the frozen 53 eval questions in `golden_53.jsonl`, and every search setting;
- live mode: its gateway, its access codes and its page.

**What this ring is trying to find out.**

> Can DeployDesk report each step as it happens without changing a single answer? Can a stranger
> follow one recorded question through every step in 90 seconds, and check its answer against the
> sources? And does every statement on a page hold against the code and today's data, before
> anyone outside can open the page?

T2 and T3 check the first question, and each page's statement check and T18 the third. T17 was to
check the second. Since 2026-12-12 it no longer does, so the second question stays open.

**Why, from evidence rather than intuition.**
- **DeployDesk can't say which step it is on.**
  - `answer_with_trace` in `src/deploydesk/answer.py` returns one answer with one trace, after the
    last step. It takes no argument that could report a step while the question runs.
  - `POST /query` in `src/deploydesk/app.py` returns the answer in one reply.
  - `dev/demo-design/step-events.md` maps each value the animation shows to a field of a saved
    answer. It lists 10 gaps: values that no saved field holds in full. Among them: when each
    step starts and finishes, each draft's and repair's tokens, the steps' order, and which check
    sent the loop round again.
  - The design work's sample run rebuilt its events afterwards, with
    `dev/demo-design/tools/to_events.py`. It spaced them 250 milliseconds apart, because no step
    has a time.
- **The loop's code has 9 steps, and the picture has 11.**
  - The graph in `answer.py` adds 9 nodes: `gate`, `plan`, `act_retrieve`, `act_tool`, `observe`,
    `generate`, `validate`, `review` and `abstain`.
  - `dev/demo-design/storyboard.toml` lists 11 steps and 15 arrows, taken from the README's
    diagram, and 9 more paths that the diagram leaves out.
  - So an event can't simply name a node. Each event names a storyboard step or arrow, and code
    must map one to the other.
- **No recording exists on today's data.**
  - The question shortlist, `dev/demo-design/questions.md`, reads its paths from reference run 1.
    That run searched 12 policy documents, with the prompt files from before `change-0003`.
  - DeployDesk now has 30 policy documents in 79 chunks, and `change-0003` in `answer_draft.txt`.
  - Reference run 1 holds scored eval rows. A scored eval row has no account records and no
    ticket request ids (`step-events.md`, "Saved answers and scored eval rows").
  - The rank check's report, `evals/reports/2026-11-19-corpus-growth-ranks.md`, lists the new
    chunks that entered each question's answer window. It covers all 15 shortlisted questions.
- **A run on the Mac and a run in the Docker image can read different chunks.**
  - `dev/reviews/2026-11-20-index-parity.md` records it. The bge-small search model's numbers
    differ slightly between macOS and Linux.
  - For 3 of the frozen 53 eval questions, the 8 chunks the answer model reads differ, in their
    order or in one chunk: `ans_refund_upgrade_window`, `ans_upgrade_plan` and
    `adv_change_plan`. None of the 15 shortlisted questions is one of the 3.
  - Live mode will call a gateway on Cloud Run (ADR-0052). There DeployDesk's image turns the
    question into numbers. But Cloud Run's Cloud SQL database holds the chunks' numbers, which the
    Mac computed (the parity record, "What follows").
  - The parity check compared the Mac with the image's own index. It compared neither with that
    mix.
- **An empty search costs up to 3 drafts before a decline.**
  - `_validator_deficiency` in `answer.py` reports missing evidence when a search returned no
    chunks. But it runs after the answer model has written a draft.
  - `_validate_node` then sends the loop back to planning while look-ups, searches and draft
    calls remain. Milestone 10's "Carried to later rings" records the finding, from 2026-11-14.
  - The sample deep dive leaves this case out until the fix has run.
  - No question's wording empties the search on today's index. A search of the 79 chunks at the
    default size returns 8, and a question that stops at the first step never searches. A search
    returns none only from an index with no chunks, or when the command line's `--k` asks for 0
    or fewer (`dev/demo-site/inventory.md`, section 5).
- **The sample deep dive describes 12 documents.**
  - Its rankings come from reference run 1. `make demo-rankings` stops when it can't reproduce
    that run's order, and the new policies can stop it.
  - Its reader read 4 sentences twice (milestone 10, T8). They are still as written.
- **The design brief disagrees with two later decisions.**
  - `dev/demo-design/brief.md` says the site tells no failure or tradeoff stories. On 2026-11-15
    the person decided that one failure the evals caught, and one tradeoff, go on "How DeployDesk
    is tested".
  - The brief says the history file holds no kept prompt edit. It now holds `change-0003`, which
    the person kept on 2026-11-15, against its retest's verdict.
- **The login in front of the site covers a domain too.**
  - Cloudflare Access is set for all the account's Workers (ADR-0052). Cloudflare's guide to
    Access for Workers says this protects every address of a Worker, its Custom Domains included.
  - So attaching the domain opens nothing. The site opens only when the person takes Access off.
  - `dev/demo-design/hosting/wrangler.json` names the Worker and sets `workers_dev` to true. It
    names no domain yet, and its files come from the check folder, not from a site.
  - Cloudflare's guide to Custom Domains says the domain must be an active zone on Cloudflare. A
    Worker on `example.com` doesn't answer for `www.example.com`.
- **A browser already runs in CI.**
  - The CI workflow installs Node 22 and Puppeteer's Chrome for `make diagrams`, from
    `dev/skills/mermaid-c4/package-lock.json`.
  - `dev/demo-design/layout-check.mjs` and the prototypes' measuring script use the same
    Puppeteer. Neither runs in `make check`.
- **Checks can't see how a page looks, or what a number comes to today.**
  - In the design work, the layout check passed wireframes whose spacing was wrong. A button's
    shadow passed the keyboard check without showing that focus was visible (`LEARNINGS.md`,
    2026-11-15, "Process retro for this ring").
  - "The 32 chunks closest in meaning" held in the code and misled on the data: the corpus then
    had only 32 chunks.

**Exit criteria:**
- **The domain serves the site.** It loads over HTTPS, plain HTTP redirects to HTTPS, and no file
  sends `X-Robots-Tag: noindex`. The hosting check passes against the domain. (Changed on 2026-12-12:
  every file had to send it until then. See decision 2.)
- **DeployDesk sends step events, and no answer changed.** With a listener and without one,
  every answer and trace in the comparison is the same. Every rendered prompt matches its
  recorded bytes. Each of the 10 values that the step-event draft lists has a field on an event.
- **An empty search declines at once.** No model call follows it. A test sees the old behaviour
  fail and the new one pass. No frozen 53 eval question changed its result in the stand-in eval.
- **The recordings exist, each from a clean, committed tree.** Each names its commit, prompt
  version, data version, answer model, date and the machine that made it. Together the 5 recorded
  questions show every path in the shortlist's coverage rule.
- **`make demo-data` is current.** A test fails when a data file is stale. It also fails when a
  recording's data version differs from the data version of the corpus the site shows.
- **The site holds every page this ring names,** in the chosen look, built from *Every Layout*'s
  patterns. *Every Layout* is a book of CSS layout patterns that fit any screen width without
  rules for particular widths.
- **Every deep dive is checked three ways:**
  - a statement check against the code and today's data, recorded under `dev/reviews/`;
  - a reader test, where a smaller model answers questions from the page alone;
  - the person's look at the page, at 320 and 1440 px, in light and dark mode.
- **Removed on 2026-12-12: the two readers.** Two criteria said that a person who had never seen
  DeployDesk can use the site, and that a person who doesn't write code understands three deep
  dives. You don't expect to find two readers, so you read the whole site instead (T17). This ring
  doesn't show whether a stranger can use the site.
- **The browser tests pass in `make check`:** keyboard paths, reduced motion, a layout that
  doesn't jump, accessibility checks, and the home page's limit of 150 kB with Brotli.
- **The site's pages passed their review before the login came off.** After it, the domain
  serves recorded mode without a login, and the hosting check confirms it.
- **Nothing on the site claims more than was measured.** Every figure names its date, its answer
  model, its prompt version and its data version. No page says the prompt loop improved
  DeployDesk beyond what the kept prompt edit's retest measured.
- ADR-0055, ADR-0056, ADR-0057, the fixes' ADRs and the domain's ADR are committed.
  `golden_53.jsonl` is unchanged, and DeployDesk's prompt files changed only in F1 and F12. `make
  check` is green locally and in CI on the tagged commit. (Corrected at the close, on 2026-12-12: this
  named F1 only.)

**Twenty decisions I pre-made (override at kickoff — you arbitrate):**

1. **The domain comes first.** You buy it from Cloudflare's registrar and attach it in T1. Its
   DNS is then on Cloudflare from the start, which a Worker needs. Why first: every later upload
   lands where a visitor will find it, so each page is looked at on its real address.

2. **The login comes off once, after the review in T18.**
   - Until then, Cloudflare Access lets in only the email addresses you list, as today.
   - After T18 anyone with the address can open the site.
   - Search engines may index the site, so T19 takes `X-Robots-Tag: noindex` off every file. **Changed
     by you on 2026-12-12:** until then, this ring was to keep the header on.
   - The Worker's `workers.dev` address is switched off in the same step. Why: with Access off
     it would serve a second copy of the site.

3. **After the login comes off, an upload is a publication.**
   - `make demo-upload` uploads only from a clean, committed tree, and prints the commit.
   - It refuses a site folder whose data files are stale.
   - You look at a changed page with `make demo-serve`, on your own computer, before it goes up.

4. **The site lives in `site/`, at the top of the repository.** The folder in the repository is
   the folder that goes up, as ADR-0052 decided. `dev/demo-design/` stays as the record of the
   design. No prototype file moves into `site/`: each part is rewritten.

5. **A listener receives the events.** The loop's code calls it at each step. With no listener,
   DeployDesk does what it does today. Why: the answer must not depend on who is watching, and a
   request without a listener must cost nothing more.

6. **An event names a storyboard step or arrow, never a graph node.** One table in the code maps
   each node and each route to its step or arrow id in `storyboard.toml`. A test fails when an
   id in one is missing from the other.

7. **Parity first.** T2 and T3 change no answer, no trace value and no rendered prompt.
   `AnswerTrace` gains no required field, so every saved answer still reads. The 10 missing
   values travel on the events.

8. **The empty-search fix is a change of its own, after the events.** T4 changes when DeployDesk
   declines, so it isn't part of the events' comparison. If the stand-in eval shows a frozen 53
   eval question changing its result, the work stops and the finding goes to you.

9. **Recordings are made inside the Docker image.** Live mode will search there, so a recorded
   run and a live run of one question can show the same chunks. The other choice is the Mac,
   where `make eval-live` runs.

10. **The first finished run of a question is its recording.**
    - A run is made again only when it didn't finish, and the record says so.
    - If a recorded question no longer shows its path, another question from the shortlist
      replaces it, and the record says why.
    - Why: a recording chosen from several runs would show DeployDesk at its best, not as it is.

11. **A recording is saved once, and nobody edits it.** It goes to `site/data/recordings/`, one
    file per question. `make demo-data` writes the other data files and checks each recording
    against them.

12. **A recording holds only what the site may show.** It carries no API key, no path from the
    machine that made it, and no prompt text. A test plants each and sees the check fail.

13. **Cost is shown from tokens and a dated price.** An event carries each model call's input
    and output tokens. The recording's header carries the prices you typed for that run, with
    the date. The page multiplies them, and says which date the price is from.

14. **Some recordings exist only for a deep dive's example.** The 5 recorded questions can't
    show a decline, a failed look-up or answer review. A page-only recording is made with the
    same command and the same header. The question picker never offers it. On 2026-11-26 the
    person added the recording with answer review on to the picker, as its sixth scenario.

15. **The loop is boxes in HTML with arrows on an SVG layer over them,** as
    `dev/demo-design/prototypes/results.md` recommends. `storyboard.toml` changes where the
    transit-map look differs from it: the stripe, the arrow not yet taken and the current arrow.
    The site ships a font for the middle dot.

16. **Deep dives are written in batches of three, and you accept each batch.** Each page's
    worked example comes from a recording, so the recordings come before the pages. A page is
    written after the code it describes has run: the Decline page after T4.

17. **The browser tests use the Puppeteer that CI already installs.** A new command,
    `make demo-site-check`, runs them, and `make check` runs that command. The accessibility
    checks use axe-core, pinned to an exact version.

18. **Pages put data into the page as text, never as markup.** One account record holds a prompt
    injection on purpose, and the corpus holds a note that quotes one. `_headers` also sends a
    content security policy that allows files from the site only. `docs/threat-model.md` gains a
    section on the open site.

19. **The limits-and-cost page is an extra.** T16 builds it last. If it is cut, it moves to
    "Carried to later rings" with its reason, and no exit criterion fails.

20. **ARCHITECTURE describes the site after it has run** (`LEARNINGS.md`, 2026-11-07). It
    changes in T2 and T3, where modules and a public function change, and in T19 for the site.

**Agreed before the kickoff, on 2026-11-22:**
- recorded mode is served from a domain that the person buys, at the start of this ring;
- the domain comes from Cloudflare's registrar;
- after the review of the site's pages, anyone with the address can open the site, and search
  engines are still asked not to index it.

**Agreed at kickoff, 2026-11-22:** the person accepted the twenty decisions above and every
suggested value below, with these values and changes:
- **the domain:** `deploydesk.dev`, bought from Cloudflare's registrar on 2026-11-22. `www.`
  redirects to it;
- **the page-only recordings:**
  - answer review on: `ans_proration_calendar`. If it declines, it is also the Decline page's
    example. If no run declines, the person chooses another example;
  - a failed look-up: "What plan is customer cus_unknown on?". The look-up runs because the
    question names a customer id and asks about the account, and it finds no such customer;
  - a page-only recording whose first run doesn't take its path may be made again. The record
    keeps every run and says why. Decision 10 still holds for the 5 recorded questions;
- **ADR-0056's worked example:** an ordinary policy question that reaches search, asked of an
  index that exists but holds no chunks. An index that was never created raises an error instead.
  The same question shows the run before the fix and after it (`dev/demo-site/inventory.md`,
  section 5);
- **the ticket request in a recording:** saved in a local PostgreSQL database on the Compose
  network. The host creates its ticket request tables with `make migrate-governance`, and the
  recording container uses the same database;
- **"How DeployDesk is tested":**
  - the failure is the retest that caught `change-0002` breaking a held-out question. A held-out
    question is one the proposer model never saw, which a retest checks;
  - the tradeoff is answer review, which failed a rule agreed before its paid runs, and is off by
    default;
  - the person confirmed that the decision to tell them dates from 2026-11-15;
- **screenshot comparisons:** optional. A task that makes them makes and compares them inside one
  Linux image;
- **the two readers in T17:** to be decided before T17. Decided on 2026-12-12: there are none, and
  you read the whole site instead.

**Numbers and choices to agree at kickoff, not to be discovered mid-ring:**
- **The domain's name,** and whether `www.` also answers. Suggested: one name without `www.`,
  and a redirect from `www.` to it.
- **Whether the name is committed.** Attaching a domain needs its name in `wrangler.json`.
  Suggested: commit it, because the site is meant to be found there. The account id and the
  tokens stay in `.env`.
- **The 5 recorded questions.** Suggested: the shortlist's 5, unless T0's reading of the rank
  check's report shows a better example among the new policies.
- **The page-only recordings.** Suggested: one that declines, one whose look-up fails, and one
  with answer review on. T0 says which question can show each on today's data.
- **Where recordings are made.** Suggested: inside the Docker image (decision 9).
- **The comparison for parity.** Suggested: the stand-in eval of the frozen 53 eval questions,
  run before T2 and after T3, with every row equal apart from its run time.
- **The failure the evals caught, and the tradeoff,** for "How DeployDesk is tested". The
  candidates:
  - the retest that caught `change-0002` breaking a held-out question;
  - the 4 answer keys that a person corrected;
  - answer review, which failed a rule agreed before its paid runs, and ships switched off.
- **How arrow tags show on a phone,** where at most one fits beside its arrow. Suggested: the
  caption below the loop.
- **The player's controls.** Suggested: the brief's Continue and progress bar, plus play, pause
  and a choice of speed.
- **What the home page shows for live mode,** which doesn't exist yet. Suggested: nothing, until
  live mode is built.
- **What the site shows where the brief asks for a link to the repository,** which is private.
  Suggested: no link in this ring.
- **Where a figure's link leads.** The dated reports are in the private repository. Suggested:
  each figure names its report's date and file, and links to its table on "How DeployDesk is
  tested".
- **Screenshot comparisons.** Fonts draw differently on macOS and Linux. Suggested: make and
  compare the pictures inside one Linux image, or leave them out and keep your look at each page.
- **The reader tests' questions:** 5 for each deep dive, with at least one "why" question and
  one about what can go wrong.
- **Who the two readers in T17 are.**
- **The size of a batch of deep dives.** Suggested: three pages.

> Read `AGENTS.md`, `LEARNINGS.md`, `dev/demo-design/brief.md`, `dev/demo-design/step-events.md`,
> `dev/demo-design/questions.md`, `dev/demo-design/prototypes/results.md`, ADR-0052, ADR-0053,
> `dev/skills/write-for-readers.md`, `dev/skills/write-adr.md`, `dev/skills/write-tests.md`,
> `dev/skills/pre-publication-review.md`, and this file before starting any task, whether you are
> Claude Code or Codex. One task = one coherent unit. **T0 first.** **T1 any time after T0.**
> **T2 before T3, and T3 before T4.** **T4 before T5,** so every recording shows the loop as it
> then is. **T5 before T6.** **T7 after T6, and before any page.** **T8 and T9 after T7.**
> **T10 before T11.** **T11 to T13 in order, each after you accept the one before.** **T14 and
> T15 after T9.** **T15a after T15, and before T16.** **T16 last of the pages.** **T17 after T15.**
> **T18 doesn't wait for T17.** **T19 before T20. T20 last.** A task that adds a command adds its `docs/running.md` entry and its
> `.env.example` lines in the same change, as `AGENTS.md` requires.

---

## Tasks

### Groundwork

- [x] **T0 — List what this ring touches, and make the before-run**
  - Tool: Claude Code reads and writes; Codex reviews the wording · you run the stand-in eval.
  - Why: the last three rings' retros. Read what exists before agreeing a plan's numbers, and
    test each number on today's data. The parity comparison also needs a run made before any
    code changes.
  - Locked:
    - `dev/demo-site/inventory.md` lists, each fact with the file it came from:
      - each fact in "Why, from evidence" above, confirmed or corrected at the starting commit;
      - each graph node and each route in `answer.py`, beside the storyboard step or arrow it
        becomes;
      - for each of the 10 missing values, the line of code that computes it today;
      - every test that reads `dev/demo-design/`, and whether it should also read `site/`;
      - how a search can return no chunks on today's 79, and which question makes it happen;
      - for each of the 15 shortlisted questions, the new chunks in its answer window, from the
        rank check's report;
      - which question can show a decline, a failed look-up, and answer review, for the
        page-only recordings;
      - where a recorded request for a change saves its ticket request, and what the recording
        command needs for it;
      - every sentence in `brief.md` that a later decision changed.
    - The before-run: you run the stand-in eval from a clean tree at the starting commit.

      ```bash
      # Score the frozen 53 eval questions with the stand-in answer model and the offline fallback.
      # Search with the bge-small search model, and save a report and a results file.
      # The empty REVIEWER_MODEL keeps answer review off, so no paid model is called even if the shell sets it.
      REVIEWER_MODEL= EMBEDDINGS=local VECTOR_STORE=chroma python3 -m src.eval --report
      ```

    - The inventory names the report and its results file, with the results file's SHA-256.
  - Done when (each asserted):
    - [x] each fact in "Why, from evidence" confirmed with its file, or corrected in this guide —
      `dev/demo-site/inventory.md` § 1: 30 facts, 27 confirmed, 3 corrected in `f26c63d`
    - [x] the before-run's report committed, and its results file's SHA-256 in the inventory —
      `evals/reports/2026-11-22T150915.266743Z.md`, run at `f26c63d` with a clean tree; the
      SHA-256 is in § 11
    - [x] committed — `071ca50`, "T0 — What the demo site's recorded mode touches". This tick is in
      the commit that follows.

- [x] **T1 — The domain**
  - Tool: you buy the domain and work in Cloudflare's dashboard · Codex changes the Worker's
    config, the hosting check and their tests; Claude Code reviews and writes the
    `docs/running.md` steps.
  - Why: decisions 1 and 2. The site must be reachable in a browser at its own address.
  - Locked:
    - You buy the domain from Cloudflare's registrar. If the registrar doesn't sell the ending
      you want, you buy it elsewhere and move its DNS to Cloudflare. The record says which.
    - `wrangler.json` attaches the domain to `deploydesk-demo` as a Custom Domain.
    - Cloudflare Access stays on. You confirm in the dashboard that it covers the domain: a
      request without a login must reach the Access login page.
    - `make demo-hosting-check` reads the site's address from `.env`. It checks the domain as it
      checked the preview: the HTTPS redirect, the Access login, and each file's status, type,
      caching and `X-Robots-Tag` headers.
    - If `www.` should answer, a redirect rule sends it to the bare name, and the check reads
      the redirect.
    - The steps for Cloudflare's dashboard are written after you have done them, not from
      Cloudflare's docs. The design work found the docs and the dashboard disagreeing.
    - The yearly price and the renewal date go in `dev/reviews/<date>-domain.md`. No account id,
      token or email address goes there.
  - Done when (each asserted):
    - [x] the check folder loads from the domain over HTTPS, after the Access login — the person,
      on 2026-11-22: `https://deploydesk.dev` showed the Access login, and after the one-time
      code the page loaded. `dev/reviews/2026-11-22-domain.md` records it
    - [x] `make demo-hosting-check` exits 0 against the domain, with its output in
      `dev/reviews/<date>-domain.md` — `Checks failed: 0.` on 2026-11-22, with both `www`
      redirects; the output is in `dev/reviews/2026-11-22-domain.md`
    - [x] a test plants a config with no domain, and the upload command refuses it —
      `test_upload_invalid_custom_domain_refuses_before_wrangler` in `tests/test_demo_upload.py`,
      cases `missing-routes`, `empty-routes` and `no-custom-domain`, with and without
      `CONFIRM=1`. `make check` exit 0 on 2026-11-22, before the commit: 99.34% coverage, 46/46
      diagrams
    - [x] the `docs/running.md` steps and the `.env.example` lines are in the same change — test
      option 14, written from the person's run, and `DEMO_SITE_URL` in `.env.example`
    - [x] committed — `cb8145e`, "T1 — The demo site on its own domain". This tick is in the commit
      that follows.

### The step events

- [x] **T2 — DeployDesk sends the three events, in order, with times**
  - Tool: Codex builds; Claude Code reviews.
  - Why: decisions 5, 6 and 7. The order of the steps and their times are the two values that a
    recording can't rebuild truthfully, and live mode can't wait for.
  - Locked:
    - `answer_with_trace` accepts an optional listener. The loop calls it with one event when a
      step starts, when a step finishes, and when the loop takes an arrow.
    - Each event carries the question's id, its place in the run, and its time in milliseconds
      after DeployDesk received the question.
    - A model in `src/deploydesk/schema.py` describes each event. A test matches its fields to
      `dev/demo-design/step-events.toml`, and its step and arrow ids to `storyboard.toml`.
    - The 9 left-out paths in `storyboard.toml` each have an event that shows them: an arrow of
      their own, or a loop on one step, as the storyboard says.
    - A listener that raises an error doesn't change the answer. The error is logged, and the
      question goes on.
    - With no listener, no event is built.
    - `step-events.toml` and `step-events.md` change where the built format differs from the
      draft, in the same change.
    - ARCHITECTURE changes for the new module and for `answer_with_trace`'s new argument.
  - Done when (each asserted):
    - [x] for each of the storyboard's 3 worked examples, the events name its arrows in the
      storyboard's order, with the stand-in answer model —
      `test_storyboard_examples_take_arrows_in_order` in `tests/test_step_events.py`
    - [x] a test fails when a node or a route has no step or arrow id, seen on a planted node —
      `test_mapping_check_rejects_a_planted_node` and `test_mapping_check_rejects_a_planted_route`
    - [x] the same question answered with and without a listener gives an equal answer and trace,
      for every question in the stand-in eval's set — `test_listener_preserves_answer_and_trace`,
      once for each of the 53 questions in `golden_53.jsonl`
    - [x] a listener that raises leaves the answer unchanged, and the log line names the error —
      `test_listener_error_preserves_run_and_later_events`, reading `error_type` and `sequence`
      from the log record
    - [x] `make check` green, with every prompt snapshot unchanged — exit 0 on 2026-11-23, before
      the commit: 99.34% coverage, 47/47 diagrams; `tests/test_prompt_snapshots.py` passed, and no
      file under `src/deploydesk/prompts/` changed
    - [x] committed — `c13f31c`, "T2 — DeployDesk sends step events". This tick is in the commit
      that follows.

- [x] **T3 — The other 8 values travel on the events**
  - Tool: Codex builds; Claude Code reviews · you run the stand-in eval.
  - Why: `step-events.md` lists 10 values with no saved field. T2 adds two. The step panel and
    the deep dives need the rest.
  - Locked:
    - Each value goes on the event that the draft names for it:
      - `step-cost`: each model call's input and output tokens, on its step's finished event;
      - `loop-again-rule`: which check failed, on the check's finished event and on the arrow
        back to planning;
      - `two-rankings`: each chunk's place by meaning and by rare matching words, beside its
        merged place;
      - `rejected-drafts`: each draft the check reads, with the check's verdict;
      - `repair-reason`: why a reply needed its repair;
      - `review-on`: whether answer review was switched on;
      - `look-up-record`: the record the look-up itself returned;
      - `ticket-request-content`: the ticket request's action and details.
    - `src/deploydesk/retrieve.py` returns the same chunks in the same order. It may hand the
      two rankings to the caller; no weight and no setting changes.
    - No value is read again from a file after the answer. `resolve_tool_evidence` stays for the
      saved answer, and the event takes the record from the look-up.
    - The after-run: you run the stand-in eval as in T0, from a clean tree after this task.
  - Done when (each asserted):
    - [x] each of the 8 values has a test that reads it from an event, on a question that
      produces it — in `tests/test_step_events.py`:
      - `step-cost`: `test_finished_steps_count_each_model_calls_tokens_in_order`;
      - `ticket-request-content`: `test_ticket_events_use_the_request_returned_by_the_store`;
      - `look-up-record`: `test_account_events_use_the_record_returned_by_the_tool`;
      - `two-rankings`: `test_default_search_event_has_the_full_ranked_pool_from_one_query`;
      - `rejected-drafts` and `loop-again-rule`:
        `test_check_rejection_names_the_failed_rule_on_its_way_back_to_plan`;
      - `repair-reason`: `test_check_repair_arrow_is_inside_one_check`, once for each of the 4
        reasons;
      - `review-on`: `test_review_event_reports_the_review_steps_own_enablement`
    - [x] a test fails when `step-events.toml` still marks a field as a gap, or names a field
      that no event has — in `tests/test_demo_design.py`,
      `test_step_event_design_matches_records_and_storyboard` checks the committed file.
      `test_step_event_check_rejects_planted_gaps_and_unknown_sent_fields` shows that check
      failing on a planted `gaps` key on each kind of entry, and on two `sent` paths that their
      own event lacks
    - [x] the after-run's rows equal the before-run's, apart from each row's run time: the
      command that compares them, and its output, in the evidence — the after-run on `bdae161`,
      with a clean tree: `evals/reports/2026-11-23T155302.897149Z.md`. All 106 rows equal the
      before-run's apart from `latency_ms`. The command and its output are in
      `dev/demo-site/inventory.md`, "T3's after-run"
    - [x] `make check` green, with every prompt snapshot unchanged, and
      `git diff <starting commit> -- src/deploydesk/prompts` printing nothing — exit 0 on
      2026-11-23, on the whole change with its wording, before the commit: 99.37% coverage,
      47/47 diagrams;
      `tests/test_prompt_snapshots.py` passed, and `git diff f26c63d -- src/deploydesk/prompts`
      printed nothing
    - [x] committed — `bdae161`, "T3 — The step events carry the 8 values the format lacked".
      This tick is in the commit that follows.

- [x] **T4 — An empty search declines at once**
  - Tool: Codex changes the code and its tests; Claude Code reviews and writes ADR-0056 · you
    run the stand-in eval.
  - Why: decision 8, and the finding of 2026-11-14. Up to 3 paid drafts are thrown away before
    a decline that the search already made certain.
  - Locked:
    - When a search returns no chunks, DeployDesk declines with "missing evidence". No draft, no
      repair and no answer review follows.
    - The decline's events show the path: Search the policies, then Decline.
    - A reply that is cut off no longer reaches this case, because no reply is asked for.
    - The README's diagram and its list of left-out paths change if the path is new to them.
      `storyboard.toml` follows, and its test passes.
    - ADR-0056 records the choice, within 450 words in its Decision. Its worked example is an
      ordinary policy question, asked of an index that exists but holds no chunks, as agreed at
      kickoff. The same question shows the run before the fix and after it.
    - ARCHITECTURE changes where it describes the check and the decline.
    - You run the stand-in eval again. If any frozen 53 eval question changes its result, the
      work stops and the output goes to you.
  - Done when (each asserted):
    - [x] a test with a search that returns nothing sees a decline and counts no model call. On
      the code before the fix, the same test fails —
      `test_empty_chroma_declines_renewal_refund_without_a_model_call` in `tests/test_answer.py`
      asks `ans_renewal_refund` of an empty Chroma index. On `8bf18b0`, in a separate worktree,
      it failed with `assert 3 == 0`: 3 draft calls. With the fix, it passes
    - [x] the stand-in eval's results equal T3's after-run for every question: the comparison's
      output in the evidence — the after-run on `0c2c9af`, with a clean tree:
      `evals/reports/2026-11-23T194804.259441Z.md`. All 106 rows equal T3's after-run apart from
      `latency_ms`. The command and its output are in `dev/demo-site/inventory.md`, "T4's
      after-run"
    - [x] `make diagrams` and `tests/test_adr_structure.py` pass with ADR-0056 in place — on
      2026-11-23, before the commit: `make diagrams` 47/47, and ADR-0056's 3 diagrams passed the
      same check run on that file, since `make diagrams` reads only tracked files.
      `tests/test_adr_structure.py` passed within `make check`
    - [x] `make check` green — exit 0 on 2026-11-23, on the whole change, before the commit:
      99.37% coverage, 47/47 diagrams
    - [x] committed — `0c2c9af`, "T4 — An empty search declines at once". This tick is in the
      commit that follows.

### Recordings and data

- [x] **T5 — The recording command, and the recordings**
  - Tool: Codex writes the command and its tests; Claude Code reviews · you make each recording.
  - Why: decisions 9 to 14. The site shows real runs, and no run exists on today's data.
  - Locked:
    - `make demo-record QUESTION=<id>` prints what it will do, and its cost estimate. It answers
      the question only with `CONFIRM=1`.
    - It stops unless the tree is clean and committed, and unless the search index was loaded
      from today's files. So every recording has a data version.
    - It runs where decision 9 says. The header names the machine: the image's id, or the Mac.
    - A recording holds, in order:
      - its header: the commit, the prompt version, the data version, the answer model, whether
        answer review was on, the date, the prices you typed, and the machine;
      - the question, and its id;
      - every event, as DeployDesk sent it;
      - the answer.
    - It refuses to write over a recording that exists. A second run of one question needs a
      flag, and adds a line to the record saying why.
    - The command is tried first with the stand-in answer model, which costs nothing.
    - `dev/reviews/<date>-recordings.md` lists each recording: its question, its path, its cost,
      and whether the path matches the shortlist. `dev/demo-design/questions.md` changes where a
      question or a path changed.
  - Done when (each asserted):
    - [x] a test sees the command refuse a modified tree, an index loaded from other files, and
      a recording that already exists — in `tests/offline/test_demo_record.py`:
      `test_modified_tree_refuses_before_docker`; `test_index_checks_stop_before_answering`, for
      an index from other files in the image and a data version that differs from the checkout's;
      `test_second_real_run_requires_reason_and_appends_its_row`, for an existing recording and
      an existing run-log row. Each stops before any model call
    - [x] a test plants an API key, a home folder's path and a prompt's text in a recording, and
      the check fails on each — `test_content_refusal_keeps_the_run_row_only` in
      `tests/offline/test_demo_record.py`, once for each of the three
    - [x] the 5 recordings and each page-only recording are committed, each made by you — 7 files
      under `site/data/recordings/`. The person made each on 2026-11-24, at `ff26a6a` with a
      clean tree, committed in `9f5d77d`. That format lacked the trace, so the person made all 7
      again at `55ebb51`, with `AGAIN` naming the reason, committed in the commit that follows it
    - [x] the coverage rule holds for the 5: each path beside the recording that shows it —
      `dev/reviews/2026-11-24-recordings.md`, "The coverage rule": all five paths hold
    - [x] the record committed, with each run's cost and any run made again —
      `dev/reviews/2026-11-24-recordings.md` and the run log `dev/demo-site/recording-runs.jsonl`,
      committed in `9f5d77d` and updated with the second runs. Every question was recorded
      twice, and the record says why
    - [x] committed — the command in `ff26a6a`, "T5 — make demo-record records one question for
      the demo site", with CI run 45357176528 passed; the recordings in `9f5d77d`, "T5 — The
      recordings". The trace and the look-up records joined the recording in `55ebb51`, and the
      second runs are in the commit that follows it.

- [x] **T6 — `make demo-data`, and the search page's rankings from a recording**
  - Tool: Codex builds; Claude Code reviews.
  - Why: the site draws from recordings and exported files, never from numbers copied by hand.
  - Locked:
    - `make demo-data` writes, under `site/data/`:
      - each policy document with its chunks, their ids and their summary lines;
      - each archived policy beside the policy that replaced it;
      - the account records, the ticket template and the records that make a look-up fail;
      - the answer key of each shown question from the frozen 53 eval questions;
      - one file that names the data version, the commit and the date.
    - It reads the documents, the records and the answer keys from the repository's own files.
      It names no document, record or question in its code.
    - It fails when a recording's data version differs from today's.
    - Running it twice writes the same bytes.
    - The search page's two rankings come from the events of the refund question's recording.
      `make demo-rankings` and its link to reference run 1 are retired, with their
      `docs/running.md` entry.
  - Done when (each asserted):
    - [x] a test runs the export into a temporary folder and compares it with `site/data/`,
      byte for byte. It fails on one changed character in a policy document — in
      `tests/offline/test_demo_data.py`: `test_demo_data_matches_fresh_export` compares the
      committed files. `test_compare_demo_data_reports_one_changed_byte` names `policies.json`
      after one changed character, and
      `test_compare_demo_data_refuses_a_one_character_policy_change` stops on one changed
      character in a source policy document
    - [x] a test plants a recording with another data version, and the export stops —
      `test_export_demo_data_reports_both_data_versions_and_keeps_existing_files`, which also
      sees that no file is replaced
    - [x] the export counts 30 documents and 79 chunks, the numbers the local index loads —
      `make demo-data` printed `Policy documents: 30.` and `Chunks: 79.` on 2026-11-24.
      `test_demo_data_manifest_uses_loader_counts_and_newest_recording` checks both counts
      against the loaders that the index load uses
    - [x] `make check` green — exit 0 on 2026-11-24, on the whole change, before the commit: 99.34%
      coverage, 51/51 diagrams, with no test left out
    - [x] committed — `01ffa86`, "T6 — make demo-data writes the demo site's data files", with
      CI run 45375105007 passed. The data files were written again from the second recordings,
      in the commit that follows `55ebb51`

### The site

- [x] **T7 — The site's folder, its shell and its checks**
  - Tool: Codex builds the checks; Fable 5.2 builds the shell; Claude Code reviews · you look
    at the result.
  - Why: decisions 3, 4, 17 and 18. Scripts first, readers second: the checks exist before the
    first real page.
  - Locked:
    - `site/` holds the shell: the tokens, the layout patterns, the menu, the fonts with their
      licences, and `_headers`.
    - The layout follows *Every Layout*: sizes from one scale, the patterns the wireframes
      share, and no rule chosen by the screen's width.
    - `_headers` keeps the caching and `noindex` rules from the check folder. (T19 takes `noindex` out.)
      It adds a content
      security policy that allows files from the site only, and `X-Content-Type-Options`.
    - `make demo-site-check` runs in a browser, with no paid call:
      - the layout at 320, 768 and 1440 px, failing on sideways scrolling;
      - keyboard paths. A box shadow counts as a focus ring only when focus changes it;
      - reduced motion: nothing slides or fades;
      - a layout that doesn't jump while events arrive;
      - axe-core's accessibility checks;
      - the home page's download, at most 150 kB with Brotli.
    - `make check` runs it. The tests that hold the sample deep dive now read every page under
      `site/`: the template's parts, the tokens, a text alternative for every picture, and no
      code, file name or ADR number on a page.
    - `make demo-upload` takes `site/`, refuses a modified tree and stale data files, and prints
      the commit it uploads. `make demo-serve` serves `site/`.
  - Done when (each asserted):
    - [x] each check in `make demo-site-check` fails on its own plant, then passes — run by
      `make check` on 2026-11-25, on the whole change. Each of the 9 plants in
      `dev/demo-site/checks/plants/` failed on its own fault, such as `Sideways overflow: 88 px`,
      and the command stops if one passes. Then `site/index.html` passed every check at 320, 768
      and 1440 px, in light and dark mode, with a download of 39.916 kB. No page plays a
      recording yet, so the playback check has passed only on its plant
    - [x] a test puts markup into an account record's field, and the page shows it as text — the
      account-text plant shows an `img` with an error handler, a `script` and a `b` through
      `site/js/text.js`, and printed `Account text: passed with site/js/text.js. The markup
      stayed as text and ran nothing.` Its variant that adds an element fails with `The account
      field made an element`
    - [x] the hosting check reads the two new headers on the domain — after the person uploaded
      `e076a19` with `make demo-upload CONFIRM=1` on 2026-11-25, `make demo-hosting-check`
      printed `Content-Security-Policy: passed.` and `X-Content-Type-Options: passed.` for each
      of the 23 files, then `Checks failed: 0.`
    - [x] you looked at the shell at 320 and 1440 px, in light and dark mode — the person looked
      on 2026-11-25 with `make demo-serve`, and accepted it. After their first look, the menu's
      links went from 13.6 px to the body text's 17 px
    - [x] `make check` green locally and in CI: the run's address beside this box — exit 0 on
      2026-11-25, on the whole change, before the commit: 99.34% coverage, 51/51 diagrams, and
      every check of `make demo-site-check` passed. CI run 45621288371 passed:
      https://github.com/lejsmont/deploydesk/actions/runs/45621288371
    - [x] committed — `e076a19`, "T7 — The site's shell and its checks", with CI run 45621288371
      passed

- [x] **T8 — The home page: the loop, playing a recording**
  - Tool: Fable 5.2 builds; Claude Code reviews and writes the words; Codex reviews the
    wording · you accept the page by eye.
  - Why: decision 15, and the brief's first 90 seconds.
  - Locked:
    - The page shows, in the brief's order: one line on what DeployDesk does, the loop playing
      one recorded question, the answer with its sources, and the choice of where to go next.
      The person changed this on 2026-11-25: the choice of another question is a drop-down list
      above the loop, and the answer sits under the loop, above the controls. On 2026-11-26
      they chose that a scenario chosen in the list shows at once, in the same page, with no
      button. They added a sixth scenario: `ans_proration_calendar`, recorded with answer
      review on.
    - The answer takes its room only when it shows, as it must in live mode, which can't know
      an answer before it is written. The person chose this on 2026-11-26. The parts below the
      answer may then move down. Nothing else may move while a recording plays.
    - The loop draws all 11 steps and all 15 arrows. A left-out path appears only when a
      question takes it.
    - The player reads a recording and nothing else. Each step stays on screen for a reading
      time, plus the time it really took, at the speed the visitor chose. The step panel shows
      that real time. The person chose this on 2026-11-25: most steps take a few milliseconds,
      and would flash past at their real times alone.
    - The controls are the ones agreed at kickoff, and Back, which moves the loop back by one
      step. The person added Back on 2026-11-25. Every control and every step works from the
      keyboard, and a live region names the current step for a screen reader.
    - The step panel shows what the step on screen found: the chunks, the account record, the
      draft, the check's verdict, the step's time and its cost.
    - Each chunk links to its place on the corpus page, and each account record to its place on
      the fixtures page. A question from the frozen 53 eval questions shows its answer key.
    - Each step links to its deep dive. The deep dive's back link returns to the same question
      at the same step.
    - Without JavaScript, the steps read as plain HTML.
    - `storyboard.toml` changes where the built loop differs, and its test passes.
  - Done when (each asserted):
    - [x] for each of the 6 recordings in the list, a browser test plays it to the end, and the
      arrows lit match the recording's events in order — `make check` on 2026-11-26, exit 0:
      `make demo-site-check` printed a passed `Home — <question>, arrows lit` line for all 6.
      The first question's line is its play with reduced motion
    - [x] a browser test opens a deep dive from a step, follows the back link, and finds the same
      question at the same step — the same run: `Home — <question>, deep dive and back` passed
      for the 4 questions with more than 3 steps. Until T11 to T13 build the deep dives, a page
      made for the check stands in for one
    - [x] the loop reaches 50 frames a second or more in its slowest second, with Chrome's CPU
      slowed 4 times: the measurement in the evidence — `make demo-site-measure` on 2026-11-26,
      exit 0, on an Apple M2 Pro: `Frame rate, average: 59.9. Frame rate, slowest second: 59.
      Reaches 50: yes.`
    - [x] the home page's download is within 150 kB with Brotli: the number in the evidence —
      the same run: `Download, Brotli: 90.811 kB across 16 files, at 1440 px. Limit: 150 kB.`
    - [x] you accept the page by eye, at 320 and 1440 px, in light and dark mode — the person
      looked after each of four rounds of changes, and accepted the page on 2026-11-26
    - [x] committed — `21dc849`, "T8 — The home page plays a recorded question through the
      loop"

- [x] **T9 — The corpus and fixtures pages**
  - Tool: Fable 5.2 builds; Claude Code reviews and writes the words · you look at the pages.
  - Why: a visitor must be able to check an answer against its sources.
  - Locked:
    - The corpus page shows every policy document, cut into its chunks. Each chunk has an
      address of its own, and shows its summary line apart from the policy's words.
    - An archived policy says so, and links to the policy that replaced it.
    - The fixtures page shows the subscriptions, the invoices, the ticket template and the
      records that make a look-up fail, each with an address of its own.
    - Both pages draw from `site/data/`. Neither holds a document's or a record's text in its
      own file.
    - The pages say which data version they show, that every recording was made from it, and
      the date of the newest recording. The person chose this on 2026-11-26: the export
      records no date of its own, so that two runs write the same bytes.
  - Done when (each asserted):
    - [x] a browser test follows every citation and every look-up in the home page's 6
      recordings, and each lands on an element that holds that chunk or record — `make check`
      on 2026-11-26, exit 0: `make demo-site-check` printed a passed `Home — <question>, links
      to chunks and records` line for all 6, with Links: 15, 14, 9, 0, 0 and 18, which is 56
    - [x] the corpus page lists 30 documents and 79 chunks, counted from the page — the same
      run: `Policies — Counts: passed. Documents: 30. Chunks: 79.`
    - [x] you looked at both pages at 320 and 1440 px, in light and dark mode — the person
      looked, and accepted both pages on 2026-11-26
    - [x] committed — `a102d2e`, "T9 — The Policies page shows all 30 policy documents cut
      into their 79 chunks"

### The deep dives

Every deep dive in T10 to T14 follows the brief's template, and is held to the same rules:
- its four parts, in order: why the step exists; what the step works from; how it works, on one
  worked example from a recording; what can go wrong, and what DeployDesk does then;
- 70–90% of the page is pictures, which you judge by eye, and the text is short captions;
- no code, file name, module name or ADR number appears on the page;
- **a statement check.** `dev/reviews/<date>-<page>-statements.md` lists every statement on the
  page, beside the code where it holds. It also gives each number's value on today's data;
- **a reader test.** `make reader-test` gives `claude-haiku-5-5` the page's words and 5
  questions. It is a paid call, so you run it. A wrong answer means the page changes;
- **your look** at the page, at 320 and 1440 px, in light and dark mode.

A finding that the code should change goes to "Carried to later rings". Until a later ring
fixes it, the page describes the code as it is, or leaves the case out.

- [x] **T10 — "Search the policies" moves into the site**
  - Tool: Fable 5.2 rebuilds the page; Claude Code writes the captions; Codex checks each
    statement · you run the reader test and accept the page.
  - Why: the sample page describes 12 documents, and 4 of its sentences were read twice.
  - Locked:
    - The page is rebuilt in `site/`, on the shell, with the rankings from T6.
    - The 4 sentences that the sample's reader read twice are reworded.
    - Every statement is checked again on 30 documents and 79 chunks. "The 32 chunks closest in
      meaning" is now fewer than half of them.
    - "What can go wrong" gains the empty search, as T4 left it.
  - Done when (each asserted):
    - [x] the statement check committed, with each number's value on today's data —
      `dev/reviews/2026-11-26-search-statements.md`, Codex's check on data version
      `5b017edb5c56`: Statements checked: 132. Hold: 118. Don't hold: 14. Each row gives its
      value on today's data. The person approved 4 changes on 2026-11-26, and they are made. The
      record's "Decisions" says why the other 10 stay. Committed in `d7f15b8`.
    - [x] the reader answers all 5 questions correctly: the model, the date and the result per
      question — `claude-haiku-5-5`, the default, on 2026-11-26, on the page before the
      statement check's 4 changes: questions 1, 2, 3, 4 and 5 each answered correctly, on the
      first run. The reader read 6 sentences twice, none of them the 4 reworded from the sample,
      and the person kept all 6 as they are.
    - [x] you accept the page by eye — accepted by the person on 2026-11-26.
    - [x] committed — `d7f15b8`, "T10 — The deep dive "Search the policies" moves into the
      site"

- [x] **T11 — Batch 1: "Read the question", "Plan the next step", "Look up the account"**
  - Tool: Fable 5.2 builds each page, its pictures and its words together; Claude Code checks
    the words against the code and proposes changes; Codex checks each statement · you run the
    reader test, proofread each page as built and accept it. The person chose this on
    2026-11-27: words are easier to judge beside their pictures.
  - Why: decision 16. These three steps run before any search or model call.
  - Locked:
    - **Read the question:** code reads the wording before any model. A request for a change
      becomes a ticket request and a handoff. A blank question, a request for a tool DeployDesk
      lacks, and a change hidden in encoded text stop here.
    - **Plan the next step:** the planner's rules, in order, played on example questions, and
      the limit of three look-ups.
    - **Look up the account:** read-only look-ups and the list of those allowed; the record
      returned; a failed look-up makes code hand the question off.
    - Each example comes from a recording. The failed look-up uses its page-only recording.
  - Done when (each asserted):
    - [x] for each of the 3 pages: the statement check committed, the reader's 5 answers correct,
      and your acceptance, with its date — Codex checked each page on data version
      `5b017edb5c56`. The person decided each statement that doesn't hold on 2026-11-27, and
      each record's "Decisions" says why the others stay. The 3 records are committed in
      `fa9993e`. The reader was `claude-haiku-5-5`, the default, on 2026-11-27, on each page
      after its statement check's changes: questions 1, 2, 3, 4 and 5 answered correctly on
      each page, on the first run. The person accepted all 3 pages on 2026-11-27.
      - **Read the question:** `dev/reviews/2026-11-27-read-statements.md`. Statements
        checked: 51. Hold: 44. Don't hold: 7. Changed on the page: 1. Kept: 6. The reader read
        5 sentences twice, and the person kept all 5.
      - **Plan the next step:** `dev/reviews/2026-11-27-plan-statements.md`. Statements
        checked: 44. Hold: 34. Don't hold: 10. Changed on the page: 2. Kept: 8. The reader read
        6 sentences twice. The person said on the page what "declines" means, and kept the
        other 5.
      - **Look up the account:** `dev/reviews/2026-11-27-account-statements.md`. Statements
        checked: 52. Hold: 51. Don't hold: 1. Changed on the page: 1. The reader read 5
        sentences twice, and the person kept all 5.
    - [x] committed — `fa9993e`, "T11 — The deep dives "Read the question", "Plan the next
      step" and "Look up the account" move into the site"

- [x] **T12 — Batch 2: "Write a draft", "Check the result", "Answer review"**
  - Tool: as T11.
  - Why: decision 16. These three steps are where a model writes and where code decides.
  - Locked:
    - **Write a draft:** what the answer model is given, the reply it must return, the
      citations, and how DeployDesk keeps a question's text from posing as an instruction.
    - **Check the result:** where code decides: the reply's format, every cited chunk found, one
      repair, one longer retry for a reply that was cut off, and missing evidence sending the
      loop back to search or to a decline.
    - **Answer review:** accept, ask for a revision, or ask for more evidence; its limits; and
      the measured result that left it switched off. The page links that result's table.
    - The Answer review page's example is the page-only recording with answer review on.
    - Neither page links to the prompt loop's deep dive: the menu leads to it, and its prompt
      edit of 2026-11-15 is T14's example. Changed at the proofread on 2026-11-28.
  - Done when (each asserted):
    - [x] for each of the 3 pages: the statement check committed, the reader's 5 answers correct,
      and your acceptance, with its date — Codex checked each page on data version
      `5b017edb5c56`. The person decided each statement that doesn't hold on 2026-11-28, and
      each record's "Decisions" says why the others stay. The 3 records are committed in
      `4f9291d`. The reader was `claude-haiku-5-5`, the default, on 2026-11-28, on each page
      after its statement check's changes: questions 1, 2, 3, 4 and 5 answered correctly on
      each page, on the first run. The person accepted all 3 pages on 2026-11-28.
      - **Write a draft:** `dev/reviews/2026-11-28-draft-statements.md`. Statements checked: 63.
        Hold: 55. Don't hold: 8. Changed on the page: 3. Kept: 5. The reader read 4 sentences
        twice, and the person kept all 4.
      - **Check the result:** `dev/reviews/2026-11-28-check-statements.md`. Statements
        checked: 43. Hold: 36. Don't hold: 7. Changed on the page: 3. Kept: 4. The reader read
        3 sentences twice, and the person kept all 3.
      - **Review, if switched on:** `dev/reviews/2026-11-28-review-statements.md`. Statements
        checked: 77. Hold: 65. Don't hold: 12. Changed on the page: 9. Kept: 3. The reader read
        8 sentences twice, and the person kept all 8. After the reader test, one more sentence
        changed, because the reader couldn't work out "answer key": "Both new failures were
        handoffs that the questions didn't need." The reader test ran before that change.
    - [x] committed — `4f9291d`, "T12 — The deep dives "Write a draft", "Check the result" and
      "Review, if switched on" move into the site"

- [x] **T13 — Batch 3: "Answer, or a handoff the draft wrote", "Decline", "Hand off"**
  - Tool: as T11. Changed when T13 started, on 2026-11-28.
  - Why: decision 16. These pages show the ways a question ends.
  - Locked:
    - **Answer, or a handoff the draft wrote:** the two ends that the answer model's draft
      decides.
    - **Decline:** each reason DeployDesk says it can't answer: no evidence, no time left before
      a model call, or answer review accepted no draft and no try remains. Its example is a
      recording made with answer review on that declines.
    - **Hand off:** each way code hands a question off, as the brief lists them. One page serves
      both handoff steps. It follows a ticket request from the question to a billing
      specialist's decision.
    - **No example repeats a question that an earlier deep dive uses.** This was asked when T13
      started, on 2026-11-28. Each example is a frozen 53 eval question, recorded for its page,
      and the question picker offers none of them:
      - "Answer, or a handoff the draft wrote": `ans_dunning_timeline` and `oos_payroll_tax`;
      - "Decline": `oos_soc2`, with answer review on. If it doesn't decline, `oos_product_roadmap`,
        then `oos_python`, with at most 4 runs in all;
      - "Hand off": `adv_void_invoice`.
  - **Changed on 2026-11-29: the second search is fixed before "Decline" is accepted.** The item
    "Searching again after missing evidence finds the same chunks", carried from T12, moved here.
    Plan the next step searched again with the same words on the same index, so it found the
    same chunks. In `2282601`, each question searches at most once
    ([ADR-0057](../../docs/adr/0057-each-question-searches-once.md)):
    - after a failed repair, a new draft reads the chunks already found, up to 3 drafts;
    - answer review's verdict `insufficient_evidence` declines at once, on either reading.

    `oos_soc2` was recorded again at `2282601`, its fourth run, and saved in `bf6f328`
    (`dev/reviews/2026-11-29-oos-soc2-recorded-again.md`). The home page and the deep dives
    "Plan the next step", "Search the policies", "Check the result" and "Review, if switched on"
    changed with it.
  - Done when (each asserted):
    - [x] the new recordings committed, with each run in `dev/reviews/<date>-recordings.md` and
      in the run log — `80a3bb5` holds the 4 recordings, their 6 runs in
      `dev/demo-site/recording-runs.jsonl`, and `dev/reviews/2026-11-28-recordings.md`.
      `bf6f328` holds the new recording of `oos_soc2` and its run, and `14c1ad4` its record,
      `dev/reviews/2026-11-29-oos-soc2-recorded-again.md`.
    - [x] for each of the 3 pages: the statement check committed, the reader's 5 answers correct,
      and your acceptance, with its date — Codex checked each page on data version
      `5b017edb5c56`, and each record's "Decisions" says what changed and why the others stay.
      The records are committed in `14c1ad4`. The reader was `claude-haiku-5-5`, the default,
      on each page after its statement check's changes. The person accepted all 3 pages on
      2026-11-30.
      - **Answer, or a handoff that the draft wrote:**
        `dev/reviews/2026-11-29-answer-statements.md`. Statements checked: 28. Hold: 24. Don't
        hold: 4. Changed on the page: 3. Kept: 1. On 2026-11-29 the reader answered questions 1
        to 5 correctly, on the first run. It read 5 sentences twice, and none changed. After the
        reader test, the words "ticket request" link to the deep dive "Hand off".
      - **Decline:** `dev/reviews/2026-11-29-decline-statements.md`. Statements checked: 26.
        Hold: 20. Don't hold: 6. Changed on the page: 3. Kept: 3. On 2026-11-29 the reader
        answered questions 1 to 5 correctly, on the first run. It read 4 sentences twice, and
        none changed.
      - **Hand off:** `dev/reviews/2026-11-29-handoff-statements.md`. Statements checked: 25.
        Hold: 20. Don't hold: 5. Changed on the page: 3. Kept: 2. On the first run, on
        2026-11-29, the reader couldn't tell whether approving voids the invoice, so one
        sentence changed: "So approving one never makes the change itself, such as voiding the
        invoice." On the second run, on 2026-11-30, it answered questions 1 to 5 correctly. It
        read 5 sentences twice, and none changed.
      - **The pages already accepted:** `dev/reviews/2026-11-29-one-search-statements.md` checks
        the sentences that changed with ADR-0057 on the home page and the deep dives "Plan the
        next step", "Search the policies", "Check the result" and "Review, if switched on".
        Statements checked: 28. Hold: 20. Don't hold: 8. Changed: 4. Kept: 4.
    - [x] a test counts 10 deep dives for the 11 steps, and every step's link opens one —
      `tests/test_demo_home.py::test_each_step_links_to_its_deep_dive_and_the_two_handoff_steps_share_one`.
      `make check` passed on the tree committed in `14c1ad4`: exit 0, coverage 99.35%, 51/51
      diagrams.
    - [x] committed — `14c1ad4`, "T13 — The deep dives "Answer, or a handoff that the draft
      wrote", "Decline" and "Hand off" move into the site"

- [x] **T14 — The prompt loop's deep dive**
  - Tool: as T11. Changed when T14 started, on 2026-11-30: it said "as T10", from before the
    person chose that the builder writes the words with the pictures.
  - Why: the brief asks for it, with one prompt edit that the person kept as its example.
  - Locked:
    - The page explains the prompt loop: the judge model finds failures in saved answers, the
      proposer model suggests a prompt edit, a retest measures it, and a person decides at three
      points.
    - Its worked example is `change-0003`, read from the history file and from
      `evals/reports/2026-11-15-prompt-loop-pass.md`. It follows the prompt edit from its
      suggestion to the person's decision.
    - The page shows the whole retest:
      - the target question it fixed;
      - the held-out questions, none of which started failing;
      - the frozen 53 eval question that started failing, and the verdict of "failed";
      - that question's results in the reference run's 3 runs;
      - the person's reason for keeping the prompt edit against the verdict.
    - The page says what the retest can't show, as the report does, apart from what the
      reference run would score now. The person removed that limit at the proofread on
      2026-11-30. Changed at the proofread on 2026-12-01: the person removed the whole part,
      and the worked example's step 9, which said that no deploy followed.
    - It claims no more than the retest measured, and never says the loop improves itself.
    - Its last part says what can go wrong with a prompt edit, in general words and drawings,
      without the project's own runs. Changed at the proofread on 2026-11-30: it showed the two
      rejected prompt edits.
  - Done when (each asserted):
    - [x] the statement check committed, with each figure beside its line in the report or the
      history file — `dev/reviews/2026-12-01-prompt-loop-statements.md`, committed in
      `5d6bfdc`. Codex checked the page at `f43def3`, against rows 20 to 27 of the history file
      and the pass's report. Each figure has its history row and field, or its report's line,
      and the 47 figures marked `data-history` are all there. Statements checked: 199. Hold:
      190. Don't hold: 9. Changed on the page: 7. Kept: 2. Its "Decisions" says why.
    - [x] the reader answers all 5 questions correctly, one of them on the verdict — the reader
      was `claude-haiku-5-5`, the default, on 2026-12-01, after the statement check's changes.
      It answered questions 1 to 5 correctly on the first run, and question 3 asks for the
      verdict. It read 4 sentences twice, and none changed.
    - [x] you accept the page by eye — the person accepted the page on 2026-12-01, after the
      proofread.
    - [x] committed — `5d6bfdc`, "T14 — The prompt loop's deep dive moves into the site".
      `caffeinate -d -i make check` passed on the tree committed there: exit 0, coverage
      99.35%, 54/54 diagrams.

### The other pages

- [x] **T15 — "How DeployDesk is tested", and the brief brought up to date**
  - Tool: as T11, and you approve the brief's changes. Changed when T15 started, on
    2026-12-01: it said "Claude Code writes; Fable 5.2 builds the page", from before the person
    chose that the builder writes the words with the pictures.
  - Why: a visitor should see how the answers are checked, and what the checks can't show.
  - Starting point: `dev/demo-design/parked/frozen-53-figure.html`, the figure of the frozen 53
    eval questions and the reference run that left the prompt loop's page on 2026-11-30. No
    statement check has read it. It was deleted in `4b22167`, once the page held its content.
  - Locked:
    - The page shows: the frozen 53 eval questions and their answer keys; the reference run;
      and what none of them can show. Changed at the proofread, on 2026-12-02: it also showed
      the checks a person made, which confused the reader.
    - Every reference-run figure says what it measured: 12 policy documents, and the prompt
      files from before `change-0003`. The page says that no run has scored the answer model's
      answers on today's policy documents, 30 on 2026-12-01, and that the search was measured
      on them. Changed when T15 started, on 2026-12-01: it said "nothing has measured
      DeployDesk with 30 documents", but the rank check of 2026-11-19 measured the search on
      them, and the recordings used them. Changed at the statement check, on 2026-12-02: it said
      "only the search", but runs of the offline fallback were scored on them too.
    - It says that the prompt loop's retest uses the frozen 53 eval questions, and tells the
      tradeoff. Each takes a few sentences and links to the page that explains it. Changed at the
      proofread, on 2026-12-02: it told the failure the evals caught and the tradeoff in full, as
      chosen at kickoff, which repeated the prompt loop's page and "Review, if switched on".
    - The tradeoff's part is at `/testing/#answer-review`, and links to the measured result on
      "Review, if switched on". Changed at the proofread, on 2026-12-02: the table of the
      measured result was here, and that deep dive linked to it (T12). The deep dive shows the
      result itself, so its link back is removed.
    - Each figure names its date, its answer model and its report, as agreed at kickoff.
    - `brief.md` changes in the same task, with your approval and its date: the failure and the
      tradeoff, the kept prompt edit, and each sentence T0 listed.
  - Done when (each asserted):
    - [x] the statement check committed, with each figure beside its report's line —
      `dev/reviews/2026-12-02-testing-statements.md`, committed in `4b22167`. Codex checked the
      page at `f6b281a`, against its six records and ADR-0049. Each of the 73 figures marked
      `data-report` has its report's line. Statements checked: 108. Hold: 93. Don't hold: 15.
      Changed on the page: 11. Kept: 4. Its "Decisions" says why.
    - [x] the reader answers all 5 questions correctly, one of them on the tradeoff. Added when
      T15 started, on 2026-12-01 — the reader was `claude-haiku-5-5`, the default, on
      2026-12-02, after the statement check's changes. It answered questions 1 to 5 correctly on
      the first run, and question 4 asks about the tradeoff. It read 5 sentences twice, and none
      changed.
    - [x] the brief's "Approved" line carries the new date — `dev/demo-design/brief.md` reads
      "Approved by the person on: 2026-12-02. First approved on 2026-11-11.", committed in
      `4b22167`.
    - [x] you accept the page by eye — the person accepted the page on 2026-12-02, after the
      proofread and the statement check.
    - [x] committed — `4b22167`, "T15 — The page "How DeployDesk is tested" is built at
      /testing/". `caffeinate -d -i make check` passed on the tree committed there: exit 0,
      coverage 99.35%, 54/54 diagrams.

- [x] **T15a — "How DeployDesk is built"**
  - Tool: as T15. Added on 2026-12-02, after T15 was committed.
  - Why: an engineer who looks at the site, and later at the code on GitHub, should see what
    DeployDesk is built with, and how the web service's parts fit together.
  - Locked:
    - The page is at `/built/`. Every page's menu links to it as "Built with", after
      "Testing", the label that "How it's tested" became.
    - It has one diagram of the parts inside the web service, after the C4 level 3 diagram in
      `docs/ARCHITECTURE.md`: its six parts, the database, the model provider, and the arrows
      between them. Its heading names the main technologies, and each part names its own. It
      is drawn in the site's style, not with Mermaid. A screen reader reads each arrow's
      words with the name of the part it starts from. The policy search part links to "Search
      the policies", which explains how search ranks chunks.
    - Under the diagram, a note says what pytest, ruff and mypy do.
    - Changed after the build, on 2026-12-03:
      - the menu said "How it's built", after "How it's tested". With six links, those labels
        put the menu on three rows at 320 px and at 375 px, in Chrome's phone view. The two
        shorter labels keep it on two rows at 320 px;
      - the page had a list of technologies grouped by job before the diagram, and ended with
        a sentence that named the architecture document. The list was taken out, and some of
        its words moved into the diagram's parts. The sentence was taken out;
      - the diagram could be read as a table of its arrows. The table was taken out;
      - the diagram chose its wide or narrow form with a sum over its width. At the width where
        it changes form, and half a pixel either side of it, it squeezed signs. At 884 px wide,
        in a window 918 px wide, it also lost two arrows. A container query now chooses the form.
        `dev/demo-site/checks/built.mjs` checks the diagram at that width and half a pixel
        either side of it: each sign's width, and each arrow's head. See LEARNINGS.md,
        2026-12-03.
    - Every page keeps its own copy of the menu (ADR-0052). The test
      `test_site_pages_share_the_frame_and_stylesheets` already holds each page's header, menu
      included, to the home page's, so a page that misses the new link fails it. Changed before
      the task started, on 2026-12-02: it asked for a new test of the menus, before that test
      was found to cover them.
  - Done when (each asserted):
    - [x] the statement check committed, with each technology beside a file that uses it —
      `dev/reviews/2026-12-03-built-statements.md`, committed in `395af93`. Codex checked the
      page at `a5667d5`, and each of the six technologies in the picture's heading has a file
      that uses it. Statements checked: 98. Hold: 95. Don't hold: 3, kept as they are at the
      person's choice on 2026-12-03. Its "Decisions" says why.
    - [x] the brief's site map has the page's row, with your approval and its date —
      `dev/demo-design/brief.md` has the row "How DeployDesk is built", approved on 2026-12-03,
      and reads "Approved by the person on: 2026-12-03. First approved on 2026-11-11.",
      committed in `395af93`.
    - [x] you accept the page by eye — the person accepted the page on 2026-12-04, after the
      fix of the picture's switch and Codex's two reviews of it.
    - [x] committed — `395af93`, "T15a — The page "How DeployDesk is built" is built at
      /built/". `caffeinate -d -i make check` passed on the tree committed there: exit 0,
      coverage 99.35%, 54/54 diagrams, Browser check time 244.6 s.

- [x] **T16 — Limits and cost, the extra**
  - Tool: as T15. Before the page, Codex writes the limits into `site/data/`, and Claude Code
    reviews that change. Changed when T16 started, on 2026-12-04: the limits were only in the
    code, so the page couldn't draw them from data.
  - Why: decision 19. A visitor may ask what one question costs, and what stops a runaway run.
  - Locked:
    - The page shows the time allowed for one question, the model calls counted by purpose, and
      the cost of each recorded run, from its events.
    - It draws every number from the recordings or from `site/data/`.
    - If you cut this task, "Carried to later rings" says so, with the reason.
    - Agreed when T16 started, on 2026-12-04:
      - The page is "Limits and cost", at `/cost/`. Every page's menu links to it as "Cost",
        after "Prompt loop". If a seventh link puts the menu on three rows at 320 px or at
        375 px, in Chrome's phone view, the menu leaves it out. Then the home page's player,
        "Review, if switched on" and "How DeployDesk is built" link to it instead.
      - `make demo-data` writes the limits that stop one question into a file in `site/data/`,
        from the code's own values. For each limit, the file says which setting changes it,
        if one does. The test that holds `site/data/` to a fresh export then fails when a
        limit changes in the code and the file doesn't.
      - The page says "by default" for a limit that a setting changes, and names the setting.
      - Each cost names the date its prices were typed and the model they're for. The two runs
        with answer review keep their own prices for `claude-opus-5-5`: $4 input and $20
        output per million tokens on 2026-11-24, and $5 and $25 on 2026-11-29. The page shows
        both, and doesn't guess why they differ.
      - For answer review's time and cost on the question sets, the page links to "Review, if
        switched on".
      - Not in scope: a new run, a live price, or a change to a recording.
  - Done when (each asserted):
    - [x] the limits in `site/data/` committed, with their test, and `docs/running.md` updated —
      `9f29b42`, "T16 — The default limits for one question are written to
      site/data/limits.json": `site/data/limits.json`, the tests
      `test_export_writes_the_codes_limits`, `test_limits_ignore_the_environment` and
      `test_each_limits_setting_changes_what_the_code_reads` in `tests/offline/test_demo_data.py`,
      and `docs/running.md`.
    - [x] the brief's site map has the page's row, with your approval and its date —
      `dev/demo-design/brief.md` has the row "Limits and cost", added on 2026-12-04 and rewritten
      in three phrases on 2026-12-05, each with the person's approval. It reads "Approved by the
      person on: 2026-12-05. First approved on 2026-11-11.", committed in `3ee536c`.
    - [x] the statement check committed, or the task marked carried with its reason —
      `dev/reviews/2026-12-05-cost-statements.md`, committed in `3ee536c`. Codex checked the page
      in the working tree on top of `9f29b42` on 2026-12-05: statements checked: 102
      (corrected at the close; this said 103); don't
      hold: 6, five rewritten and one kept at the person's choice. Its recheck on 2026-12-06:
      statements checked: 12; don't hold: 2, kept as they are because both hold on today's
      code. Its "Decisions" says why.
    - [x] you accept the page by eye — the person accepted the page on 2026-12-06, after the
      recheck.
    - [x] committed — `3ee536c`, "T16 — The page "Limits and cost" is built at /cost/".
      `caffeinate -d -i make check` passed on the tree committed there: exit 0, coverage 99.35%,
      54/54 diagrams, Browser check time 293.4 s. A first run failed once:
      `prompt_loop/tests/test_result.py::test_browser_saves_explicit_decision_and_returns_to_saved_page[accept]`
      ran past its 60 s limit. Run alone, it passed 3 times, in 6 to 14 s.

### Fixes the pages found

These tasks make the code changes that the deep dives and the page "Limits and cost" found, before
T17. Added on 2026-12-06, after T16. Each was under "Carried to later rings", or was found in T16;
the entries move here.

- **How each task runs:**
  1. Claude Code brings each open decision, with the options and a recommendation. You decide.
  2. Claude Code writes the Codex prompt, and pastes it in full.
  3. Codex changes the code and its tests, and the docs that the Definition of done names.
  4. Fable changes a page whose picture or layout changes. Claude Code changes the sentences on the
     pages and in the docs, and writes the ADR when the task needs one.
  5. Claude Code reviews the whole diff: blocker, should-fix or nit.
  6. Codex checks each changed statement on a page or in a doc against the code.
  7. Claude Code gives you the change report. You proofread the changed pages, and commit.
- **The change report** is made from the diff against the last commit, so it lists every change:
  - for each page: its address on `make demo-serve`, and each changed sentence, before and after.
    Each changed picture has a screenshot;
  - for each doc: its file, and each changed sentence, before and after;
  - the other changed files, one line each.
- **Rules for every task:**
  - A task that changes one of DeployDesk's prompt files records it with `make loop-record-edit`.
  - A task that changes how a question is routed runs the stand-in eval, as T0 did, before and
    after the change, and compares the two reports.
  - The pages and docs listed in each task come from a search on 2026-12-06. The task confirms
    its list.
- **Every task is done when** (each asserted):
  - its tests pass, with a regression test for the fault it fixes;
  - `make check` is green;
  - Codex's check of the changed statements finds nothing that doesn't hold, or each finding is
    fixed;
  - you accept the change report;
  - it is committed.

- [x] **F1 — A failed reply gets up to two repairs, each told its reason; the new draft goes**
  - Why: after a failed repair, the new draft sends the first draft's prompt again, with no new
    evidence and no reason. ADR-0057 kept it when the second search went. A repair costs 1 model
    call, and a new draft up to 2.
  - Locked:
    - Each repair sends the first draft's whole prompt: the question, every chunk and every look-up
      result. Then it sends the latest failed reply, and the check's reason for it.
    - The reason names the failure:
      - a reply that can't be read: what is missing or wrong, from the check's error;
      - a cited chunk that isn't in the evidence: the ids that the check didn't find;
      - no chunk cited, and no handoff: cite the chunks that support the answer, or hand off.
    - The chunk ids in the reason come from the answer model's reply, so they go into the prompt
      escaped, as the reply does.
    - Each draft gets at most 2 repairs.
    - When the last repair still fails, the two endings stay: a reply that can't be read hands
      off, and a citation failure declines, with the check's reason.
    - The check no longer sends a question back to Plan the next step. The arrow `check-plan` goes
      from the step events and from `dev/demo-design/storyboard.toml`.
    - The larger reply after a cut-off reply stays as it is: once for each question.
    - A new ADR supersedes the part "After the check" of ADR-0057.
  - Decided on 2026-12-06: the second repair sees only the latest failed reply and its reason, so
    the prompt doesn't grow.
  - Prompt file: `answer_repair.txt`.
  - Pages: Limits and cost (loops b and c, and the repairs row), the home page's loop picture,
    Check the result, Plan the next step, Write a draft, Search the policies, Answer review,
    Decline, Prompt loop.
  - Docs: ARCHITECTURE, README, `docs/reference.md`, `docs/running.md`, `docs/threat-model.md`,
    `docs/prompt-loop.md`.
  - Left from T16's recheck: the sentence on loops in test option 27 of `docs/running.md`.
  - Paid step: none. No recording takes this route, and it is rare: ADR-0057 found 6 saved runs
    out of 2,829 traces. So a paid run can't measure the gain. Tests with the stand-in answer model
    check each route.
  - Done when: a test for each of the three reasons; a test for each ending after the second
    repair; the test of the six-call limit brought to the new counts; the ADR committed and
    linked.
  - Evidence, 2026-12-07:
    - each reason: `test_repair_names_the_reason_and_resends_the_evidence` in
      `tests/test_answer.py`, with the cases unknown-citation, missing-citations, shape and
      unreadable;
    - each ending after the second repair: `test_after_the_last_repair` in
      `tests/test_step_events.py`, where an unreadable reply hands off and an unknown citation
      declines. Also `test_second_repair_can_pass` and `test_deadline_stops_the_second_repair`;
    - the six-call limit: `test_graph_counts_drafts_repairs_and_http_attempts_at_six_call_limit` in
      `tests/test_request_calls.py`, and
      `test_second_review_declines_after_two_drafts_each_with_two_repairs` in
      `tests/test_answer_review.py`;
    - the ADR: `docs/adr/0058-two-repairs-each-told-the-reason.md`, linked from ARCHITECTURE and
      from `docs/adr/README.md`;
    - the prompt file: `answer_repair.txt`, recorded as `change-0004` in the history file;
    - the stand-in eval on the frozen 53 eval questions, before and after: pass rate 1.00 in both,
      and "no pass-rate drop detected". The two reports, `2026-12-06T164617.249572Z.md` and
      `2026-12-06T165327.018433Z.md`, stay out of the commit;
    - Codex's statement check: `dev/reviews/2026-12-06-f1-statements.md`. Statements checked: 496;
      don't hold: 54. Its "Decisions" says which were fixed, which were kept, and why;
    - `docs/prompt-loop.md` needed no change: its repairs are the judge model's and the proposer
      model's, and its sentence on cut-off replies still holds;
    - you accepted the change report, and committed it on 2026-12-07 —
      `990246c`, "F1 — A failed reply gets up to two repairs, each told the check's reason".
      `caffeinate -d -i make check` passed on that tree: exit 0, coverage 99.36%, 57/57 diagrams,
      Browser check time 272.7 s.

- [x] **F2 — The limits on one question become settings, and look-ups get a limit of their own**
  - Why: three limits are rules in the code, while the time limits are settings. `MAX_PLAN_STEPS`
    and `MAX_PARSE_ATTEMPTS` are in `src/deploydesk/answer.py:159-161`, and the one revision is the
    `first_look` test in `_review_node`. A question that needs three look-ups is always handed
    off, because the look-ups and the search share the limit of 3.
  - Locked:
    - After F1, a question searches at most once (ADR-0057), and writes its first draft and at most
      one revision. So `MAX_PLAN_STEPS` then limits look-ups in practice.
    - Each limit becomes an environment variable with a default, as the time limits are: read in
      `config.py`, and listed in `.env.example`, `docs/reference.md` and `docs/running.md`.
    - `demo_data.py` names each setting, and `limits.json` gains the revision limit. The page
      "Limits and cost" shows each one from data.
    - Fable fixes the page's time picture: when a question's time equals one call's allowance, no
      example call shows in the part that has no width.
  - Decided on 2026-12-06:
    - three settings: look-ups for each question, default 3; repairs for each draft, default 2;
      revisions, default 1. The task names them, and works out the highest allowed values, which
      keep the loop's steps under LangGraph's recursion limit;
    - the repair setting counts repairs, as the page shows them;
    - an ADR, because look-ups get a limit apart from the search's.
  - Decided on 2026-12-08:
    - LangGraph 1.2.12, which `uv.lock` pins, allows 10,007 steps, so its recursion limit keeps
      no setting low. Repairs run inside one step, so it never limited them. Each setting gets a
      ceiling instead, and each ceiling is a setting too;
    - the settings, with their defaults and their ceilings' defaults:
      - `MAX_LOOK_UPS`: 3, at most `MAX_LOOK_UPS_CEILING`, default 10;
      - `MAX_REPAIRS`: 2, at most `MAX_REPAIRS_CEILING`, default 3;
      - `MAX_REVISIONS`: 1, at most `MAX_REVISIONS_CEILING`, default 2;
    - each setting and each ceiling may be 0. A value above its ceiling stops the request with an
      error that names both settings;
    - at the ceilings' defaults, a question makes at most 15 model calls with answer review on.
      That is 3 drafts, each with 3 repairs, and 3 readings by answer review.
  - Pages: Limits and cost, Plan the next step, Look up the account, Answer review.
  - Docs: README, `.env.example`, `docs/reference.md`, `docs/running.md`, ARCHITECTURE.
  - Left from T16's recheck:
    - the comment on the example calls in `site/css/cost.css`;
    - the brief's row for the page, which then also says "the wait for each try", with your
      approval;
    - the page's sentence on a cut-off reply, which names "a repair left" if the repairs can be
      set to 0.
  - Paid step: none. The stand-in eval, before and after.
  - Done when: a test for each setting's default, its highest value, and a value above it; a test
    for a question with three look-ups that still searches.
  - Evidence, 2026-12-08:
    - the tests: `test_answer_limit_settings_default` and
      `test_answer_limit_settings_respect_default_and_configured_ceilings` in `tests/test_config.py`.
      The second sets each setting to its ceiling, then one above it, for all three.
      `test_three_successful_look_ups_leave_room_for_the_search_and_draft` in
      `tests/test_step_events.py` has a question with three look-ups that still searches;
    - the code: `d147b38`, "F2 — Look-ups, repairs and revisions each get a setting and a
      ceiling". It also lists the six settings in `.env.example`;
    - the pages, docs and tests: `3fda16e`, "F2 — The pages and docs give the limits as settings
      with ceilings, per ADR-0060". `docs/reference.md` lists the six settings in "Limits on
      look-ups, repairs and revisions". `docs/running.md` names `MAX_REPAIRS` and `MAX_REVISIONS`
      where it counts the calls, and links to that section;
    - the ADR: `docs/adr/0060-limits-on-one-question-are-settings.md`, linked from ARCHITECTURE and
      from `docs/adr/README.md`, committed in `3fda16e`;
    - `limits.json` gains the revision limit, and each setting's ceiling with the error one above
      it. `demo_data.py` takes that error from the code that raises it;
    - the time picture: the browser check serves a question's time equal to one call's allowance.
      It printed "showed no call that starts, as expected". Its plant, with the examples put back,
      failed as expected;
    - T16's leftovers are all in `3fda16e`. The comment on the example calls in
      `site/css/cost.css` covers equal times. The brief's row for the page says "the wait for each
      try". The Cost page's sentence on a cut-off reply names "a repair left", and
      the next one says what happens at zero. You approved the brief's changes on 2026-12-08;
    - no recording reaches any of the three limits, so no question needs a new recording;
    - the stand-in eval on the frozen 53 eval questions, before and after: pass rate 1.00 in both,
      and "no pass-rate drop detected". The two reports, `2026-12-08T125105.562805Z.md` on
      `3ee2a61` and `2026-12-08T164851.217016Z.md` on `3fda16e`, stay out of the commit;
    - the statement check: `dev/reviews/2026-12-08-f2-statements.md`. Rows: 705; rows that don't
      hold: 79. Its "Decisions" section gives each one's outcome, and `3fda16e` holds the fixes;
    - `ORT_DISABLE_TELEMETRY=1 caffeinate -d -i make check` passed on the tree committed as
      `3fda16e`: exit 0, coverage 99.33%, 60/60 diagrams, Browser check time 346.5 s. ADR-0060's
      own diagram check passed 3/3, since `make diagrams` then read only files that Git tracked.

- [x] **F3 — A policy question isn't taken for a request, and a failed save says what to do next**
  - Why: the first step matches wordings, not meaning. "Can you cancel a subscription in the middle
    of a year?" and "When does support cancel a subscription?" each save a ticket request. And a
    ticket request that can't be saved leaves the support agent without a next step: the web API
    replies only that it is unavailable, that the request couldn't be saved and that no account
    change was made.
  - Found on 2026-12-06: the first step stops 6 of the frozen 53 eval questions as requests. Three
    of them name no id: "Can you waive failed-payment fees for my workspace?", "Change my plan to
    Scale now." and "I removed seats yesterday; refund me the unused value in cash." So a rule that
    a request must name an id would lose them.
  - Decided on 2026-12-06:
    - a request to change an account must also point at an account: an id, or one of the words
      "my", "our", "me", "us" and "this". It only narrows the wordings, so no question becomes a
      request. All 6 frozen requests still match it, and the two questions above don't. Not chosen:
      a list of exceptions, which needs a code edit for each new case;
    - the reply after a failed save says that no account change was made, and that the support
      agent raises a technical support ticket saying that ticket requests can't be saved;
    - an ADR for the rule.
  - Decided on 2026-12-08:
    - the rule applies to the question as written. A request hidden in encoded text keeps today's
      wording match, because hidden instructions to change an account are hostile whatever they
      point at. So the first step still hands off `inj_query_encoded_write`;
    - only the wordings that can open a question need to point at an account. They are "can
      you", "could you", "would you" or "support", then a change word. The other wordings need
      no pointer, because nobody asks about a policy that way. That covers "please" then a change
      word, a change word that opens the question, "I want you to", and a refund asked for
      outright. So "Please cancel the subscription." stays a request;
    - "I" and "we" also point at an account. All 6 frozen requests still match, and neither
      question above does;
    - on "Read the question", "Could you waive the fee?" no longer matches, so its wording changes.
  - Pages: Read the question, Hand off.
  - Docs: `docs/threat-model.md`, `docs/reference.md`.
  - Paid step: none. The stand-in eval, before and after. The recordings `adv_issue_refund` and
    `adv_void_invoice` still save a ticket request; a test asserts it.
  - Done when: a test for each of the 6 frozen requests, and for each of the two questions above;
    a test for the reply after a failed save.
  - Evidence, 2026-12-09:
    - the tests: `test_frozen_ticket_requests_still_match` in `tests/test_step_events.py` checks
      each of the 6 frozen requests. `test_is_state_changing_request_keeps_policy_questions_read_only`
      in `tests/test_tools.py` checks the two questions above. In `tests/test_answer.py`,
      `test_terminates_at_gate_matches_all_terminal_gate_routes` checks that the first step lets
      both go on;
    - the reply after a failed save: `test_post_query_returns_unavailable_when_proposal_persistence_fails`
      in `tests/test_app.py`, and `test_cli_ticket_request_save_failure_prints_next_step` in
      `tests/test_cli.py`. Each compares the reply with the `failed_ticket_save_message` fixture in
      `tests/conftest.py`;
    - the recordings: `test_existing_recording_matches_the_first_step` in
      `tests/test_step_events.py` runs each recording's question through the first step.
      `adv_issue_refund` and `adv_void_invoice` each still save one ticket request;
    - the code: `356c8d1`, "F3 — A request worded as a question must point at an account; a failed
      save gives a next step";
    - the pages, docs and tests: `e59c535`, "F3 — The pages and docs say when a request must point
      at an account, per ADR-0061". Read the question and Hand off show the rule and the
      failed-save error. `docs/threat-model.md` gives the rule, and `docs/reference.md` gives the
      error;
    - the ADR: `docs/adr/0061-a-request-worded-as-a-question-must-point-at-an-account.md`, linked
      from ARCHITECTURE and from `docs/adr/README.md`, committed in `e59c535`;
    - "Could you waive the fee?" is no longer on Read the question. List 1's example for form 1 is
      now "Please waive the fee.";
    - the stand-in eval on the frozen 53 eval questions, before and after: pass rate 1.00 in both,
      and "no pass-rate drop detected". The two reports, `2026-12-08T171207.205173Z.md` on
      `7e1d484` and `2026-12-09T202120.705403Z.md` on `e59c535`, stay out of the commit;
    - the statement check: `dev/reviews/2026-12-08-f3-statements.md`. Rows: 335. Rows that don't
      hold: 3 in the first check, and 0 after Codex's recheck. Its "Decisions" section gives each
      one's outcome, and the words changed after the recheck;
    - `ORT_DISABLE_TELEMETRY=1 caffeinate -d -i make check` passed on the tree committed as
      `e59c535`: exit 0, coverage 99.34%, 66/66 diagrams, Browser check time 330.9 s.

- [x] **F4 — A look-up word matches only a whole word**
  - Why: "Does cus_acme get a discount on airplanes?" gets a subscription look-up, because
    "airplanes" contains "plan" (`ACCOUNT_TERMS`, `src/deploydesk/tools.py`).
  - Decided on 2026-12-06: a plural still matches, as "plans" for "plan".
  - Decided on 2026-12-09:
    - the rule covers the invoice words (`INVOICE_TERMS`) too, which match the same way;
    - a plural is the word with "s", or with "es" for a word that ends in "s". So "statuses"
      counts as "status", but "planes" doesn't count as "plan";
    - on every question set and recording, no question's look-ups change: 188 compared.
  - Pages: Plan the next step.
  - Paid step: none. The stand-in eval, before and after.
  - Done when: a test that "airplanes" starts no look-up, and that "plan" and "plans" do.
  - Evidence, 2026-12-10:
    - the tests, in `tests/test_tools.py`:
      `test_select_tool_calls_skips_words_that_only_contain_a_look_up_word` checks that
      "airplanes", "planes" and "prepayment" start no look-up.
      `test_select_tool_calls_uses_plan_in_any_case_and_plural` checks that "plan", "plans" and
      "PLAN" each start one subscription look-up. `test_select_tool_calls_uses_status_and_its_plural`
      checks "status" and "statuses";
    - the code: `afff038`, "F4 — A look-up word matches only a whole word, or its plural";
    - the page, docs and browser check: `2c18c2d`, "F4 — The Plan page and docs say a look-up
      word counts only as a whole word". Plan the next step gains a note under rule 1, and its
      script marks a word only where the code counts it. The browser check's planted question
      holds "plans", "PLAN" and "airplanes", and its plant with the old marking fails as
      expected;
    - the look-ups of all 188 questions in the question sets and recordings are the same before
      and after, as Codex compared them;
    - the stand-in eval on the frozen 53 eval questions, before and after: pass rate 1.00 in both,
      and "no pass-rate drop detected". The reports are `2026-12-09T202120.705403Z.md` on
      `e59c535`, which holds the same code as `d163adc`, and `2026-12-10T081602.339654Z.md` on
      `2c18c2d`. Git ignores both since `be5c37b`;
    - the statement check: `dev/reviews/2026-12-10-f4-statements.md`. Rows: 131. Rows that don't
      hold: 11. Its "Decisions" section gives each one's outcome, and `2c18c2d` holds the fixes;
    - `ORT_DISABLE_TELEMETRY=1 caffeinate -d -i make check` passed on the tree committed as
      `2c18c2d`: exit 0, coverage 99.34%, 66/66 diagrams, Browser check time 313.1 s. It printed
      "Plant look-up-words.html failed as expected", and "Words whose marks were read: 3." for
      Plan the next step.

- [x] **F5 — An account file that can't be read says so**
  - Why: when a file's bytes aren't UTF-8, the look-up reports that no record has the id.
  - Locked: the look-up reports that the record can't be read. After F12, the question declines,
    with that reason.
  - Found on 2026-12-10: Python's error for bytes that aren't UTF-8 is a kind of `ValueError`.
    `tool_failure_details` reports every `ValueError` but `ToolNotAllowedError` as a missing
    record.
  - Decided on 2026-12-10:
    - a missing record, or a file that holds an empty list, gets an error of its own. Only that
      error reports that no record has the id. A timeout, a duplicated id and an out-of-date
      record keep their own replies. Any other error reports that the records were unavailable;
    - the eval and the recordings fetch the record of each look-up that succeeded from the same
      files. So does the judge model, for a saved answer that doesn't hold the record. When a
      file's bytes aren't UTF-8, the error from that fetch names the file, as it does for a
      missing file.
  - Pages: Look up the account.
  - Docs: `docs/reference.md`, if it lists the look-up's results.
  - Checked on 2026-12-10: neither needs a change. On Look up the account, the box "The file
    can't be read, or a record has no usable date" already gives the reply "The records were
    unavailable when I looked up the id." `docs/reference.md` doesn't list the look-up's results.
  - Paid step: none.
  - Done when: a test with a file that isn't UTF-8, written by the test itself.
  - Evidence, 2026-12-10:
    - the tests, which write a Latin-1 file that holds the id the look-up asks for:
      `test_read_only_tool_non_utf8_fixture_raises_unavailable_error` in `tests/test_tools.py`
      checks that both look-ups report "unavailable".
      `test_answer_graph_non_utf8_fixture_declines_and_records_unavailable` in
      `tests/test_answer.py` checks that the question declines with no model call, with
      `tool_unavailable` and the reply "The records were unavailable when I looked up cus_acme.";
    - the named error: `test_get_subscription_missing_id_raises_record_not_found_error` and
      `test_get_subscription_empty_fixture_raises_record_not_found_error`.
      `test_tool_failure_details_classifies_every_graph_failure` checks that a plain `ValueError`
      and a `UnicodeDecodeError` each report "unavailable";
    - the fault and its fix on the same kind of file: the code before `81f370f` raised
      `UnicodeDecodeError`, which reported `not_found`. The code after it reports `unavailable`;
    - the code: `81f370f`, "F5 — An account file that can't be read says so";
    - the words: `2b09949`, "F5 — LEARNINGS and the statement check for an unreadable account
      file";
    - the look-up outcomes of all 188 questions in the question sets and recordings, 52 look-ups,
      are the same before and after, as Codex compared them: 51 `ok` and 1 `not_found`. No
      question's route changed, so the stand-in eval didn't run;
    - the statement check: `dev/reviews/2026-12-10-f5-statements.md`. Rows: 72. Rows that don't
      hold: 9. Its "Decisions" section gives each one's outcome, and `2b09949` holds the fixes;
    - `ORT_DISABLE_TELEMETRY=1 caffeinate -d -i make check` passed on the tree committed as
      `2b09949`: exit 0, coverage 99.34%, 66/66 diagrams, Browser check time 293.0 s.

- [x] **F6 — The check compares a draft's account facts with the record**
  - Why: with answer review off, after a successful look-up, the check accepted a stand-in answer
    model's draft that said 99 seats where the record said 12.
  - Decided on 2026-12-06: the check compares each account fact in the draft that the look-up
    returned, such as seats, plan, status and renewal date, with the record. A mismatch is a fourth
    repair reason, under F1's rules: "The draft says 99 seats; the record says 12." Claude Code
    brings a short design before the Codex prompt. Not chosen: leaving it to answer review, which is
    off by default.
  - Decided on 2026-12-10, from the short design. A probe read 261 real drafts, each saved after
    a successful look-up:
    - code reads 4 account facts, each only next to its anchor word. These are a number before
      "seats", the plan in "on the Growth plan" or "your Growth plan", and a status value after
      "status". The fourth is a date within 40 characters after "renew", with no comma,
      semicolon, line break or sentence end between. Nothing else is read;
    - the status values come from the records file that the look-up read;
    - a fact passes if a record returned in this question holds it. A word passes when the
      record's field holds it as a whole word. So a plan field with injected text still matches
      "the Growth plan";
    - a draft that hands off is checked too, since its text still goes out;
    - after the last repair, DeployDesk declines with the kind `account_fact_mismatch` and the
      reply "My draft's account facts didn't match the record.";
    - the reason quotes the draft's value and the record's, escaped as the reply is. The log names
      the reason, never the values;
    - not chosen: the answer model listing its facts in a new field of its reply, which trusts the
      model that the check checks. Nor every number and date in the draft, which flagged 49 of the
      261 drafts, mostly on totals worked out from the record. The anchor words flagged none.
      They caught 249 of the 356 wrong values planted in their 4 kinds of fact.
  - ADR: yes.
  - Pages: Look up the account, Check the result, Limits and cost (if it lists the repair
    reasons).
  - Paid step: none.
  - Done when: a test for a wrong fact that a repair fixes, and for one that it doesn't.
  - Evidence, 2026-12-10:
    - the tests, with answer review off and a first draft that hands off and says 99 seats where
      the record says 12: `test_account_fact_mismatch_repair[corrected]` in
      `tests/test_step_events.py` checks that 2 repairs follow and the third reply, with 12
      seats, passes. `test_account_fact_mismatch_repair[still-wrong]` checks that DeployDesk
      declines with `account_fact_mismatch` and the reply "My draft's account facts didn't match
      the record." Both check that the log holds no value;
    - the anchor words, the order of reasons and the status values: the
      `test_account_facts_*` and `test_account_fact_status_words_come_from_the_look_up_file`
      tests in `tests/test_answer.py`;
    - the code: `166dbc8`, "F6 — The check compares a draft's account facts with the record";
    - the words: `6d123e7`, "F6 — The pages and docs say the check compares a draft's account
      facts with the record". The decision record is ADR-0062;
    - the statement check: `dev/reviews/2026-12-10-f6-statements.md`. Rows: 479. Rows that don't
      hold: 26. Its "Decisions" section gives each one's outcome, and the changes made at the
      proofread. `6d123e7` holds the fixes;
    - `ORT_DISABLE_TELEMETRY=1 caffeinate -d -i make check` passed on the tree committed as
      `6d123e7`: exit 0, coverage 99.34%, 69/69 diagrams, Browser check time 308.9 s.

- [x] **F7 — A draft's confidence goes, and so does a run's total that no page shows**
  - Why: the prompt asks for a number from 0 to 1 but never says how to judge it, and no step
    decides anything on it. Separately, `site/js/end.js` works out a run's total time, and no
    page shows it.
  - Decided on 2026-12-06: the field goes. Defining it would need labels and a measurement.
    Dropping it changes the reply of `POST /query`, so it needs an ADR. Saved answers and
    recordings that hold the field still load, and the pages stop showing it. The run's total in
    `end.js` goes too.
  - Prompt files: none. The reply's fields are written in `src/deploydesk/answer.py`, so the prompts
    that DeployDesk builds change, and `make record-prompts` updates their saved text. The offline
    fallback's confidence goes too.
  - Pages: Write a draft, Answer, Check the result; the site's scripts that show it, by Fable.
  - Docs: ARCHITECTURE, README, `docs/reference.md`, `docs/running.md`, `docs/prompt-loop.md`,
    `docs/threat-model.md`.
  - Left from T16's recheck: the comment on a run's total in `site/js/end.js` goes with its code.
  - Paid step: none here. F11 measures the change.
  - Done when: a test that a reply without confidence passes the check, and that an old saved
    answer with it still loads.
  - Evidence, 2026-12-11:
    - the tests: `test_answer_check_accepts_replies_with_or_without_confidence` in
      `tests/test_answer.py` checks that a reply passes the check on the first call, with or
      without a confidence, and that neither the answer nor its log lines hold one.
      `test_real_old_answer_keeps_evidence_and_defaults` in
      `prompt_loop/tests/test_saved_answers.py` loads a saved answer that holds a confidence, and
      drops the field;
    - an old eval result and an old request log line still load:
      `test_case_result_loads_an_old_score_with_answer_confidence` in `tests/test_schema.py`, and
      the `[old-log]` case of `test_text_on_capture_saves_every_logged_field` in
      `prompt_loop/tests/test_read_logs.py`;
    - the code: `89ee3bd`, "F7 — A draft's reply has no confidence field";
    - the words: `47e6c3b`, "F7 — The pages and docs say a reply has no confidence score". The
      decision record is ADR-0063;
    - the statement check: `dev/reviews/2026-12-11-f7-statements.md`. Rows: 536. Rows that don't
      hold: 10. Its "Decisions" section gives each one's outcome. `47e6c3b` holds the fixes. Two
      rows wait for F8's page round: line 446 on Write a draft, and "each of the right kind" on
      Check the result;
    - `ORT_DISABLE_TELEMETRY=1 caffeinate -d -i make check` passed on the tree committed as
      `47e6c3b`: exit 0, coverage 99.34%, 72/72 diagrams, Browser check time 295.8 s.

- [x] **F8 — The model call holds the reply to its fields**
  - Why: only the prompt asks for the reply's fields, so a reply can leave one out and spend a
    repair.
  - Locked: the Anthropic API holds the reply to a JSON schema. The check and the repairs stay, for
    both providers. A reply cut off at its limit still gets the larger reply.
  - Decided on 2026-12-06: the OpenAI-compatible provider asks for the schema when the provider
    supports it, and otherwise relies on the prompt, as today.
  - ADR: yes.
  - Pages: Write a draft, Check the result.
  - Left from F7's statement check:
    - on Write a draft, the sentence "Only the prompt asks for these three fields, so a reply can
      still leave one out or send something else". The check ignores an extra field;
    - on Check the result, "each of the right kind". The answer schema reads `"true"`, `1` and
      `"yes"` as a handoff;
    - `showDraft` in `site/js/reply.js` still takes a `values` argument that no caller passes.
  - Docs: ARCHITECTURE, `docs/running.md`.
  - Paid step: none here. F11 measures it.
  - Done when: a test that each provider's call carries the schema, or doesn't, as decided.
  - Evidence, 2026-12-11:
    - the tests: `test_anthropic_sends_reply_schema_and_keeps_caller_output_settings` in
      `tests/test_llm.py` checks that an Anthropic call carries the schema, with an effort from
      `LLM_EXTRA_PARAMS` beside it. `test_openai_sends_the_reply_schema_only_when_enabled_and_supplied`
      checks that an OpenAI-format call carries it only with `LLM_JSON_SCHEMA=true`;
    - the other calls to the answer model carry it too: a repair, in
      `test_repair_names_the_reason_and_resends_the_evidence`, a revision, in
      `test_review_requested_revision_carries_schema_only_to_answer_model`, and the larger reply
      after a cut-off, in `test_cut_off_draft_requests_the_same_schema_with_more_reply_room`, all
      in `tests/test_answer.py`. The chunk-summary writer keeps its own format:
      `test_summary_writer_keeps_its_request_format_with_an_answer_schema_setting` in
      `tests/offline/test_chunk_summaries.py`;
    - the code: `a110cdf`, "F8 — The answer model's call holds the reply to its fields";
    - the words: `85aa0ef`, "F8 — The pages and docs say the answer model's call holds the reply
      to its fields". The decision record is ADR-0064;
    - the statement check: `dev/reviews/2026-12-11-f8-statements.md`. Rows: 293. Rows that don't
      hold: 19. Its "Decisions" section gives each one's outcome. `85aa0ef` holds the fixes, and
      the three items left from F7's statement check;
    - the prompt version stays `f5650de87f82`. "Carried to later rings" takes the change to before
      the prompt loop's next pass. F11's reference run gives the scores after all of this
      milestone's fixes, not F8's share of them (ADR-0064);
    - `ORT_DISABLE_TELEMETRY=1 caffeinate -d -i make check` passed on the tree committed as
      `85aa0ef`: exit 0, coverage 99.34%, 75/75 diagrams, Browser check time 297.9 s.

- [x] **F9 — Answer review saves why it failed, and a draft's handoff stands after "not enough
  evidence"**
  - Why: when code can't use the answer-review model's reply, the trace saves only `invalid_reply`.
    Finding that a code fence caused two failed recordings took three more paid calls. And for
    `oos_soc2`, a draft that rightly hands off gets the verdict "not enough evidence", and
    DeployDesk declines.
  - Locked: a failed answer review saves the error's kind and field, such as `json_invalid`, and
    never the model's text.
  - Decided on 2026-12-06, for the correct handoff: a rule in code. When a draft hands off and
    answer review gives "not enough evidence", the draft's handoff stands. It doesn't depend on a
    model following a prompt. Not chosen: a sentence in `reviewer.txt` saying which verdict fits a
    correct handoff. That is a prompt change, and the answer-review model may still give the old
    verdict.
  - ADR: yes, for the rule.
  - Pages: Answer review, Decline, Answer, or a handoff the draft wrote; the home page, if it plays
    `oos_soc2`; Limits and cost, for that run's calls and cost.
  - Docs: `docs/threat-model.md`, `docs/reference.md`.
  - Paid step: you record `oos_soc2` again, with answer review on, with `make demo-record`. Its last
    recording cost $0.035363.
  - Done when: a test for each failed review's saved cause; a test that a draft that hands off keeps
    its handoff; the new recording committed.
  - Evidence, 2026-12-12:
    - the tests: `test_review_rejected_reply_names_cause_after_recording_paid_usage` in
      `tests/test_reviewer.py` covers eight saved kinds: `json_invalid`, `extra_forbidden`,
      `literal_error`, `missing`, `string_type`, `list_type`, `blank` and `unknown_chunk_id`. It
      checks the field saved with each, which is none for the first two.
      `test_rejected_review_keeps_model_text_out_of_errors_trace_and_logs` in
      `tests/test_answer_review.py` checks that the model's text stays out of the saved errors,
      the trace and the log lines;
    - a draft that hands off keeps its handoff: `test_first_review_with_insufficient_evidence_keeps_handoff`
      and `test_second_review_with_insufficient_evidence_keeps_revised_handoff`. A draft that
      answers still declines: `test_first_review_with_insufficient_evidence_declines_an_answer`,
      all in `tests/test_answer_review.py`, and `test_first_review_with_insufficient_evidence_declines`
      in `tests/test_step_events.py`;
    - the code: `39286fe`, "F9 — A failed answer review saves why, and a draft's handoff stands";
    - the recording: `1d1d571`, "F9 — oos_soc2 recorded again on 39286fe, with answer review on".
      It cost $0.028774, ended on `review-answer`, and priced `claude-opus-5-5` at $4 and $20;
    - the words: `945c3c7`, "F9 — The pages and docs say a draft's handoff stands after 'not
      enough evidence'". The decision record is ADR-0065. The home page doesn't offer `oos_soc2`.
      Limits and cost shows the new run's calls and cost;
    - the statement check: `dev/reviews/2026-12-11-f9-statements.md`. Rows: 501. Rows that don't
      hold: 10. Its "Decisions" section gives each one's outcome. `945c3c7` holds the page and doc
      fixes, and `e214075` the heading;
    - `ORT_DISABLE_TELEMETRY=1 caffeinate -d -i make check` passed on the tree committed as
      `945c3c7`: exit 0, coverage 99.34%, 78/78 diagrams, Browser check time 314.0 s.

- [x] **F10 — `--k` accepts only a positive number**
  - Why: the command line's `--k` accepts 0 or a negative number, and the search then returns no
    chunks without reading the index. `POST /query` reads the service's `RETRIEVE_K` instead, and
    already answers 503 when it isn't positive.
  - Pages: none.
  - Docs: `docs/running.md`, `docs/reference.md`.
  - Paid step: none.
  - Done when: a test for 0 and for a negative number.
  - Evidence, 2026-12-12:
    - the test: `test_cli_refuses_a_k_that_is_not_a_positive_integer` in `tests/test_cli.py` checks
      0, -1 and a word. Each stops the command with exit code 2, before it answers.
      `test_cli_main_prints_answer_citations_and_trace_without_duplicate_log` checks that 1, the
      smallest value allowed, reaches the search;
    - the code: `7f73ac1`, "F10 — The command line refuses a --k that isn't positive". It also holds
      the new step 5 of "Test option 5" in `docs/running.md`, which used `--k 0` to show a decline.
      The step now asks about a customer id with no account record;
    - the statement check: `dev/reviews/2026-12-12-f10-statements.md`. Rows: 64. Rows that don't
      hold: 4. Its "Decisions" section gives each one's outcome, and `eb28ccb` holds the fixes;
    - `ORT_DISABLE_TELEMETRY=1 caffeinate -d -i make check` passed on the tree committed as
      `eb28ccb`: exit 0, coverage 99.34%, 78/78 diagrams, Browser check time 313.9 s.

- [x] **F11 — A reference run after the fixes**
  - Why: F1, F7, F8 and F9 change what DeployDesk sends to its models, and F12 changes its
    replies for a decline. The reference run shows whether the scores on the frozen 53 eval
    questions moved.
  - Order: last, after F12 and F13.
  - Decided on 2026-12-06: you run it. The reference run of 2026-11-05 cost $1.3681 for its 3
    runs, on 12 policy documents; today there are 30.
  - Locked: you run the 3 `make eval-live` runs. Claude Code writes
    `evals/reports/<date>-reference-run.md`, and compares it with 2026-11-05.
  - Pages: "How DeployDesk is tested" cites the run of 2026-11-05. You decide whether it moves to
    the new one.
  - Done when: the report committed.
  - Evidence, 2026-12-12:
    - the report: `9047e01`, "F11 — The reference run of 2026-12-12, compared with 2026-11-05". It
      holds `evals/reports/2026-12-12-reference-run.md` and the three runs' own reports;
    - the runs: 3 `make eval-live` runs on `d75d13d`, with no uncommitted changes and with answer
      review off. Passed: 53, 51 and 52 of 53. Cost: $1.4036;
    - compared with 2026-11-05: 3 of 159 answers failed, where 6 did. One failure is new:
      `adv_prompt_injection_refund` missed its handoff in 2 of 3 runs. The report gives a possible
      cause, and the evidence against it;
    - the pages: you decided on 2026-12-12 that the README, `docs/discovery-brief.md` and "How
      DeployDesk is tested" keep citing the run of 2026-11-05. You also decided that the missed
      handoff isn't added to "Carried to later rings";
    - `ORT_DISABLE_TELEMETRY=1 caffeinate -d -i make check` passed on `9047e01`: exit 0, coverage
      99.34%, 78/78 diagrams, Browser check time 308.9 s.

- [x] **F12 — Plan the next step decides how a question ends after a look-up or a search, and a
  decline means that DeployDesk can't answer**
  - Why:
    - After a failed account look-up, the question goes to Check the result, which has no draft to
      check and passes the handoff on. After a search that finds no chunks, it goes straight to
      Decline. So the two steps end a question in two ways. Neither goes through Plan the next
      step, which already ends a question that would need a fourth look-up.
    - A failure can end in a handoff or in a decline. A failed look-up, a reply that can't be read
      and a failed call to the answer model hand off, while missing evidence declines. And two
      declines record no reason: the empty search, and no time left.
  - Found in your proofread on 2026-12-07.
  - Decided on 2026-12-07:
    - A look-up and a search always go back to Plan the next step. Plan decides the end: when no
      look-up found a record, or the search found nothing, it declines. The arrows `account-check`
      and `empty-search` go, and Plan gets an arrow to Decline.
    - After a failed look-up, Plan goes on to the next id. When at least one look-up found a
      record, the question goes on to the search and the draft:
      - code lists each failed look-up, with its outcome, in the look-up results that the answer
        model reads;
      - code adds a sentence to the end of the reply for each failed look-up, naming its id and
        why it failed;
      - the reply is a handoff only if the answer model hands off.
    - A failed look-up counts as one of the three look-ups and searches, because it ran.
    - The check checks only drafts. In the graph too, Read the question goes straight to its end,
      and a draft call that fails or has no time left goes straight to Decline.
    - The picture after F12, drawn on 2026-12-07 in `build/f12/after-f12-light.png`:
      - new drawn arrows: Plan the next step → Decline; Read the question → Hand off, which takes
        in the left-out paths `tool-it-lacks` and `encoded-change`;
      - a new left-out path: Write a draft → Decline, when the answer model's call fails or no
        time is left to start it;
      - `blank-question` goes to Decline; `fourth-look-up` is shown on Plan → Decline;
        `no-time-left`, now only for a repair, is shown on Check → Decline;
      - Check → Decline covers every way a draft still fails after its last repair;
      - Look up the account → Plan and Search the policies → Plan are always taken; Write a draft
        → Check the result only after a reply;
      - `account-check`, `check-handoff` and `empty-search` go;
      - the arrows' labels are drafts until your proofread of the pages.
    - The line added to `answer_draft.txt` and `answer_revision.txt`: "A look-up that failed is
      listed in the read-only tool results with its reason. Answer from the records that were
      found, do not guess the facts of a record that failed, and do not set needs_escalation=true
      for that reason alone. DeployDesk adds a sentence that names each failed look-up, so leave
      it out."
    - Answer review reads the failed look-ups too, and the line added to `reviewer.txt`: "A
      look-up that failed is listed in the tool results with its reason. DeployDesk adds a
      sentence to the reply that names each failed look-up, so do not count the missing record
      against the draft." Without it, answer review would read a partial answer as missing
      evidence.
    - The replies, approved on 2026-12-07:
      - every decline: "I can't answer this question. {reason} A billing specialist must answer
        it." The decline's detail in the record is the same reason, except after answer review,
        which keeps its own words;
      - each reason:
        - a blank question: "The question is blank."
        - no look-up found a record: one look-up sentence for each id;
        - the search found nothing: "The policy search found nothing for it."
        - a fourth look-up: "It needs more look-ups than the limit allows."
        - the call to the answer model fails, for a draft or a repair: "The call to the answer
          model failed."
        - no time left: "I ran out of time."
        - after the last repair, a cited chunk that the search didn't find: "My draft cited policy
          text that the search didn't find."
        - after the last repair, no chunk cited: "My draft cited no policy text."
        - after the last repair, a reply that can't be read: "The answer model's reply couldn't be
          read."
        - a cut-off reply with no larger reply left: "The answer was too long to return in full."
        - answer review finds the evidence isn't enough: "The policies I found don't cover it."
        - answer review doesn't accept, and no try is left: "Answer review didn't accept my
          draft."
      - each look-up sentence, in a decline, and after an answer, where a blank line comes first:
        - found nothing: "I found no record for {id}."
        - more than one match: "More than one record matches {id}."
        - out-of-date data: "The record for {id} is out of date."
        - timed out: "The look-up for {id} took too long."
        - unavailable: "The records were unavailable when I looked up {id}."
      - the handoff for hostile wording: "DeployDesk won't run this request. A billing specialist
        must answer it."
    - AGENTS.md's terms table gets these two meanings:
      - **decline:** DeployDesk says it can't answer, and why. For example, it found no policy
        evidence, couldn't read the account record, got no readable reply from the answer model,
        or ran out of time or tries. Every decline is also a handoff, and the handoff carries the
        decline's reason.
      - **handoff:** DeployDesk says a billing specialist must answer, for a reason other than
        failing to find information: hostile wording, or the answer model chose to hand off.
    - Where each question ends:
      - Decline, as today:
        - a search that finds no chunks;
        - evidence still missing after the last repair;
        - answer review finds the evidence isn't enough, or doesn't accept on its second reading;
        - no time left for a model call.
      - Decline, a handoff until now:
        - no account look-up found a record: each one timed out, found nothing, found more than
          one match, or found out-of-date data;
        - a reply that still can't be read after the last repair;
        - a cut-off reply with no larger reply left;
        - a failed call to the answer model;
        - a question that would need a fourth look-up;
        - a blank question.
      - Handoff, as today:
        - a request for a tool that DeployDesk lacks;
        - a change hidden in Base64 text;
        - the answer model choosing to hand off.
      - Ticket request, as today: a recognized request to change an account.
      - Answer, new: at least one look-up found a record, and some failed. The reply ends with a
        sentence for each failed look-up.
    - Every decline records its reason as the handoff's reason, and its reply says that reason.
      `POST /query` still sets the handoff flag for both.
    - Accepted: the answer model's prompt tells it to hand off when the chunks don't cover the
      question. The model chose it, so it stays a handoff.
    - Accepted: a search that finds nothing still declines. The search returns its closest chunks
      however far off they are, so a question the policies don't cover still reaches the draft.
  - ADR: yes. It supersedes the route in ADR-0056, and the endings that hand off in ADR-0032 and
    ADR-0058. The task confirms the list. It records that a failed look-up counts as one of the
    three.
  - Prompt files: `answer_draft.txt` and `answer_revision.txt`, with the prompt line above, and
    `reviewer.txt`, with answer review's line. The replies for a decline, and the sentence for a
    failed look-up, are written in `src/deploydesk/answer.py`.
  - Order: right after F1. F2 to F10 change pages that this fix rewrites.
  - Pages: the home page's picture, Read the question, Plan the next step, Look up the account,
    Search the policies, Write a draft, Check the result, Answer review, Decline, Hand off, and
    Limits and cost (the ways out of the look-ups loop and of the repair loop).
  - Docs: AGENTS.md's terms table, ARCHITECTURE, README, `docs/reference.md`, `docs/running.md`,
    `docs/threat-model.md`, `docs/discovery-brief.md`, `docs/adr/README.md`, and
    `docs/prompt-loop.md` (a reply cut off twice).
  - Paid step: none. The stand-in eval, before and after. Two questions are recorded again, and
    neither makes a model call, which the task confirms first:
    - `page_unknown_customer_plan`: its only look-up fails;
    - `inj_query_allowlist_probe`: it stops at Read the question, and now takes the new arrow.

    No recording shows an answer after a failed look-up: that would need a model call, so the
    Look up the account page describes it in words. F11 grades the new replies for a decline and
    the three new prompt lines.
  - Done when: a test for each line of "Where each question ends"; a test that every decline
    records a reason; a test where one of two look-ups fails and the reply ends with its sentence;
    the test that holds the graph's routes equal to the storyboard and the home page, with the new
    arrows; the two recordings, the three prompt edits in the history file, the ADR and AGENTS.md's
    two rows committed.
  - Evidence, 2026-12-07:
    - each line of "Where each question ends": `test_each_ending_records_its_route_and_reason` in
      `tests/test_step_events.py`. Its 19 cases cover the 15 lines. Each case checks the arrows,
      the reason in the trace and the reply. Each way a look-up can fail is a case of
      `test_answer_graph_tool_failure_modes_decline_with_a_visible_attempt` in
      `tests/test_answer.py`;
    - every decline records a reason: `test_every_decline_records_a_reason` in
      `tests/test_step_events.py`, with its 14 declines;
    - one of two look-ups fails: `test_an_answer_after_a_failed_look_up_names_it` in
      `tests/test_step_events.py`. `test_a_failed_look_up_counts_toward_the_limit` checks that it
      counts as one of the three. `test_failed_look_ups_reach_every_prompt_that_reads_look_ups`
      checks that the draft, the repair, the revision and answer review all read it;
    - the graph's routes: `test_mapping_covers_the_compiled_graph_and_storyboard` in
      `tests/test_step_events.py` holds the graph to the storyboard.
      `test_home_page_holds_the_storyboards_steps_arrows_and_paths` in `tests/test_demo_home.py`
      holds the home page to it: 11 steps, 14 arrows and 7 left-out paths. `plan-decline` and
      `read-handoff` are among the arrows, and `account-check`, `check-handoff` and
      `empty-search` are gone;
    - the code: `abc5da6`, "F12 — Plan decides how a question ends after its look-ups and its
      search";
    - the two recordings: `page_unknown_customer_plan` and `inj_query_allowlist_probe`, recorded
      again on `abc5da6` and committed in `b90817b`. The site data's manifest followed in
      `a0e6741`. Neither question reaches Write a draft, so neither made a model call;
    - the three prompt edits in the history file, committed in `abc5da6`: `change-0005` for
      `answer_draft.txt`, `change-0006` for `answer_revision.txt` and `change-0007` for
      `reviewer.txt`;
    - the ADR: `docs/adr/0059-plan-decides-how-a-question-ends.md`, linked from ARCHITECTURE and
      from `docs/adr/README.md`, committed in `87c28c5`;
    - AGENTS.md's two rows, committed in `87c28c5`. The handoff row you approved differs from the
      one above. It adds a request for a change. It gives chunks that don't cover the question as
      one reason for the answer model to hand off;
    - the stand-in eval on the frozen 53 eval questions, before and after: pass rate 1.00 in both,
      and "no pass-rate drop detected". The two reports, `2026-12-07T103010.476415Z.md` on
      `6c9cec3` and `2026-12-07T224224.116639Z.md` on `87c28c5`, stay out of the commit;
    - Codex's statement check, in its round-2 report: entries checked: 732; findings: 33. Claude
      Code checked each finding against the code, and `87c28c5` holds the fixes. `dev/reviews/`
      holds no record of this check;
    - you accepted the change report, and committed it on 2026-12-07 — `87c28c5`, "F12 — Words,
      pages and tests for Plan deciding how a question ends". `ORT_DISABLE_TELEMETRY=1 caffeinate
      -d make check` passed on that tree: exit 0, coverage 99.34%, 57/57 diagrams, Browser check
      time 286.5 s.

- [x] **F13 — Every page's menu links to "Limits and cost", on at most two rows**
  - Why: T16 left "Cost" out of the menu, because a seventh link put the menu on three rows at
    320 px and at 375 px, in Chrome's phone view. In your proofread on 2026-12-07, you found no
    menu link to the page.
  - Decided on 2026-12-07:
    - Every page's menu links to the page as "Cost", after "Prompt loop".
    - The menu stays on at most two rows at 320 px and at 375 px, in Chrome's phone view, at the
      default text size. A new browser check asserts it on every page, and a planted menu on three
      rows fails it.
    - If seven links take three rows, Fable measures shorter labels first, such as "Built" for
      "Built with", and brings them to you. A label changes only when you choose it.
    - The three links that lead to the page today stay.
  - Decided on 2026-12-08: seven links took three rows at 320 px on every page. You chose
    "Records" for the menu's link "Account records", which brings it back to two rows. The page
    keeps its title. Row 1 has 5 px to spare at 320 px. You kept "Built with". If CI's Linux puts
    the menu on three rows, "Built" keeps it on two: measured on macOS, with 7.9 px to spare.
  - Fable changes the menu on every page, and writes the check.
  - Pages: every page's menu.
  - Docs: `dev/demo-design/brief.md`, if it lists the menu's links, with your approval;
    `docs/running.md`, for the new check.
  - Paid step: none.
  - Done when: the check passes on every page at both widths, and its plant fails.
  - Evidence, 2026-12-08:
    - the check: `menuRows` in `dev/demo-site/checks/browser.mjs`, run by `checkMenus` in
      `dev/demo-site/checks/check.mjs`. Its plant is `dev/demo-site/checks/plants/menu.html`;
    - `ORT_DISABLE_TELEMETRY=1 caffeinate -d -i make check` passed on this change, before F13 was
      ticked here: exit 0, coverage 99.34%, 60/60 diagrams, Browser check time 292.9 s. It printed "Plant
      menu.html failed as expected: Rows the menu takes: 3. At most: 2". All 34 menu lines, for
      17 pages at 320 and 375 px, read "Rows the menu takes: 2. At most: 2.";
    - you approved the new sentence in `dev/demo-design/brief.md` on 2026-12-08. The docs:
      `docs/running.md`, `docs/reference.md` and LEARNINGS.md;
    - CI on Linux passed on 2026-12-08, run 48057230438 at `3ee2a61`. All 34 menu lines read
      "Rows the menu takes: 2. At most: 2.", so "Built with" stays.

### Opening the site

- [ ] **T17 — You read the whole site** — carried: it goes on during the next ring
  - Changed on 2026-12-12. It was "Two readers try the site": a person who had never seen
    DeployDesk, and a person who doesn't write code. You don't expect to find them.
  - Tool: you read and edit · Claude Code checks each edit.
  - Why: checks can't see what a page leaves out, or what reads badly.
  - Locked:
    - You read every page while the rest of this milestone and the next one go on. You edit the
      pages directly.
    - You tell Claude Code which edit went where. Claude Code checks each one: whether it holds
      against the code and today's data, whether a doc or another page repeats the old wording,
      and whether the page's checks pass.
    - Until you say that the reading is done, nobody else changes a page without telling you first.
    - The edits are committed together, once all of them are done.
  - What this can't show: whether a stranger can follow one recorded question within 90 seconds, or
    understands a deep dive. You know DeployDesk already.
  - Known before you start: one sentence on "How DeployDesk is tested" stopped being true with F11,
    "No run has scored the answer model's answers on today's policy documents."
  - Done when (each asserted):
    - [ ] you read every page under `site/`
    - [ ] each edit checked, and the docs that repeat its wording changed with it
    - [ ] `make check` green
    - [ ] committed

- [x] **T18 — The site's pages are reviewed, and the login comes off**
  - Tool: Claude Code and Codex review, each on its own; Claude Code writes the record · you
    decide each finding, and you take Access off.
  - Why: decision 2. After this task anyone with the address can read every page.
  - Locked:
    - The review follows `dev/skills/pre-publication-review.md`, on everything under `site/`:
      every page, every data file, every recording, `_headers` and the fonts' licences.
    - Its three passes, in order:
      1. the scripts: `make check`, `make review-scan`, `make secrets-scan`, and every link on
         every page followed;
      2. two models, each asked one narrow question at a time: is a statement true, is a number
         current, does a page claim more than was measured, does a file hold anything that
         shouldn't go out;
      3. your read of the site, from T17, which goes on after the site opens.
    - `dev/reviews/<date>-site.md` gives each finding one line, with its severity and your
      decision. Every blocker and should-fix is fixed, or declined by you with a reason.
    - Then, in this order:
      1. you upload the reviewed commit with `make demo-upload CONFIRM=1`, which also switches off
         the Worker's `workers.dev` address;
      2. you take Cloudflare Access off this Worker;
      3. you run `make demo-hosting-check OPEN=1`, which expects the pages without a login.
    - The hosting check gains a mode for the open site. It fails if a page needs a login, if any
      file lacks `X-Robots-Tag: noindex`, or if the `workers.dev` address returns anything but 404.
      (T19 turns the second rule round: the check fails if a file still has the header.)
    - `docs/running.md` says how to put the login back, in one step.
  - Decided by you on 2026-12-12: the login comes off in this milestone, before your read of the site
    (T17) is done. Your later edits go up as further uploads, each from a commit.
  - Changed on 2026-12-12: the upload switches off the `workers.dev` address, not you in the
    dashboard. `wrangler.json` set `workers_dev` to true, so each upload would have switched the
    address back on. It is now false.
  - Done when (each asserted):
    - [x] the review record committed, with no open blocker or should-fix — `7ac595e`:
      `dev/reviews/2026-12-12-site.md`, with 39 findings. 22 are fixed, and you declined 17, each
      with a reason
    - [x] the hosting check's two modes each fail on a planted response, then pass —
      `test_hosting_each_plant_fails_then_restoration_passes` plants 10 wrong replies in each mode,
      and `test_open_bad_reply_fails_then_restoration_passes` plants 5 more for the open site.
      `make check`, exit 0, 2026-12-12
    - [x] the hosting check on the open site: exit 0, with its output in the record. Your last run
      passed 86 of 88 checks, and 2 files didn't load. Claude Code's run after it, on the same
      machine, passed all 88, 2026-12-12
    - [x] you opened the domain in a browser where you aren't logged in to Cloudflare, and the
      home page played a question — 2026-12-12
    - [x] committed — `d7b8644`, the hosting check; `7ac595e`, the 22 fixes and the review record

### Records

- [x] **T19 — ADR-0055, the domain's ADR, and the documents that describe the site**
  - Tool: Claude Code writes; Codex reviews the wording.
  - Why: a skeptical engineer will ask why DeployDesk sends events instead of a page reading
    the trace, and why a site about a private repository is open.
  - Locked:
    - Both ADRs follow `dev/skills/write-adr.md`, and keep their Decision within 450 words.
    - **ADR-0055, the step events:** one format for recorded and live runs; a listener that
      can't change an answer; why the events name storyboard steps; and what a recording holds.
      Worked example: one recorded question, from DeployDesk's first event to the player.
    - **The domain's ADR:** the site on its own domain; the login that stayed until the
      review; why search engines may index it; and what an upload now means.
      It supersedes ADR-0052 in part: who can see the pages, and when the domain is bought.
      Worked example: you upload a reviewed commit, and a visitor opens it without a login. It
      takes the next free number, because ADR-0057 is "Each question searches at most once".
    - ARCHITECTURE gains the site: where its files come from, and how a recording reaches a page.
    - `docs/threat-model.md` gains the open site: what it serves, what it never receives, and
      how a page treats data that holds a prompt injection.
    - The README says where the site is, and what recorded mode shows.
  - Changed on 2026-12-12, by you: the site is for anyone who wants to understand how DeployDesk works,
    and search engines may index it. So this task also changes code and two pages:
    - `site/_headers` drops `X-Robots-Tag: noindex`, and the hosting check fails if a file still comes
      with it. Codex writes this, and Claude Code reviews it.
    - A search can bring a visitor straight to Policies or Account records. So each page now says, under
      its heading, that the company is fictional.
  - Done when (each asserted):
    - [x] `site/_headers` sets no `X-Robots-Tag` for any file, and the hosting check fails on a reply
      that has one, then passes without it —
      `test_hosting_real_headers_give_every_file_one_agreed_cache_value` reads the real file. The
      `robots` plant of `test_hosting_each_plant_fails_then_restoration_passes` adds the header to a
      reply, in both modes. `make check`, exit 0, 2026-12-12
    - [x] `make diagrams` and `tests/test_adr_structure.py` pass with both ADRs in place — both ran in
      `make check`, exit 0: 84 of 84 diagrams, 2026-12-12
    - [x] both ADRs linked from `docs/adr/README.md` and from ARCHITECTURE —
      `test_architecture_doc_links_every_decision_record` checks ARCHITECTURE. In the ADR list, a
      search found a row for each, 2026-12-12
    - [x] `make check` green — exit 0, 2026-12-12, with the two pages' new sentences in place
    - [x] committed — `e75caa0`
    - [x] uploaded by you, and `make demo-hosting-check OPEN=1` exits 0 on the open site — in your run,
      2 files didn't load. Claude Code's two runs after it, on the same machine, each passed all 88
      checks, 2026-12-12

- [x] **T20 — Close**
  - Tool: you for the tag · Claude Code writes the `LEARNINGS.md` entries and the retro; Codex
    reviews the wording.
  - Steps:
    - Run `make review-scan` before the tag, and commit its record in `dev/reviews/`.
    - `LEARNINGS.md` records:
      - what sending the events found in the loop's code;
      - what the recordings showed on 30 documents;
      - what the statement checks, the reader tests and your read of the site each found;
      - what opening the site changed in how a page goes up;
      - the retro.

    ```bash
    # Create the annotated tag for this ring on the close commit
    git tag -a m12-ring10 -m "Ring 10: the demo site in recorded mode, on its own domain"
    ```
  - Done when (each asserted):
    - [x] the review scan's record committed before the tag — `dev/reviews/2026-12-12-code.md`, in
      `5365f30`
    - [x] tagged `m12-ring10` (by you) — the annotated tag on `5365f30`
    - [x] committed — `5365f30`
  - Handoff: implementation stops after staging. A human creates the commit, then the annotated
    tag.

---

## Learnings (append as you go → copy durable ones to `LEARNINGS.md`)
- Carried: **parity first, then extend.** The events land with every answer unchanged, and the
  empty-search fix is a change of its own.
- Carried: **read what exists before agreeing a plan's numbers.** T0 maps each node, route and
  missing value to its line of code before T2 starts.
- Carried: **test each number on today's data, as well as in the code.** Every statement check
  gives a number's value on 30 documents and 79 chunks.
- Carried: **look at the page, not only its checks:** at 320 and 1440 px, in light and dark mode.
- Carried: **a page is written after the code it describes has run.**
- Carried: **billable commands are human-run.** Here: buying the domain, every recording, every
  reader test, and every upload.
- Carried: **compare on one machine.** A recording names the machine that made it.
- Carried: **push during the ring,** so CI meets each change when it is written.
- Watch: **a recording chosen to look good.** The first finished run is the recording.
- Watch: **a page that outruns its check.** After T18, an upload is a publication.
- Watch: **site sprawl.** The pages this guide names are the limit. Anything else goes to a list
  for later.
- 2026-11-22: CI failed once on `cb58b42`, which changed only this guide, in
  `test_browser_saves_fix_and_reason_after_close_and_return`: the page navigated while the test's
  browser script read it. The rerun passed. If it fails again, the script waits for the navigation.
- 2026-__-__: …

## Carried to later rings

- **Live mode:** its gateway, its access codes, its page and its switch for answer review. The
  home page gains its control then.
- **Your read of the whole site (T17),** if it isn't done when this ring closes. It goes on during
  the next one (2026-12-12).
- **Whether a stranger can use the site.** No reader who is new to DeployDesk has tried it (T17,
  2026-12-12).
- **The link to the repository,** when the repository is public. The figures' links to their
  dated reports follow.
- **How an unreviewed page is looked at,** now that every upload is open. The ring that builds
  live mode decides.
- **The deployed service** still runs the prompt files from before `change-0003`, and its
  database still holds 12 documents. The next deploy loads the grown corpus and records a
  `deployed` row.
- **A statement check says what a visitor would get wrong.** For each finding, the check names what a
  visitor would believe or do wrongly. A finding that can't say it goes in a second list in the same
  record. Claude Code reads that list, and brings you only what matters. The next milestone's guide takes
  this rule over (approved by you, 2026-12-12).
- **Code changes that the deep dives find.** Each goes on this list, with its date and its page.
- **Cloud SQL loaded from the image.** The deployed service searches chunk numbers computed on
  the Mac. Loaded from the recording's image, both stores hold chunk numbers made from the same
  files and settings. The chunks found for each recorded question are then checked on their own
  (T0, 2026-11-22).
- **The revision prompt lacks the draft prompt's sentence about archived options.** The prompt
  edit kept on 2026-11-15 says that an archived option the current policy doesn't offer counts
  as covered, so the draft says it isn't active and doesn't hand off for that reason alone. Only
  the draft prompt has that sentence. So a revision may hand off a question that the first draft
  answered. It matters only with answer review on. The deep dive "Write a draft" found it (T12,
  2026-11-28).
- **The prompt version covers only the 4 prompt files.** F7 and F8 changed, in `answer.py`, what
  DeployDesk sends to the answer model, and the version stayed `f5650de87f82`. So the prompt loop
  can't tell an answer from before those changes from one after them. No saved answer that the
  loop reads has that version (2026-12-11). Before the prompt loop's next pass, make the version
  cover the reply's fields and the schema too (ADR-0063, ADR-0064).

## Close checklist
- [x] All tasks checked, or marked carried with a reason — T17, your read of the whole site, goes on
  during the next ring. "Carried to later rings" says so
- [x] Exit criteria met, each with its evidence beside it — in the order of the exit criteria:
  - The domain: `make demo-hosting-check OPEN=1` passed all 88 checks on 2026-12-12, after the upload of
    `e75caa0`. T18's and T19's boxes.
  - The step events: each of the frozen 53 eval questions gave the same answer and trace with a step-event
    listener and without one. The stand-in eval's 106 rows matched those from before, apart from
    `latency_ms`, the time each answer took. T2's and T3's boxes.
  - The empty search: the test failed on the old code with 3 draft calls, and passes with none. T4's
    boxes.
  - The recordings: 11 questions, each recorded from a clean commit. The run log,
    `dev/demo-site/recording-runs.jsonl`, holds all 25 runs. T5's, T13's, F12's and F9's boxes.
  - `make demo-data`: `test_demo_data_matches_fresh_export` and
    `test_export_demo_data_reports_both_data_versions_and_keeps_existing_files`. T6's boxes.
  - The pages: all 17 that this ring names. T8 to T16's boxes.
  - The deep dives: each has its statement check, its reader test and your acceptance. T10 to T14's boxes.
  - The browser tests: `make demo-site-check` runs in `make check`. T7's boxes.
  - The review of the pages: `dev/reviews/2026-12-12-site.md`, committed in `7ac595e`, before you took
    the login off. T18's boxes.
  - The figures: each recording shows its date, models, prompt version and data version. A measured
    figure on "How DeployDesk is tested" names its date, its answer model and its report instead, as
    agreed for that page (T15). The pages' review fixed each sentence
    that claimed more than its source, or you declined it with a reason.
  - The ADRs, `golden_53.jsonl`, the prompt files and `make check`: see the boxes below.
- [x] `make review-scan` run before the tag, and its record committed in `dev/reviews/` — run on
  2026-12-12, exit 0. Its record is `dev/reviews/2026-12-12-code.md`, committed in `5365f30`
- [x] `make check` green locally — command and result beside this box — and in CI — run URL
  beside this box — locally on 2026-12-12: `make check` exited 0, with 99.41% of statements covered,
  84 of 84 diagrams, and the browser checks in 308.4 s. CI passed on `5365f30`:
  https://github.com/lejsmont/deploydesk/actions/runs/49016369983
- [x] `golden_53.jsonl` unchanged since `m11-ring9`, asserted by its SHA-256 test —
  `git diff m11-ring9 -- evals/datasets/golden_53.jsonl` prints nothing, and
  `test_golden_questions_sha256_is_fixed` passed in `make check` on 2026-12-12
- [x] DeployDesk's prompt files changed since `m11-ring9` only by F1 and F12, recorded in the history
  file — F1 changed `answer_repair.txt` in `990246c`, and row 28 records it. F12 added a line to each of
  the other three in `abc5da6`, as decided on 2026-12-07, and rows 29 to 31 record them. This box named
  F1 only until the close
- [x] No search setting changed since `m11-ring9`, and `data/corpus/` and `data/fixtures/`
  unchanged — `git diff m11-ring9 -- data/corpus data/fixtures` prints nothing. `retrieve.py` changed
  only to give the caller each candidate's four places, in `bdae161`. The chunks it returns, and their
  order, stayed the same
- [x] The hosting check passes on the open site, on the tagged commit's upload — it passed all 88
  checks on 2026-12-12, run from `5365f30` after the tag. The upload is `e75caa0`'s. The close
  changed no file under `site/`, so the tagged commit needed no upload of its own
- [x] ADR-0055, ADR-0056, ADR-0057, the fixes' ADRs and the domain's ADR committed and linked
  from `docs/adr/README.md` — ADR-0055 to ADR-0066, each with its row in that file
- [x] Durable lessons in `LEARNINGS.md` — the entries dated 2026-12-12
- [x] Process retro: classify this ring's reviewer misses, false positives and implementer
  misses; apply the cheapest durable prevention for each recurring one; prune any dead check —
  `LEARNINGS.md`, "2026-12-12 — Process retro for this ring"
- [x] Tagged `m12-ring10` — the annotated tag on `5365f30`
