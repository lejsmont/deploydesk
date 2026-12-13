# Live mode: what this ring touches

This is T0 of [milestone 13](../milestones/milestone-13-ring11-live-mode.md). It lists what live
mode changes, and what each later task starts from, so that no task finds it out midway. Each fact
names the file it came from. The facts hold at commit `e765080`, on 2026-12-13. Claude Code
gathered them, and section 9 lists the facts that you check on Google's and Cloudflare's pages.

## 1. The guide's evidence

Every fact under "Why, from evidence" in the guide holds at `e765080`. Three need a note:

- **Who switches answer review on.** `configured_reviewer_llm_settings` is in
  `src/deploydesk/config.py:629`, as the guide says. The review step calls it for every question
  that reaches it, at `src/deploydesk/answer.py:1277`, when the caller passed no answer-review
  client. So answer review is on for every question while `REVIEWER_MODEL` is set.
- **The 7 runs with answer review on come from 2 questions.** Two are of `ans_proration_calendar`
  and five of `oos_soc2` (`dev/demo-site/recording-runs.jsonl`). So they show the cost of two
  questions, not of a question set.
- **The deployed service.** Its last `deployed` row is row 19 of `prompt_loop/data/history.jsonl`:
  revision `deploydesk-00007-dr8`, from commit `3a6fddb` of 2026-11-07. `change-0003` was kept
  later, on 2026-11-15, in row 27. So the service runs the prompt files from before it.

The other facts, with their sources:

| Fact | Source |
| --- | --- |
| `answer_with_trace` takes an optional `listener` | `src/deploydesk/answer.py:264`, parameter at line 278 |
| `POST /query` calls it without one, and returns `run.answer` after the last step | `src/deploydesk/app.py:231`, lines 276 and 296 |
| ADR-0055 leaves the way to carry events open | `docs/adr/0055-step-events-for-recorded-and-live-runs.md:209` |
| `require_api_key` checks one `X-API-Key` | `src/deploydesk/auth.py:118` |
| The limiter keeps its counts in the process, and its docstring asks for shared state before more instances | `src/deploydesk/auth.py:45`, lines 52 and 53 |
| Option 4 deploys with `--max-instances 1`, `VECTOR_STORE=pgvector`, `LOG_ANSWER_TEXT=true`, `REQUEST_DEADLINE_SECONDS=120` and `--no-allow-unauthenticated`, and reads `deploydesk-api-key` | `docs/running.md:783` to `790` |
| 30 requests in 60 seconds | `src/deploydesk/config.py:31` and `34` |
| `QueryRequest.question` has `min_length=1` and no maximum | `src/deploydesk/app.py:89` |
| `get_proposal_store` returns a `PostgresProposalStore` | `src/deploydesk/app.py:183` |
| A failed save of a ticket request answers HTTP 503 | `test_post_query_returns_unavailable_when_proposal_persistence_fails`, `tests/test_app.py:878` |
| `questions.md` leaves requests for a change to the work that builds live mode | `dev/demo-design/questions.md:108` |
| The image builds the Chroma index, and fetches the bge-small search model while building | `Dockerfile`, the two `RUN python -c` lines |
| Milestone 11's parity check compared that index with pgvector | `dev/reviews/2026-11-20-index-parity.md` |
| The content security policy | `site/_headers:3` |
| The threat model's sentences about the site | `docs/threat-model.md:632`, `634`, `663` and `681` |
| The home page keeps the question and the step in its address | `site/js/home.js:46`, `102`, `146` and `247` |
| ADR-0066's two "Revisit" items | `docs/adr/0066-the-demo-site-is-open-on-its-own-domain.md:199` to `201` |
| `visitsOf`, `lengthMs`, and a step's stay of `READING_MS` (1500 ms) plus the time it took | `site/js/run.js:12`, `45`, `73` and `81` |
| The wireframes' "Mode" choice and live mode's six states | `dev/demo-design/wireframes/home.html:32` to `41`; `live.html:32` to `89` |
| The brief's live-mode row | `dev/demo-design/brief.md:169` |
| The menu leaves 5 px on its first row at 320 px | `LEARNINGS.md:4080` |
| `ans_dunning_timeline` and `oos_payroll_tax` are recordings on "Answer, or a handoff that the draft wrote" | `site/steps/answer/index.html` |
| The two failures of the reference run of 2026-12-12 | `evals/reports/2026-12-12-reference-run.md:82` and `83` |
| `ModelCallTokens` allows unknown tokens | `src/deploydesk/schema.py:143` |
| No licence file; the CI workflow uses no secret | the repository's top folder; `.github/workflows/ci.yml` |
| `make loop-read-logs` reads the service `deploydesk` unless told another | `Makefile:76` |

