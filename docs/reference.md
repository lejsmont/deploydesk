# DeployDesk reference

Use this page to look up one thing: a setting, a command, or a score. Each part stands on its own,
so you can jump straight to the one you need:

- [Settings reference](#settings-reference): every setting that DeployDesk reads, its default, and
  what it changes. Three parts below it explain answer review, the two search modes and the
  one-line chunk summaries.
- [What the commands do](#what-the-commands-do): one row for each command.
- [Reading the scores](#reading-the-scores): what a scored run prints, and what it can and can't
  tell you.

This page gives no steps from start to finish. For those, use
[the run and test options](running.md) or [the prompt loop guide](prompt-loop.md). Run every
command from the repository's top folder, the one that holds `README.md`.

---

# Settings reference

DeployDesk reads each setting below from an environment variable. Keep yours in a `.env` file in
the repository's top folder:

```bash
# Copy the example settings file to .env
cp .env.example .env
```

Then fill in the settings that you need. Each placeholder in the copy starts with
`replace-with-`. A paid command also needs its prices, which you add yourself.

Not every command reads `.env`, so check where yours gets its settings:

- **These read `.env` themselves:** `python3 -m src.cli`, `src.ingest`, `src.governance`,
  `src.judge` and `src.summarize_chunks`. So do `make eval-live`, every prompt loop command that
  needs a setting, `make reader-test`, and the parked loop's `improve` and `judge` commands.
- **These read only your shell's settings:** `python3 -m src.eval` without a real answer model,
  with or without `--report`, and `make mcp`. Put each setting in front of
  the command, such as `EMBEDDINGS=local python3 -m src.eval --report`, or export it first.
- **The web server** reads `.env` when it starts, before it answers any request. So `/health`
  uses the same settings as `/query` from the first request. If you change `.env`, start the
  server again.
- **The Docker container** gets the file through `docker run --env-file .env`, and doesn't read it
  itself.
- **Live mode's gateway** reads only its own environment, never `.env`. In live mode, a visitor
  to the demo site asks their own question with an access code. The gateway checks the code and
  the spending, then passes the question to the live service, a private copy of DeployDesk. See
  [its settings](#live-modes-gateway).
- **Live mode's commands**, such as `make live-spend`, read only your shell's settings and the
  `make` command line, never `.env`. See [their settings](#live-modes-commands).

A few more rules:

- A setting exported in your shell wins over the same line in `.env`, even when the shell value is
  empty. A setting in front of a command wins too.
- Git ignores `.env`, so your keys stay out of the repository. No key belongs in the source code.
- `EVAL_DATASET`, `EVAL_ADJUDICATE` and `CATEGORY_NEWEST_RUN` are Make settings. Make reads them
  from your shell or the `make` command line, never from `.env`.

The tables below group the settings by the part of DeployDesk they change. Every table has the same
columns:

- **Required?** says when you must set the setting. "Optional" means that the default works.
- **Default** is the value used when the setting is missing. "None" means no value, and some
  cells describe the default instead of quoting it. A blank number, store or search mode is an
  error, so leave its line out instead. `PORT` is the one exception: a blank `PORT` means `8080`.
- **What it does** says what the setting changes. Every price must be a number above zero, in
  dollars for a million tokens.

A value that DeployDesk can't use stops the command with an error, before any model call. An
ordinary question to the web service gets HTTP 503 instead. Answer review is the one exception, as
its table says.

### Answer model

The answer model is the language model that drafts each answer.

| Setting | Required? | Default | What it does |
| --- | --- | --- | --- |
| `DEPLOYDESK_LLM_MODEL` | for every answer from a real model | none | The answer model's id, sent to the provider that `LLM_PROVIDER` names. The judge model's commands need it too, to check that the judge model is a different one. `make loop-group` needs it to leave out answers from another answer model. `python3 -m src.cli --model <id>` replaces it for one run. |
| `LLM_API_KEY` | for every answer from a real model | none | The API key for the answer model's provider. The judge model and the proposer model also use it when their own key is blank and their provider is `anthropic`. |
| `LLM_PROVIDER` | optional | `anthropic` | How DeployDesk sends requests to the answer model: `anthropic`, or `openai` for any provider that accepts OpenAI's request format. |
| `LLM_BASE_URL` | optional | the provider's own address | The address that requests go to. Set it for a provider that accepts OpenAI's request format, such as DeepSeek. |
| `LLM_OUTPUT_TOKEN_PARAMETER` | optional; required for the `openai` provider | none | The request field that carries the output limit: `max_completion_tokens` for current OpenAI chat models, or `max_tokens` for DeepSeek. The `anthropic` provider doesn't use it. |
| `LLM_JSON_SCHEMA` | optional; for the `openai` provider | blank, which means `false` | `true` sends the reply's three fields as a JSON schema with each call to the answer model, as a `response_format` of type `json_schema`. Set it only if the endpoint accepts that. Blank or `false`: DeployDesk sends no schema of its own, and a `response_format` in `LLM_EXTRA_PARAMS` still goes out. Any other value stops with an error. The `anthropic` provider always sends the schema, and the chunk-summary writer ignores this setting. |
| `LLM_MAX_OUTPUT_TOKENS` | optional | `700` | The most tokens that an ordinary reply may use. If you raise it to `1400` or more, raise `LLM_TRUNCATION_MAX_OUTPUT_TOKENS` above it too. |
| `LLM_TRUNCATION_MAX_OUTPUT_TOKENS` | optional | `1400` | The larger limit for the one retry after a reply is cut off; see [When a reply is cut off](#when-a-reply-is-cut-off). The chunk-summary writer uses it the same way. It must be larger than `LLM_MAX_OUTPUT_TOKENS`, or every question stops with an error. |
| `LLM_EXTRA_PARAMS` | optional | none | A JSON object added to each request to the answer model. It can't replace the model, the prompt, the output limit or the reply's schema: a `format` inside `output_config`, or a `response_format` when `LLM_JSON_SCHEMA=true`. With the `anthropic` provider, its `output_config`, such as `{"effort": "low"}`, goes out with the schema in the same field. |
| `ANTHROPIC_API_KEY` | optional | none | An older name for the answer model's key. DeployDesk uses it only when `LLM_API_KEY` is blank and `LLM_PROVIDER` is `anthropic`. `make reader-test` uses it when `READER_TEST_API_KEY` is blank. |

### Time limits for model calls

The three network settings apply to every model client. That covers the answer model, the judge
model, the answer-review model, the proposer model, the chunk-summary writer and the reader test.
`REQUEST_DEADLINE_SECONDS` applies only while DeployDesk answers one question, answer review
included.

| Setting | Required? | Default | What it does |
| --- | --- | --- | --- |
| `LLM_TIMEOUT_SECONDS` | optional | `30` | How many seconds a client waits while no data arrives. A reply that keeps sending data can take longer. |
| `LLM_CONNECT_TIMEOUT_SECONDS` | optional | `5` | How many seconds a client waits to connect. |
| `LLM_MAX_RETRIES` | optional | `1` | How many times the client library retries a failed call. `0` turns retries off. |
| `REQUEST_DEADLINE_SECONDS` | optional | `120` | The time limit for one question. Before each model call, DeployDesk adds the time already spent to `LLM_TIMEOUT_SECONDS * (LLM_MAX_RETRIES + 1)`. If the sum is over this limit, it doesn't make the call. |

The seconds must be numbers above zero, and `LLM_MAX_RETRIES` a whole number of 0 or more. What
happens when the request deadline stops a call:

- Before a draft or a repair call, DeployDesk declines the question. It says it can't answer, so a
  billing specialist, the person who answers handed-off questions, must answer instead.
- Before a review call, the checked draft goes out without answer review.
- If `LLM_TIMEOUT_SECONDS * (LLM_MAX_RETRIES + 1)` alone is over `REQUEST_DEADLINE_SECONDS`, no call
  could ever start. So every question stops with an error, and the web service answers HTTP 503.

DeployDesk checks the deadline only before a call. It doesn't stop a call, a client-library retry
or a look-up that has already started. So a question can take longer than the limit. On Cloud
Run, the service's own timeout can then end the request with an HTTP timeout instead of an answer.

### Limits on look-ups, repairs and revisions

These settings limit how often one question may repeat a step. They apply wherever DeployDesk
answers a question: the web service, the terminal program and an eval run. Each has a ceiling,
the highest value it may take, and each ceiling is a setting too.

| Setting | Required? | Default | What it does |
| --- | --- | --- | --- |
| `MAX_LOOK_UPS` | optional | `3` | How many account look-ups one question may make. A failed look-up counts. The search counts toward no limit, because a question searches at most once. |
| `MAX_LOOK_UPS_CEILING` | optional | `10` | The highest value that `MAX_LOOK_UPS` may take. |
| `MAX_REPAIRS` | optional | `2` | How many repairs each draft may get: the first draft, and each revision. A larger reply after a cut-off reply takes the place of one. |
| `MAX_REPAIRS_CEILING` | optional | `3` | The highest value that `MAX_REPAIRS` may take. |
| `MAX_REVISIONS` | optional | `1` | How many revisions answer review may ask for in one question. |
| `MAX_REVISIONS_CEILING` | optional | `2` | The highest value that `MAX_REVISIONS` may take. |

Each value must be a whole number of 0 or more. What happens at the edges:

- With `MAX_LOOK_UPS=0`, DeployDesk declines any question that needs a look-up.
- With `MAX_REPAIRS=0`, it declines as soon as a reply fails the check.
- With `MAX_REVISIONS=0`, it declines the first time answer review asks for a revision.
- A value above its ceiling, or one that isn't a whole number of 0 or more, stops every question
  before any search or model call. The error names the setting, as in "MAX_LOOK_UPS is 11, above
  MAX_LOOK_UPS_CEILING (10)". The web service answers HTTP 503.

At the ceilings' defaults, a question with answer review on makes at most 15 model calls. That
is 3 drafts, each with 3 repairs, and 3 readings by answer review.
[ADR-0060](adr/0060-limits-on-one-question-are-settings.md) explains the ceilings. The demo
site's page "Limits and cost" shows the defaults, never your own settings.

### Web service

| Setting | Required? | Default | What it does |
| --- | --- | --- | --- |
| `API_KEY` | for the web service's `/query`, `/query/stream` and `/proposals/` routes, and for `make loop-send` | none | The secret that callers send in the `X-API-Key` header. A missing or wrong key gets HTTP 401. A missing or blank `API_KEY` makes those routes answer HTTP 503. `GET /health` needs no key. |
| `RATE_LIMIT_REQUESTS` | optional | `30` | How many requests one API key may make in each window. The next one gets HTTP 429, with a `Retry-After` header. Each running copy of the service keeps its own count, in memory. |
| `RATE_LIMIT_WINDOW_SECONDS` | optional | `60` | The length of that window, in seconds. |
| `RETRIEVE_K` | optional | `8` | The most chunks the web service gives the answer model for each question. Changing it can change the evidence, and so the answers. It must be a positive whole number. Otherwise `POST /query` answers 503. Only the web service reads it: `python3 -m src.cli` uses `--k`, which must be positive too, and scoring runs and `make loop-answer` always use `8`. |
| `TICKET_REQUEST_STORE` | optional | `postgres` | Where the web service keeps ticket requests. `postgres` saves each one, with its history, in the database that `DATABASE_URL` names. `none` keeps no ticket request, for the live service: the step events show it, and the reply says it isn't kept and gives no id. With `none`, the `/proposals/` routes answer HTTP 404 with the reason `ticket_requests_not_kept`. Another value makes `/query`, `/query/stream` and the `/proposals/` routes answer 503. The terminal program, MCP, the recording command and scoring runs don't read it. |
| `QUESTION_MAX_CHARS` | optional | `500` | The longest question that `POST /query/stream` accepts. It counts Unicode code points in the question as sent, so spaces count. A longer question gets HTTP 422 with the reason `question_too_long`, before any model call. It must be a positive whole number. Otherwise `POST /query/stream` answers 503. `POST /query` has no such limit. Live mode's gateway reads the same setting, and there it is required. |
| `LOG_ANSWER_TEXT` | optional | `false` | Only `true` adds text to each HTTP request log line: `question_text`, `answer_text`, and the answer's `citations`. The `passages` field gets the text of each chunk DeployDesk gave the answer model. It also adds `tool_evidence`: each look-up's argument values, and the matching account record, read again when the request ends. Capital letters and spaces around `true` don't matter. `make loop-read-logs` needs it on. Keep it off for real customer data. |
| `PORT` | optional | `8080` | The port that the container's web server listens on. The local `uvicorn src.app:app` command uses port 8000 instead. |

### Search and storage

| Setting | Required? | Default | What it does |
| --- | --- | --- | --- |
| `VECTOR_STORE` | optional | `chroma` | Where DeployDesk keeps and searches the policy chunks: `chroma`, a local index in the `.chroma` folder, or `pgvector`, a PostgreSQL database. `make eval-live`, `make loop-answer` and `make loop-retest` always use `chroma`, whatever `.env` or your shell says. |
| `DATABASE_URL` | for `VECTOR_STORE=pgvector`, and for ticket requests | none | The PostgreSQL connection string. DeployDesk saves each ticket request, a request to create a ticket, there until a billing specialist approves or rejects it. |
| `EMBEDDINGS` | optional | `hash` | The search model: `hash`, the hash search model, or `local`, the bge-small search model. `make eval-live`, `make loop-answer` and `make loop-retest` always use `local`, whatever `.env` or your shell says. `python3 -m src.eval --runner product_live` refuses `hash`. The container image sets `local`, but an `EMBEDDINGS` line in the file that `docker run --env-file` passes replaces it. The copied example says `hash`, so change it to `local` for Docker. [The two search modes](#the-two-search-modes) explains the choice. |
| `EMBEDDING_MODEL_CACHE` | optional | `.fastembed` in the repository's top folder | The folder that holds the downloaded bge-small search model. The container image uses `/app/.fastembed`. |

### Scoring runs

| Setting | Required? | Default | What it does |
| --- | --- | --- | --- |
| `EVAL_DATASET` | optional; Make only | `evals/datasets/golden_53.jsonl` | The question set that `make eval-live` answers: the questions, each with its answer key. The default holds the frozen 53 eval questions, a question set that never changes, so runs stay comparable. A prompt-loop retest reuses only a run of that file. To collect answers without scores, use `evals/datasets/fresh_adjudication.jsonl` with `EVAL_ADJUDICATE=1`. |
| `EVAL_ADJUDICATE` | optional; Make only | `0` | `1` makes `make eval-live` pass `--adjudicate`, so it saves the answers without scoring them. |
| `LIVE_EVAL_INPUT_USD_PER_MTOK` | for `make eval-live`, `make loop-answer`, `make loop-send` and `make loop-retest` | none | The answer model's current price for a million input tokens, in dollars. |
| `LIVE_EVAL_OUTPUT_USD_PER_MTOK` | for `make eval-live`, `make loop-answer`, `make loop-send` and `make loop-retest` | none | The answer model's current price for a million output tokens, in dollars. |
| `CATEGORY_NEWEST_RUN` | optional; Make only | the newest saved run of `golden_53.jsonl`, by file name | The saved run of the frozen 53 eval questions behind the newest-run column of `make category-rates`. It must be a complete `make eval-live` run whose every row records the SHA-256 of `golden_53.jsonl`. |

### Judge model

The judge model is the language model that grades saved answers. It must not be the answer model:
if `JUDGE_PROVIDER` and `JUDGE_MODEL` both match the answer model's, the command stops. The same
provider with another model is allowed.

| Setting | Required? | Default | What it does |
| --- | --- | --- | --- |
| `JUDGE_MODEL` | for `python3 -m src.judge`, `make loop-judge`, `make loop-retest` and the parked loop's `python3 -m improvement_loop.judge` | none | The judge model's id, sent to the provider that `JUDGE_PROVIDER` names. |
| `JUDGE_PROVIDER` | optional | `anthropic` | How DeployDesk sends requests to the judge model: `anthropic`, or `openai` for any provider that accepts OpenAI's request format. |
| `JUDGE_API_KEY` | optional with the `anthropic` provider; required with `openai` | none | The API key sent only to the judge model's provider. When it is blank and the provider is `anthropic`, the judge model uses `LLM_API_KEY`, then `ANTHROPIC_API_KEY`. |
| `JUDGE_BASE_URL` | optional | the provider's own address | The address that judge model requests go to. Set it for a provider that accepts OpenAI's request format. |
| `JUDGE_OUTPUT_TOKEN_PARAMETER` | optional; required for the `openai` provider | none | The request field that carries the judge model's output limit, such as `max_completion_tokens`. |
| `JUDGE_MAX_OUTPUT_TOKENS` | optional | `2000` | The most tokens that one verdict may use. |
| `JUDGE_EXTRA_PARAMS` | optional | none | A JSON object added to each request to the judge model. It can't replace the model, the prompt or the output limit. |
| `JUDGE_INPUT_USD_PER_MTOK` | for `python3 -m src.judge`, `make loop-judge`, `make loop-retest` and the parked loop's `python3 -m improvement_loop.judge` | none | The judge model's current price for a million input tokens, in dollars. |
| `JUDGE_OUTPUT_USD_PER_MTOK` | for `python3 -m src.judge`, `make loop-judge`, `make loop-retest` and the parked loop's `python3 -m improvement_loop.judge` | none | The judge model's current price for a million output tokens, in dollars. |

### Answer-review model

The answer-review model is the second language model, used only in answer review.
[Optional answer review](#optional-answer-review) explains that step. A wrong value in this table
doesn't stop the question. DeployDesk skips answer review instead, and the trace, the record of
what happened to one question, gives the reason. The exception is a `POST /query/stream` request
that asks for answer review: it gets HTTP 503 before the run, with the reason
`answer_review_unavailable`.

| Setting | Required? | Default | What it does |
| --- | --- | --- | --- |
| `REVIEWER_MODEL` | optional; must be blank for `make loop-answer` and `make loop-retest` | blank, so answer review is off | The answer-review model's id. When it is set, each draft that passes DeployDesk's own checks goes to answer review. Those checks cover its format, its citations and the account facts they can read. `POST /query/stream` is the exception: it runs answer review only for a request that asks for it. |
| `REVIEWER_PROVIDER` | optional | `anthropic` | How DeployDesk sends requests to the answer-review model: `anthropic`, or `openai` for any provider that accepts OpenAI's request format. |
| `REVIEWER_API_KEY` | when `REVIEWER_MODEL` is set | none | The API key sent only to the answer-review model's provider. It never falls back to another key. |
| `REVIEWER_BASE_URL` | optional | the provider's own address | The address that answer review requests go to. Set it for a provider that accepts OpenAI's request format. |
| `REVIEWER_OUTPUT_TOKEN_PARAMETER` | optional; required for the `openai` provider | none | The request field that carries the answer-review model's output limit. |
| `REVIEWER_MAX_OUTPUT_TOKENS` | optional | `2000` | The most tokens that one review reply may use. It is separate from the answer's limit. |
| `REVIEWER_EXTRA_PARAMS` | optional | none | A JSON object added to each request to the answer-review model. It can't replace the model, the prompt or the output limit. |
| `REVIEWER_MAX_CRITIQUE_CHARS` | optional | `4000` | How many characters of a critique DeployDesk keeps, from its start. Saved traces keep only the shortened critique. The `answer_review_completed` log record holds the cut and the original length as extra fields, which DeployDesk's own log formats don't print. It must be a whole number above zero. |
| `REVIEWER_INPUT_USD_PER_MTOK` | for `make demo-record` with answer review on | none | The answer-review model's current price for a million input tokens, in dollars. The plan's cost estimate and the recorded `review` step's cost use it. |
| `REVIEWER_OUTPUT_USD_PER_MTOK` | for `make demo-record` with answer review on | none | The answer-review model's current price for a million output tokens, in dollars, used as the input price is. |

### Proposer model

The proposer model is the language model that suggests prompt edits in the prompt loop. Only
`make loop-propose` calls it.

| Setting | Required? | Default | What it does |
| --- | --- | --- | --- |
| `PROPOSER_MODEL` | for `make loop-propose` | none | The proposer model's id. |
| `PROPOSER_PROVIDER` | optional | `anthropic` | The proposer model's provider. `anthropic` is the only one that `make loop-propose` supports. |
| `PROPOSER_API_KEY` | optional | none | The API key sent only to the proposer model's provider. When it is blank, the proposer model uses `LLM_API_KEY`, then `ANTHROPIC_API_KEY`. |
| `PROPOSER_INPUT_USD_PER_MTOK` | for `make loop-propose` | none | The proposer model's current price for a million input tokens, in dollars. |
| `PROPOSER_OUTPUT_USD_PER_MTOK` | for `make loop-propose` | none | The proposer model's current price for a million output tokens, in dollars. |

### Reader test

`make reader-test` sends the text in `passage.md` to a small model, to check that a newcomer can
follow it. It needs a key and both prices, even when it only prints the cost.

| Setting | Required? | Default | What it does |
| --- | --- | --- | --- |
| `READER_TEST_MODEL` | optional | `claude-haiku-5-5` | The model that `make reader-test` sends `passage.md` and `questions.md` to, through Anthropic's API. |
| `READER_TEST_API_KEY` | for `make reader-test`, unless `ANTHROPIC_API_KEY` is set | none | The API key for `make reader-test`. When it is blank, the command uses `ANTHROPIC_API_KEY`. |
| `READER_TEST_INPUT_USD_PER_MTOK` | for `make reader-test` | none | The model's current price for a million input tokens, in dollars. |
| `READER_TEST_OUTPUT_USD_PER_MTOK` | for `make reader-test` | none | The model's current price for a million output tokens, in dollars. |

### Demo site's hosting

`make demo-upload` prints what it would upload. With `CONFIRM=1`, it puts `site/` and the Worker's
script on the demo site on Cloudflare, at its own domain. `make demo-hosting-check` checks the files
there and, with `OPEN=1`, live mode's routes. Test option 14 in `docs/running.md` shows how to fill
in each value.

| Setting | Required? | Default | What it does |
| --- | --- | --- | --- |
| `CLOUDFLARE_API_TOKEN` | for `make demo-upload CONFIRM=1` | none | The token Wrangler uploads with. It can only edit Workers, in this one account. |
| `CLOUDFLARE_ACCOUNT_ID` | for `make demo-upload CONFIRM=1` | none | The Cloudflare account that holds the Worker. |
| `DEMO_SITE_URL` | for `make demo-hosting-check` | none | The site's address: `https://` and the hostname that Cloudflare sends to the Worker, its Custom Domain in `dev/demo-design/hosting/wrangler.json`. Nothing goes after it. Before any request, the check stops if this hostname differs from the one in `wrangler.json`. |
| `DEMO_WORKERS_DEV_URL` | only for `make demo-hosting-check OPEN=1` | none | The Worker's other address, which must not serve the site: `https://<worker>.<account>.workers.dev`, with nothing after it. `<worker>` is the `name` in `dev/demo-design/hosting/wrangler.json`, and `<account>` is the name before `.workers.dev` in the account's subdomain. Before any request, the check stops if the address has another form. |
| `DEMO_GATEWAY_URL` | only for `make demo-hosting-check OPEN=1` | none | The gateway's Cloud Run address, which the check calls without the Worker's secret. Its form is `https://`, then a hostname that starts with the service's name, `deploydesk-gateway-`, and ends in `.run.app`, with nothing after it. Before any request, the check stops if the address has another form. The check never prints it, because it holds the project's number. |
| `CF_ACCESS_CLIENT_ID` | for `make demo-hosting-check` without `OPEN=1` | none | The Client ID of the Access service token that lets the check past the login. |
| `CF_ACCESS_CLIENT_SECRET` | for `make demo-hosting-check` without `OPEN=1` | none | That service token's Client Secret. The check sends it to curl on its standard input, and never prints it. |

The Worker's script, `dev/demo-design/hosting/worker.mjs`, reads two settings of its own. You set
them as the Worker's secrets in Cloudflare, never in `.env` or the repository. Without valid ones,
every request under `/live/` gets HTTP 503 with the reason `gateway_not_set_up`, and the site's
pages still load.

| Setting | Required? | Default | What it does |
| --- | --- | --- | --- |
| `GATEWAY_URL` | for live mode | none | The gateway's Cloud Run address, with nothing after it: `https`, or `http` only for `localhost` and `127.0.0.1`, with or without a port. The Worker sends each request under `/live/` there, keeping its path and query. |
| `GATEWAY_WORKER_SECRET` | for live mode | none | The same secret as the gateway's `GATEWAY_WORKER_SECRET`: at least 32 characters, printable ASCII only. The Worker sends it as `X-Gateway-Secret`. |

### Live mode's gateway

The gateway reads these from its own environment, never from `.env`. Each one is required: a
missing, blank or invalid one stops the gateway when it starts, with an error that names it. None
has a default in the code, so each row gives the value that `.env.example` suggests. Every number
must be above zero. Counts and token numbers are whole numbers. The deployed gateway's values are in
`dev/live-mode/gateway-env.yaml`, apart from the last four rows', which the deploy adds.

| Setting | Required? | Default | What it does |
| --- | --- | --- | --- |
| `GATEWAY_MONTHLY_CEILING_USD` | yes | none | The most live mode may spend in one calendar month, in UTC, in dollars, to at most 6 decimal places. A run starts only when its reservation still fits under it. Otherwise it gets HTTP 503 with the reason `monthly_limit_reached`. Suggested: `8.00`. |
| `GATEWAY_RUNS_PER_CODE` | yes | none | How many runs one access code may start within `GATEWAY_RUN_WINDOW_SECONDS`. One more gets HTTP 429 with the reason `too_many_runs`. Suggested: `5`. |
| `GATEWAY_RUN_WINDOW_SECONDS` | yes | none | The window for each access code's runs, in seconds. Suggested: `600`. |
| `GATEWAY_FAILED_ATTEMPTS_PER_ADDRESS` | yes | none | How many failed attempts from one address, within `GATEWAY_FAILED_ATTEMPT_WINDOW_SECONDS`, block it. A failed attempt is a refused access code, or a body the gateway can't read. An IPv6 address counts by its first 64 bits. Suggested: `5`. |
| `GATEWAY_FAILED_ATTEMPT_WINDOW_SECONDS` | yes | none | The window for one address's failed attempts, in seconds. Suggested: `900`. |
| `GATEWAY_BLOCK_SECONDS` | yes | none | How long a block lasts, in seconds. A blocked address gets HTTP 429 with the reason `too_many_attempts`, before the gateway reads its access code. Suggested: `3600`. |
| `GATEWAY_WARNING_FAILED_ATTEMPTS` | yes | none | How many failed attempts from all addresses, within `GATEWAY_WARNING_WINDOW_SECONDS`, write the warning `gateway_failed_attempts_warning` to the log, once for each window. The warning blocks no one. Suggested: `50`. |
| `GATEWAY_WARNING_WINDOW_SECONDS` | yes | none | The warning's window, in seconds. Suggested: `900`. |
| `GATEWAY_RESERVED_INPUT_TOKENS_PER_CALL` | yes | none | The input tokens that a run's reservation counts for each model call. [ADR-0069](adr/0069-a-gateway-checks-each-live-access-code-and-reserves-the-runs-cost.md) works out what a run reserves with the suggested values. Suggested: `10000`. |
| `QUESTION_MAX_CHARS` | yes, for the gateway | none in the gateway | The longest question the gateway accepts, counted as `POST /query/stream` counts it. A longer one gets HTTP 422 with the reason `question_too_long`. DeployDesk reads the same setting, with its own default. Suggested: `500`. |
| `GATEWAY_REFRESH_SECONDS` | yes | none | How old the gateway's copy of the access codes, the switch or the blocks may get before a request reads it again from Firestore. A revoked access code works for up to this long. Suggested: `5`. |
| `GATEWAY_TIMEOUT_SECONDS` | yes | none | The most time that the call to the live service and the settling of the run's cost may take together. The gateway's own last line goes out after that, outside this limit. Keep it longer than the live service's `REQUEST_DEADLINE_SECONDS`. Suggested: `180`. |
| `GATEWAY_ANSWER_MODEL_INPUT_PRICE_USD` | yes | none | The answer model's price for a million input tokens. Suggested: `2.00`, for `claude-sonnet-5-5`. |
| `GATEWAY_ANSWER_MODEL_OUTPUT_PRICE_USD` | yes | none | The answer model's price for a million output tokens. Suggested: `10.00`. |
| `GATEWAY_ANSWER_REVIEW_MODEL_INPUT_PRICE_USD` | yes | none | The answer-review model's price for a million input tokens. The gateway uses it for the step `review`. Suggested: `4.00`, for `claude-opus-5-5`. |
| `GATEWAY_ANSWER_REVIEW_MODEL_OUTPUT_PRICE_USD` | yes | none | The answer-review model's price for a million output tokens. Suggested: `20.00`. |
| `GATEWAY_PRICES_DATE` | yes | none | The date you typed the prices, as `YYYY-MM-DD`. The gateway's last line and its log lines carry it. `.env.example` holds the date of its suggested prices, and `dev/live-mode/gateway-env.yaml` the date of the deployed ones. |
| `GATEWAY_ALLOWED_ORIGIN` | yes | none | The one origin a browser's request may come from. A request from another origin gets HTTP 403 with the reason `origin_not_allowed`. A request with no origin, such as one from a command, goes on to the other checks. It must use `https`, except `http://localhost` and `http://127.0.0.1`, with or without a port. Suggested: `https://deploydesk.dev`. |
| `GATEWAY_STORE` | yes | none | `firestore` keeps the access codes, the spending, the switch and the blocks in the default Firestore database of the Google Cloud project. `memory` keeps them in the gateway's memory until it stops, for tests and your computer. Suggested: `firestore`. |
| `GATEWAY_IDENTITY_TOKEN` | yes | none | `on` sends a Google identity token for `GATEWAY_LIVE_SERVICE_URL` with each call, as a private Cloud Run service needs. `off` sends none, for a live service on your computer. Suggested: `on`. |
| `GATEWAY_WORKER_SECRET` | yes | none | The value of the `X-Gateway-Secret` header that the site's Worker sends, at least 32 characters. A request without it gets HTTP 403 with the reason `forbidden`, before any other check. |
| `GATEWAY_ADDRESS_HASH_SECRET` | yes | none | The key for the hash of a visitor's address, which the blocks and the log lines hold instead of the address. At least 32 characters, and different from the Worker's secret: the gateway won't start if the two are the same. A new key makes every saved block miss its address. |
| `GATEWAY_LIVE_SERVICE_URL` | yes | none | The live service's address, `http` or `https`, with no query. The gateway calls `POST /query/stream` under it. |
| `GATEWAY_LIVE_SERVICE_API_KEY` | yes | none | The live service's `API_KEY`, which the gateway sends as `X-API-Key`. |

### Live mode's commands

The seven commands that manage live mode run on your computer. They read these from your shell or
the `make` command line, never from `.env`. Each command's own inputs, such as `ALLOWANCE` or `ID`, are
in [its row](#live-mode).

| Setting | Required? | Default | What it does |
| --- | --- | --- | --- |
| `PROJECT` | optional | `deploydesk`, set by the `Makefile` | The Google Cloud project whose default Firestore database the commands read and write. They use your sign-in from `gcloud auth application-default login`. |
| `CONFIRM` | for any change | none | Only `1` lets a command change Firestore, or `make live-ask` send its question. Any other value gives a dry run. |
| `GATEWAY_MONTHLY_CEILING_USD` | for `make live-spend` | none | The gateway's monthly ceiling, which `make live-spend` prints beside the month's spending. The gateway's own value is in Cloud Run, so set the same value here. |
| `LIVE_URL` | for `make live-ask` | none | The address that `make live-ask` sends its question to, ending in `/live/`: `https://deploydesk.dev/live/`, or the local stack's address. It adds `run`. It must use `https`, except for `localhost`, `127.0.0.1` and `::1`, and holds no user name, query or fragment. |
| `LIVE_CODE` | no | none | The access code for `make live-ask`. Leave it unset: the command then asks for the code, and doesn't show what you type. Never write it in a file, or type it on a command line. |

### Parked self-improvement loop

| Setting | Required? | Default | What it does |
| --- | --- | --- | --- |
| `IMPROVEMENT_LOOP_DIR` | optional | `improvement_loop/data/loop` | The folder where `python3 -m improvement_loop.improve` keeps its records. Any other folder must be outside this repository. The loop then keeps its improvement plans in a `proposals` folder beside it. |

### Counting model calls

HTTP request logs and saved scoring traces record each question's model calls in `model_calls`.
It holds three totals, `draft`, `repair` and `review`. Each total has these fields:

- `application_calls`: the calls that DeployDesk made to the model.
- `transport_attempts`: the HTTP requests sent, including the client library's retries. It is
  `null` when a client can't count them.
- `input_tokens` and `output_tokens`: only the usage that the provider reported.
- `unknown_usage_calls`: the calls whose usage the provider didn't report, and the calls that took
  more than one attempt. An earlier attempt may have cost tokens that the last reply doesn't
  report. The token totals leave these calls out, so read this field next to them.
- `expanded_reply_calls`: the retries with the larger output limit, including failed ones. A
  larger limit can add tokens and time without adding a call.

An older trace has `model_calls=null`, and an older total has `expanded_reply_calls=null`. Neither
means zero cost.

By default, one question makes at most 2 draft calls and 4 repair calls:

- The first draft call writes the draft.
- The second is a revision, which only answer review can ask for.
- Each draft gets up to 2 repair calls.

Answer review adds at most 2 review calls. `MAX_REPAIRS` and `MAX_REVISIONS` change these counts.
At the ceilings' defaults, a question makes at most 3 draft calls, 9 repair calls and 3 review
calls. The request deadline can stop a question sooner.

### When a reply is cut off

When the provider cuts a reply off at the output limit, DeployDesk asks again, with the larger
limit in `LLM_TRUNCATION_MAX_OUTPUT_TOKENS`:

- The retry takes the place of one of that draft's repairs, and the trace counts it as a repair
  call. It sends the same full prompt again, with no reason.
- Each question gets at most one larger retry. Ordinary replies keep their usual limit.
- DeployDesk declines when a reply is cut off and it can't retry. That happens when the question
  has used its larger retry, or the draft has no repair call left. A decline means DeployDesk says
  it can't answer, and why. Here it tells the caller that the answer was too long to return in
  full. The recorded reason is `answer_truncated`.
- If no time is left for the retry, DeployDesk declines too, with the reason
  `request_deadline_exhausted`.
- A reply that finished but can't be used is a different case. Its reason is
  `parse_budget_exhausted`.

A model adapter is the code that sends requests to one provider. Python code that passes in its own
adapter must set `LLM_TRUNCATION_MAX_OUTPUT_TOKENS` above that adapter's ordinary limit. Otherwise
DeployDesk raises `ValueError` before any search or model call starts.

## Optional answer review

Answer review is an optional step. A second language model, the answer-review model, reads each
draft that passed DeployDesk's own checks of its format, its citations and the account facts it
can read, before it goes out. It is off by default.

**To switch it on,** set `REVIEWER_MODEL` and `REVIEWER_API_KEY`. The
[answer-review model's settings](#answer-review-model) list the rest. You might switch it on to
repeat that comparison with another model or output limit, or to read individual critiques. Leave it
off for the prompt loop: `make loop-answer` and `make loop-retest` refuse to run while
`REVIEWER_MODEL` is set.

**On `POST /query/stream`,** a request also has to ask: answer review runs only when its body
holds `"answer_review": true`. Without that field, the route never calls the answer-review model,
whatever `REVIEWER_MODEL` says. A request that asks is refused before any model call:

- with HTTP 422 and the reason `answer_review_not_configured`, when `REVIEWER_MODEL` is blank;
- with HTTP 503 and the reason `answer_review_unavailable`, when its other settings or its client
  fail.

**What the answer-review model reads:** the question, the retrieved policy text, the account
look-up results, each failed look-up with its outcome, and the draft.

**What it can decide,** as the verdict in its reply:

- `accept`: the draft goes out.
- `revise`: the answer model writes the draft again, with the critique. This is one more draft
  call.
- `insufficient_evidence`:
  - a draft that hands off goes out as it is ([ADR-0065](adr/0065-a-drafts-handoff-stands-when-answer-review-finds-too-little-evidence.md)). The trace keeps the
    verdict, its `final_decision` is `escalated`, and its `escalation_reason` stays
    `model_chosen`. The log line `answer_review_handoff_kept` gives the verdict and the review's
    number;
  - for any other draft, DeployDesk declines at once. Its reply gives the reason "The policies I
    found don't cover it." Each question searches at most once, so another search would find
    the same chunks ([ADR-0057](adr/0057-each-question-searches-once.md)).

**Limits:**

- Answer review reads each draft that passes the check. So at most one more review call runs than
  `MAX_REVISIONS` allows revisions: 2 by default.
- A review can ask for a revision until the question has had `MAX_REVISIONS` of them. By
  default, that is the first review only. When no revision is left, a review that asks for one
  declines the question, and records the reason `review_rejected`. To decline is to say it can't answer,
  so a billing specialist, the person who answers handed-off questions, must answer instead.
- DeployDesk also declines when any review gives `insufficient_evidence` for a draft that doesn't
  hand off.
- With `MAX_REVISIONS=0`, no revision is allowed. Then a first review that asks for one declines
  the question.
- Handoffs and declines that code decides never reach answer review. A handoff is DeployDesk
  saying that a billing specialist must answer, and why.

**When answer review fails:**

- If the call fails, or its reply can't be used, the checked draft still goes out. The trace, the
  record of what happened to the question, sets `review_skipped`, and gives the cause in
  `review_failure_reason`. A failed call never counts as an acceptance.
- If code can't use the reply, the trace also lists each error in `review_failure_errors`: its
  `kind`, such as `json_invalid`, `missing` or `unknown_chunk_id`, and its `field`. The field is
  `verdict`, `critique`, `cited_chunk_ids`, or empty for any other place. The name of a field the
  reply shouldn't have stays out, because the answer-review model wrote it. The list never holds
  the reply's words.
- If the review of a revision fails, the trace also marks the draft `unreviewed_after_revision`.
- If the request deadline leaves too little time for another model call, the cause is
  `request_deadline_exhausted`. DeployDesk then counts no review call.
- The HTTP request log carries the same fields. It never copies the provider's error message, the
  critique or the drafts.

**Where to read the critiques:** saved scoring results keep each review in the trace's `reviews`
field. Each review holds its `verdict`, the critique in `reason`, and `cited_chunk_ids`, the
chunks that the critique names. A critique longer than `REVIEWER_MAX_CRITIQUE_CHARS` keeps only
its start. [The `review` step in ARCHITECTURE](ARCHITECTURE.md#review-optional-answer-review)
explains each route, and the trace fields for failed and skipped reviews.

## The two search modes

`EMBEDDINGS` sets how DeployDesk turns text into numbers for the search. These numbers are called
embeddings. The search ranks chunks partly by how close their numbers are to the question's, and
partly by the words that they share with it.

- **`hash`** (default): the hash search model. It turns each word into numbers with a hash
  function, so it matches words, not meanings. It downloads nothing, gives the same result every
  time, and is what the automated tests use.
- **`local`**: the bge-small search model, `BAAI/bge-small-en-v1.5`. It is a small open model that
  runs on your computer's processor, and it matches meaning, not just shared words.

`hash` needs no setup. Some commands use `local` whatever `.env` or your shell says:
`make eval-live`, `make loop-answer`, `make loop-retest` and `make test-pgvector`. The first three
would download the model during a paid run, so download it first, with steps 1 to 3 below. The
container image downloads its own copy when you build it.

**Nothing extra to install.** `fastembed`, the library that runs the bge-small search model, is a
normal dependency. So `make install` installs it.

**Step 1.** Set `EMBEDDINGS=local` in your `.env` file, or put it in front of each command, as
below. The scoring command `python3 -m src.eval` doesn't read `.env` when it uses the stand-in
answer model. That is a test replacement for the answer model, whose replies come from each
question's answer key. So the scoring command needs `EMBEDDINGS=local` in front of it, or exported
in your shell.

**Step 2.** Load the documents again, which also downloads the model on the first run. The end of
this section explains why you must load them again:

```bash
# Load the documents with the bge-small search model, which downloads it on first use
EMBEDDINGS=local python3 -m src.ingest
```

It prints `Ingested <n> chunks into chroma.` The first run downloads `BAAI/bge-small-en-v1.5`,
about 65 MB, into a `.fastembed` folder. To use another folder, set `EMBEDDING_MODEL_CACHE`. In
this mode, the load also puts a checked-in summary line before each chunk, as
[Using one-line chunk summaries](#using-one-line-chunk-summaries) explains. Add
`--no-chunk-summaries` when you need only the original policy text.

**Step 3.** Check that the model arrived:

```bash
# Show the size of the downloaded model's folder
du -sh .fastembed
```

A size in the tens of megabytes means that you're set. From then on, search works without the
internet. A command that calls the answer model still needs it.

**Step 4.** Use it. `python3 -m src.cli` reads `.env`, so it needs the prefix only if neither
`.env` nor your shell sets `EMBEDDINGS=local`. The scoring command needs the prefix unless your
shell exports `EMBEDDINGS=local`; a line in `.env` isn't enough. Without either, it loads the index
again in hash mode and scores that, with no warning:

```bash
# Ask a question with the bge-small search model; --baseline answers without a language model
EMBEDDINGS=local python3 -m src.cli "Can I get a refund after 40 days on a renewal?" --baseline
# Score DeployDesk with the bge-small search model and the stand-in answer model
EMBEDDINGS=local python3 -m src.eval --runner product_mock
```

Without `--baseline`, the answer model writes the answer. That needs an API key, and costs money.

Two things to know:

- Loading documents is the only step allowed to download the model. `python3 -m src.ingest` loads
  them, and so do the scoring commands before they score. If the model is missing when you only ask
  a question, you get a clear error that starts `Could not load model BAAI/bge-small-en-v1.5`. You
  never get a surprise download in the middle of a request.
- Switching between `hash` and `local` means loading the documents again. The two modes make
  numbers of different shapes, and the stored index remembers which shape it holds. A mismatch
  stops with an `embedding dimension mismatch` error, instead of quietly returning bad results.

More on this choice: [ADR-0008](adr/0008-local-embedding-model.md).

## Using one-line chunk summaries

A chunk summary is one line, written by a language model, that says what one policy chunk covers.
A load puts each line before its chunk's text. Both parts of the search then read it: the search
model's meaning match, and the ranking by the question's words. Which loads use the lines:

- With `EMBEDDINGS=local`, Chroma and PostgreSQL loads put the checked line from
  `data/chunk-summaries.jsonl` before each policy chunk, unless you pass `--no-chunk-summaries`.
- With `EMBEDDINGS=hash`, loads stay plain, unless you pass a summary file with
  `--chunk-summaries <path>`.

The lines come in batches. A batch is the lines that one run of the writer added. The checked-in
file, `data/chunk-summaries.jsonl`, records each batch's model and UTC date. It is the source of
truth for both. Its batches, by model:

- Batch 1. `claude-haiku-4-5-20251001` wrote the summary lines.
- Batch 2. `claude-haiku-4-5-20251001` wrote the summary lines.
- Batch 3. `claude-haiku-4-5-20251001` wrote the summary lines.
- Batch 4. `claude-haiku-4-5-20251001` wrote the summary lines.

When a run adds a batch, add its line to this list. `make check` fails until the list names every
batch in the file.

[ADR-0019](adr/0019-chunk-summary-retrieval.md) records the decision to adopt the summaries.
[ADR-0020](adr/0020-postgresql-summary-load-record.md) records how PostgreSQL saves the matching
load details. The measured evidence stays under `evals/reports/` and `evals/rag-optimization/`.

That measured evidence doesn't prove that summaries improve every set of documents. It covers one
small, made-up set of documents, one search model, and the lines of batch 1, which one model wrote
on one day. It doesn't cover the lines of later batches. Different summary lines can rank chunks differently.

What costs money:

- Loading and scoring the checked-in lines makes no paid call to a language model.
- Writing new lines calls a paid model, once for each chunk that has no line yet.

### Load and score the checked-in lines

**You need:** Python 3.12 or newer, `pip`, and the bge-small search model. Install the project and
download the search model with steps 1 to 3 of
[test option 4](running.md#test-option-4--quality-scores-with-a-real-model). Loading or scoring
them needs no model provider's API key. It needs Docker and a database only if you use PostgreSQL.

**Step 1.** Load the documents with the adopted lines, then score the index that you loaded:

```bash
# Load the documents with the adopted summary lines
EMBEDDINGS=local python3 -m src.ingest
# Score the index that is already loaded, and save a report
EMBEDDINGS=local python3 -m src.eval --use-loaded-index --report
```

For PostgreSQL, use the same two commands with its connection string:

```bash
# Load the documents into PostgreSQL with the adopted summary lines
EMBEDDINGS=local VECTOR_STORE=pgvector DATABASE_URL=<your-postgres-url> python3 -m src.ingest
# Score the PostgreSQL index that is already loaded, and save a report
EMBEDDINGS=local VECTOR_STORE=pgvector DATABASE_URL=<your-postgres-url> python3 -m src.eval --use-loaded-index --report
```

For a local PostgreSQL database, start the `db` Compose service, as in
[the PostgreSQL run steps](running.md#2b-with-postgres-the-same-setup-the-cloud-version-uses).
Then use `postgresql://deploydesk:deploydesk@localhost:5432/deploydesk` in place of
`<your-postgres-url>`.

**Success:** the load prints `Ingested <n> chunks into chroma`, or `into pgvector` for
PostgreSQL. The scoring prints a table of scores. Then `Report:` and `Results:` name the files that
it saved. [Reading the scores](#reading-the-scores) explains the table.

What the load checks, before it writes anything:

- The file has one line for each current chunk, and no line for any other chunk.
- Each line's SHA-256 of the chunk text still matches the chunk. A line written for older text
  stops the load.

Each finished load also saves a load record: the load's name, any summary file and its SHA-256, the
search model, and the time. Chroma keeps the record next to the index. PostgreSQL keeps it as one
row in its database.

`--use-loaded-index` scores the store already on disk, without loading it again. Before any search,
it checks the load record. The store, the search mode and the search model must match the scoring
command's own settings, from your shell or in front of it. A missing or different record stops
it. The report names the summary file and its SHA-256.

### Compare with plain chunks or another summary file

Load each input in turn, and score it after each load. To load plain chunks, without summary lines:

```bash
# Load the documents without summary lines
EMBEDDINGS=local python3 -m src.ingest --no-chunk-summaries
```

To test another complete summary file instead, use:

```bash
# Load the documents with another summary file
EMBEDDINGS=local python3 -m src.ingest --chunk-summaries <path>
```

`--chunk-summaries <path>` works with either store, and in either search mode. After each load,
score with the same settings in front of the command as the load had, such as
`EMBEDDINGS=local python3 -m src.eval --use-loaded-index --report`. The scoring command doesn't
read `.env`. Then open the two Markdown reports under `evals/reports/`, named with the UTC time.
Compare these parts of them:

- **Per-case mean rank:** each question's mean rank of its wanted chunks, averaged over the
  questions. A wanted chunk is one that the question's answer key names. Lower is better.
- **Per-case rank movement:** the later report counts the questions that improved, stayed level or
  got worse, and names the largest move each way. It needs the earlier report's matching JSONL
  file in `evals/results/`. Both runs must score the same question set file, because a report
  compares only with a run whose rows record the same SHA-256.
- **Answer-window edge:** wanted chunks in the last two places that the answer model sees, or
  outside them.
- **`esc precision`:** the share of a runner's handoffs that the answer key calls for. A runner is
  one way of answering, such as `product_mock`. A handoff is DeployDesk saying that a billing
  specialist must answer. Check that it doesn't change for either runner.

The matching JSONL files under `evals/results/` keep each question's ranks, and the exact retrieved
text that the answer model saw, summary lines included. That saved text is what the judge model,
the language model that grades saved answers, reads. The label worksheet shows its cited chunks,
for a person who writes their own grades in the label file. Git ignores those result files.

### Write new summary lines

**This calls a paid model, so a person must choose to run it.**

The writer keeps every saved line, byte for byte. It asks the model only for chunks that have no
line, usually the chunks of a new policy document. The running guide's
[steps for a new policy document](running.md#add-summary-lines-for-a-new-policy-document) go from
start to finish. This part says what the writer does at each step.

**You need:** everything that the part above needs, and a model id and an API key from a
supported provider.

**Step 1.** Set `DEPLOYDESK_LLM_MODEL` and `LLM_API_KEY`, in `.env` or in your shell. The writer
uses the same settings as a live answer. It saves only the model name, never the key.

**Step 2.** Before you approve the paid calls, count them:

```bash
# Count the chunks without a summary line, and the paid calls they need; calls no model
python3 -m src.summarize_chunks --count
```

It prints `Chunks without a summary line: <n>.`, then
`Maximum model calls with cut-off retries: <n>.` It needs no key, and calls no model. What the
counts mean:

- The writer makes one call for each chunk without a line. Each call gets the whole source
  document, plus the chunk.
- A cut-off reply gets one retry, with the larger output limit `LLM_TRUNCATION_MAX_OUTPUT_TOKENS`.
  That limit must be larger than the ordinary one.
- If both counts are 0, every chunk already has a line. A paid run then makes no call.

**Step 3. This command costs money, so a person must choose to run it.** Write the missing lines:

```bash
# Write a summary line for each chunk that has none; this costs money
python3 -m src.summarize_chunks --confirm-paid-api
```

It prints the same two counts before its first call. Without `--confirm-paid-api`, the command
stops before it reads the key or creates a model client. It prints
`paid chunk-summary generation requires --confirm-paid-api`.

**Success:** it prints `Wrote chunk summaries to <path>.`, and the path is
`data/chunk-summaries.jsonl`. If no chunk needed a line, it prints
`Chunk summaries already match the corpus at <path>.`, and changes nothing. Either way, it then
prints `Model calls made in this run: <n>.`, counting retries and failed calls. A run that stops
partway prints this line before its error. The file holds these
records:

- The first record holds a SHA-256 of every document name and text that the latest run read.
- The same record names batch 1's model and UTC date. Its `later_batches` field lists each later
  batch: the model, the UTC date, and the chunk ids of its lines.
- A line that no later batch lists belongs to batch 1.
- Each later record holds one document id, one chunk id, one summary line, and a SHA-256 of the
  chunk text that it describes.

**If a saved line no longer matches its chunk:** the writer stops before any call, and names the
document.

- For a document with lines in batch 1, it prints
  `Existing document '<file name>' changed. Restore the document text used by the first batch.`
  Batch 1's documents must stay as they are, so restore the text.
- For a document from a later batch, it says to use `--drop-document`. That happens when you
  reword a document that a later batch covers.

**To replace one document's lines:** add `--drop-document <file name>`. The writer drops that
document's lines, then asks for new ones in the same run. It refuses a document with any line in
batch 1, and a document with no saved lines.

```bash
# Count the calls needed to replace one document's lines; calls no model
python3 -m src.summarize_chunks --count --drop-document <file name>
```

**This command costs money, so a person must choose to run it.**

```bash
# Drop one document's lines and write new ones; this costs money
python3 -m src.summarize_chunks --confirm-paid-api --drop-document <file name>
```

**If a call fails:** after each successful call, the command saves this batch's finished lines in
a `.partial` file next to the output. Run the same command again, with the same
`--drop-document` if you used one. It carries on:

- It first checks the model, the hash of all the documents and the `--drop-document` value. Then it
  skips the calls already done.
- Editing any document stops the restart, even a part whose chunk has no summary yet. The message
  says to move or delete the `.partial` file, then start a new paid batch.
- If the larger retry is also cut off or fails, the run stops, and keeps the finished chunks in the
  `.partial` file. It never saves a partial reply as a finished summary.
- The writer replaces the final JSONL file only when every chunk has a summary. It never changes a
  saved line.

**Step 4.** Add the new batch to the list in
[Using one-line chunk summaries](#using-one-line-chunk-summaries). Take its model from the last
entry in `later_batches`, and use this form:

```text
- Batch <n>. `<model>` wrote the summary lines.
```

**Step 5.** Load and score the new lines, as in
[Load and score the checked-in lines](#load-and-score-the-checked-in-lines).

---

# What the commands do

One row for each command, grouped by task, in the order you're likely to meet them. Run each one
from the repository's top folder, in the project's Python environment. The **Costs money?** column
says whether a command can call a paid model:

- **no:** it calls no paid model.
- **yes:** it makes paid model calls, so only a person runs it.
- **only with `CONFIRM=1`:** without it, the command prints the cost and stops. With it, the
  command makes the paid calls, so only a person adds it.

Some commands that use settings don't read `.env`: `python3 -m src.eval` without a real answer
model, `make mcp`, and live mode's commands. Their rows say so, and
[Settings reference](#settings-reference) explains it.

### Load the documents and ask questions

| Command | What it does | Costs money? |
| --- | --- | --- |
| `python3 -m src.ingest` | Deletes and refills the search store. With `EMBEDDINGS=local`, Chroma and PostgreSQL loads use the adopted summary file; hash mode stays plain. Add `--no-chunk-summaries` for plain chunks, or `--chunk-summaries <path>` for another complete file. Prints `Ingested <n> chunks into <store>.` | no |
| `python3 -m src.cli "<question>"` | Asks one question, and prints the answer, the citations and the trace. The trace records what happened, such as the chunks found and the look-ups made. The answer model drafts the answer. | yes |
| `python3 -m src.cli "<question>" --baseline` | Asks one question, and the offline fallback answers it: it copies the closest sentences from the documents. | no |
| `uvicorn src.app:app --reload` | Starts the web service on port 8000. It restarts by itself when a source file changes. Each question to `/query` that reaches the answer model costs money. | yes |
| `make mcp` | Starts the local MCP server, over standard input and output. The MCP client sends its messages on standard input. It doesn't read `.env`, so the MCP client must pass any setting the server needs, such as `DATABASE_URL`. | no |

### Ticket requests

A ticket request is a request to create a ticket. DeployDesk saves it until a billing specialist,
the person who answers handed-off questions, approves or rejects it.

DeployDesk saves a ticket request when its first step finds a request to change an account.
[ARCHITECTURE](ARCHITECTURE.md#gate-should-work-start) gives the wordings it looks for. If
PostgreSQL can't save the ticket request, the web service answers HTTP 503, and
`python3 -m src.cli` exits with status 2. Both give this error:

> The ticket request couldn't be saved, and no account change was made. Raise a technical
> support ticket that says DeployDesk can't save ticket requests.

| Command | What it does | Costs money? |
| --- | --- | --- |
| `python3 -m src.governance` | Creates or updates the PostgreSQL tables for ticket requests and their history. Run it before you use approvals. Safe to run again. Prints `Governance schema is ready.` `make migrate-governance` runs the same command. | no |
| `python3 -m src.cli --approve <id> --actor <name>` | Approves a saved ticket request, and runs its action once. Approving it again runs nothing more. Needs `DATABASE_URL`. | no |
| `python3 -m src.cli --reject <id> --actor <name>` | Rejects a saved ticket request. Its action never runs. Needs `DATABASE_URL`. | no |

### Scores, grades and labels

| Command | What it does | Costs money? |
| --- | --- | --- |
| `python3 -m src.eval --runner product_mock` | Loads the documents again, then scores DeployDesk on the frozen 53 eval questions in `evals/datasets/golden_53.jsonl`, and prints a table. It uses the stand-in answer model, whose replies come from each question's answer key. Saves no report. Reads only your shell's settings, not `.env`. | no |
| `python3 -m src.eval --report` | Loads the documents again, then scores DeployDesk and the offline fallback on every question. Saves a Markdown report in `evals/reports/`, named with the UTC time, and a JSONL record per question in `evals/results/`. Reads only your shell's settings, not `.env`. | no |
| `python3 -m src.eval --use-loaded-index --report` | Checks and scores the index already on disk, without loading it again. The report names its summary file and hash. Reads only your shell's settings, not `.env`. | no |
| `make corpus-rank-check BEFORE=<file> AFTER=<file>` | Compares wanted chunk ranks and DeployDesk's saved answer windows before and after adding policies. Reads two results files and their paired reports. Saves the comparison as Markdown and JSON. See [the rank check steps](running.md#test-option-15--check-search-ranks-after-adding-policies). | no |
| `make eval-live` | Scores a question set that has answer keys, with a real answer model. Saves the Markdown report and the per-question JSONL file. With `EVAL_ADJUDICATE=1` and `EVAL_DATASET=evals/datasets/fresh_adjudication.jsonl`, it saves the answers without scores, in `evals/results/`. | yes |
| `python3 -m src.judge --results <path> --fixtures-dir data/fixtures` | The judge model, a language model, grades the saved answers in a live results file. Writes `evals/reports/YYYY-MM-DD-judge.md`, and the verdicts file `evals/results/YYYY-MM-DD-judge.jsonl`. A second run on the same day writes `YYYY-MM-DD-judge-2.md`, and replaces the verdicts file. | yes |
| `python3 -m src.validate sample --results <path> --seed <number>` | Picks the saved answers that a person labels, and writes blank label files and a worksheet. `--judge <path>` adds the questions where the code checks and the judge model disagree. | no |
| `python3 -m src.validate report --judge <path> --labels <path>` | Compares the finished labels with the judge model's verdicts, and writes the rates into the judge model's report. Add `--refresh-judge-hash` after a new judge model run. | no |
| `python3 -m src.review_sheet --results <path> [--output <html>] [--judge <path>] [--decisions <path>]` | Makes a self-contained offline review sheet from saved answers, by default `evals/results/review-sheet.html`. It never overwrites a sheet. Your judgments export to a separate JSONL file, checked by hash, that no scorer reads. | no |
| `make category-import CHOICES=<path>` | Checks a person's category choices for every question, then replaces the tags file. Prints `Category tags:` and the file's path. | no |
| `make category-rates` | Prints failures and defects per question category, from saved runs of `golden_53.jsonl` and from decision files. Writes no file. With no such run, it prints one line saying to run `make eval-live` first. `CATEGORY_NEWEST_RUN` picks another run for the newest-run column. | no |
| `python3 -m src.summarize_chunks --count` | Counts the chunks that have no summary line, and the most paid calls that writing them could take. Add `--drop-document <file name>` to count a replacement of that document's lines. | no |
| `python3 -m src.summarize_chunks --confirm-paid-api` | Writes a summary line for each chunk that has none, as a new batch in `data/chunk-summaries.jsonl`. Keeps every saved line. With `--drop-document <file name>`, it first drops that document's lines. | yes |

### The prompt loop

The rows follow the order of [the prompt loop guide](prompt-loop.md), which explains these terms:

- A prompt edit is one exact change to one of DeployDesk's prompt files. The proposer model, a
  language model, suggests it.
- The held-out questions are 6 questions that the judge model passed, drawn from each pass's
  answers after page 1. The proposer model never sees them.
- The frozen 53 eval questions, in `golden_53.jsonl`, are a question set that never changes. Code
  checks score every answer to them against their answer keys.
- The history file, `prompt_loop/data/history.jsonl`, records every change to DeployDesk's prompt
  files, one row per step.

| Command | What it does | Costs money? |
| --- | --- | --- |
| `make loop-check` | Lists the prompt loop's settings, and fails when a required one is missing. | no |
| `make loop-next` | Prints where the prompt loop stands, and the next command. Changes nothing. | no |
| `make loop-answer` | Answers the 18 questions in `fresh_adjudication`, 3 times each, with the answer model. `SET` and `REPEAT` change the set and the count. Refuses while `REVIEWER_MODEL` holds a value. | only with `CONFIRM=1` |
| `make loop-send SOURCE=docker` | Sends each question of `fresh_adjudication` to the Docker container, and keeps a receipt. `SOURCE=cloudrun` sends to Cloud Run instead, a path no test has run against a real service yet. `PROJECT`, `SERVICE` and `REGION` name the Cloud Run service; their defaults are `deploydesk`, `deploydesk` and `europe-central2`. | only with `CONFIRM=1` |
| `make loop-read-logs SOURCE=docker` | Turns the request log lines of the Docker container `deploydesk` into saved answers; `CONTAINER` names another container. The service needs `LOG_ANSWER_TEXT=true`. `SOURCE=cloudrun SINCE=<YYYY-MM-DD>` reads Cloud Run instead, a path no test has run against real Cloud Logging yet. `PROJECT` and `SERVICE` name the service, both `deploydesk` by default. | no |
| `make loop-judge` | The judge model grades the newest saved answers, and the command saves the verdicts. | only with `CONFIRM=1` |
| `make loop-group` | Groups the failures in the newest verdicts file by kind and topic, and saves the groups beside it. Leaves out answers from older prompts or another answer model, and handoffs that code made. | no |
| `make loop-review` | Starts the review pages on `127.0.0.1`, with a new token in the address, and opens one in your browser. Opens page 1, or page 2 once `make loop-propose` has recorded an outcome. Groups the newest verdicts file first if needed. Saves each choice in the history file. | no |
| `make loop-split SEED=<number>` | Draws 6 held-out questions from the newest answers, after page 1: only questions whose every answer the judge model passed. Records the draw in the history file. Refuses a second draw for the same answers file. | no |
| `make loop-propose` | Asks the proposer model for prompt edits: it sends each group with a failure marked real and no usable reply yet. Refuses until `make loop-split` has drawn the held-out questions. Records each checked prompt edit in the history file. | only with `CONFIRM=1` |
| `make loop-retest` | Retests the next approved prompt edit. Reads its target questions and the 6 held-out questions from the answers file the draw names. Answers each 3 times, without and with the prompt edit, for the judge model to grade. Answers the frozen 53 eval questions too, for code checks to score, unless it can reuse a saved run without the prompt edit. Runs `make check`, applies the retest's rules, and records the result in the history file. Refuses while `git status` shows a change. | only with `CONFIRM=1` |
| `make loop-result` | Starts page 3 on `127.0.0.1`, for the retest waiting for a decision. Saves accept, reject or keep in the history file. Reject and keep put the old text back. An accept against the verdict needs a confirmed warning and a reason. After a failed `make check`, it offers only reject. Page 3 opens only when every retest file matches the hash the retest saved. When one doesn't, `REJECT=1` rejects the prompt edit without the page. | no |
| `make loop-history` | Lists the changes to DeployDesk's prompt files, newest first, from `prompt_loop/data/history.jsonl`. Changes nothing. | no |
| `make loop-record-edit FILE=<file> REASON="<why>"` | Records a hand edit to one of DeployDesk's prompt files in the history file, and rewrites the prompt snapshots. | no |
| `make loop-revert CHANGE=<id> REASON="<why>"` | Writes back the old text of an accepted change or a recorded hand edit, records it, and rewrites the prompt snapshots. | no |
| `make loop-deployed REVISION=<name>` | Records your commit at `HEAD`, the Cloud Run revision name you give, and the changes accepted since the last deploy row. Refuses while a prompt file has uncommitted changes. The history file's only uncommitted rows may be deploy rows for `HEAD`, after its committed rows. So two services deployed from one commit can each get a row before you commit the file. | no |

### Checks and repository tools

| Command | What it does | Costs money? |
| --- | --- | --- |
| `make install` | Installs DeployDesk, the libraries of live mode's gateway and the development tools, at the versions in `uv.lock`, into the virtual environment of the `Makefile`'s Python. Stops when `uv.lock` doesn't match `pyproject.toml`, or when that Python isn't in a virtual environment. CI and the Docker image install from the same file. | no |
| `make check` | The standard check: the lock-file check, lint, type checks, the tests, the diagrams and the demo site's browser checks, in that order. The tests cover DeployDesk, live mode's gateway, the site's Worker script and the prompt loop, including the figure list and the links. They must run enough of the Python code to pass the `Makefile`'s coverage floor. Runs no code from the parked self-improvement loop. CI runs it on every push and pull request. | no |
| `make test` | Runs the tests of DeployDesk, live mode's gateway, the site's Worker script and the prompt loop, without the coverage floor. | no |
| `make lint` | Checks the code style, with ruff. | no |
| `make typecheck` | Checks the types in `src/`, `prompt_loop/` and the review tools, with mypy. | no |
| `make lock-check` | Fails when `uv.lock` no longer matches `pyproject.toml`. | no |
| `make lock` | Refreshes `uv.lock`, the Python dependency lock file, after a dependency change. Then `make install` installs the versions it names. | no |
| `make gateway-image-check` | Builds the gateway's image from `gateway.Dockerfile`, then starts it once with no settings and no network. It passes when the gateway stops at start and names `GATEWAY_MONTHLY_CEILING_USD`, the first setting it reads. It needs Docker, and pushes nothing. | no |
| `make live-image-check` | Builds DeployDesk's image for `linux/amd64`, then starts it with the live service's settings from `dev/live-mode/service-env.yaml`, sample keys and no network. Inside the container, it sends four requests. `/health` must say ready. A question without the API key must get 401. A question over `QUESTION_MAX_CHARS` must get 422 with `question_too_long`. Approving a ticket request must get 404 with `ticket_requests_not_kept`. It removes the container either way. It needs Docker, and pushes nothing. | no |
| `make live-service-check` | Checks the deployed live service, and changes nothing. It runs only `gcloud run services describe`, `gcloud run services get-iam-policy` and `gcloud auth print-identity-token`. It checks the revision that gets all the traffic, and its settings against `dev/live-mode/service-env.yaml`. It checks the names of the three secrets, the instance limits of 0 and 1, and that no Cloud SQL is connected. It checks the service's identity, and the startup probe on `/health`, asked every second with a one-second timeout, at most 240 times. The access policy must let only the gateway's identity call the service. Then it sends two requests with a blank question. With no identity token, it expects 403. With yours and no API key, it expects 401. It exits 0 when all pass, 1 when one fails, and 2 when it can't run. Set `PROJECT`, `REGION`, `SERVICE`, `LIVE_SERVICE_ACCOUNT` or `GATEWAY_SERVICE_ACCOUNT` on the `make` command line to check another service. Their defaults are `deploydesk`, `europe-central2`, `deploydesk-live`, and the two identities `deploydesk-live` and `deploydesk-gateway` in that project. | no model call. The request with your identity can start one Cloud Run instance, which bills its time. |
| `make diagrams` | Checks the Mermaid diagrams in `README.md`, the Markdown files under `docs/`, and `.mmd` files, including new files that Git doesn't track yet. It skips the files that `.gitignore` names. It needs the diagram checker's libraries, from `npm ci --prefix dev/skills/mermaid-c4`. | no |
| `make demo-layout-check` | Opens each wireframe of the demo site, in `dev/demo-design/wireframes/`, at 320, 768 and 1440 pixels wide. Fails when a page scrolls sideways at any of them. It needs the diagram checker's libraries, from `npm ci --prefix dev/skills/mermaid-c4`. `make check` doesn't run it. | no |
| `make demo-site-check` | Opens every page under `site/` in Chrome, at 320, 768 and 1440 pixels wide, in light and dark mode. A page fails on sideways scrolling, a keyboard stop with no focus ring, or motion when the visitor's computer asks for less. It fails on a fault that axe-core's accessibility checks find, a console error, a failed request, or a file the content security policy blocks. It fails on a layout shift while a recording plays, apart from the parts below the answer, when it shows. The home page also fails when its download is over 150 kB with Brotli. In Chrome's phone view, 320 and 375 pixels wide, the menu may take at most two rows. Then the command compares what each page shows with the recordings and the data files, and tries its controls and links. [Test option 1](running.md#test-option-1--the-standard-check) gives the order, and what it checks on "How DeployDesk is built". [Test option 19](running.md#test-option-19--play-the-demo-sites-home-page-and-measure-it) covers the home page. [Test option 20](running.md#test-option-20--check-an-answer-against-the-demo-sites-policies-and-account-records) covers Policies and Account records. [Test option 21](running.md#test-option-21--check-the-demo-sites-deep-dive-against-its-recording) covers the deep dive "Search the policies", and [test option 22](running.md#test-option-22--check-three-more-deep-dives-against-their-recordings), [test option 23](running.md#test-option-23--check-the-deep-dives-about-a-draft-against-their-recordings) and [test option 24](running.md#test-option-24--check-the-deep-dives-about-a-questions-end-against-their-recordings) cover nine more. [Test option 25](running.md#test-option-25--check-the-prompt-loops-deep-dive-against-the-history-file) covers the prompt loop's page. [Test option 26](running.md#test-option-26--check-the-page-how-deploydesk-is-tested-against-its-reports) covers "How DeployDesk is tested", and [test option 27](running.md#test-option-27--check-the-page-limits-and-cost-against-the-limits-and-the-recordings) covers "Limits and cost". Before the command opens the pages, each check must fail on a page, a list or data made to fail it. First of all, it starts [the local live stack](#live-mode). The stack's home page must read live mode's status from its own origin, and find it on. Later it checks live mode's switch and code form there, as [Live mode's browser checks](running.md#live-modes-browser-checks) lists. It stops the stack at the end, and fails if the stack's address still answers. It needs the diagram checker's libraries, axe-core from `npm ci --prefix dev/demo-site/checks`, and Wrangler from `npm ci --prefix dev/demo-design/hosting`. `make check` runs it. | no |
| `make demo-site-measure` | Measures the demo site's home page in Chrome. It plays the first recorded question at 1× on a 320 × 640 pixel screen, with the CPU slowed 4 times. It counts the frames in each second. Then it measures what a first visit downloads, with Brotli. A low frame rate or a large download never fails it, but an error while measuring does. It needs the same libraries as `make demo-site-check`, and a graphics card. `make check` doesn't run it. | no |
| `make demo-question-paths RESULTS=<file>` | Reads the scored eval rows of one `make eval-live` run, and lists the paths each question took. A path is, for example, a cited answer, a handoff or a ticket request. Writes the list to `dev/demo-design/question-paths.json`, with the file's name and SHA-256. Calls no model. | no |
| `make demo-sample-run RESULTS=<file> QUESTION=<id> FIXTURES_COMMIT=<commit>` | Turns one question's scored eval row into the step events that the demo site's prototypes play back. Reads each look-up's account record again from `data/fixtures/` at the run's commit. Writes `dev/demo-design/prototypes/sample-run.json`. Stops on a route it can't rebuild from the row. Calls no model. | no |
| `make demo-record QUESTION=<id>` | Records one question for the demo site, with DeployDesk's Docker image and its search index. The id comes from the frozen 53 eval questions or `dev/demo-site/page-only-questions.jsonl`. It prints the plan, and records only with `CONFIRM=1`. `STAND_IN=1` uses the stand-in answer model, and writes to `build/demo-recordings/`. A question already recorded needs `AGAIN=<reason>`, which the run log keeps. | only with `CONFIRM=1` and without `STAND_IN=1` |
| `make demo-data` | Writes the demo site's data files to `site/data/`. They hold each policy document with its chunks and summary lines, and every file in `data/fixtures/`. They also hold the answer key of each recorded question that has one. Two more files are `manifest.json` and `limits.json`. The manifest names the data version, and the commit and date of the newest recording, so two runs write the same bytes. It also lists the id of every recording, in order. `limits.json` holds the code's default limits for one question. With each comes the setting that changes it, if one does, and that setting's ceiling, if it has one. `live.json` holds the predefined questions from `dev/live-mode/predefined-questions.json`, with their text. It also holds the hosts on which the home page shows the switch between recorded and live mode. Stops, and writes nothing, unless every recording has today's data version and names only chunks that exist. It also stops unless every predefined question is in the question set, listed once and not recorded. `make check` fails when the files differ from a fresh export. Calls no model. | no |
| `make demo-upload` | Prints the Worker's name, its domain, the commit, the number of files in `site/` and the Worker's script. With `CONFIRM=1`, uploads `site/` and the script to the demo site on Cloudflare and attaches the domain, with the Wrangler version that `dev/demo-design/hosting/package.json` pins. Each upload also switches off the Worker's `workers.dev` address and its preview addresses. Refuses a checkout with any change, even a new file, and a data file in `site/data/` that differs from a fresh `make demo-data` export. Refuses a `wrangler.json` that doesn't name exactly one Custom Domain, with only a hostname as its pattern. Refuses one whose `main` doesn't name a file in `dev/demo-design/hosting/`. Also refuses an `.env` file, a symbolic link or a file Git doesn't track, in `site/`. Shows Wrangler's output only when the upload fails. | no, on Cloudflare's free plan |
| `make demo-hosting-check` | Checks the site with curl. Plain HTTP must redirect to HTTPS. Over HTTPS, `www.` must redirect `/` and one file, with status 301 or 308, to the same path on the bare domain. By default, a request without a login must be redirected to the Access login page. With the Access service token, each file in `site/`, apart from `_headers`, must have status 200. It must have the `Cache-Control`, `Content-Security-Policy` and `X-Content-Type-Options` headers that `site/_headers` sets. It must have no `X-Robots-Tag` header, because search engines may index the site. Its type must be the one `site/_headers` sets or, where it sets none, suit its extension. `OPEN=1` checks a site without the login, and uses no token. Then each file must load without a login, and the Worker's `workers.dev` address must return 404. `OPEN=1` also checks live mode's routes, with no real access code. The status route must say whether live mode is on. The gateway must refuse a request from another origin, three runs, and a call to its Cloud Run address without the Worker's secret. The three runs have no code, a wrong code, and a code in the address. With live mode off, they must be refused as switched off. When no reply arrives, the check sends the same request again, at most twice more. It never repeats a request that got a reply, even a wrong one, and sends each live request once. Prints how Cloudflare compressed each file and how many requests it sent again. With `OPEN=1`, it also prints how long the status route took, and the failed attempts it added for your address. Prints no address or secret. | no; the live checks call the gateway, never a model |
| `make demo-serve` | Serves `site/` at `http://127.0.0.1:8000`, to this machine only, with the headers that `site/_headers` sets. So a page runs under the same content security policy as on the demo site. Set `PORT=<number>` for another port. Stop it with Ctrl+C. | no |
| `make demo-design-serve` | Serves `dev/demo-design/` at `http://127.0.0.1:8000`, to this machine only, so that a browser can open the prototypes and the sample deep dive. They read JSON files, which a page opened from disk can't. Set `PORT=<number>` for another port. Stop it with Ctrl+C. | no |
| `make demo-prototype-measure` | Checks each prototype of the demo site, in `dev/demo-design/prototypes/`, in Chrome: the order its arrows light up, the keyboard, and reduced motion. It also checks that each one stays readable at 320, 768 and 1440 pixels wide. It measures each one's compressed download, and its frame rate on a slowed phone. A large download or a low frame rate never fails it, but an error while measuring does. It needs the diagram checker's libraries, from `npm ci --prefix dev/skills/mermaid-c4`, and a graphics card. `make check` doesn't run it. | no |
| `make record-prompts` | Rewrites `tests/prompt_snapshots.jsonl`, the saved prompt text, for review, after a prompt change that you intend. | no |
| `make test-mcp` | Checks the MCP tool list, the tool calls, their failure reasons, and a real launch, without opening a network port. | no |
| `make test-pgvector` | Needs Docker running. Starts a separate Postgres container, and runs the tests that need a real database. Then it loads the documents with the bge-small search model, and scores every question with the stand-in answer model. Writes its report under `/tmp/deploydesk-pgvector-reports/`; `PGVECTOR_REPORT_DIR=<folder>` picks another. `make stop-pgvector` removes its container afterwards. | no |
| `make index-parity` | Builds the `deploydesk` image. Loads the test database and searches Chroma and PostgreSQL in containers from that image. Compares the ordered candidate lists for the frozen 53 eval questions. See [the parity check steps](running.md#test-option-16--compare-search-in-docker-and-postgresql). | no |
| `make stop-pgvector` | Stops and removes the test database container used by `make test-pgvector` and `make index-parity`. | no |
| `make review-scan` | Prints sentences over 25 words, likely passives, unused code, similar code, and code lines that the tests didn't run. A person decides which suggestions need changes. | no |
| `python3 -m dev.review_tools.figures --draft` | Prints a new draft of the figure list, `dev/review_tools/figures.tsv`, with reviewed sources carried over. `--check` checks the saved list instead. | no |
| `make secrets-scan` | Uses gitleaks to check every commit that a branch or tag in your copy reaches. CI runs it on every push and pull request. | no |
| `make history-scan` | Lists committed `.env*` and `*.log` paths, stored files over 1 MB, and `evals/results/` paths. Then runs the secret scan. | no |
| `make reader-test TEST=<folder>` | Sends `passage.md` and `questions.md` from `dev/reader-tests/<folder>/` to a small model, and saves its reply as `reply.md`. | only with `CONFIRM=1` |

### Live mode

These commands manage live mode from your computer: its access codes, its switch, its spending and
its blocks. [Manage live mode](running.md#manage-live-mode) shows each one's steps, and
[their settings](#live-modes-commands) say where they read from. Without `CONFIRM=1`, a command
that changes something prints what it would do, and changes nothing. Each one stops if Firestore
doesn't reply within its time limit. The gateway sees a change within `GATEWAY_REFRESH_SECONDS`.
`make live-serve` is different: it runs live mode on your computer, and reads no Firestore.

| Command | What it does | Costs money? |
| --- | --- | --- |
| `make live-code-create ALLOWANCE=<dollars> LABEL=<text>` | Makes an access code, and saves only its SHA-256 hash, with the allowance and the label. With `CONFIRM=1`, prints the code once, with its id. The allowance is in dollars, above zero, with at most 6 decimal places. The label is one line of at most 60 characters. | no |
| `make live-code-revoke ID=<code id>` | Revokes the access code with that id. The gateway refuses its next run at once. Refuses an unknown id without printing it, since it could be a code pasted by mistake. | no |
| `make live-switch STATE=on` or `STATE=off` | Turns live mode on or off for every visitor. While it is off, the gateway refuses every run and every check of an access code with `switched_off`. A switch that was never set counts as off. | no |
| `make live-spend` | Prints the month's spending in UTC, the ceiling and what is left. Then one line for each access code: its id, label, allowance, spending, what is left and whether it is revoked. Prints no access code and no hash. Needs `GATEWAY_MONTHLY_CEILING_USD`. | no |
| `make live-blocks` | Lists the blocks in force: each one's id, start, end, and the count of wrong access codes that started it. The id is a hash of the address, so no address shows. | no |
| `make live-unblock ID=<block id>` or `ALL=1` | Lifts one block, or every block in force. `ALL=1` also clears every address's count of wrong access codes. The count across all addresses, which raises the gateway's warning, stays. | no |
| `make live-ask QUESTION=<id or text> REVIEW=on` or `REVIEW=off` | Asks one question through `LIVE_URL`, as the site's page does, and prints each event as it arrives, then the gateway's last line. Then it prints the seconds to the first event and to the stream's end. A `QUESTION` that is an id in `evals/datasets/golden_53.jsonl` sends that question's text. A value of only lowercase letters, digits and `_` that isn't an id there is refused. Asks for the access code only with `CONFIRM=1`. | only with `CONFIRM=1` |
| `make live-serve` | Runs live mode on your computer, on `127.0.0.1`. It starts the site's Worker under Wrangler, and the gateway with its store in memory. It also starts DeployDesk with the stand-in answer model, the stand-in answer-review model and the hash search model. Prints the address to open, and a test code with an allowance of one dollar, new each time. Uses port 8000; set `PORT=<number>` for another, or `PORT=0` to let your computer choose a free one. The gateway's limits and prices are the values in `.env.example`, unless your shell sets them. Calls no model, Firestore or Cloud Run. Needs Wrangler, from `npm ci --prefix dev/demo-design/hosting`. Stop it with Ctrl+C. [Run live mode on your computer](running.md#run-live-mode-on-your-computer) shows its steps. | no |

### The parked self-improvement loop

CI doesn't run these commands, and no test keeps them working.
[The self-improvement loop guide](improvement-loop.md) has their steps.

| Command | What it does | Costs money? |
| --- | --- | --- |
| `make improvement-check` | The self-improvement loop's own check: lint, type checks, one run of the loop's tests with at least 99% source coverage, and the closed regression cases. | no |
| `make improvement-test` | Runs the loop's tests and its closed regression cases, without the coverage floor. | no |
| `python3 -m improvement_loop.diagnose --results <path> --judge <path> --runner <name> --report` | Sorts saved scoring failures into classes, from the trace, the code checks and the saved judge model verdicts. Use `--runner` only for a result file with more than one runner. | no |
| `python3 -m improvement_loop.improve scan --results <path> --judge <path>` | Writes one YAML worksheet and diagnosis rows from saved scoring and judge model results. | no |
| `python3 -m improvement_loop.improve decide` | Reads one finished YAML worksheet, and records dated recommendation decisions. | no |
| `python3 -m improvement_loop.improve plan --case <case-id> --kind <kind> --proposed-change "<text>" --implementer-prompt "<text>" --expected-metric <name> --expected-effect increase\|decrease` | Saves a planner's improvement plan, in words only, for an approved recommendation. Then records its planned event. | no |
| `python3 -m improvement_loop.improve approve-plan --case <case-id> --decision approved\|rejected [--comment "<text>"]` | Records a person's approval or rejection of the latest improvement plan. A rejection needs a comment. | no |
| `python3 -m improvement_loop.improve brief --case <case-id>` | From a clean `master`, creates and switches to `fix/<case-id>`. Then writes the approved prompt and the saved failure for the implementer. | no |
| `python3 -m improvement_loop.improve ingest --case <case-id>` | Checks the returned branch diff, and saves its patch and check result as an implemented event. Doesn't commit or merge it. | no |
| `python3 -m improvement_loop.improve measure --case <case-id> --before <path> --after <path>` | Compares two saved full comparison runs. Records all six before-and-after rates and the changed cases, and prints the free regression result. | no |
| `python3 -m improvement_loop.improve replan --case <case-id> --kind <kind> --proposed-change "<text>" --implementer-prompt "<text>" --expected-metric <name> --expected-effect increase\|decrease` | Saves a new improvement plan from the planner, after a person sends a measured case back. | no |
| `python3 -m improvement_loop.judge --results <path> --judge-results-json <path>` | The judge model grades the paid answer to a pending regression case: its usual verdicts, and whether the answer meets the required sentence. Writes one result per case to the `--judge-results-json` path, for `improve close --after-judge`. | yes |
| `python3 -m improvement_loop.improve close --case <case-id> --reviewer-answer-requirement "<sentence>" [--after-judge <path>]` | Adds a code-check case to the regression file. Or finishes an answer-meaning case, once a saved judge model run confirms the required sentence and both support verdicts. | no |
| `python3 -m improvement_loop.improve next` | Lists every open case, who must act, and the next command. | no |
| `python3 -m improvement_loop.improve regression` | Runs the closed regression cases with the stand-in answer model, whose replies come from the answer key. Fails when any case fails. | no |
| `python3 -m improvement_loop.improve view` | Rebuilds the per-case JSONL and Markdown views from `improvement_loop/data/loop/events.jsonl`. | no |

---

# Reading the scores

`python3 -m src.eval` and `make eval-live` print a table of scores, with one row per runner. A
runner is one way of answering the questions.
[What each scored run can tell you](#what-each-scored-run-can-tell-you) says what each runner
shows. A run with `EVAL_ADJUDICATE=1` saves answers, and prints no scores.

Five code checks score each answer against the question's answer key: what a good answer to that
question must do. Most columns are the share of the questions that passed something, from `0.00`
to `1.00`. The three `esc` columns are about handoffs, where DeployDesk says that a billing
specialist must answer. The report's failing-cases list and the JSONL records use each check's code
name, shown here in brackets.

| Column | What it shows |
| --- | --- |
| `runner` | The way of answering that the row scores. |
| `cases` | How many questions the runner answered. |
| `pass-rate` | The share that passed all five code checks, and didn't count towards `hallucination`. |
| `retrieval` | Check 1 (`retrieval_hit`): the search found every chunk that the answer key names. When it names documents but no chunks, the search found a chunk of each document. An answer key that names neither passes. |
| `grounded` | Check 2 (`answer_groundedness`): the answer has at least one citation, and every citation names a document that the search returned. A handoff without citations passes. |
| `citations` | Check 3 (`citation_support`): the answer cites every document that the answer key names, and no document that the search didn't return. A handoff, or a question whose answer key names no document, needs only the second part. |
| `tools` | Check 4 (`tool_call_correctness`): DeployDesk made exactly the account look-ups that the answer key names. |
| `esc accuracy` | Check 5 (`escalation_accuracy`): DeployDesk's handoff decision matches the answer key. |
| `esc precision` | Of the questions that DeployDesk handed off, the share that the answer key says need a handoff. It shows zero when DeployDesk handed off none. |
| `esc recall` | Of the questions that the answer key says need a handoff, the share that DeployDesk handed off. It shows zero when none needs one. |
| `hallucination` | The share where DeployDesk answered a question that needed a handoff, or failed check 2. Lower is better. |
| `total cost` | The estimated model cost of the run, in dollars: the tokens that the provider reported, at your prices. It is zero for runners that call no paid model. |
| `p50 ms` | The median time to answer one question, in milliseconds. |

With `--report`, the command also saves a Markdown report under `evals/reports/`. Besides this
table, the report has these parts:

- **Run details:** the search model and mode, the answer window, the question set, the commit, and
  the load that filled the index.
- **Wanted chunk ranks:** where the search ranked the chunks that the answer keys name, as
  [Compare with plain chunks or another summary file](#compare-with-plain-chunks-or-another-summary-file)
  explains.
- **Regression gate:** each runner's `pass-rate`, compared with an earlier report of the same kind
  in that folder. It takes the latest one whose saved rows all record the SHA-256 of this run's
  question set file. With none, it says so and compares nothing. The report flags a drop, but
  the command doesn't fail. It skips a runner whose question count changed.
- **Failing cases:** the first 20 failed answers, each with the code names of the checks it failed.
- **Notes:** what the runners in this report can and can't show.

A real-model report also has a section on the model's token use and cost.

## What each scored run can tell you

The quality-score test options in the running guide run three runners on the frozen 53 eval
questions in [`evals/datasets/golden_53.jsonl`](../evals/datasets/golden_53.jsonl):

- [Test option 3a](running.md#3a-deploydesk-alone) runs `product_mock`.
- [Test option 3b](running.md#3b-deploydesk-and-the-offline-fallback-with-a-saved-report) adds
  `baseline_extract`.
- [Test option 4](running.md#test-option-4--quality-scores-with-a-real-model) runs `product_live`.

What each runner shows:

- **`product_mock`**: DeployDesk itself, with the stand-in answer model, whose replies come from
  each question's answer key. It shows that the machinery works: search, citations, account
  look-ups, handoffs, output format and traces. It is **not** a claim about how good a real
  model's answers are. This is the row that the automated check uses. `make check` scores every
  question with it and with `baseline_extract`, in hash mode. It fails if any of their rates
  changes.
- **`product_live`**: DeployDesk with a real answer model. Its scores are evidence from one paid
  run, and never the gate that every change must pass.
- **`baseline_extract`**: the offline fallback. It searches once and copies sentences out of the
  documents, with no answer model and no account look-ups. It hands off a blank question, a
  question that no chunk supports well enough, and a request to change an account. For that last
  one it uses the same test as DeployDesk's first check, the gate. It skips DeployDesk's other
  checks, such as the citation check. It is the comparison that shows what DeployDesk adds.

The question set includes hard questions on purpose:

- Some ask about a policy that a newer one replaced.
- Some meet near-miss documents, which look relevant but aren't.
- Others carry text that tries to take over DeployDesk's instructions. The text is in the question,
  in a policy document, or in an account record.

## Measuring the deployed service yourself

These steps measure how long the deployed service takes to answer, and what one question costs.
They use three variables: `SERVICE_URL`, `AUTHORIZATION` and `QUERY_API_KEY`. The first block of
step 11 in [option 4 in the running guide](running.md#option-4--run-it-on-google-cloud-run) sets
them. Run that block again first, because the end of step 11 removes the last two.

**Each question costs money, because the service calls its answer model.** By default, an
ordinary question makes at most 6 calls to the answer model. A question that DeployDesk's first check stops, such
as a blank one, makes none.

**Time.** Send the same `/query` request 20 or more times with `curl --write-out '%{time_total}'`:

```bash
# Ask the same question 21 times, printing each reply's status and seconds taken; this costs money
for n in {1..21}; do curl --silent --output /dev/null --write-out '%{http_code} %{time_total}\n' \
  --request POST --header "$AUTHORIZATION" --header "X-API-Key: $QUERY_API_KEY" \
  --header 'content-type: application/json' \
  --data '{"question":"What is the refund window for an annual subscription renewal?"}' \
  "$SERVICE_URL/query"; done
```

1. Use only the lines that start with `200`.
2. Throw the first result away, because it also pays for the service starting up.
3. Take the median of the rest.

Keep to fewer than 30 requests a minute, the default rate limit. A request over the limit gets
`429` instead of an answer. Step 11's own rate-limit check uses the whole minute's budget, so wait
a minute after it before you start.

**Cost.** Work out the cost of one question from the provider's own figures:

1. Read the batch's input and output token totals from the provider's usage page.
2. Multiply each total by its price, and add the two costs.
3. Divide by the number of requests.

Each request's log line also holds the tokens that the provider reported, in `model_calls`, as
[Counting model calls](#counting-model-calls) explains.

**Other costs.** Cloud Run's computing cost is likely small next to the model tokens. That is an
estimate from Cloud Run's published prices per CPU-second and per GiB-second, for the deploy's 2
CPUs and 2 GiB, not a measurement. It leaves out Cloud Build and the image's storage. The Cloud SQL
instance costs a fixed amount per hour while it runs, and its storage still bills after you stop
it. So stop it when you don't use it, as step 13 of option 4 shows. Track its cost separately,
instead of adding it to a cost per question.

**What a local test can't show.** `make test-pgvector` uses the same search mode and summary file as
the Cloud Run deployment: `EMBEDDINGS=local`, with the adopted summary lines. It runs against a
local database, though. So it doesn't check the built image, the readiness check that the service
answers, or Cloud Run itself. Only the deployed service shows those.
