# Milestone 13 — Ring 11: Live mode on the demo site, and the repository public

**Ring / deliverable:** Ring 11 — live mode on `deploydesk.dev`, behind access codes, then the
repository open to anyone.

In **recorded mode**, a visitor watches a run that DeployDesk already made. In **live mode**, a
visitor with an access code asks DeployDesk a question and watches it go through the same loop
while DeployDesk answers. Each live question calls the answer model, so it costs money. Live mode
must never let a visitor without a code, or a burst of requests, spend more than its limits allow.

This ring produces:
- **a streaming route on DeployDesk.** It sends each step event as the step happens, then the
  answer. The answer is the same as `POST /query` gives;
- **answer review per request,** off by default, and a limit on a question's length;
- **ticket requests that are kept nowhere** when a live question asks for a change;
- **the gateway:** a small service on Cloud Run between the page and DeployDesk. It checks the
  access code, the code's allowance, the month's spending, the rate of runs and where the request
  comes from, and it slows anyone who guesses codes. Then it calls DeployDesk and streams its
  events back;
- **the site's Worker passes live requests on.** Requests under `/live/` go to the gateway, behind
  Cloudflare's rate-limit rule, and every other request is served from `site/` as today;
- **access codes, allowances, spending and the switch for live mode in Firestore,** with commands
  that you run to create a code, revoke one, and switch live mode off and on;
- **a local live stack,** so the browser checks and your look at a live-mode page need no paid
  call and no upload;
- **the switch on the home page,** Recorded or Live, and the code form that comes first;
- **a live run through the loop,** with the 10 predefined questions, a box for the visitor's own
  question, the answer review switch, the allowance left, and each run's time and cost;
- **two deployments:** DeployDesk's live service, which searches the index built into its image,
  and the gateway;
- **the review of the repository,** then live mode and the repository open together;
- **ADRs,** from the next free number: the streaming route; the gateway, its codes and its
  limits; the live service and its ticket requests; and the repository open, with the site linking
  to it.

What this ring leaves alone:
- DeployDesk's prompt files, apart from the sentence about archived options that T3 gives the
  revision prompt (Carried from milestone 12; agreed at kickoff, 2026-12-13). That change is one
  prompt edit, recorded with `make loop-record-edit`;
- the answer graph's steps and routes. Live mode adds a way to carry the events, not a step;
- the policy documents, the account records and the summary lines;
- the frozen 53 eval questions in `golden_53.jsonl`, and every search setting;
- the recordings, unless a page needs a new one;
- question categories and choosing the answer model per request, which are later rings.

**What this ring is trying to find out.**

> Can a visitor with a code watch DeployDesk answer their own question as it happens, through the
> same loop as a recording, while no visitor without a code, and no burst of requests, can make it
> spend more than its limits? And does the repository hold up when anyone can read it?

T5, T8, T9, T12 and T14 check the first question. T13 checks the second.

**Why, from evidence rather than intuition.**
- **No step event leaves DeployDesk's web service today.**
  - `answer_with_trace` in `src/deploydesk/answer.py` takes an optional `listener`.
    `POST /query` in `src/deploydesk/app.py` calls it without one, and returns `run.answer` in one
    reply after the last step.
  - ADR-0055 left the way to carry events to a browser open: "This record doesn't choose one.
    Whatever it is, the listener must return at once."
- **The web service has one key and one process.**
  - `require_api_key` in `src/deploydesk/auth.py` checks one `X-API-Key`, which Option 4 of
    `docs/running.md` reads from the secret `deploydesk-api-key`.
  - `PerKeyRateLimiter` keeps its counts in the process. Its docstring says: "A multi-instance
    deployment must replace this limiter with shared state before increasing its instance count."
    So Option 4 deploys with `--max-instances 1`. The defaults are 30 requests in 60 seconds
    (`src/deploydesk/config.py`).
  - Every live run will reach DeployDesk under the gateway's one key, so that limit caps all live
    traffic together.
- **A request can't choose answer review, and a question has no length limit.**
  - `configured_reviewer_llm_settings` in `config.py` turns answer review on for every request
    when `REVIEWER_MODEL` is set, and off when it is blank.
  - `QueryRequest.question` in `app.py` has `min_length=1` and no maximum.
- **A ticket request needs the database.**
  - `get_proposal_store` in `app.py` returns a `PostgresProposalStore`, which reads `DATABASE_URL`
    when a question asks for a change.
  - A service that searches its image's index has no database. There, a request for a change
    would fail with the reply that ticket requests can't be saved (F3 of milestone 12,
    `test_post_query_returns_unavailable_when_proposal_persistence_fails`).
  - `dev/demo-design/questions.md` left requests for a change out of live mode: "the work that
    builds it decides whether it may".
- **The deployed service searches the database, and is behind the repository.**
  - Option 4 deploys `deploydesk` with `VECTOR_STORE=pgvector`, `LOG_ANSWER_TEXT=true`,
    `REQUEST_DEADLINE_SECONDS=120` and `--no-allow-unauthenticated`.
  - It runs the prompt files from before `change-0003` and none of milestone 12's changes, and its
    Cloud SQL database holds the 12-document load (Carried from milestone 12).
  - The `Dockerfile` already builds the Chroma index from today's files (`ingest_corpus()`), and
    downloads the bge-small search model at build time. Milestone 11's parity check compared that
    index with pgvector inside one image.
- **The site can't call anything today, and its documents say so.**
  - `site/_headers` sends `default-src 'self'; base-uri 'none'; form-action 'none';
    frame-ancestors 'none'; object-src 'none'`. A request to the gateway's address would be
    blocked.
  - The site's Worker only serves files: `dev/demo-design/hosting/wrangler.json` names an `assets`
    folder and no script.
  - `docs/threat-model.md`, "The demo site", says: "The site has no form, and no place to type a
    question or an account's details." It says the scripts use neither local storage nor session
    storage, that "No model reads the site", and that live mode "will need a section of its own".
  - The home page keeps the question and the step on screen in its address. A visitor's own
    question must never go there.
  - ADR-0066 asks to revisit it "when the repository becomes public", and "when live mode is
    built, where visitors will ask questions of their own".
- **The player reads a whole recording.**
  - `visitsOf(recording)` and `lengthMs(visits, speed)` in `site/js/run.js` work out every step
    and the run's length before it plays. Each step stays on screen for `READING_MS`, 1500 ms, plus
    the time it really took.
  - A live run arrives one event at a time, and its length is known only at its end.
- **The design already has the switch and the code form.**
  - `dev/demo-design/wireframes/home.html` has a "Mode" choice, Recorded or Live, and a link
    "Open live mode".
  - `dev/demo-design/wireframes/live.html` shows six states: entering a code, choosing a
    question, typing a question, the answer review switch, the allowance left, and live mode
    switched off. Its list of questions tags one as a ticket request.
  - The brief's site map, `dev/demo-design/brief.md`, gives live mode a row of its own.
  - The menu has no room for another link. Since F13 of milestone 12 it takes two rows at 320 px,
    with 5 px to spare on the first.
- **The 10 live candidates were chosen from the run of 2026-11-05.**
  - `questions.md` took them from reference run 1 of 2026-11-05, on 12 policy documents. It says:
    "None of the candidates repeats a recorded question".
  - Two of them, `ans_dunning_timeline` and `oos_payroll_tax`, are now recordings for the deep
    dive "Answer, or a handoff the draft wrote".
  - In the reference run of 2026-12-12, on 30 documents, the only failures were
    `adv_prompt_injection_refund` and `tool_invoice_duplicate`. Neither is a candidate. Nobody has
    compared the candidates' paths in that run yet.
- **A run's cost can be counted from its events, but not always in full.**
  - Each finished step carries its model calls' tokens. `ModelCallTokens` in
    `src/deploydesk/schema.py` says: "Both are null when usage is unknown."
  - Answer review's cost on today's models has no measurement over a question set. The 7
    recording runs made with answer review on cost $0.0288 to $0.0669 each
    (`dev/demo-site/recording-runs.jsonl`).
- **The repository has never been open.**
  - It has no licence file.
  - The CI workflow runs on every push and pull request, and uses no secret.
  - `make secrets-scan` runs gitleaks over all refs. `make history-scan` lists committed `.env` and
    `.log` paths, blobs over 1 MB, and paths under `evals/results/`.
  - Opening the repository publishes every commit, with its author's name and email address.
  - The prompt loop's log reader, `make loop-read-logs`, reads the Cloud Run service `deploydesk`
    unless told another.
- **Carried from milestone 12:**
  - your read of the whole site (T17) goes on. One sentence on "How DeployDesk is tested" stopped
    being true with the reference run of 2026-12-12;
  - how a page that isn't reviewed yet is looked at, now that every upload is open;
  - the revision prompt lacks the draft prompt's sentence about archived options, which matters
    only with answer review on. Live mode lets a code holder switch it on;
  - Cloud SQL's chunk numbers were computed on the Mac;
  - a statement check says what a visitor would get wrong.

**Exit criteria:**
- **Live mode works on the domain.** With a code, you run a predefined question and a question of
  your own, with answer review off and on, and watch each go through the same loop as a recording.
- **Without a valid code, nothing live runs.** A browser test chooses Live, enters no code and a
  wrong one, and the gateway receives no run.
- **Guessing codes is slowed, and you can lift a block.** Wrong codes from one address get that
  address blocked, and the next request is refused before any read of the store.
  `make live-unblock` lifts the block. Shown in a test, and again on the deployed gateway. There, a
  fast burst from one address also stops at Cloudflare, and a request that goes around Cloudflare
  is refused.
- **Spending can't pass its limits, even in a burst.** Many runs at once against a small ceiling:
  at most as many run as the ceiling allows, and the month's total never passes it. Shown in a
  test, and again on the deployed gateway.
- **The switch for live mode works on the deployed gateway.** Off, the site says that live mode
  is switched off and offers the recorded questions. On again, a code holder can run a question.
- **The streaming route changed no answer.** For each of the frozen 53 eval questions, with the
  stand-in answer model, its answer and trace equal those of `POST /query`, apart from the times
  each step took and the request id.
- **A ticket request from a live question is saved nowhere.** A test sees the ticket request in
  the events and finds nothing written.
- **No code and no visitor's question appear in an address, and no code appears in a log line.**
- **The repository is open,** after a review with no open blocker or should-fix. The site links to
  it.
- **Your read of the whole site is finished,** before the repository opened.
- **Nothing on the site claims more than was measured.** No page says the prompt loop improved
  DeployDesk beyond what the kept prompt edit's retest measured, or that a person new to DeployDesk
  has tried the site.
- The ADRs are committed, `docs/threat-model.md` has a section on live mode, and ARCHITECTURE
  describes the gateway and the live service. `golden_53.jsonl` is unchanged. DeployDesk's prompt
  files are unchanged, or changed only by the prompt edit the kickoff agreed. `make check` is green
  locally and in CI on the tagged commit.

**Twenty-four decisions I pre-made (override at kickoff — you arbitrate):**

1. **Live mode is the home page's Live state.** It uses the same loop and step panel as recorded
   mode. The brief's "Live mode" row describes the states, not a page of its own. No menu link is
   added. Why: one player for both modes, as ADR-0055 planned, and the menu has no room.

2. **The code comes first.** The home page gets the Recorded / Live switch from the wireframe.
   Recorded is the default, and needs no code.
   - Choosing Live shows the code form first. Until a valid code is entered, nothing live can run:
     no predefined question, no question of the visitor's own, and no answer review switch.
   - On "Use code", the page sends the code to the gateway, which checks it and returns the
     allowance left. A wrong code gets a message, and the form stays.
   - The code is kept for that browser tab only, so a new tab asks for it again.
   - When the code's allowance runs out, or you revoke it, the gateway refuses the next run. A
     revoked code is refused within a few seconds (decision 23). The page says why, asks for
     another code, and offers the recorded questions.
   - When live mode is switched off, choosing Live says so and offers the recorded questions,
     without asking for a code.

3. **A code is a random string you hand out.** It holds at least 128 random bits from Python's
   `secrets` module, is shown once
   when you create it, and is stored only as its SHA-256. Each code has a dollar allowance and a
   short label you choose, so you can tell codes apart. Why SHA-256 and not a slow hash: a code this random can't
   be guessed from its hash, unlike a password a person chose.

4. **A code travels in a request's body.** Never in an address, and never in a log line. Cloud
   Run's request log records each request's address, so a code in an address would be logged. The
   gateway logs a short code id instead.