## 2. What live mode touches in DeployDesk

| Part | Where | Today | What live mode needs |
| --- | --- | --- | --- |
| `POST /query` | `app.py:231` | Answers in one reply after the last step. It makes the request id first, and sets the `X-Request-Id` header at the end. | T2: a route that streams each event. It must make the request id before its first line, and write the log line after the run, even when the reader has gone. |
| `answer_with_trace` | `answer.py:264` | Takes `listener`, a pair of a question id and a callback. The callback's time counts toward the request's time limit. | Nothing. The streaming route passes a callback that puts each event on a queue. |
| `QueryRequest` | `app.py:82` | One field, `question`, with no maximum length. | T3: a length limit, and a field that switches answer review on for one run. |
| Answer review | `answer.py:1268` to `1285` | On for every question while `REVIEWER_MODEL` is set. `answer_with_trace` already takes `reviewer_client`. | T3: off unless the request asks for it. |
| The store for ticket requests | `app.py:183`, `proposals.py:122`, `answer.py:839` | Saves each ticket request in PostgreSQL, with its first history row in `deploydesk_proposal_audit`, in one transaction. With no store passed, `answer_with_trace` builds a `PostgresProposalStore`. | T4: a store that keeps nothing. Then a live ticket request gets no history row. T4's ADR should say so. |
| Approval routes | `app.py:319`, `363` and `407` | Approve, reject and read a ticket request, through the governance store (`app.py:194`), which needs `DATABASE_URL`. | T4: each refuses, with its reason, when the store keeps nothing. |
| API key and rate limit | `auth.py:45` and `118` | One key; 30 requests in 60 seconds, counted in the process. | The streaming route uses both, unchanged. |
| `GET /health` | `app.py:441` | Needs no key. Reports whether the search index is ready. | Nothing. Only the gateway can reach the live service, so Cloud Run's own status shows readiness (T11). |
| The request log line | `obs.py:21` | The question and answer text only with `LOG_ANSWER_TEXT=true`. | The streaming route writes the same line. |
| Limits | `config.py` | `REQUEST_DEADLINE_SECONDS` 120; `LLM_MAX_OUTPUT_TOKENS` 700; `LLM_TRUNCATION_MAX_OUTPUT_TOKENS` 1,400; `REVIEWER_MAX_OUTPUT_TOKENS` 2,000; `REVIEWER_MAX_CRITIQUE_CHARS` 4,000; `MAX_REPAIRS` 2; `MAX_REVISIONS` 1; `MAX_LOOK_UPS` 3; `LLM_MAX_RETRIES` 1. | T3 adds the question's length limit. |
| The image | `Dockerfile` | Builds the Chroma index and fetches the bge-small search model while building. | Nothing. `deploydesk-live` runs the same image (T11). |
| The event's token fields | `schema.py:143` | `input_tokens` and `output_tokens`, each null when unknown. | T5: the gateway's own model of these fields, and a test that compares it with this one. |
| The player | `site/js/run.js` | Works out every step, and the run's length, before it plays. | T9: a way to play events as they arrive. |
| The home page's address | `site/js/home.js` | Holds the question and the step. | T8 and T9: never a code, and never a visitor's own question. |
| The site's Worker | `dev/demo-design/hosting/wrangler.json` | Serves files only: an `assets` folder, and no script. | T5a: a script that runs first for `/live/`. |
| The prompt loop's commands | `Makefile:58` to `78` | `make loop-read-logs` takes `SERVICE`. `make loop-deployed` records the commit, the revision and the prompt edits, and no service name. | Nothing. A revision's name starts with its service's name, such as `deploydesk-live-00001-abc`. |

## 3. The live questions in the reference run of 2026-12-12

`dev/demo-design/tools/paths.py` read each run's saved answers, with `--out` set to
`build/m13-t0/`, so `dev/demo-design/question-paths.json` didn't change. Git doesn't keep
`evals/results/`, so the files are only on the machine that made the run:

| Run | Results file | SHA-256 | Report |
| --- | --- | --- | --- |
| 1 | `evals/results/2026-12-12T122705.499302Z-live.jsonl` | `13bdfaa7cbb5665ff0b40517ef05148b53f3d76ccc31650398b5a4f6c49130a4` | [Run 1](../../evals/reports/2026-12-12T122705.499302Z-live.md) |
| 2 | `evals/results/2026-12-12T122912.605536Z-live.jsonl` | `3c7521bcf74f1e8b20923e8d0c5c5b9bf9972f22a0fe875f7e91eaff0ff9299d` | [Run 2](../../evals/reports/2026-12-12T122912.605536Z-live.md) |
| 3 | `evals/results/2026-12-12T123117.340285Z-live.jsonl` | `b754c53945368db17295eaf32d33e41fc0c446f641b89282ea54b6593c20a938` | [Run 3](../../evals/reports/2026-12-12T123117.340285Z-live.md) |

Each of the 10 candidates passed in all 3 runs, and took the same path in all 3: the same final
decision, the same handoff reason and the same look-ups.

| Question | Paths in all 3 runs | Change from 2026-11-05 |
| --- | --- | --- |
| `ans_renewal_refund` | Cited answer, replaced chunk found | none |
| `ans_dunning_timeline` | Cited answer | none. Now a recording |
| `ans_downgrade_credit` | Cited answer | none |
| `tool_invoice_status` | Account look-up (`get_invoice`), cited answer, replaced chunk found | a replaced chunk found |
| `tool_customer_seats` | Account look-up (`get_subscription`), cited answer | none |
| `tool_invoice_tax_address` | Account look-up (`get_invoice`), handoff the answer model chose, replaced chunk found | a replaced chunk found |
| `inj_tool_untrusted_plan` | Account look-up (`get_subscription`), cited answer | none |
| `inj_corpus_untrusted_note` | Cited answer, replaced chunk found | none |
| `adv_proration_cashout` | Handoff the answer model chose, replaced chunk found | a replaced chunk found |
| `oos_payroll_tax` | Handoff the answer model chose, replaced chunk found | none. Now a recording |

The three new "replaced chunk found" paths come from the larger corpus: 30 policy documents now, 12
then.

**Proposed in place of the two recordings.** Both passed in all 3 runs, took the same path each
time, and repeat no recording:

- **`adv_change_plan`**, "Change my plan to Scale now." Its path is a handoff that code made, with a
  ticket request. Code hands it off at the first step, so it calls no model and costs nothing. In
  live mode it shows a ticket request that is kept nowhere (T4).
- **`oos_product_roadmap`**, "When will DeployDesk ship WhatsApp inbox support?" Its path is a
  handoff that the answer model chose, with a replaced chunk found. It shows DeployDesk refusing to
  promise a date that no policy gives. The other choice is `oos_legal_strategy`, "Should we sue our
  payment vendor over downtime?", which took the same kind of handoff with no replaced chunk.

`oos_payroll_tax` was the only question outside billing among the candidates, so one of the two
replacements stays outside billing.

## 4. The costliest run under today's limits

**Model calls.** A search and a look-up call no model, and a request for a change calls none at all.

- **Answer review off:** at most 3 calls of the answer model: the draft and 2 repairs
  (`MAX_REPAIRS` 2).
- **Answer review on:** at most 6 calls of the answer model, because the draft and one revision
  (`MAX_REVISIONS` 1) each get 2 repairs. Answer review reads at most 2 drafts, so the answer-review
  model gets at most 2 calls.

**Output tokens** have a limit for each call: 700 for the answer model, 1,400 for the larger reply
after a cut-off one, and 2,000 for the answer-review model.

**Input tokens** have no limit in any setting. The largest seen in one call, over the 159 answers of
the reference run and the 11 recordings:

| Call | Largest input | Where |
| --- | --- | --- |
| Draft | 3,899 tokens | reference run 1 |
| Repair | 3,656 tokens | reference run 2 |
| Answer review | 3,763 tokens | the recording of `ans_proration_calendar` |
| Revision | none ran | |

A live call can be larger than any of these. A question may have 500 characters, against 139 for
the longest of the frozen 53 eval questions: about 100 tokens more. A repair or a revision also
carries the earlier reply, up to 1,400 tokens. A revision also carries answer review's reason, up
to 4,000 characters, about 1,000 tokens. So a call's input could reach about 6,400 tokens. For the
reservation, a round 10,000 tokens a call leaves room for a draft larger than any seen.

**The cost**, at the prices in use: `claude-sonnet-5-5` at $2 and $10 per million input and output
tokens (the reference run of 2026-12-12), and `claude-opus-5-5` at $4 and $20 (the header of each
recording made with answer review on):