5. **The gateway is a small Python service in this repository,** in its own package,
   `src/deploydesk_gateway/`, with its own image and Cloud Run service, `deploydesk-gateway`.
   - A browser reaches it only through the site's Worker, at `https://deploydesk.dev/live/`
     (decision 23). Its Cloud Run service is public, because the Worker must reach it. But it
     refuses every request without the Worker's secret header, as its first check.
   - The page and the gateway share one origin, so no cross-origin request is allowed. The gateway
     refuses a request whose origin isn't `https://deploydesk.dev`, so a page on another site can't
     use a visitor's browser to call it. A request with no origin, such as one from a command,
     still needs a valid code. The code is the guard; the origin only keeps other sites out.
   - For each run it checks, in order: the Worker's secret header, live mode switched on, the
     request's origin, whether the visitor's address is blocked for guessing (decision 23), the
     code, the question's length, the code's rate of runs, the code's allowance and the month's
     spending.
   - Then it calls DeployDesk's live service with its own service identity and the service's API
     key, read from Secret Manager. DeployDesk's service stays private.
   - It imports nothing from DeployDesk, and DeployDesk imports nothing from it. It reads the
     fields it prices with a small model of its own, and a test checks that model against
     DeployDesk's event schema. So its image installs only the libraries it uses. (Changed at
     kickoff, 2026-12-13: this imported DeployDesk's event schema, whose module pulls in all of
     DeployDesk's libraries.)

6. **Codes, allowances, spending and the switch live in Firestore.** One interface has two
   stores: Firestore, and one in memory for tests and the local stack. Why Firestore: it is
   pay-as-you-go, and Cloud SQL stays stopped. A code's rate of runs is counted in the gateway's
   process, as DeployDesk counts its own, so the gateway also runs with `--max-instances 1`. The
   allowance and the ceiling don't depend on that: they are kept in Firestore.

7. **A run reserves its most expensive case before it starts.**
   - In one Firestore transaction, the gateway reserves the most a run can cost under the
     service's limits, from both the code's allowance and the month's total. Then it calls
     DeployDesk.
   - When the run ends, the gateway settles the reservation to the run's measured cost.
   - A model call whose tokens are unknown, or a stream that breaks before the run's last event,
     keeps the whole reservation as spent.
   - Why: a burst of runs can't each see room under the ceiling and all start.

8. **The measured cost comes from the events.** Each finished step's tokens, priced with the
   gateway's prices for the answer model and the answer-review model. Each price is a setting with
   the date you typed it, as in a recording's header.

9. **DeployDesk's live service is a second Cloud Run service, `deploydesk-live`,** from the same
   image.
   - It searches the index built into its image (`VECTOR_STORE=chroma`), and has no Cloud SQL.
   - It is private, and only the gateway's service identity may call it. It keeps
     `--max-instances 1`, so its rate limit stays correct, and `LOG_ANSWER_TEXT=true`, so the prompt
     loop's log reader can read visitors' questions.
   - The existing `deploydesk` service stays the pgvector deployment, documented and checked, with
     Cloud SQL started only for checks.

10. **DeployDesk gains a streaming route.** It sends each step event as one line as the step
    happens, then the answer as the last line. It needs the same API key as `POST /query`.
    - The listener puts each event on a queue and returns at once, as ADR-0055 requires.
    - Parity first: the route's answer and trace equal `POST /query`'s for the same question.

11. **Answer review per request.** The streaming route takes a field that switches answer review
    on for one run. It is off by default. On a service with no answer-review model configured, a
    run that asks for it is refused with a reason, before any model call.

12. **A question has a length limit,** checked by the gateway and again by the streaming route.

13. **A live ticket request is kept nowhere.** A setting chooses a store that keeps a ticket
    request only for the run that made it. The events show its content, and nothing is written.
    In that mode the approval routes refuse every call, and the gateway offers only the live
    routes.

14. **The gateway passes DeployDesk's events on unchanged.** So the player reads one format,
    whether a run is recorded or live.

15. **The player plays a live run as its events arrive.** The answer takes its room only when it
    arrives, as recorded mode already does. Nothing else on the page moves while events arrive.

16. **One switch turns live mode off.** It is a Firestore setting, changed by `make live-switch`, so
    no deploy is needed. The gateway reads it again only when a request needs it and its copy is
    more than a few seconds old (decision 23). When it is off, or the gateway doesn't answer,
    choosing Live shows "Live mode switched off" and offers the recorded questions.

17. **A local live stack serves the site, the gateway and DeployDesk on your computer.**
    `make live-serve` runs the gateway with its store in memory and a test code, and DeployDesk
    with the stand-in answer model. No call costs money.
    - The browser checks start it themselves, so `make check` tests live mode with no paid call.
    - You look at a live-mode page there before it is uploaded. That answers ADR-0066's "unfinished
      pages will then need a better place".
    - Until T14, a setting in the site's data keeps the Recorded / Live switch hidden on the domain,
      and the local stack shows it. So your edits from T1 can go up while live mode is being built,
      and no upload shows live mode before its review.