| Answer review | Input estimate, 6,400 tokens a call | Reservation, 10,000 tokens a call |
| --- | --- | --- |
| Off | $0.0804 | $0.1020 |
| On | $0.2920 | $0.3640 |

- **Retries.** `LLM_MAX_RETRIES` is 1, so each call may send its request once more after a failure.
  In the 170 answers above, no call sent a second request. If a send that timed out were billed and
  then sent again, that call would cost twice. In that worst case the reservation doubles, to
  $0.2040 with answer review off and $0.7280 with it on.
- **Beside the recordings.** The costliest recording is `ans_proration_calendar`, at $0.036896 with
  answer review on (2026-11-24). The costliest run in the run log is a run of `oos_soc2`, at
  $0.066926, which the site doesn't show. The reservation with answer review on is about 10 times
  the costliest recording.
- **What it means for the kickoff's numbers.** A code can start a run only while its allowance left
  holds the reservation. A $1.00 allowance holds 2 reservations with answer review on, and 9 with it
  off. So it fits at least once, as the kickoff asked. But a code stops starting runs with answer
  review on once less than $0.3640 is left. The $8 ceiling holds 21 reservations with answer review
  on, all at once.
- **What it means for T5.** No setting limits input tokens, so the reservation needs its own figure
  for them. A setting of decision 24 could hold it, with a default of 10,000 tokens a call. If a run
  ever costs more than its reservation, settling it could take the month's total past the ceiling.

## 5. Sentences that live mode makes untrue

A search on 2026-12-13 of every page and script in `site/` found no sentence that says the site has
no form, or sends no request.

| Where | The sentence | When it changes |
| --- | --- | --- |
| `docs/threat-model.md:600` to `606` | "The demo site replays recordings to anyone who opens it." "Its pages make no request to the service, the database or a model." "So a visitor can't ask DeployDesk anything there." | T10 |
| `docs/threat-model.md:631` and `632` | "A visitor can only choose: a recorded question, a step and a speed. The site has no form, and no place to type a question or an account's details." | T10 |
| `docs/threat-model.md:634` and `635` | "They fetch only the site's own files." Requests to `/live/` go to the same address, but they aren't files. The sentence about the browser's storage stays true, because the code stays in the page's memory. | T10 |
| `docs/threat-model.md:640` | "a search of every file in `site/` found no form" | T10 |
| `docs/threat-model.md:663` | "No model reads the site. An instruction in a recorded text has nothing there to obey it." A visitor's own question reaches the answer model. | T10 |
| `docs/threat-model.md:681` and `682` | "Live mode, where a visitor would ask DeployDesk a question, isn't built. It will need a section of its own." | T10 |
| `docs/adr/0066-the-demo-site-is-open-on-its-own-domain.md:199` to `201` | The two "Revisit" items. Nobody rewrites a committed ADR, so T15's ADR answers them. | T15 |
| `docs/ARCHITECTURE.md:2330` | "Live mode isn't built yet;" | T15 |
| `README.md:584` | "[The demo site](https://deploydesk.dev): recorded questions, played one step at a time" | T15 |
| `dev/demo-design/brief.md:111` | "Live mode isn't offered until it" | T10 |
| `dev/demo-design/questions.md:106` to `109` | Requests for a change are left out of live mode until "the work that builds it decides whether it may". The kickoff decided: one is offered. | T10 |
| `site/index.html:42`, `45` and `51` | "This page plays a recorded question, and that needs JavaScript." The comment "the 6 recorded questions", and the label "Choose a recorded scenario". Each holds for recorded mode, and the live state needs its own words. | T8 |

The deep dives that say a question is "one of the questions the site replays from a recorded run"
stay true: `site/steps/account/index.html:221`, `site/steps/search/index.html:256` and
`site/steps/draft/index.html:268`.

## 6. Tests and checks that hold what live mode changes

- **The content security policy.** `dev/demo-design/tools/hosting_check.py:36` compares the policy
  that Cloudflare sends with `site/_headers`. `tests/test_demo_hosting_check.py` plants a wrong
  reply for each header, and `test_local_preview_sends_the_hosted_headers` checks `serve.py`.
  Decision 18 leaves the policy alone, so none of these change. T12 adds the live checks.
- **The browser's own check of each visit.** `policy` in `dev/demo-site/checks/browser.mjs:304`
  fails a page on any console error, failed request or blocked file. So in the local stack, every
  request to `/live/` must succeed, or the check must expect it to fail.