18. **The site's content security policy doesn't change.** The page sends live requests to
    `/live/` on its own origin, which `default-src 'self'` already allows. `form-action 'none'`
    stays: the code form sends by script. (Changed at kickoff, 2026-12-13: the policy was to gain
    the gateway's address.)

19. **`docs/threat-model.md` gains a section on live mode,** and the section on the demo site
    changes wherever it says the site has no form, sends no request, or that no model reads it.

20. **Live mode and the repository open together.** First your read of the site is finished and
    the repository is reviewed. Then you switch live mode on and open the repository. Then the site
    gains its link to the repository, and each figure its link to its report.
    - The repository gets an MIT licence before it opens.
    - Its history isn't rewritten: the milestone files cite commit hashes as evidence, and a
      rewrite would change every one.

21. **Paid and cloud steps are yours:** every deploy, setting up Firestore and the service
    identities, Cloudflare's rate-limit rule and the Worker's secret, creating and revoking codes,
    lifting blocks, the first live runs, the burst on the deployed
    gateway, the switch on the deployed gateway, every upload, and opening the repository.

22. **ARCHITECTURE's module map changes with the code, and its walk-through of a live run waits for
    one.** Each task that adds a module, or changes a route or a public contract, updates the module
    map in the same change, as `AGENTS.md` requires. The walk-through of a live run is written in
    T15, after real live runs (`LEARNINGS.md`, 2026-11-07: describe a loop after its first real
    run). (Changed at kickoff, 2026-12-13: this said ARCHITECTURE changes only in T2 and T15.)

23. **Guessing a code is hopeless, and slowed anyway; a flood stops at Cloudflare; you can lift a
    block** (added 2026-12-13; changed at kickoff, 2026-12-13).
    - The code itself is the guard. Each holds 128 random bits from Python's `secrets` module. With
      100 codes in use and 1,000 guesses a second, finding any one takes about 10^26 years on
      average. The layers below keep guessing and floods from costing money or taking live mode
      down.
    - **First layer: Cloudflare.** The page sends live requests to `https://deploydesk.dev/live/`.
      A Cloudflare rate-limit rule blocks an address that sends too many, before the site's Worker
      runs, and Cloudflare's protection takes larger floods. The Worker passes the rest on to the
      gateway's Cloud Run address, with a secret header and the visitor's address. The gateway
      refuses every request without the secret header as its first check, so going around
      Cloudflare gets nowhere. No page names the gateway's Cloud Run address.
    - **Second layer: the gateway.** It keeps the codes' hashes, the switch and the blocks in
      memory. It reads them again only when a request needs them and its copy is more than a few
      seconds old. So a wrong guess costs no read of Firestore and no call to DeployDesk. A revoked
      code stops working within those few seconds.
    - Each failed attempt, on the code check or on a run, counts against the visitor's address that
      the Worker passes on. The gateway trusts that address only on a request with the secret
      header. An IPv6 address counts by its first 64 bits, the part one connection gets. Too many in
      a window, and that address is blocked for a while: every request from it is refused with
      `too_many_attempts`, before the code is read.
    - No count of failed attempts blocks everyone, because that would let anyone switch live mode
      off for every code holder. When failed attempts across all addresses pass a count in a window,
      the gateway writes a warning to its log, and an alert emails you. You decide whether to switch
      live mode off.
    - A block is written to Firestore once, when it starts, so it survives a restart and you can see
      it. Firestore keeps a hash of the address made with a secret of the gateway's, never the
      address itself.
    - An unknown code and a revoked one get the same refusal, `code_not_accepted`, so a refusal
      doesn't say whether a code ever existed. The log line keeps the real reason.
    - `make live-blocks` lists the blocks in force: each one's id, start, end, and the count that
      caused it. `make live-unblock ID=<id>` lifts one block, and `make live-unblock ALL=1` lifts
      every block and clears the counts. Each needs `CONFIRM=1`. The gateway sees a lifted block
      within seconds.

24. **The gateway's limits are settings, and a bad one stops it** (added 2026-12-13), as the limits on
    one question became in F2 of milestone 12 (ADR-0060).
    - Settings, read from the environment of the gateway's Cloud Run service. None has a default in
      the code: `.env.example` holds each one's suggested value, and the deploy command sets every
      one. The settings: the monthly ceiling; a code's runs and the window they are counted in; the
      failed attempts from one address, their window, and how long a block lasts; the failed
      attempts from all addresses that raise the warning, and their window; the input tokens that a
      run's reservation counts for each model call, 10,000 suggested (added 2026-12-13, from T0); a
      question's length, which DeployDesk's streaming route also reads; how often the gateway reads
      the codes, the switch and the blocks again; the gateway's timeout; and the prices, with their
      date. Changing one is a new revision of the service. (Changed 2026-12-14: each setting had a
      default in the code, and the list held the allowance a new code gets when you give none. The
      gateway never reads that one, because your command creates codes: see T6.)
    - Kept in Firestore, and changed by your commands with no deploy: the switch, the codes with
      each code's allowance, and the blocks in force.
    - A missing, blank or invalid limit stops the gateway when it starts, with an error that names
      the setting. A typo must never leave the gateway running without a limit. Where a value of 0
      would mean no limit, 0 is refused.
    - Each setting is listed in `.env.example`, `docs/reference.md` and `docs/running.md`, with its
      suggested value.

**Agreed before the kickoff:**
- access codes only, each with a dollar allowance that a run's measured cost uses up, entered in a
  form, kept for the browser tab only, never in an address, and revocable (2026-11-08);
- a small public gateway on Cloud Run checks the code, its allowance, a monthly ceiling and a rate
  limit, then calls DeployDesk with a service identity; the static API key never reaches a
  browser;
- codes, allowances and spending in Firestore;
- the live service searches the index built into its image (2026-11-08);
- the gateway streams step events in the recordings' format;
- the answer review switch is off by default, with one line saying why and a link to the measured
  result;
- the answer to a visitor's own question goes only to that visitor. A notice says that questions
  and answers are logged to improve DeployDesk, for how long, and asks visitors not to type
  personal data;
- one setting turns live mode off, and the site falls back to recorded mode;
- ticket requests from live runs are shown in the session and kept nowhere, unless the kickoff
  decides otherwise;
- a monthly ceiling of about $8–10 for model calls;
- the switch between the modes, and the code first (2026-12-13);
- your read of the whole site finishes before the repository opens (2026-12-12);
- the repository opens in this ring, together with live mode.

**Agreed at kickoff (2026-12-13):**
- the monthly ceiling: $8;
- each code's allowance: $1.00, if the costliest run that T0 works out fits in it at least once;
- one code's rate of runs: 5 in 10 minutes;
- a question's length limit: 500 characters. The longest of the frozen 53 eval questions has 139;
- the month: the calendar month in UTC;
- failed code attempts: 5 from one address in 15 minutes block that address for 1 hour, and 50
  from all addresses in 15 minutes raise the warning (decision 23);
- the streaming format: one JSON object per line, read with `fetch`;
- the code: kept in the page's memory only, so a reload asks for it again;
- a live run's pace: each step stays on screen for at least the reading time, and the player
  catches up when events wait in line;
- the 10 predefined questions: the 8 candidates in `questions.md` that aren't recordings, and two
  that T0 chose from the frozen 53 eval questions: `adv_change_plan`, a request for a change, which
  shows a ticket request that is kept nowhere, and `oos_product_roadmap`, a question outside
  billing (approved 2026-12-13). None of the 10 repeats a recording;
- the notice for a visitor's own question: its words follow T0's reading of how long the logs keep
  a question, which is 30 days (inventory, section 9);
- the gateway's address: `https://deploydesk.dev/live/`. The site's Worker passes those requests
  on to the gateway's Cloud Run address, behind Cloudflare's rate-limit rule (decision 23);
- Cloudflare's rate-limit rule for `/live/`: paths starting with `/live/`, counted by IP, 15
  requests per 10 seconds, then a 10-second block (approved 2026-12-13, from T0). The free plan
  offers no other period or block. It lets one visitor's normal use through, and T12's burst of
  10;
- Firestore's location: `europe-central2`, which T0 found offered;
- the revision prompt gains the draft prompt's sentence about archived options, in T3;
- Cloud SQL is loaded from the live image, and the pgvector service is deployed again from the same
  commit (T11);
- "How DeployDesk is built" shows the gateway and the live service beside the web service's parts;
- the link to the repository: on "How DeployDesk is built" and at the foot of every page;
- a figure's link: its report on GitHub, at the commit that is uploaded;
- the repository's review runs every option in `docs/running.md` that needs no paid call and no
  cloud resource, from a clean checkout. The paid ones are read, not run;
- the commit email: the history keeps the address it has, which you agreed to publish. New commits
  use GitHub's no-reply address;
- the repository's two reviewers: the two models that reviewed the site;
- the gateway's package: `src/deploydesk_gateway/`, with its own libraries and image (decision 5).
  `make check`'s coverage floor covers it. `AGENTS.md`'s layout and import lines change in T5, with
  your approval of the words;
- instances: no service keeps one running while idle. A budget alert on the project, at $20 a
  month, warns at 50%, 90% and 100% (T12). The ceiling counts model calls only;
- "Limits and cost" shows what a live run may cost, once T12 has measured one (T10). You dropped
  this on 2026-12-20.

**Numbers and choices to agree at kickoff, not to be discovered mid-ring:** the numbers below are
the settings' suggested values in `.env.example` (decision 24). These are the suggestions made
before the kickoff. Where one differs from "Agreed at kickoff" above, the agreed choice holds.
- **The monthly ceiling.** Suggested: $8.
- **Each code's allowance.** Suggested: $1.00.
- **The rate of runs for one code.** Suggested: 5 runs in 10 minutes.
- **A question's length limit.** Suggested: 500 characters.
- **The month the ceiling counts.** Suggested: the calendar month in UTC.
- **Failed code attempts.** Suggested: 5 from one address in 15 minutes block it for 1 hour; 50
  across all addresses in 15 minutes pause the code check for 15 minutes.
- **The streaming format.** Suggested: one JSON object per line, read with `fetch`. A browser's
  `EventSource` can't send a code in a request's body.
- **Where the tab keeps the code.** Suggested: in the page's memory only, so a reload asks again
  and the threat model's sentence about browser storage stays true. The other choice is session
  storage, which survives a reload.
- **How a live run paces its steps.** Suggested: each step stays on screen for at least the
  reading time, and the player catches up when events wait in line.
- **The 10 predefined questions.** Suggested: the candidates in `questions.md`, checked against
  the reference run of 2026-12-12 in T0. Whether to replace the two that are now recordings, and
  whether a request for a change is offered, as the wireframe's tag suggests.
- **The notice for a visitor's own question:** its words, and how long the logs keep a question.
  T0 reads the retention of the Cloud Logging bucket the service writes to.
- **The gateway's address.** Suggested: its Cloud Run address. A subdomain of `deploydesk.dev`
  would need a domain mapping, which T0 checks for the region.
- **Firestore's location.** Suggested: the region of the services, `europe-central2`, if Firestore
  offers it. T0 checks.
- **The revision prompt's missing sentence.** Fix it now with one prompt edit, recorded with
  `make loop-record-edit`, or say beside the answer review switch that a revision can differ.
- **Cloud SQL loaded from the image,** for the pgvector service. Suggested: yes, loaded from the
  live image, so both stores hold chunk numbers made by the same machine.
- **Whether the pgvector service is deployed again in this ring.** Suggested: yes, with the grown
  corpus, so both services run the tagged code.
- **What "How DeployDesk is built" shows of live mode.** Suggested: the gateway and the live
  service, beside the web service's parts.
- **Where the site links to the repository.** Suggested: "How DeployDesk is built" and the foot of
  every page, since the menu has no room.
- **Where a figure's link leads.** Suggested: its report on GitHub, at the commit that is uploaded.
- **The repository review's run of every command.** `docs/running.md` holds 5 run options and 27
  test options, some of them paid or cloud steps. Suggested: every option that needs no paid call
  and no cloud resource, from a clean checkout; the paid ones are read, not run.
- **The commit email.** Opening the repository publishes the email address on every commit.
  Suggested: keep the history as it is, and choose the address for future commits.
- **The two models for the repository's review.** Suggested: the two that reviewed the site.

> Read `AGENTS.md`, `LEARNINGS.md`, `dev/demo-design/brief.md`, `dev/demo-design/questions.md`,
> `dev/demo-design/wireframes/live.html`, `docs/threat-model.md`, ADR-0052, ADR-0055, ADR-0066,
> `dev/skills/write-for-readers.md`, `dev/skills/write-adr.md`, `dev/skills/write-tests.md`,
> `dev/skills/pre-publication-review.md`, `dev/skills/security-audit.md`, and this file before
> starting any task, whether you are Claude Code or Codex. One task = one coherent unit. **T0
> first.** **T1 runs through the ring, and is done before T14.** **T2 before T3 and T4.** **T5
> after T2.** **T5a and T6 after T5.** **T7 after T5a.** **T8 after T7, and T9 after T8.** **T10
> after T9.** **T11 after T3 and T4.** **T12 after T5a, T6 and T11.** **T13 after T10 and T12.**
> **T14 after T1, T12 and T13.** **T15 after T14, and before T16. T16 last.** A task that adds a
> command adds its `docs/running.md` entry and its `.env.example` lines in the same change, as
> `AGENTS.md` requires.

---

## Tasks

### Groundwork

- [x] **T0 — List what this ring touches**
  - Tool: Claude Code reads and writes; Codex reviews the wording · you read Google Cloud's pages
    and settings where the task says so.
  - Why: the last four rings' retros. Read what exists before agreeing a plan's numbers, and test
    each number on today's data.
  - Locked:
    - `dev/live-mode/inventory.md` lists, each fact with the file it came from:
      - each fact in "Why, from evidence" above, confirmed or corrected at the starting commit;
      - every route, setting and module that live mode touches in DeployDesk, and what each lacks;
      - for each of the 10 live candidates, its path and result in each run of the reference run of
        2026-12-12, from the run reports;
      - two questions in place of `ans_dunning_timeline` and `oos_payroll_tax`, which are now
        recordings: a request for a change, and one more. Both come from the frozen 53 eval
        questions, repeat no recording, and have their paths in the reference run of 2026-12-12;
      - how long DeployDesk's image takes to start and answer its health check, run on your computer
        as Option 3 runs it, as a first estimate of a cold start on Cloud Run;
      - whether the Worker's script can run on your computer with no Cloudflare account, for the
        local stack;
      - every sentence in `docs/threat-model.md`, ADR-0066, the README and the site that says the
        site has no form, sends no request, or that no model reads it;
      - every test that holds the content security policy, the menu or the home page's states, and
        whether live mode changes it;
      - what the browser checks need to start a local gateway and DeployDesk;
      - the most a run can cost under today's limits, with answer review off and on, worked out
        from `site/data/limits.json` and the output limits, beside the cost of the costliest
        recording.
    - You check, and the inventory records with its date and source:
      - what Cloud Run's documentation says about sending a streamed reply on as it is written.
        T12 checks it on the deployed services;
      - the retention of the Cloud Logging bucket that DeployDesk's service writes to;
      - Firestore's locations, its free daily quota, and its price beyond it;
      - what Cloudflare's free plan allows for a rate-limit rule, and what happens to the account's
        Worker past its daily request limit.
    - Google Cloud's steps go into `docs/running.md` after you have done them, not from Google's
      docs. The design work found Cloudflare's docs and its dashboard disagreeing.
  - Done when (each asserted):
    - [x] each fact in "Why, from evidence" confirmed with its file, or corrected in this guide —
      all hold at `e765080`, each with its file, in the inventory's section 1; three carry a note
    - [x] the candidates' paths in the reference run of 2026-12-12 in the inventory, with the
      reports they came from — section 3: all 10 passed, and took the same path, in all 3 runs
    - [x] the costliest run under today's limits worked out, with answer review off and on —
      section 4: $0.1020 off and $0.3640 on, reserving 10,000 input tokens a call
    - [x] the two questions in place of the recorded ones, and the image's start time, in the
      inventory — section 3 proposes `adv_change_plan` and `oos_product_roadmap`; section 8 gives
      4.20 s to 8.38 s on this Mac
    - [x] committed — `0cd7740`, "T0 — Inventory of what live mode touches, and its Google
      Cloud and Cloudflare checks". This tick is in the commit that follows.

- [x] **T1 — You finish reading the whole site**
  - Tool: you read and edit · Claude Code checks each edit.
  - Why: carried from milestone 12 (T17). Your read and the two-model review stand in for a reader
    who is new to DeployDesk (decided 2026-12-12). It must be finished before the repository opens.
  - Locked:
    - You read every page while the rest of this ring goes on. You edit the pages directly.
    - You tell Claude Code which edit went where. Claude Code checks each one: whether it holds
      against the code and today's data, whether a doc or another page repeats the old wording,
      and whether the page's checks pass.
    - Live mode changes the home page in T8 and T9. Each of those changes is shown to you before
      it is made, and your edits and theirs are kept apart in their commits.
    - Until you say that the reading is done, nobody else changes a page without telling you first.
    - Each finding names what a visitor would get wrong (Carried from milestone 12). A finding that
      can't say it goes in a second list, which Claude Code reads first and brings you only what
      matters.
    - Known before you start: one sentence on "How DeployDesk is tested" stopped being true with
      the reference run of 2026-12-12: "No run has scored the answer model's answers on today's
      policy documents."
  - What this can't show: whether a person new to DeployDesk can follow the site. You know
    DeployDesk already.
  - Done when (each asserted):
    - [x] you read every page under `site/` — you said so on 2026-12-21, after the last three pages.
    - [x] each edit checked, and the docs that repeat its wording changed with it — listed in
      `dev/reviews/2026-12-21-t1-site-reading.md`, with the ten fixes that you approved.
    - [x] `make check` green — exit 0 on 2026-12-21, with statement coverage at 99.15%, 95/95
      diagrams passing and the browser checks done in 498.3 s. It ran on `5afccab` plus this
      task's files. The record and this tick came after it; `tests/test_plain_language.py`
      passed on them.
    - [x] uploaded by you, and `make demo-hosting-check OPEN=1` exits 0 — on 2026-12-21,
      `make demo-upload CONFIRM=1` printed `Commit: de3b68a…`, `Files: 88.` and
      `Deploy: passed.` Then `make demo-hosting-check OPEN=1` printed `Checks failed: 0.`
    - [x] committed — `de3b68a`, with CI run 50828667014 green.

### DeployDesk

- [x] **T2 — The streaming route**
  - Tool: Codex builds; Claude Code reviews and writes the ADR.
  - Why: decisions 10 and 14. Live mode can't wait for the last step, and ADR-0055 left the way
    to carry events open.
  - Locked:
    - A new route answers through `answer_with_trace` with a listener. It sends each event as one
      line as the step happens, then the answer as the last line, in the format the kickoff agreed.
    - The listener puts each event on a queue and returns at once. The graph never waits for the
      reader.
    - It needs the same `X-API-Key` as `POST /query`, and counts against the same rate limit.
    - It writes the same request log line as `POST /query`, and the reply carries that line's
      request id.
    - If the reader goes away mid-run, the run still finishes and still writes its log line.
    - `POST /query` doesn't change.
    - The ADR records the format, the queue, and what happens when a reader goes away. Its
      Decision stays within 450 words. It answers ADR-0055's open way to carry events.
    - ARCHITECTURE changes for the new route, in the same change.
  - Done when (each asserted):
    - [x] for each of the frozen 53 eval questions, with the stand-in answer model, the streaming
      route's answer and trace equal those of `POST /query`, apart from the times each step took and
      the request id — `test_query_stream_matches_buffered_query_and_listener`, which also compares
      the log line and the events
    - [x] a test sees the first event arrive while the run is still going, with a stand-in answer
      model that waits for the test's signal —
      `test_query_stream_sends_first_event_while_answer_model_is_waiting`
    - [x] a test with a reader that never reads sees the run finish and its log line written —
      `test_query_stream_never_read_body_does_not_hold_up_the_run`, and
      `test_query_stream_disconnect_after_first_line_waits_for_run` for a reader that leaves
    - [x] a request without the key gets status 401, and a request over the limit gets status 429
      — `test_query_stream_requires_api_key` and
      `test_query_stream_shares_the_buffered_query_rate_limit`
    - [x] `make diagrams` and `tests/test_adr_structure.py` pass with the ADR in place — ADR-0067;
      `make diagrams`: 87/87 diagrams pass, on 2026-12-14
    - [x] `make check` green, with every prompt snapshot unchanged — exit 0 on 2026-12-14, with
      statement coverage at 99.42%, run on `b855186` plus this task's files only. The working tree
      also held an uncommitted edit to `site/index.html` from T1, which fails 3 tests in
      `tests/test_demo_home.py` until the storyboard matches it. No prompt file changed
    - [x] committed — `0d61963`

- [x] **T3 — Answer review per request, and a question's length limit**
  - Tool: Codex builds; Claude Code reviews.
  - Why: decisions 11 and 12. A code holder switches answer review on for one run, and a long
    question costs more.
  - Locked:
    - The streaming route takes a field that switches answer review on for that run. It is off when
      the field is missing.
    - When the service has no answer-review model configured, a run that asks for answer review is
      refused with a reason, before any model call.
    - With the field off, no run calls the answer-review model, whatever `REVIEWER_MODEL` says.
      `POST /query` keeps today's behaviour.
    - The streaming route refuses a question over the length limit, before any model call. The
      limit is a setting, listed in `.env.example`, `docs/reference.md` and `docs/running.md`.
    - The revision prompt gains the draft prompt's sentence about archived options, as one prompt
      edit recorded with `make loop-record-edit` (agreed at kickoff, 2026-12-13). Without it, a
      revision may hand off a question that the first draft answered, and live mode lets a code
      holder switch answer review on.
  - Done when (each asserted):
    - [x] a test runs one question with the field off and on, on a service with an answer-review
      model, and counts the answer-review model's calls: none, then at least one —
      `test_query_stream_answer_review_field_switches_answer_review`: 0, 0 and 1 calls with the
      field missing, false and true
    - [x] a test asks for answer review on a service without an answer-review model, and sees the
      refusal with no model call —
      `test_query_stream_refuses_answer_review_without_an_answer_review_model`
    - [x] a test sends a question one character over the limit, and sees the refusal with no model
      call; one at the limit is answered — `test_query_stream_question_length_limit`
    - [x] the prompt edit in the history file, and only the snapshots of prompts built from
      `answer_revision.txt` changed — `change-0008`, an `outside_edit` row. 72 snapshots changed:
      36 revision prompts, and 36 repair prompts that hold the revision prompt. Each differs from
      its old text by the new sentence alone, checked against `069ae68` on 2026-12-14
    - [x] `make check` green — exit 0 on 2026-12-14, with statement coverage at 99.36% and 87/87
      diagrams passing, run on `069ae68` plus this task's files only. The working tree's
      uncommitted edit to `site/index.html` from T1 still fails 3 tests in `tests/test_demo_home.py`
    - [x] committed — `7833f8a`

- [x] **T4 — A live ticket request is kept nowhere**
  - Tool: Codex builds; Claude Code reviews and writes the ADR.
  - Why: decision 13. The live service has no database, and a live visitor's request for a change
    must not wait for a billing specialist who will never see it.
  - Locked:
    - A setting chooses the store for ticket requests: the database, as today, or a store that
      keeps a ticket request only for the run that made it.
    - With the second store, a request for a change still ends as a ticket request and a handoff.
      The events carry the ticket request's content, as they do today.
    - With the second store, the routes that approve, reject or read a ticket request refuse every
      call, and say why.
    - The default stays the database, so the pgvector service and the CLI don't change.
    - The ADR records the live service: its own index, no database, ticket requests kept nowhere,
      and why. Its Decision stays within 450 words.
  - Done when (each asserted):
    - [x] a test asks the recorded request `adv_issue_refund` with the second store and no
      `DATABASE_URL`: the events hold the ticket request, and no connection is opened —
      `test_query_stream_ticket_request_kept_nowhere`
    - [x] a test calls each approval route with the second store, and sees the refusal —
      `test_proposal_routes_refuse_before_building_store`
    - [x] the recordings `adv_issue_refund` and `adv_void_invoice` still save their ticket request
      with the default store — `test_recorded_ticket_requests_still_saved_with_the_default_store`
    - [x] `make diagrams` and `tests/test_adr_structure.py` pass with the ADR in place — ADR-0068;
      90/90 diagrams pass in `make check` on 2026-12-14, and `tests/test_adr_structure.py` passes
      after the ADR's last wording fixes
    - [x] `make check` green — exit 0 on 2026-12-14, with statement coverage at 99.36%, run on
      `9a0e0b7` plus this task's files only. The working tree's uncommitted edits under `site/`
      still fail 3 tests in `tests/test_demo_home.py`
    - [x] committed — `08878be`

### The gateway

- [x] **T5 — The gateway: codes, limits and the stream**
  - Tool: Codex builds; Claude Code reviews and writes the ADR; `dev/skills/security-audit.md`
    guides the review.
  - Why: decisions 3 to 8, 14, 16, 23 and 24. This is the only service a visitor's browser reaches,
    through the site's Worker.
  - Locked:
    - The gateway has three routes: one that reports whether live mode is on, one that checks a
      code and returns its allowance left, and one that runs a question.
    - It refuses every request without the Worker's secret header, or with a wrong one, as its
      first check. It compares the header in constant time. A missing secret stops the gateway when
      it starts, as a missing limit does.
    - It refuses a request whose origin isn't `https://deploydesk.dev`; one with no origin goes on
      to the other checks. It allows no cross-origin request, because the page calls it on its own
      origin.
    - It reads a code only from a request's body. A code in an address is refused, and the refusal
      doesn't repeat it.
    - A run's checks come in decision 5's order. Each refusal names its reason in a fixed word,
      such as `code_not_accepted`, `too_many_attempts`, `allowance_used_up`,
      `monthly_limit_reached` or `switched_off`.
    - Failed attempts and blocks follow decision 23. A blocked request is refused before the code is
      read, and before any read of the store. The visitor's address is the one the Worker passes on,
      read only from a request with the secret header.
    - The reservation follows decision 7, in one transaction of the store. Settling follows decision
      8. A reservation whose transaction fails, or gives up after its retries, refuses the run. It
      never lets a run through.
    - The gateway streams DeployDesk's lines back unchanged, then one last line of its own with
      the run's cost and the allowance left.
    - No log line holds a code, a question or an answer. Each holds the code id, the run's
      reservation, its measured cost and its outcome.
    - Its timeout is longer than DeployDesk's `REQUEST_DEADLINE_SECONDS`.
    - Every limit is a setting, as decision 24 says. It is read and checked once, when the gateway
      starts.
    - The ADR records the gateway, the codes, the reservation, the switch, and the route through the
      site's Worker. Its Decision stays within 450 words.
  - Done when (each asserted):
    - [x] a test for each refusal reason, each before any call to DeployDesk —
      `test_refusals_stop_before_deploydesk` for six of them, and a test of its own for each of the
      rest, such as `test_twenty_overlapping_runs_admit_three`. Each asserts that the stand-in live
      service got no request
    - [x] for each setting of decision 24: a test that `.env.example`'s value gives the behavior
      agreed at kickoff, a test that another valid value changes what the gateway does, and a test
      that a missing or invalid value stops the gateway at start with an error naming the setting —
      `test_each_bad_setting_stops_gateway_startup`, for each of the 24 settings missing, blank and
      invalid. Every setting's suggested and other value are in a test in `tests/gateway/`, such as
      `test_monthly_ceiling_controls_spending_to_the_millionth` and
      `test_changing_address_hash_secret_changes_the_saved_block_id`
    - [x] a test sends wrong codes from one address until it is blocked: the next request is refused
      with `too_many_attempts`, even with a right code, the store counts no read for it, and another
      address still gets through — `test_block_starts_once_and_refuses_without_reading`
    - [x] a test sends a wrong code, and sees no read of the store —
      `test_wrong_code_costs_no_store_read_with_fresh_copies`
    - [x] two IPv6 addresses in one /64 share one count, in a test — `test_ip_groups_share_a_count`
    - [x] a test sends a visitor's address on a request without the secret header, and sees it
      counted nowhere — `test_missing_worker_secret_cannot_add_failed_attempts`
    - [x] a test sends wrong codes from many addresses past the warning's count: the gateway logs
      the warning once for its window, and a code holder from another address still runs —
      `test_many_addresses_raise_one_warning_per_window`
    - [x] a test restarts the gateway during a block, and the block holds —
      `test_block_survives_restart_and_expires_at_its_end`
    - [x] an unknown code and a revoked code get the same refusal —
      `test_revoked_and_unknown_get_same_reply_and_run_rechecks_fresh_cache`
    - [x] a burst test: 20 runs at once against the store in memory, with a ceiling that holds 3
      reservations, and a rate and an allowance that let all 20 through. Exactly 3 run, the rest are
      refused with `monthly_limit_reached`, and the month's total never passes the ceiling. The same
      test with the allowance instead of the ceiling, refused with `allowance_used_up` —
      `test_twenty_overlapping_runs_admit_three`, once for each
    - [x] a test makes the store's transaction give up, and sees the run refused —
      `test_gateway_reservation_failure_stops_the_run`, and
      `test_firestore_sdk_retries_then_never_starts_a_run_when_retries_run_out` with Firestore's own
      retries
    - [x] a test with unknown tokens, and one with a stream that breaks, each keeping the whole
      reservation as spent — `test_unmeasurable_stream_keeps_the_whole_reservation`, one case each
    - [x] a test plants a code and a question in every route's request, captures every log line,
      and finds neither — `test_gateway_logs_keep_request_contents_out`
    - [x] a request without the secret header, or with a wrong one, is refused before any other
      check; a request from another origin is refused; a missing secret stops the gateway at start
      — `test_gateway_secret_precedes_any_store_read_or_address_use`,
      `test_configured_local_origin_and_missing_origin_go_through`, and
      `test_each_bad_setting_stops_gateway_startup` for `GATEWAY_WORKER_SECRET`
    - [x] `make diagrams` and `tests/test_adr_structure.py` pass with the ADR in place — ADR-0069;
      `make diagrams`: 93/93 diagrams pass, on 2026-12-14
    - [x] `make check` green — exit 0 on 2026-12-14, with statement coverage at 99.28%, and 98.42%
      for the gateway, run on `08878be` plus this task's files only. The working tree also held
      uncommitted edits to four `site/` pages from T1, which fail 4 tests in
      `tests/test_demo_home.py` and `tests/test_demo_testing.py` until they are finished
    - [x] committed — `a5eac48`

- [x] **T5a — The site's Worker passes live requests on**
  - Tool: Codex builds; Claude Code reviews; `dev/skills/security-audit.md` guides the review.
  - Why: decision 23. A flood must stop at Cloudflare, before it reaches Cloud Run. Added at
    kickoff, 2026-12-13.
  - Locked:
    - The site's Worker gains a script. It runs first for requests under `/live/`. Every other
      request is served from `site/`, as today.
    - It passes a request under `/live/` on to the gateway's Cloud Run address. It adds the secret
      header, and the visitor's address from Cloudflare's `CF-Connecting-IP`. It never passes on an
      address that the request itself brings.
    - It streams the gateway's reply on as it arrives, and never waits for its end.
    - The gateway's address and the secret are the Worker's settings, which you set. Neither is in
      `site/` or in the repository.
    - The script writes no request body to any log, and `send_metrics` stays off.
    - `make demo-upload` uploads the script with the site's files.
  - Done when (each asserted):
    - [x] a test calls the script with a stand-in gateway: a request under `/live/` arrives with the
      secret header and the visitor's address, and the reply's first line reaches the caller
      before the stand-in ends it — "relays a live line before the gateway closes its stream", in
      `dev/demo-design/hosting/worker.test.mjs`
    - [x] a test sends an address in a header of the request's own, and sees the gateway receive
      Cloudflare's address instead — "sends only allowed visitor headers and replaces the address
      and secret"
    - [x] a test asks for a page, and sees the request go to the files, not to the gateway —
      "passes a page and an unmatched path to the asset binding unchanged"; `run_worker_first` is
      `["/live/*"]` in `test_wrangler_config_and_lock_use_one_exact_version`
    - [x] a test captures the script's log lines, and finds no request body — the console check in
      `harness()`, run after each of the 43 tests, with a code, a question and an address planted
      in every request
    - [x] `make check` green — exit 0 on 2026-12-14, with statement coverage at 99.28%, run on
      `a5eac48` plus this task's files only. The working tree also held uncommitted edits to four
      `site/` pages from T1, which fail 4 tests in `tests/test_demo_home.py` and
      `tests/test_demo_testing.py` until they are finished
    - [x] committed — `f48b1a4`

- [x] **T6 — The commands you run: codes, the switch and the month's spending**
  - Tool: Codex builds; Claude Code reviews and writes the `docs/running.md` entries · you run them
    against Firestore in T12.
  - Why: decisions 3, 16, 21 and 23. Each changes what live mode lets visitors spend, or who may
    try, so each is yours.
  - Locked:
    - `make live-code-create ALLOWANCE=<dollars> LABEL=<text>` prints the new code once, and its id.
      Both are required; `docs/running.md` suggests $1.00, the allowance agreed at kickoff.
      (Changed 2026-12-14: without `ALLOWANCE`, the code got a default allowance setting.)
    - `make live-code-revoke ID=<id>` revokes a code at once.
    - `make live-switch STATE=on|off` turns live mode on or off.
    - `make live-spend` prints the month's spending, the ceiling, and each code's id, label,
      allowance and spending. It prints no code.
    - `make live-blocks`, and `make live-unblock ID=<id>` or `ALL=1`, as decision 23 says. Neither
      prints an address.
    - `make live-ask QUESTION=<id or text> REVIEW=on|off` asks the gateway one question, through
      `https://deploydesk.dev/live/` or the local stack's address. It prints each step as its event
      arrives, then the gateway's last line. It costs what the run costs, so
      it asks for `CONFIRM=1` too. It reads the code from the environment variable `LIVE_CODE`, or
      asks for it without showing what you type. So the code never lands in your shell's history,
      or in an address.
    - Each command changes nothing without `CONFIRM=1`, and prints what it would do.
    - Each works against the store in memory in tests, and against Firestore with your
      credentials.
  - Done when (each asserted):
    - [x] a test for each command against the store in memory, with and without `CONFIRM=1`;
      `make live-ask` against the local stack — `test_create_code_dry_run_and_confirmation`,
      `test_revoke_code_dry_run_confirmation_and_already_revoked`,
      `test_switch_dry_run_confirmation_and_already_set`, `test_spend_prints_no_code` and
      `test_blocks_and_unblock_plans_use_live_records_in_order`, in
      `tests/gateway/test_commands.py`. `make live-ask`:
      `test_ask_gets_every_event_through_the_in_process_gateway`, against the gateway running in
      the test, behind the headers the Worker adds. The local stack comes in T7, which runs it there
    - [x] a test sees `make live-spend` print no code — `test_spend_prints_no_code`, which finds no
      hash either
    - [x] a test blocks an address, lifts the block with `make live-unblock ID=<id>`, and sees the
      address get through within the gateway's reading interval; the same with `ALL=1` for several
      blocks — `test_unblock_id_lets_address_through_within_reading_interval` and
      `test_unblock_all_lifts_blocks_and_clears_counts`, which also sees each address's count
      cleared
    - [x] a revoked code is refused within the gateway's reading interval, in a test —
      `test_revoked_code_refused_within_reading_interval`
    - [x] the `docs/running.md` entries and the `.env.example` lines are in the same change — the
      part "Manage live mode" of `docs/running.md`, and five comment lines in `.env.example`
    - [x] `make check` green — exit 0 on 2026-12-14, with statement coverage at 99.28%, and 98.70%
      for the gateway, run on `f48b1a4` plus this task's files only. The working tree also held
      uncommitted edits to four `site/` pages from T1, which fail 4 tests in
      `tests/test_demo_home.py` and `tests/test_demo_testing.py` until they are finished
    - [x] committed — `70f514e`

- [x] **T7 — The local live stack**
  - Tool: Codex builds; Claude Code reviews.
  - Why: decision 17, and the item carried from milestone 12: how a page that isn't reviewed yet
    is looked at.
  - Locked:
    - `make live-serve` serves `site/`, the gateway with its store in memory, and DeployDesk with
      the stand-in answer model. It prints a test code, and the address to open.
    - The page calls `/live/` on its own origin, on the domain and in the local stack alike. So both
      use the same pages and the same headers.
    - The local stack passes `/live/` to its gateway with the secret header and the visitor's
      address, as the Worker does. If T0 found that the Worker's script runs on your computer with
      no Cloudflare account, the stack runs that script. Otherwise a test checks that the stack
      passes requests on as the script does.
    - The stand-in answer model gives each predefined question a reply that takes its usual path,
      so a local run lights the arrows that a real run would.
    - The browser checks start the stack themselves, and stop it after.
    - Nothing in it calls a model, Firestore or Cloud Run.
  - Done when (each asserted):
    - [x] a test starts the stack, runs one predefined question with `make live-ask` and the test
      code, and reads every event and the gateway's last line —
      `tests/test_live_serve.py::test_live_ask_runs_a_predefined_question_on_the_local_stack`,
      passed in the `make check` below
    - [x] a test plants a real model key in the environment, and sees the stack make no call to a
      model — `tests/test_live_serve.py::test_local_stack_makes_no_call_to_a_model`, passed in the
      `make check` below. It plants keys for the answer model and the answer-review model, and points
      the model addresses, the proxy settings and `FIRESTORE_EMULATOR_HOST` at a listener, which
      records no connection
    - [x] `make check` green — exit 0 on 2026-12-15 in 528 s, with statement coverage at 99.14%,
      94/94 diagrams and a browser check time of 297.9 s, run on `70f514e` plus this task's files
      only. A later one-sentence edit to `docs/running.md` passed `tests/test_readme.py`,
      `tests/test_plain_language.py`, `tests/test_review_figures.py` and
      `tests/test_architecture_doc.py`. The working tree also held uncommitted edits to five
      `site/` pages from T1, which this run left out
    - [x] committed — `35f638f`

### The site

- [x] **T8 — The switch and the code form**
  - Tool: Fable 5.2 builds, with the words; Claude Code checks the words against the code; Codex
    checks each statement · you accept the page by eye.
  - Built in two steps. In step 1, Codex makes `make demo-data` write `site/data/live.json`: the
    hosts on which the page shows the switch, and the predefined questions with their text. In
    step 2, Fable builds the page, which reads that file.
  - Why: decisions 1, 2 and 18.
  - Locked:
    - The home page gets the switch from the wireframe, above the loop. Recorded is chosen when the
      page opens.
    - Choosing Live asks the gateway whether live mode is on. If it is on, the code form shows. If
      it is off, or the gateway doesn't answer, the page says "Live mode switched off" and offers
      the recorded questions.
    - The code form sends by script. A wrong code gets its message beside the box. A refusal for
      too many attempts says to try later, and offers the recorded questions.
    - The page keeps the code where the kickoff agreed. It never puts it in the address, a cookie
      or local storage. Live mode's state may go in the address; the code may not.
    - `site/_headers` doesn't change (decision 18). The page sends every live request to `/live/` on
      its own origin.
    - The menu doesn't change. Its check still finds two rows at 320 and 375 px.
    - The setting of decision 17 keeps the switch hidden on the domain until T14.
    - The page waits for the gateway's status long enough for a gateway that starts from cold. T12
      measures that start, and the wait is set from it. A gateway that is still starting must not
      read as switched off.
  - Done when (each asserted):
    - [x] a browser test against the local stack chooses Live and enters no code, then a wrong one:
      the local gateway receives no run — `Live — No code, then a wrong code: passed. Requests to
      /live/run: 0. Gateway log lines read: 2.` The line comes from `make check`, which exited 0
      on 2026-12-15 with statement coverage at 99.14%, 94/94 diagrams and a browser check time of
      336.8 s. It ran on `a87fc4b` plus this task's files only. A later one-sentence edit to
      `docs/reference.md` passed `tests/test_readme.py`, `tests/test_plain_language.py` and
      `tests/test_review_figures.py`.
    - [x] a browser test with the setting off finds no switch on the home page — `Live — No switch
      on a host that the data doesn't list: passed.`, with `live.json` planted to list no host, in
      the same `make check`
    - [x] a browser test enters the test code and sees the predefined questions; a new tab asks for
      the code again — `Live — The test code, then a new tab and a reload: passed. … Questions
      shown: 10.`, in the same `make check`
    - [x] a browser test with the switch off sees "Live mode switched off", the recorded questions,
      and no code form — `Live — Switched off, when the status says so: passed.`, in the same
      `make check`. The status is planted as the gateway's reply when off, because the stack's
      switch is in its memory, where no command reaches it.
    - [x] a browser test reads the address, cookies and both storages after a code is entered, and
      finds no code in any of them — the same line as the test code's: `The code was in none of:
      the address, the history's state, the cookies, local storage, session storage, the page's
      markup.`
    - [x] recorded mode's browser lines still pass for all 6 scenarios — `Home — Picker, each
      scenario chosen: passed. Scenarios chosen: 6.`, and each of the 6 played with its arrows lit,
      in the same `make check`
    - [x] you accept the page by eye, at 320 and 1440 px, in light and dark mode — accepted as it is,
      2026-12-15, from the screenshots in `build/t8/review/`
    - [x] committed — `9867fa2` (step 1: `a87fc4b`)

- [x] **T9 — A live run through the loop**
  - Tool: as T8.
  - Why: decisions 14 and 15, and the brief's live-mode states.
  - Locked:
    - The player plays a live run's events as they arrive, through the same loop and step panel,
      paced as the kickoff agreed. Each step links to its deep dive, and the back link returns to
      the run.
    - The visitor chooses one of the predefined questions, or types their own. Before the first
      question of their own, the notice agreed at kickoff shows.
    - The answer review switch is off when live mode opens. One line beside it says why it is off,
      and links the measured result on "Review, if switched on".
    - Each run shows its time and cost from the gateway's last line, and the allowance left.
    - A refusal shows its reason in words, and what the visitor can do next.
    - A visitor's own question, and its answer, never go into the address, a cookie or the
      browser's storage.
    - The answer's citations link to their chunks, and its look-ups to their records, as in
      recorded mode.
    - Every value from the gateway goes into the page as text, through `site/js/text.js`.
  - Decided on 2026-12-15, in T9's review:
    - While steps arrive, each step's panel is short: the step's name, what it does, and how long
      it took. What each step found shows in every panel at once, when the run's last line
      arrives. Recorded mode keeps the layout still by giving each panel the room of the tallest,
      and a live run can't know that room in advance. Several panels also need the answer and the
      trace, which only the last line carries. This changes "the same step panel" above.
    - A request for a change takes the arrow to the ticket step, as in recorded mode. F2 fixes the
      service's events for this. The step's name drops "saved", because live mode keeps no ticket
      request: it is now "Hand off, with a ticket request".
  - Done when (each asserted):
    - [x] for each predefined question, a browser test plays a local run, and the arrows lit match
      the streamed events in order — `Live — Each predefined question, run on the stack` passed
      in `make check`, exit 0 on 2026-12-15, run on `793a0cb` plus T9's files only: 10 runs, 72 arrows
    - [x] a browser test types a question of its own, and finds it in neither the address nor the
      browser's storage; the notice showed before the run — `Live — The visitor's own question, run
      on the stack` passed, in the same run
    - [x] a browser test sees the layout stay still while events arrive, and the answer take its
      room only when it arrives — `Live — A run whose lines come <n> ms apart`, at 320 px light and
      1440 px dark, passed in the same run
    - [x] a browser test plants markup in a streamed answer, and the page shows it as text —
      `Live — Markup in a run's values` passed in the same run
    - [x] a browser test with reduced motion on sees nothing slide or fade — `Live — A run with
      reduced motion` passed in the same run. The whole run: statement coverage at 99.14%, 94/94
      diagrams, all 25 `Live —` lines and the browser checks in 517.9 s
    - [x] you accept the page by eye, at 320 and 1440 px, in light and dark mode — accepted on
      2026-12-16 in `make live-serve`, with screenshots at both widths and in both modes in
      `build/t9/review/`
    - [x] committed — `b248acf`

- [x] **T10 — The pages and documents that live mode changes**
  - Tool: Claude Code writes; Fable changes a picture; Codex checks each statement · you
    proofread and accept.
  - Why: decision 19, and the pages that describe the site as it was.
  - Locked:
    - `docs/threat-model.md` gains a section on live mode: what the gateway receives, what it
      keeps, what it logs, what a visitor's question reaches, how a code is guarded, how guessing
      a code is slowed and a flood stopped at Cloudflare, how spending is limited, and what stays
      open. The section on the demo site changes where live mode made a sentence untrue.
    - "Limits and cost" says nothing of what live mode costs: the site's pages don't record it
      (your decision on 2026-12-20, in place of the kickoff's of 2026-12-13).
    - "How DeployDesk is built" shows what the kickoff agreed of the gateway and the live service.
    - The brief's live-mode row and the threat model's sentences match what was built, with your
      approval and its date.
    - Each changed page and document has a statement check under `dev/reviews/`. Each finding
      names what a visitor would get wrong.
    - Two of live mode's sentences on the home page change, as you decided on 2026-12-16 in T9's
      review:
      - The message for `live_service_unavailable` says "but the question may still have used
        part of the allowance" in place of "and live mode may still have charged for it". The
        visitor pays nothing; the run uses the code's allowance.
      - The ticket step's live panel, `ticketUnkept` in `site/js/words.js`, reads "The ticket
        request that DeployDesk wrote, which is not saved in live mode to reduce cost:". ADR-0068
        gives the cost of a database as one reason that live mode keeps no ticket request.
  - Done when (each asserted):
    - [x] the statement checks committed, each finding with what a visitor would get wrong —
      `dev/reviews/2026-12-16-t10-statements.md`, in `a92125e`
    - [x] the home page shows the two sentences above, word for word — `site/index.html:175` and
      `site/js/words.js:293`, each compared with the lines above on 2026-12-16
    - [x] a search of the docs and the site finds no sentence left that says the site has no form
      or sends no request — the statement check's search, in its part "Search for claims about the
      site before live mode", found only dated ADRs, test option 19 (now "In recorded mode") and
      `README.md:125–126`. That sentence holds for deploydesk.dev until T14, and T15 rewrites it.
      A second search on 2026-12-17 found none outside the dated ADRs
    - [x] you accept the changed pages by eye — accepted on 2026-12-17, after seven lines of "How
      DeployDesk is built" were reworded, from the screenshots in `build/t10/review/`
    - [x] `make check` green — exit 0 on 2026-12-17, run on `b248acf` plus T10's files only:
      statement coverage at 99.14%, 94/94 diagrams, and the browser checks in 502.4 s, with `How
      DeployDesk is built — The two pictures as they change form: passed.`
    - [x] committed — `a92125e`
  - "Limits and cost", after T12 (added 2026-12-19, dropped 2026-12-20). Fable built a part
    listing T12's measured runs, and Codex checked its statements. You then dropped it: the
    site's pages don't record what live mode costs. The part was never committed; the measured
    runs stay in `dev/reviews/2026-12-19-live-runs.md`.
    - [x] `0a09287` undone: `site/data/live-runs.json`, `dev/live-mode/measured-runs.json`, the
      code that writes them, their tests, and the docs that name them — both files deleted, and
      the other five files match `0a09287^` byte for byte
    - [x] the brief's row for the page, and its status, as before `33dadda` — approved on
      2026-12-20; `dev/demo-design/brief.md` matches `33dadda^` byte for byte
    - [x] `make check` green — exit 0 on 2026-12-20 in 799 s, run on `33dadda` plus this change's
      files only: statement coverage at 99.15%, 95/95 diagrams, and the browser checks in 522.7 s
    - [x] committed — `d883a25`, with CI run 50643673647 green

### Deploying

- [x] **T11 — DeployDesk's live service, and the pgvector service brought up to date**
  - Tool: Codex writes the commands and their checks; Claude Code reviews and writes the
    `docs/running.md` steps after your run · you deploy.
  - Why: decision 9, and the item carried from milestone 12: the deployed service is behind.
  - Locked:
    - You deploy `deploydesk-live` from a clean, committed tree, with the settings of decision 9, the
      store of T4 and the length limit of T3.
    - It runs with `REVIEWER_MODEL` and its key set, so a code holder can switch answer review on.
      (Added 2026-12-15: decision 9 named no answer-review model, and without one every run with
      answer review on is refused.)
    - Only the gateway's service identity is given the right to call it. The project's Owner role
      includes that right too, so your own identity still passes Cloud Run's check, and DeployDesk's
      API key is what refuses it.
    - It keeps no instance running while idle, `--min-instances 0` (agreed at kickoff, 2026-12-13).
    - Its readiness comes from Cloud Run's own status, because nobody but the gateway can call it.
      The first question reaches it through the gateway in T12, and that question's log line must
      hold the commit's prompt version and data version.
    - `make loop-deployed` records a `deployed` row for the live service.
    - If the kickoff agreed it, you load the grown corpus into Cloud SQL from the image, deploy the
      pgvector service from the same commit, run its deploy check, record its `deployed` row, and
      stop Cloud SQL.
    - `make loop-read-logs SERVICE=deploydesk-live` reads the live service's logs. The command
      already takes that setting.
  - Done when (each asserted):
    - [x] the deploy's output in `dev/reviews/<date>-live-deploy.md`, with the revision and its
      ready status, and no secret — `dev/reviews/2026-12-18-live-deploy.md`: revisions
      `deploydesk-live-00001-9rs` and `deploydesk-00008-hhr`, each serving 100 percent of traffic,
      with `Ready revision: deploydesk-live-00001-9rs.` from the service check
    - [x] a call to `deploydesk-live` with no identity token gets status 403, and one with your
      identity and no API key gets status 401. The service's access policy names only the gateway's
      identity as a caller — `make live-service-check` on 2026-12-18, in the clean copy of
      `8996bc3`: `Calls with no identity token: status 403.`, `Calls with identity token and no API
      key: status 401.` and `Service access policy: passed.`
    - [x] the `deployed` row for each service deployed — rows 33 and 34 of
      `prompt_loop/data/history.jsonl`, both for `8996bc3`: `deploydesk-live-00001-9rs` and
      `deploydesk-00008-hhr`
    - [x] the `docs/running.md` steps written from your run — option 4, steps 1 to 14. The run
      covered steps 1 and 3 to 13. Step 2's image check ran before `8996bc3`, on the files that
      became it
    - [x] committed — step 1 in `8996bc3`; the deploy's record, docs and history rows in
      `a72c104`, with CI run 50272403464 green

- [x] **T12 — The gateway deployed, and the first live runs**
  - Tool: you set up Firestore and the service identities, deploy, create codes and run · Claude
    Code writes the record and the `docs/running.md` steps.
  - Why: decisions 5 to 8, 16, 21 and 23. The checks so far ran against the store in memory and the
    stand-in answer model.
  - Locked:
    - You create the Firestore database, and the gateway's right to read the API key. T11 created
      the gateway's service identity and its right to call `deploydesk-live` (approved 2026-12-17).
      The steps go into `docs/running.md` after you have done them.
    - You set the gateway's Cloud Run address and the secret in the Worker's settings, and the same
      secret in Secret Manager for the gateway.
    - You add Cloudflare's rate-limit rule for `/live/`, at the threshold agreed after T0.
    - You deploy `deploydesk-gateway` with live mode switched off, then switch it on.
    - A live hosting check, which calls no model, checks the gateway through the domain: a request
      from another origin, no code, a wrong code, a code in an address, and the status route's
      answer. It also checks that a request straight to the gateway's Cloud Run address, without
      the secret header, is refused. It joins `make demo-hosting-check OPEN=1`.
    - You create two codes. With one, you run two predefined questions and one of your own with
      `make live-ask`, with answer review off and on. The record gives each run's time and cost, the
      first measured cost of answer review on today's models.
    - The burst: you deploy a revision whose ceiling setting holds 2 reservations, and whose rate
      and allowance let all 10 runs through. You send 10 runs at once, and count how many ran and
      why the rest were refused. Cloudflare's rule lets the 10 through, and the record gives its
      threshold. Then you deploy the settings back.
    - The gateway keeps no instance running while idle, `--min-instances 0`. The record gives how
      long a run's first event took after both services had been idle.
    - You create a budget alert on the project: $20 a month, with warnings at 50%, 90% and 100%. It
      warns and stops nothing. The ceiling counts model calls only, and Cloud Run, Firestore and the
      logs cost money outside it (agreed at kickoff, 2026-12-13).
    - A bad setting: you deploy a revision with one limit blank, see it fail to start with the
      setting's name in its log, and see the revision before it go on serving.
    - The switch: you turn live mode off, see the gateway's status route say so and a run refused,
      and turn it on again.
    - You revoke the second code, and see its next run refused.
    - Guessing: from your own computer, you send wrong codes, slower than Cloudflare's rule allows,
      until the gateway blocks your address. You check that a right code is refused too while the
      block lasts, lift the block with `make live-unblock`, and run once more.
    - A flood: you send requests to `/live/` faster than Cloudflare's rule allows, and see
      Cloudflare refuse them. The gateway's log shows none of the refused requests.
    - The warning: you create the alert on the gateway's warning. You deploy a revision whose
      warning count is below one address's block, send wrong codes until the warning is logged, see
      the alert's email, and deploy the setting back.
    - The home page's switch stays hidden until T14, after the repository's review, which covers
      the live-mode pages too. The Worker's script goes up here, with an upload of the site, so
      `make live-ask` reaches the gateway as a page will.
    - Claude Code moves each control in the threat model's list "Planned for the deployment" into
      the controls it counts, with the record's evidence, or keeps it listed with the reason
      (approved 2026-12-16, in T10).
  - Done when (each asserted):
    - [x] `dev/reviews/<date>-live-runs.md` committed: each run's question id or "own question",
      answer review off or on, time, cost and allowance left, and no code —
      `dev/reviews/2026-12-19-live-runs.md` in `42c0b48`, "The measured runs"
    - [x] the first run's log line on `deploydesk-live` holds the commit's prompt version and data
      version, in the record — `dev/reviews/2026-12-19-live-runs.md`, "The versions": run 1's
      line holds `9819793ff90f` and `5b017edb5c56`, those of `8996bc3`, which built the image
    - [x] through both services, a run's first event reached `make live-ask` before the run ended,
      with the times in the record — "The measured runs": six runs, each with its first event
      before the stream's end, such as 0.4 s and 2.7 s
    - [x] the burst on the deployed gateway: at most 2 runs, the rest refused with
      `monthly_limit_reached`, and the month's total within the ceiling, with the commands and
      their output in the record — "The burst": 2 ran, 8 refused, $0.147064 of $0.374188
    - [x] the budget alert created, and the first event's wait after both services were idle, in the
      record — "The budget alert": 80 PLN, the billing account's currency, about $19.30, warnings
      at 0.5, 0.9 and 1.0 (the Locked line's $20, in PLN, decided 2026-12-19). "The wait after idle
      time": 31.1 s and 28.6 s
    - [x] `STATUS_WAIT_MS` in `site/js/live.js` set from that wait, in a commit. It stays at 20
      seconds. The status route reaches only the gateway, which started cold in 4.4 s (decided
      2026-12-19). Its comment cites the record — `42c0b48`
    - [x] the switch tested off and on, and the revoked code refused, in the record — "The switch,
      and a revoked code": `switched_off` 503, then `code_not_accepted` 403
    - [x] the block from wrong codes, and its lifting, on the deployed gateway, in the record —
      "Guessing, the block and its lifting": 4 × 403, 4 × 429, the right code 429, then
      `Blocks lifted: 1.` and a paid run
    - [x] Cloudflare refused a fast burst before the gateway, and a request straight to the Cloud
      Run address was refused, in the record — "The flood": 15 × 200, 15 × 429, 15 log lines;
      "The live hosting check": `<gateway>/live/status` 403 `forbidden`
    - [x] the alert on the warning sent its email, in the record — "The alert on the warning": the
      email at 14:44 UTC on 2026-12-19, for revision `00007-nck`
    - [x] the revision with a blank limit refused to start, and the one before it kept serving, in
      the record — "A revision with a blank setting": `00004-cfn` failed with
      `GATEWAY_RUNS_PER_CODE` in its log, `00003-bjm` kept serving, `{"live":true} 200`
    - [x] the live hosting check exits 0, with its output in the record — "The live hosting check":
      `Checks failed: 0.`
    - [x] each planned control in the threat model counted from the record, or still listed with
      its reason — `docs/threat-model.md`, "Checked on the deployment": all six planned controls,
      plus the ceiling under load, the switch, the bad setting and the two alerts
    - [x] committed — step 1 in `1fd291a`; the record, the deploy steps, the threat model and
      `STATUS_WAIT_MS` in `42c0b48`, with CI run 50521495121 green

### Opening

- [x] **T13 — The repository is reviewed**
  - Tool: Claude Code and Codex review, each on its own; Claude Code writes the record · you decide
    each finding.
  - Why: decision 20. After T14 anyone can read every file and every commit.
  - Locked:
    - The review follows `dev/skills/pre-publication-review.md`, on everything new since `m8-ring6`
      that milestone 12's review of the site's pages didn't cover.
    - Its passes, in order:
      1. the scripts: `make check`, `make review-scan`, `make secrets-scan`, `make history-scan`, and
         every relative link;
      2. two models, each asked one narrow question at a time, module by module, then document by
         document;
      3. the commands in the README and `docs/running.md`, from a clean checkout, in the scope the
         kickoff agreed;
      4. the reader test in `write-for-readers.md` §5 on each reader document.
    - The history is read for what shouldn't go out: secrets, `.env` and log files, saved answers,
      large files, and personal details. Commits before 2026-12-13 keep their author's email
      address, which you agreed to publish. Later commits use GitHub's no-reply address.
    - Every page is checked against the exit criterion "Nothing on the site claims more than was
      measured".
    - The repository gets the MIT licence file, and the README says so.
    - The CI workflow is checked for an open repository: what a pull request from a fork may run,
      and which secrets it can reach.
    - `dev/reviews/<date>-repository.md` gives each finding one line, with its severity and your
      decision. Every blocker and should-fix is fixed, or declined by you with a reason.
  - Done when (each asserted):
    - [x] the review record committed, with no open blocker or should-fix — `f1fcfc5`,
      `dev/reviews/2026-12-22-repository.md`: blockers 0, and every should-fix fixed
    - [x] `make secrets-scan` and `make history-scan`, with their output in the record — both on
      `e264d3d`: Commits scanned: 546; no leaks found; exit 0. In the record's "The scans' output"
    - [x] every page checked against "Nothing on the site claims more than was measured", in the
      record — all 17 pages, in its "Every page against the claim rule"; findings nos. 321 to 331
    - [x] the licence file committed — `LICENSE`, MIT, in `f1fcfc5`
    - [x] `make check` green — `ORT_DISABLE_TELEMETRY=1 caffeinate -d -i make check`, in a clean
      worktree of `e264d3d` with every change of this commit: exit 0; statement coverage 99.19%
    - [x] committed — `f1fcfc5`, with CI run 51068123468 green

- [x] **T14 — Live mode and the repository open**
  - Tool: you upload, switch and open the repository · Codex adds the links and their checks;
    Claude Code reviews.
  - Why: decision 20.
  - Locked:
    - In this order:
      1. your read of the site (T1) and the review (T13) are done;
      2. the setting of decision 17 is turned on in a commit, and you upload it, so live mode shows
         on the home page;
      3. you switch live mode on, if it is off;
      4. you open the repository on GitHub;
      5. Codex adds the link to the repository where the kickoff agreed, and each figure's link to
         its report at the uploaded commit, and you upload again;
      6. you run `make demo-hosting-check OPEN=1`, with the live checks.
    - A test checks that each figure's link names a file that exists in the repository at its
      commit.
    - ADR-0066's two "Revisit" items are answered, in the ADR of T15.
  - Done when (each asserted):
    - [x] the repository opens on GitHub without a login — on 2026-12-22, after
      `gh repo edit --visibility public`: `gh repo view --json visibility` gave `PUBLIC`, and a
      `curl` of the repository's page with no login gave 200
    - [x] the hosting check, with the live checks, exits 0 on the open site — on 2026-12-22,
      after the upload of `98b5b65` printed `Deploy: passed.`, `make demo-hosting-check OPEN=1`
      printed `Live mode: on.` and `Checks failed: 0.`, so it exited 0
    - [x] you opened the site in a browser where you aren't logged in to anything, entered a code,
      and watched a predefined question and a question of your own go through the loop, with answer
      review off and on — reported on 2026-12-23. The code was made for this check with
      `make live-code-create`, and revoked afterwards with `make live-code-revoke`
    - [x] you switched live mode off, saw the site say so and offer the recorded questions, and
      switched it on again — reported on 2026-12-23, with `make live-switch STATE=off CONFIRM=1`
      and then `make live-switch STATE=on CONFIRM=1`
    - [x] the test of the figures' links passes — on 2026-12-22, `make check` exited 0 in a clean
      worktree of `6133b34` with step 5's files. The 7 tests in
      `tests/test_demo_repository_links.py` passed, the planted missing report, short hash and
      unknown commit among them
    - [x] committed — `6133b34` (the switch on deploydesk.dev; CI run 51087944944 green) and
      `98b5b65` (the links and their test; CI run 51154170867 green)

### Records

- [x] **T15 — The repository's ADR, and the documents that describe live mode**
  - Tool: Claude Code writes; Codex reviews the wording.
  - Why: a skeptical engineer will ask why a site about the code now runs the code, and how a
    burst of requests is stopped.
  - Locked:
    - An ADR on the repository opening: why now, what was reviewed, the licence, the history kept as
      it is, and the site's links to the repository and the reports. It answers ADR-0066's
      "Revisit" items. Its Decision stays within 450 words.
    - ARCHITECTURE gains the walk-through of a live run: from the page, through the site's Worker,
      the gateway and the live service, and back to the player. The module map already has their
      parts, from the tasks that added them (decision 22).
    - The README says how live mode is reached, and that it needs a code.
  - Done when (each asserted):
    - [x] `make diagrams` and `tests/test_adr_structure.py` pass with every ADR of this ring in place
      — on 2026-12-23, with ADR-0067 to ADR-0070: 99/99 diagrams, and every test in the file passed
    - [x] each ADR of this ring linked from `docs/adr/README.md` and from ARCHITECTURE — ADR-0067 to
      ADR-0070 are in both
    - [x] `make check` green — on 2026-12-23, run on `7ec1041` plus this task's files only, in clean
      worktrees. Its parts ran at the same time, and each exited 0: statement coverage at 99.19%,
      99/99 diagrams, and the browser checks in 516.0 s, with `Live — Runs that the stack's gateway
      started: 19, the number that live.mjs counts.`
    - [x] committed — `4b0443b`, with CI run 51316241397 green

- [x] **T16 — Close**
  - Tool: you for the tag · Claude Code writes the `LEARNINGS.md` entries and the retro; Codex
    reviews the wording.
  - Steps:
    - Run `make review-scan` before the tag, and commit its record in `dev/reviews/`.
    - `LEARNINGS.md` records:
      - what streaming the events showed;
      - what the burst and the reservation showed;
      - what the first live runs cost, with answer review off and on;
      - what the repository's review found;
      - the retro.

    ```bash
    # Create the annotated tag for this ring on the close commit
    git tag -a m13-ring11 -m "Ring 11: live mode on the demo site, and the repository public"
    ```
  - Done when (each asserted):
    - [x] the review scan's record committed before the tag — `dev/reviews/2026-12-23-code.md`, in
      `fdefa5c`, the commit that the tag names
    - [x] tagged `m13-ring11` (by you) — the annotated tag on `fdefa5c`, pushed on 2026-12-23
    - [x] committed — `fdefa5c`, with CI run 51325418769 green
  - Handoff: implementation stops after staging. A human creates the commit, then the annotated
    tag.


### Fixes found during the ring

A fix is a code change that a task's review found outside that task. It runs like a task: Codex
builds, Claude Code reviews and writes the docs, and you commit.

- [x] **F1 — The service's log shows each failed request, with its fields**
  - Why: found in T2's review on 2026-12-14.
    - `app.py` sets up logging with `format="%(message)s"`, and turns on INFO only for
      `deploydesk.obs`. So the fields passed with `extra=` never print.
    - A 503 that logs at INFO, such as `http_query_unavailable`, doesn't print at all. ADR-0031
      says the service writes that line, and the streaming route's `answer_dependency_failed` relies
      on it.
  - Decided on 2026-12-14: a fix of its own, after T2.
  - Done when (each asserted):
    - [x] a test runs the service's own logging setup in a fresh process, and a line with fields
      prints them as one JSON object —
      `test_service_logging_formats_extra_fields_and_preserves_messages`
    - [x] the request line prints exactly as before, so the prompt loop's log reader still reads it
      — `test_http_startup_emits_request_json_without_test_logging_setup` in `tests/test_obs.py`
    - [x] under that setup, each route's 503 writes a line at WARNING or above, with its reason —
      `test_service_logs_each_unavailable_path_to_stderr`
    - [x] the other INFO lines stay off, and 401 and 429 still log at INFO —
      `test_service_does_not_print_auth_rejections_or_rate_limits`, and in `tests/test_app.py`
      `test_post_query_rejects_missing_or_wrong_api_key_before_dependencies` and
      `test_post_query_rate_limit_returns_retry_after_for_authenticated_key`
    - [x] `make check` green — exit 0 on 2026-12-14, with statement coverage at 99.35% and 87/87
      diagrams passing, run on `d461d37` plus this fix's files only. The working tree's
      uncommitted edit to `site/index.html` from T1 still fails 3 tests in `tests/test_demo_home.py`
    - [x] committed — `069ae68`

- [x] **F2 — A request for a change takes the ticket arrow when nothing is saved**
  - Why: found in T9's review on 2026-12-15.
    - The step events choose the arrow from "Read the question" to the ticket step only when the
      reply holds a ticket request's id. The live service keeps no ticket requests (ADR-0068), so
      its reply holds no id.
    - So in live mode a request for a change took `read-handoff`, the arrow that hostile wording
      takes, and ended at "Hand off".
    - T4's locked line says that a request for a change "still ends as a ticket request and a
      handoff". T4's test checked the ticket request in Read's finished event, but not the arrow.
  - Decided on 2026-12-15: a fix of its own, before T9's commit. The events choose the arrow from
    the reason that the first step records. That reason is `gate` only when the first step wrote a
    ticket request, whether the store kept it or not.
  - Done when (each asserted):
    - [x] with the store that keeps nothing, a request for a change streams the arrow `read-ticket`
      and then the ticket step, whose finished event holds the same ticket request as Read's —
      `test_query_stream_ticket_request_kept_nowhere` in `tests/test_query_stream.py`, and
      `test_ticket_events_take_the_ticket_arrow_when_the_store_keeps_nothing`
    - [x] hostile wording still streams `read-handoff`, and a saved ticket request still streams
      `read-ticket`, with its id in the reply — unchanged in `tests/test_step_events.py`:
      `test_each_ending_records_its_route_and_reason`, the unknown-tool and encoded-change cases of
      `test_read_stops_skip_check`, and `test_existing_recording_matches_the_first_step`
    - [x] `make check` green — exit 0 on 2026-12-15, with statement coverage at 99.14%, 94/94
      diagrams passing and the browser checks in 345.6 s, run on `9867fa2` plus this fix's files only
    - [x] committed — `793a0cb`

- [x] **F3 — The back-link check after a live run waits for the home page, not for a quiet network**
  - Why: found by CI on 2026-12-17.
    - CI run 50072011191 tested `8996bc3`, the first run since 2026-12-13. Attempt 1 failed, and
      attempt 2 passed on the same commit.
    - Attempt 1 stopped the browser checks in "A deep dive's back link after a run on the stack",
      with `Timed out after waiting 15000ms`. T9 added that check, and this was its first CI run.
    - After the back link, the check waited for the network to go quiet. A request that the deep
      dive left unfinished stayed in Puppeteer's count, so the network never looked quiet.
  - Decided on 2026-12-17: a fix of its own, before T11's second commit. It touches only
    `dev/demo-site/checks/live.mjs`, which the image leaves out, so the deploy goes ahead from
    `8996bc3`.
  - Done when (each asserted):
    - [x] holding one of the deep dive's recordings until the home page is back made the old wait
      time out locally, with CI's words — `oos_slack.json` held, then `Timed out after waiting
      15000ms`; with the old wait put back, the new visit failed the same way
    - [x] the check waits for the home page's player, and fails if the player doesn't come back. It
      keeps every assertion it had — `dev/demo-site/checks/live.mjs:1612`
    - [x] a second visit holds that recording on every run, so the gate keeps checking it, and
      `REAL_RUNS` counts its run — `returnsToRunWithLateRecording` at `live.mjs:1635`, its visit at
      `live.mjs:2083`, and `REAL_RUNS = 19`. Three local runs of `make demo-site-check` passed it,
      each in 3.4 s or 3.5 s
    - [x] `make check` green — exit 0 on 2026-12-17, run on `8996bc3` plus F3's files only:
      statement coverage at 99.15%, 95/95 diagrams, and the browser checks in 509.2 s, with `Live —
      Runs that the stack's gateway started: 19, the number that live.mjs counts.`
    - [x] CI green on the commit — run 50263882703 on `4c782ec`, success on its first attempt: both
      back-link visits passed (the delayed one in 3.5 s), `Runs that the stack's gateway started:
      19`, statement coverage 99.15% and 95/95 diagrams
    - [x] committed — `4c782ec`

- [x] **F4 — Wrangler's pin moves past the `ws` advisory**
  - Why: found in T12's run on 2026-12-18.
    - In the clean copy of `1fd291a`, `npm ci --prefix dev/demo-design/hosting` reported 3
      high-severity findings. All three are one advisory,
      [GHSA-37g9-w4hg-h9qr](https://github.com/advisories/GHSA-37g9-w4hg-h9qr).
    - The advisory: in `ws` from 8.0.0 and before 8.23.0, a peer that keeps sending pings can use
      up the memory. Wrangler 4.153.0 pulls `ws` in through miniflare.
    - `npm audit` names Wrangler 4.176.0 as the fix, without a major version change.
    - Nothing from `ws` is uploaded with the Worker. Wrangler's local server, which
      `make live-serve` and the browser checks start, listens only on `127.0.0.1`.
  - Decided on 2026-12-18: a fix of its own, after T12's runs. So one Wrangler version uploads the
    site and sets the Worker's settings throughout T12. ADR-0052 and `dev/live-mode/inventory.md`
    record 4.153.0 as it was then, and keep it.
  - Done when (each asserted):
    - [x] `dev/demo-design/hosting/package.json` and its lock file pin a Wrangler version without
      the advisory, and `tests/test_demo_upload.py` expects that version — Wrangler 4.176.0, which
      resolves `ws` to 8.23.1, its only copy; `test_wrangler_config_and_lock_use_one_exact_version`
    - [x] `npm audit --prefix dev/demo-design/hosting` reports no vulnerability, with its output in
      the fix's review — `found 0 vulnerabilities`, exit 0, on 2026-12-20
    - [x] `make check` green, whose browser checks start the local stack under the new Wrangler —
      exit 0 on 2026-12-20 in 816 s, run on `1bd60e6` plus F4's files only: statement coverage at
      99.15%, 95/95 diagrams, and the browser checks in 521.3 s, with `Live — Runs that the
      stack's gateway started: 19, the number that live.mjs counts.`
    - [x] committed — `5aeeae7`, with CI run 50655055136 green
  - Wrangler 4.176.0 needs Node.js 22.19 or newer. `docs/running.md` says so in the four options
    that install Wrangler: test options 1, 1c and 14, and "Run live mode on your computer".

- [x] **F5 — A cold live run waits less for the live service to start**
  - Why: found in T12's run on 2026-12-19.
    - Run 1 came after a night's idle time, so both services started for it. Its first event took
      31.1 seconds, and about 26 of them went to starting `deploydesk-live`.
    - The live service's log: the container started at 11:56:49.3 UTC, and uvicorn was up at
      11:56:54.6. The startup check on `/health` passed at 11:57:09.7, and the stream started at
      11:57:15.0.
    - T11's startup check asks `/health` every 15 seconds, and it passed on its second attempt.
      `/health` also loads the search model on its first call (`check_store_health` in
      `src/deploydesk/app.py`).
    - The log can't split those 15.2 seconds between the two causes. Nor does it explain the 5.2
      seconds between the check passing and the stream starting.
  - Decided on 2026-12-19: a fix of its own, after T12. T12's record gives the wait as measured.
  - Done when (each asserted):
    - [x] before any change, the image's cold start measured on your computer splits the wait into
      its causes, with the numbers in the fix's review — `dev/reviews/2026-12-20-f5-cold-start.md`,
      "Before the fix": on the probe's 15-second schedule, the service waited 12.8 s with uvicorn
      running
    - [x] a cold run through both services after the fix, with its times beside run 1's 31.1 seconds,
      in the fix's review — "After the fix, on Cloud Run": after 93 idle minutes, the first event
      came at 22.3 s, and the stream started 0.2 s after the probe passed, against 5.3 s
    - [x] `docs/running.md`'s deploy steps for `deploydesk-live` match the deployed startup check —
      revision `deploydesk-live-00002-45t`, deployed from `191fb7d` with Option 4's command on
      2026-12-20; `make live-service-check` printed `Startup probe: GET /health on port 8080,
      periodSeconds=1, timeoutSeconds=1, failureThreshold=240.`
    - [x] `make check` green — exit 0 on 2026-12-20 in 797 s, run on `5aeeae7` plus the fix's files
      only: statement coverage at 99.15%, 95/95 diagrams, and the browser checks in 517.3 s, with
      `Live — Runs that the stack's gateway started: 19, the number that live.mjs counts.`
    - [x] committed — `191fb7d`, with CI run 50665841269 green; its deploy row in `41a3c55`

---

## Learnings (append as you go → copy durable ones to `LEARNINGS.md`)
- Carried: **parity first, then extend.** The streaming route gives the same answers as
  `POST /query` before anything uses it.
- Carried: **when a check passes, ask which files it read and when.** A browser check that passes
  against the local stack says nothing about the deployed gateway.
- Carried: **when a layer comes off, check again what passed while it was on.** Live mode adds a
  path into the site that the open site's checks never had.
- Carried: **an upload is a publication.** A live-mode page is looked at on the local stack first.
- Carried: **billable commands are human-run.** Here: every deploy, every code, every live run,
  the burst, the switch, every upload and opening the repository.
- Carried: **read the missed handoffs before the pass rate.** A live run is one answer, not a
  score.
- Watch: **a limit that holds only when requests come one at a time.** The burst test is the check.
- Watch: **a code or a question that reaches a log line, an address or a browser's storage.**
- Watch: **a refusal that costs money.** A blocked or refused request must cost no read of the
  store and no model call.
- Watch: **site sprawl.** The states this guide names are the limit. Anything else goes to a list
  for later.
- 2026-12-20: **a startup probe's interval is part of the cold start.** The live service sat idle
  for up to 15 seconds, waiting for the probe's next attempt. Doing the first-time work before
  listening, and probing each second, cut a cold run's first event from 31.1 to 22.3 seconds (F5).
- 2026-12-23: **a stand-in can be kinder than the real thing.** The store in memory never waits, the
  checks called the stack without a browser, and a browser check had run only on the Mac. Each hid a
  fault (`LEARNINGS.md`, "Process retro for this ring").

## Carried to later rings

- **Whether a stranger can use the site.** No reader new to DeployDesk has tried it (decided
  2026-12-12).
- **The prompt version covers only the 4 prompt files.** Before the prompt loop's next pass, it
  covers the reply's fields and its schema too (ADR-0063, ADR-0064).
- **A review scan of the new lines only.** `make review-scan SINCE=<tag>` would list only the wording
  lines changed since that tag. This close sorted them with `git blame` (approved 2026-12-23).
- **Choosing the answer model in live runs,** and **question categories,** in later rings.
- **A draft shown word by word.** ADR-0055 says to revisit the events if live mode has to show
  one.

## Close checklist
- [x] All tasks checked, or marked carried with a reason — T0 to T16 and F1 to F5, none carried
- [x] Exit criteria met, each with its evidence beside it — in the order of the exit criteria:
  - Live mode on the domain: T12's six measured runs went through `https://deploydesk.dev/live/`. On
    2026-12-23 you ran a predefined question and one of your own in a browser, with answer review off
    and on. T12's and T14's boxes.
  - No valid code: the browser check `No code, then a wrong code` ends with `Requests to /live/run:
    0.` T8's boxes.
  - Guessing: `test_block_starts_once_and_refuses_without_reading`,
    `test_unblock_id_lets_address_through_within_reading_interval`, and
    `dev/reviews/2026-12-19-live-runs.md`, "Guessing, the block and its lifting", "The flood" and
    "The live hosting check".
  - Spending: `test_twenty_overlapping_runs_admit_three`, and the same record's "The burst": 2 of 10
    runs ran, and the month's total stayed under the ceiling.
  - The switch: the same record's "The switch, and a revoked code", and your check on 2026-12-23.
    T12's and T14's boxes.
  - The streaming route: `test_query_stream_matches_buffered_query_and_listener`, for each of the
    frozen 53 eval questions. T2's boxes.
  - A ticket request: `test_query_stream_ticket_request_kept_nowhere`. T4's boxes.
  - No code or question in an address, and no code in a log line:
    `test_gateway_logs_keep_request_contents_out`, and the browser checks `The test code, then a new
    tab and a reload` and `The visitor's own question, run on the stack`. T5's, T8's and T9's boxes.
  - The repository: open since 2026-12-22, after a review with no open blocker or should-fix. The
    site links to it. ADR-0070, and T13's and T14's boxes.
  - Your read of the site: finished on 2026-12-21, before the repository opened. T1's boxes.
  - The claims: all 17 pages, in `dev/reviews/2026-12-22-repository.md`, "Every page against the
    claim rule". T13's boxes.
  - The ADRs, the threat model, ARCHITECTURE, `golden_53.jsonl`, the prompt files and `make check`:
    T10's and T15's boxes, and the boxes below.
- [x] `make review-scan` run before the tag, and its record committed in `dev/reviews/` — run on
  2026-12-23, exit 0. Its record is `dev/reviews/2026-12-23-code.md`, committed in `fdefa5c`
- [x] `make check` green locally — command and result beside this box — and in CI — run URL
  beside this box — locally on 2026-12-23, on `4b0443b` plus the close's files, in clean worktrees.
  Its parts ran at the same time, and each exited 0: 99.23% of statements covered, 99/99 diagrams,
  and the browser checks in 591.8 s, with `Live — Runs that the stack's gateway started: 19, the
  number that live.mjs counts.` CI passed on `fdefa5c`:
  https://github.com/lejsmont/deploydesk/actions/runs/51325418769
- [x] `golden_53.jsonl` unchanged since `m12-ring10`, asserted by its SHA-256 test —
  `git diff m12-ring10 -- evals/datasets/golden_53.jsonl` prints nothing, and
  `test_golden_questions_sha256_is_fixed` passed in that `make check`
- [x] DeployDesk's prompt files unchanged since `m12-ring10`, or changed only by the prompt edit
  the kickoff agreed, recorded in the history file — only `answer_revision.txt` changed, by one
  sentence, in `7833f8a`. `change-0008` in the history file records it
- [x] No search setting changed since `m12-ring10`, and `data/corpus/` and `data/fixtures/`
  unchanged — `git diff m12-ring10 -- data/corpus data/fixtures` prints nothing.
  `DEFAULT_RETRIEVE_K` is still 8. `dev/reviews/2026-12-23-code.md`, "Search code", names what
  changed in the search's files
- [x] The hosting check, with the live checks, passes on the open site, on the tagged commit's
  upload — on 2026-12-23, run after the tag, `make demo-hosting-check OPEN=1` printed `Live mode:
  on.` and `Checks failed: 0.` The upload is `98b5b65`'s. No file under `site/` and no part of the
  Worker has changed since, so the tagged commit needed no upload of its own
- [x] Every ADR of this ring committed and linked from `docs/adr/README.md` — ADR-0067 to ADR-0070,
  each with its row in that file; ADR-0070 in `4b0443b`
- [x] Durable lessons in `LEARNINGS.md` — the six entries dated 2026-12-23
- [x] Process retro: classify this ring's reviewer misses, false positives and implementer
  misses; apply the cheapest durable prevention for each recurring one; prune any dead check —
  `LEARNINGS.md`, "2026-12-23 — Process retro for this ring". No check was removed
- [x] Tagged `m13-ring11` — the annotated tag on `fdefa5c`