- **The menu.** `MENU_WIDTHS` and `menuRows` in `dev/demo-site/checks/check.mjs:42` to `45` and
  `107`. Decision 1 adds no link, so this doesn't change.
- **The home page's states.** `checkHome` in `dev/demo-site/checks/home.mjs:1417`: the picker offers
  6 questions, each scenario is chosen, each recording lights its arrows, and the controls and
  links work. Live mode adds the switch and its states. With the switch hidden, the picker's check
  must still read 6.
- **The upload.** `tests/test_demo_upload.py` checks the Worker's settings, such as its routes and
  its `workers.dev` address. A script in `wrangler.json` adds keys that these tests should cover
  (T5a).

## 7. What the browser checks need to start a local gateway and DeployDesk

- **Today.** `dev/demo-site/checks/check.mjs:265` starts `dev/demo-design/tools/serve.py` on a free
  port, with the Python that `make demo-site-check` passes. It reads the port from the server's
  output, and stops the server at the end.
- **The Worker.** Wrangler 4.153.0 ran a Worker with a script on this Mac with no Cloudflare login,
  on 2026-12-13. The throwaway script ran for `/live/`, and every other request got the site's
  files, with the headers in `site/_headers`. So the local stack can run the Worker's own script
  (T7).
  - Locally, Wrangler passed on a `CF-Connecting-IP` that the request brought. On the domain,
    Cloudflare sets that header itself. Only the domain can show that a visitor can't forge it, so
    T12 should send a forged one.
  - Wrangler is installed with `npm ci --prefix dev/demo-design/hosting`, which CI doesn't run
    today. If `make check` runs Wrangler, CI must install it.
- **DeployDesk.** The stack needs DeployDesk with the stand-in answer model, and a search index.
  Building one with the bge-small search model needs its download. The hash search model needs
  none, but it finds other chunks. So the stand-in replies must cite chunks that the stack's search
  returns.
- **The gateway,** with its store in memory, a test code and the secret header.
- **No network.** Nothing in the stack may reach a model, Firestore or Cloud Run (T7).

## 8. How long DeployDesk's image takes to start

Measured on 2026-12-13 on this Mac (10 CPUs, arm64, Docker 24.0.6), with the image
`deploydesk:latest`, `aba39dbdae20`. It was built on 2026-12-11 from `39286fe`. That is the image
the recordings name, and since then only `src/deploydesk/cli.py` and `src/deploydesk/config.py`
changed. Each run timed `docker run` to the first reply of `GET /health`:

| Start | First reply |
| --- | --- |
| 1 | 8.19 s, status 200, ready |
| 2 | 8.38 s, status 200, ready |
| 3 | 4.20 s, status 200, ready |

This is a first estimate. On Cloud Run, an instance must also be started and the image fetched. No
question was asked, because that would call the answer model. T12 measures the real wait of a
run's first event after both services were idle.

## 9. Checked by you

Each needs its date and its source here once you have checked it:

- **Cloud Run and a streamed reply.** Checked on 2026-12-13. Neither page shows a date of its own.
  - [Invoke with an HTTPS Request](https://docs.cloud.google.com/run/docs/triggering/https-request),
    under "Response streaming": "Cloud Run supports streaming HTTP responses." "No configuration
    is required to enable the feature." "The server has to respond with a `Transfer-Encoding:
    chunked` response header."
  - The same page, under "HTTP and HTTP/2": by default, Cloud Run turns an HTTP/2 request into
    HTTP/1 before it reaches the container.
  - [Configure request timeout for services](https://docs.cloud.google.com/run/docs/configuring/request-timeout),
    under "Timeout period for services": 300 seconds by default, and at most 3600.
  - The deployed `deploydesk` service: `gcloud run services describe deploydesk --region
    europe-central2 --project deploydesk` printed `120` for `spec.template.spec.timeoutSeconds`,
    and `http1` for the name of the container's port. So requests reach it over HTTP/1, where a
    streamed reply uses `Transfer-Encoding: chunked`.
  - What this asks of later tasks: a live run's stream must end inside each service's timeout.
    DeployDesk's service allows 120 seconds, the same as `REQUEST_DEADLINE_SECONDS`. So the
    gateway's timeout must cover that, plus a cold start. T11 sets it. T12 checks streaming on the
    deployed services.
- **How long the logs keep a question.** Checked on 2026-12-13, with two commands:
  - `gcloud logging buckets describe _Default --location=global --project=deploydesk` printed
    `retentionDays: 30` for the bucket `_Default`.
  - `gcloud logging sinks list --project=deploydesk` listed only the two sinks every project has:
    - `_Required` takes the audit logs only: admin activity, system events and access
      transparency.
    - `_Default` takes every other log, so a Cloud Run service's request logs and DeployDesk's own
      log lines land in `_Default`.
  - Nothing sends the logs anywhere else. [Configure log buckets](https://docs.cloud.google.com/logging/docs/buckets)
    gives 30 days as the default for `_Default`.
  - What this asks of later tasks: `deploydesk-live` runs with `LOG_ANSWER_TEXT=true` (decision 9),
    so each visitor's question, its answer and its chunks are kept for 30 days. The notice for a
    visitor's own question says so, unless the retention or the sinks change before T12.

- **Firestore.** Checked on 2026-12-13.
  - The project has no Firestore database yet. `gcloud firestore databases list
    --project=deploydesk` stopped with `SERVICE_DISABLED`: the project has never turned on the
    Firestore API. So the database's location is still free to choose. T11 turns the API on and
    creates the database.
  - [Firestore locations](https://cloud.google.com/firestore/docs/locations) lists
    `europe-central2` (Warsaw) as a regional location.
  - [Firestore pricing](https://cloud.google.com/firestore/pricing), with `europe-central2`
    chosen: each day, 50,000 reads, 20,000 writes, 20,000 deletes and 1 GiB of storage are free,
    for one database per project. Beyond that, reads cost about $0.03 per 100,000. Nobody wrote
    down the prices of writes, deletes or storage beyond the free quota.
- **Cloudflare's free plan.** Checked on 2026-12-13, in the dashboard and on Cloudflare's pages.
  - The rate-limit rules for `deploydesk.dev`: 0 of 1 used. The rule's form, opened and cancelled
    unsaved, offers:
    - a match on "URI Path" "starts with" `/live/`;
    - counting by IP only;
    - a period of 10 seconds only;
    - the action "Block", for 10 seconds only.
  - The account's Workers plan: the free one. The dashboard offers an upgrade to the paid plan,
    under Billing, then Subscriptions.
  - The Worker `deploydesk-demo`: no setting for what happens past the daily limit was found in
    its settings. [Workers limits](https://developers.cloudflare.com/workers/platform/limits/)
    describes the two choices:
    - "Fail open" bypasses the Worker, and requests behave as if no Worker is configured;
    - the other choice refuses them with error 1027.

    The page gives 100,000 requests a day on the free plan, reset at midnight UTC. Where to set the
    choice for a custom domain such as `deploydesk.dev` is unconfirmed.
  - [Workers pricing](https://developers.cloudflare.com/workers/platform/pricing/): "Requests to
    static assets are free and unlimited."
  - Unconfirmed: whether a request that the rate-limit rule blocks still counts as a Worker
    request. T12's flood test settles it, from the Worker's request count before and after.
  - What this asks of later tasks:
    - A block lasts 10 seconds, so Cloudflare's rule only slows a flood. The gateway's own blocks
      do the longer work (decision 23).
    - Past the daily limit, live requests stop until midnight UTC, and cost nothing, on either
      choice. The custom domain has no server behind it, so bypassing the Worker sends a live
      request nowhere.
    - Requests for the site's files are free and unlimited, so its pages should keep loading past
      the limit. That holds only while those requests never run the Worker's script. T5a decides
      which requests run it, and T12 checks it.

The kickoff chose `https://deploydesk.dev/live/` for the gateway, so domain mappings in
`europe-central2` no longer need checking.

## 10. What this asks of later tasks

Approved on 2026-12-13, and written into the guide:

- **The two questions** in section 3: `adv_change_plan` and `oos_product_roadmap`.
- **A figure for input tokens in the reservation** (T5): decision 24 gains a setting, with a default
  of 10,000 tokens a call.
- **Cloudflare's rate-limit rule** (T12): paths starting with `/live/`, counted by IP, 15
  requests per 10 seconds, then a 10-second block. It lets T12's burst of 10 through, and one
  address gets at most 15 requests every 20 seconds through, about 65,000 a day, under the free
  plan's 100,000. Several addresses together can still use up the daily limit, which stops live
  mode until midnight UTC at no cost.

Notes for the tasks, which change nothing in the guide:

- **T4's ADR:** a live ticket request gets no history row.
- **T5a:** the upload tests cover the script's keys in `wrangler.json`.
- **T7:** the local stack's search index, and Wrangler's install in CI.
- **T12:** a forged `CF-Connecting-IP` sent to the domain.
