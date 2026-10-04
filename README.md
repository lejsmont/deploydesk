# DeployDesk

DeployDesk is a support agent for a made-up B2B SaaS company that sells
subscriptions. It answers billing and subscription questions the way a good
support engineer would: it looks up the company's policy documents, quotes the
exact source it used, and looks up account facts from a small set of approved
tools.

Three things make it different from a chatbot:

- **It shows its sources.** Every answer points back to the policy document it
  came from. If it can't find support for an answer, it says so instead of
  making one up.
- **It never changes anything on its own.** If a question asks for an action
  (issue a credit, cancel a plan), the agent writes a request and waits for a
  person to approve or reject it. Nothing runs until someone says yes.
- **It hands off when it's out of its depth.** Legal questions, tax advice, and
  anything outside the billing desk get escalated to a human.

Everything here runs on synthetic, made-up data. There is no real customer
information anywhere in this repository.

Want the technical map? See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

# How to run it

Pick **one** option below and follow it top to bottom. Each option is complete
on its own, so you don't need to read the others.

| Option | What you get | Good for |
| --- | --- | --- |
| [1. Ask questions from the terminal](#option-1--ask-questions-from-the-terminal) | A command-line tool | The fastest look at what it does |
| [2. Run the web API locally](#option-2--run-the-web-api-locally) | An HTTP server on your machine | Trying the real API |
| [3. Run it in Docker](#option-3--run-it-in-docker) | The same server in a container | Checking the container build |
| [4. Run it on Google Cloud Run](#option-4--run-it-on-google-cloud-run) | A private cloud service | Deploying it for real |
| [5. Connect a local MCP client](#option-5--connect-a-local-mcp-client) | Policy search and account tools over stdio | Using another local agent or MCP host |

## What you need before any option

- Python 3 and `pip`
- Docker Desktop (only for options 2b, 3, and 4)
- An API key for a supported model provider, if you want real generated answers. Options 1a and 2
  can run without one, but the answers will come from the simple offline
  fallback or will fail at the generation step.

---

## Option 1 — Ask questions from the terminal

The quickest way to see the agent work. No server, no database, no Docker.

### 1a. Without an API key (offline fallback)

This runs a simple text-extraction version of the agent. It doesn't call any
model, so it's free and works offline. The answers are noticeably worse — that's
the point, it's the baseline the real agent is measured against.

**You need:** Python 3 and `pip`. No API key, no Docker, no database.

**Step 1.** Install the project. This pulls in everything it needs, including
the search library and the embedding library:

```bash
python3 -m pip install -e ".[dev]"
```

**Step 2.** Load the policy documents into a local search index. This creates a
`.chroma` folder in the project:

```bash
python3 -m src.ingest
```

**Step 3.** Ask a question:

```bash
python3 -m src.cli "Can I get a refund after 40 days on a renewal?" --baseline
```

You'll see the answer, the documents it quoted, and a trace of what it did.

### 1b. With a real model

This is the actual agent: it plans, retrieves documents, calls approved
look-up tools, generates an answer, and then checks its own answer for support
before showing it to you.

**You need:** Python 3, `pip`, and a supported model-provider API key. No Docker, no database.

**Step 1.** Install the project:

```bash
python3 -m pip install -e ".[dev]"
```

**Step 2.** Create your settings file and fill in your key:

```bash
cp .env.example .env
```

Open `.env` and set:

- `DEPLOYDESK_LLM_MODEL` — your provider's model id, for example
  `claude-sonnet-5` with the default `anthropic` provider
- `LLM_API_KEY` — your provider API key
- `LLM_PROVIDER` — optional; leave it as `anthropic`, or use `openai` with
  `LLM_BASE_URL` and `LLM_OUTPUT_TOKEN_PARAMETER` set for that endpoint

To let a second model review checked answers, also set `REVIEWER_MODEL` and
`REVIEWER_API_KEY`. The reviewer is optional and off by default. It may add two
review calls and may ask the answerer for one revision or another evidence search.
The [recorded comparison](#recorded-measurements) explains why the repository does
not turn it on automatically.

**Step 3.** Load the policy documents:

```bash
python3 -m src.ingest
```

**Step 4.** Ask a question:

```bash
python3 -m src.cli "What plan and renewal date does cus_acme have for this workspace?"
```

That question makes the agent look up the account first, then find the policy
that applies to the plan it found.

### Useful flags for option 1

- `--baseline` — use the offline fallback instead of the real model
- `--model <id>` — use a different model than the one in `.env`
- `--k <n>` — how many document chunks to pull in as context
- `--chroma-dir <path>` — point at a different local index folder

---

## Option 2 — Run the web API locally

This starts an HTTP server on your machine with two useful endpoints:

- `GET /health` — a health check, no key needed
- `POST /query` — ask a question, needs an API key header

Choose **2a** if you just want it running quickly, or **2b** if you want the
same database setup that the deployed version uses.

### 2a. With the built-in local index (simplest)

**You need:** Python 3, `pip`, and a supported model-provider API key. No Docker, no database.

**Step 1.** Install the project:

```bash
python3 -m pip install -e ".[dev]"
```

**Step 2.** Create your settings file:

```bash
cp .env.example .env
```

Open `.env` and set:

- `DEPLOYDESK_LLM_MODEL` — your provider's model id
- `LLM_API_KEY` — your provider API key
- `LLM_PROVIDER` — optional; `anthropic` remains the default. With `openai`, also set
  `LLM_BASE_URL` and `LLM_OUTPUT_TOKEN_PARAMETER` for that endpoint
- `API_KEY` — any secret string you make up. This is what protects the `/query`
  endpoint. Copying `.env.example` as-is already leaves a matching placeholder
  in there.

**Step 3.** Load the policy documents:

```bash
python3 -m src.ingest
```

**Step 4.** Start the server:

```bash
uvicorn src.app:app --reload
```

It's now serving at `http://localhost:8000`.

**Step 5.** In a second terminal, check it's alive and ask a question. Use the
same value you put in `API_KEY`:

```bash
curl --fail http://localhost:8000/health

curl --fail --request POST http://localhost:8000/query \
  --header 'content-type: application/json' \
  --header 'X-API-Key: replace-with-your-http-api-key' \
  --data '{"question":"What is the refund window for an annual subscription renewal?"}'
```

Note: this option can answer questions, but it can't handle requests that ask
the agent to *change* something — those need the database from option 2b.

For synthetic-data log review, set `LOG_ANSWER_TEXT=true` in `.env` before starting
the server. Each completed `/query` request then logs its full question and answer;
on Cloud Run that text is retained in Cloud Logging. Keep this off for real customer
data. Tool argument values are not copied from the trace, but identifiers written
in a question or answer are included with that text. Restart with
`LOG_ANSWER_TEXT=false` to stop recording text. The CLI's printed answer and trace
are separate from this HTTP setting.

### 2b. With Postgres (the same setup the cloud version uses)

This gives you the full feature set,
including the approval workflow for actions.

**You need:** Python 3, `pip`, a supported model-provider API key, and Docker Desktop running
(it supplies the Postgres database). Check Docker is up with `docker info` — if
that prints an error, start Docker Desktop and try again.

**Step 1.** Install the project:

```bash
python3 -m pip install -e ".[dev]"
```

**Step 2.** Create your settings file:

```bash
cp .env.example .env
```

Open `.env` and set `DEPLOYDESK_LLM_MODEL`, `LLM_API_KEY`, and `API_KEY` as
described in option 2a.

**Step 3.** Start the Postgres database in Docker:

```bash
docker compose up -d db
```

This uses the throwaway username and password `deploydesk` / `deploydesk`. They
are for local use only and are never used anywhere real.

**Step 4.** Create the database tables that hold action requests and their
history:

```bash
DATABASE_URL=postgresql://deploydesk:deploydesk@localhost:5432/deploydesk python3 -m src.governance
```

Run this once before you start using the server. It's safe to run again — it
won't damage anything that already exists. It's a setup step for operators, not
something the server does on its own while handling requests.

**Step 5.** Load the policy documents into Postgres:

```bash
VECTOR_STORE=pgvector DATABASE_URL=postgresql://deploydesk:deploydesk@localhost:5432/deploydesk python3 -m src.ingest
```

This wipes and refills the index each time you run it.

**Step 6.** Start the server:

```bash
VECTOR_STORE=pgvector DATABASE_URL=postgresql://deploydesk:deploydesk@localhost:5432/deploydesk uvicorn src.app:app --reload
```

It's now serving at `http://localhost:8000`.

**Step 7.** In a second terminal, check it's alive and ask a question:

```bash
curl --fail http://localhost:8000/health

curl --fail --request POST http://localhost:8000/query \
  --header 'content-type: application/json' \
  --header 'X-API-Key: replace-with-your-http-api-key' \
  --data '{"question":"What is the refund window for an annual subscription renewal?"}'
```

**Step 8 (optional).** Try the approval workflow. Ask something that requests an
action rather than information. Instead of doing it, the agent saves a request
and returns its id:

```bash
curl --fail --request POST http://localhost:8000/query \
  --header 'content-type: application/json' \
  --header 'X-API-Key: replace-with-your-http-api-key' \
  --data '{"question":"Please issue a refund for the last invoice on cus_acme."}'
```

Choose one outcome for that pending request, then read its full history. Replace
`<id>` with the id you got back:

```bash
curl --fail --request POST http://localhost:8000/proposals/<id>/approve \
  --header 'content-type: application/json' \
  --header 'X-API-Key: replace-with-your-http-api-key' \
  --data '{"actor":"billing-ops"}'

curl --fail http://localhost:8000/proposals/<id> \
  --header 'X-API-Key: replace-with-your-http-api-key'
```

To reject instead, first make another change request to get a fresh id, then
run this command and read that id's history with the same `GET` command above:

```bash
curl --fail --request POST http://localhost:8000/proposals/<id>/reject \
  --header 'content-type: application/json' \
  --header 'X-API-Key: replace-with-your-http-api-key' \
  --data '{"actor":"billing-ops"}'
```

You can do the same thing from the command line instead:

```bash
python3 -m src.cli --approve <id> --actor billing-ops
python3 -m src.cli --reject <id> --actor billing-ops
```

Approving runs the action exactly once — approving a second time just tells you
it already ran. Rejecting is final: the action never runs. Every step is written
to a history log that can't be edited afterwards. Don't approve and reject the
same id: each is a final choice.

---

## Option 3 — Run it in Docker

This builds the same server as option 2 into a container image.

**You need:** Docker Desktop running, and a supported model-provider API key. You do **not**
need Python installed for the basic path — the image brings its own. Check
Docker is up with `docker info` — if that prints an error, start Docker Desktop
and try again.

**Step 1.** Create your settings file:

```bash
cp .env.example .env
```

Open `.env` and set `DEPLOYDESK_LLM_MODEL`, `LLM_API_KEY`, and `API_KEY`. Also
set `EMBEDDINGS=local` so the running service uses the same model as the index
inside the image.

**Step 2.** Build the image:

```bash
docker build -t deploydesk .
```

The build downloads the local embedding model into `/app/.fastembed` and creates
its own copy of the search index from the policy documents. You don't need to
run `python3 -m src.ingest` first, and the build won't pick up your local
`.fastembed` or `.chroma` folder.

The deployment command selects PostgreSQL, so the deployed service never reads the built-in local
index. Both the built-in index and PostgreSQL deployment use the local embedding model.

**Step 3.** Run it:

```bash
docker run --env-file .env -p 8080:8080 deploydesk
```

**Step 4.** Check it from another terminal:

```bash
curl --fail http://localhost:8080/health

curl --fail --request POST http://localhost:8080/query \
  --header 'content-type: application/json' \
  --header 'X-API-Key: replace-with-your-http-api-key' \
  --data '{"question":"What is the refund window for an annual subscription renewal?"}'
```

### Using Docker with Postgres instead

**Extra thing you need for this variant:** Python 3 and the project installed
(`python3 -m pip install -e ".[dev]"`), because the two setup commands below run
on your machine, not in the container.

If you want the container to use Postgres rather than its built-in index, run
Postgres separately, then set up and fill it before starting the container:

```bash
DATABASE_URL=<your-postgres-url> python3 -m src.governance
EMBEDDINGS=local VECTOR_STORE=pgvector DATABASE_URL=<your-postgres-url> python3 -m src.ingest
```

Then set `VECTOR_STORE=pgvector` and `DATABASE_URL` in the `.env` file you pass
to `docker run`.

---

## Option 4 — Run it on Google Cloud Run

> This section assumes the Google Cloud project already exists: billing on, APIs
> enabled, a Cloud SQL instance created, and the service account allowed to read
> secrets and connect to Cloud SQL. Setting that up lives in a separate private
> runbook, not in this repository.

**These commands cost money and create real cloud resources, so a human runs
them — not the agent.** Build and check the container image locally first; only a
person runs the deploy.

**You need:**

- The `gcloud` CLI, logged in: `gcloud auth login`, then
  `gcloud config set project deploydesk`
- The `cloud-sql-proxy` tool, for step 2
- Python 3 and the project installed (`python3 -m pip install -e ".[dev]"`),
  because step 2 runs on your machine against the tunnelled database
- Permission to deploy to Cloud Run and to read the secrets in Secret Manager

**Step 1.** Deploy the service:

```bash
gcloud run deploy deploydesk --source . \
  --project deploydesk \
  --region europe-central2 \
  --max-instances 1 \
  --memory 2Gi \
  --cpu 2 \
  --timeout 120s \
  --add-cloudsql-instances deploydesk:europe-central2:deploydesk-pg \
  --set-env-vars LOG_ANSWER_TEXT=true,EMBEDDINGS=local,VECTOR_STORE=pgvector,RETRIEVE_K=8,RATE_LIMIT_REQUESTS=30,RATE_LIMIT_WINDOW_SECONDS=60,DEPLOYDESK_LLM_MODEL=claude-sonnet-5,LLM_TIMEOUT_SECONDS=30,LLM_CONNECT_TIMEOUT_SECONDS=5,LLM_MAX_RETRIES=1,REQUEST_DEADLINE_SECONDS=120 \
  --set-secrets DATABASE_URL=deploydesk-db-url:latest,LLM_API_KEY=deploydesk-llm-key:latest,API_KEY=deploydesk-api-key:latest \
  --no-allow-unauthenticated
```

What each flag does:

- `--source .` — builds from this repository's Dockerfile
- `--project` / `--region` — which cloud project and region to deploy into
- `--max-instances 1` — caps how much it can spend, and keeps the built-in rate
  limit accurate (the limiter counts requests inside one instance only)
- `--memory 2Gi` / `--cpu 2` — starts with room for the image, embedded model,
  and CPU inference; watch the first requests before lowering either value
- `--timeout 120s` — limits the HTTP response wait; application work may continue after a timeout
- `--add-cloudsql-instances` — connects the service to the database
- `--set-env-vars` — the non-secret settings, including the local embedding model
  and `LOG_ANSWER_TEXT=true` so synthetic questions and answers reach Cloud Logging
  for later review. Keep text logging false for real customer data.
- `--set-secrets` — pulls the database URL and both keys from Secret Manager, so
  no secret ever appears in the command or in source control
- `--no-allow-unauthenticated` — keeps the service private. The `X-API-Key`
  check and the rate limit are a second layer on top of that.

**Step 2.** Fill the database before the first question. Cloud Run connects to
the database at runtime, but the policy documents still have to be loaded in.

In one terminal, open a local tunnel to the cloud database:

```bash
cloud-sql-proxy deploydesk:europe-central2:deploydesk-pg
```

In a second terminal, create the tables and load the documents. Use the Cloud
SQL `postgres` password here — **not** the local `deploydesk` / `deploydesk`
credentials from option 2b:

```bash
DATABASE_URL='postgresql://postgres:<password>@127.0.0.1:5432/deploydesk' python3 -m src.governance
EMBEDDINGS=local VECTOR_STORE=pgvector DATABASE_URL='postgresql://postgres:<password>@127.0.0.1:5432/deploydesk' python3 -m src.ingest
```

Keep the password out of your shell history where you can — read it from a
secret manager rather than typing it inline.

You can re-run these commands later. The governance command is safe to repeat;
ingestion replaces the documents, which is what
you want when the policy corpus changes.

**Step 3.** Check the deployed service. Anyone with the right cloud permissions
can do this without opening the service to the public:

```bash
SERVICE_URL="$(gcloud run services describe deploydesk --project deploydesk --region europe-central2 --format='value(status.url)')"
AUTHORIZATION="Authorization: Bearer $(gcloud auth print-identity-token)"
QUERY_API_KEY="$(gcloud secrets versions access latest --secret deploydesk-api-key --project deploydesk)"

curl --fail --header "$AUTHORIZATION" "$SERVICE_URL/health"

curl --fail --request POST \
  --header "$AUTHORIZATION" \
  --header "X-API-Key: $QUERY_API_KEY" \
  --header 'content-type: application/json' \
  --data '{"question":"What is the refund window for an annual subscription renewal?"}' \
  "$SERVICE_URL/query"
```

---

## Option 5 — Connect a local MCP client

**You need:** Python 3, `pip`, and an MCP client that can launch a local command. Search
and account look-ups need no model key or database. Ticket proposals need PostgreSQL and
Docker Desktop for the setup below. The MCP server opens no network port.

**Step 1.** From this repository, install the project with its MCP extra and load the
local policy index:

```bash
python3 -m pip install -e ".[dev,mcp]"
python3 -m src.ingest
```

**Step 2.** In an MCP client that accepts `mcpServers` settings, add this complete
server entry. Replace `/absolute/path/to/deploydesk` with this checkout's full path.
Point `command` at the Python executable that installed the project:

```json
{
  "mcpServers": {
    "deploydesk": {
      "command": "/absolute/path/to/deploydesk/.venv/bin/python",
      "args": ["-m", "deploydesk.mcp_server"],
      "env": {
        "DATABASE_URL": "postgresql://deploydesk:deploydesk@localhost:5432/deploydesk"
      }
    }
  }
}
```

If the project was installed outside `.venv`, use that Python executable instead.
Restart the client. Its tool list should show exactly `document_search`,
`get_subscription`, `get_invoice`, and `ticket_create`. Search returns policy text;
the two account tools return synthetic fixture records. A tool failure returns a named
reason such as `tool_not_found` or `tool_data_stale`.

**Step 3.** To enable `ticket_create`, start the local database, prepare its tables,
and put its URL in the MCP server's environment:

```bash
docker compose up --detach --wait db
DATABASE_URL=postgresql://deploydesk:deploydesk@localhost:5432/deploydesk make migrate-governance
```

The example's `DATABASE_URL` points at this local database. Restart the client after
starting it. Calling `ticket_create` returns a pending proposal id. It does not
create a ticket. A billing operator can review that id through the terminal or HTTP
approval commands above. Without the database, `ticket_create` returns
`proposals_unavailable`.

**Step 4.** From this checkout, verify the in-process calls and real stdio launch:

```bash
make test-mcp
```

The local launch command is `make mcp`. It waits for an MCP client on standard input;
running it in a terminal alone does not produce a human-readable prompt.

# How to test it

Again, pick the option you need. Each one stands on its own.

| Option | What it checks | Costs money? |
| --- | --- | --- |
| [1. The standard check](#test-option-1--the-standard-check) | Lock-file check, lint, type check, tests (including figures and links), and diagrams | No |
| [2. Postgres integration tests](#test-option-2--postgres-integration-tests) | The real database path | No |
| [3. Quality scores with a fake model](#test-option-3--quality-scores-with-a-fake-model) | How well the agent answers every case in the eval dataset | No |
| [4. Quality scores with a real model](#test-option-4--quality-scores-with-a-real-model) | The same cases, real model, real cost | **Yes** |
| [5. Try it by hand](#test-option-5--try-it-by-hand) | Poking a running server yourself | Only the model calls |
| [6. Review saved answers offline](#test-option-6--review-saved-answers-offline) | Read evidence beside each answer and record two human judgments | No |

---

## Test option 1 — The standard check

This is the one gate every change has to pass.

**You need:** Python 3, `pip`, Node.js 22.12 or newer and npm. No API key, no Docker, no database — the tests
use stand-ins for all of those.

**Step 1.** Install the development tools:

```bash
python3 -m pip install -e ".[dev]"
```

**Step 2.** Install the diagram tools and their local Chrome browser. Install Node.js 22.12 or newer
with npm first if it is missing; `node --version` should report `v22.12` or newer (CI uses 22):

```bash
npm ci --prefix dev/skills/mermaid-c4
```

The install downloads Chrome through Puppeteer. If the browser needs reinstalling, run
`npx --prefix dev/skills/mermaid-c4 puppeteer browsers install chrome`. On Linux, install
its system libraries with `sudo env "PATH=$PATH" PUPPETEER_CACHE_DIR="$HOME/.cache/puppeteer" npx --prefix dev/skills/mermaid-c4 puppeteer browsers install chrome --install-deps`
(which requires administrator access). Verify with `make diagrams`; every selected diagram
should pass. The source list includes tracked Markdown under `docs/`, `README.md`, and tracked
`.mmd` files, except the four deliberately bad fixtures named in `Makefile`.

**Step 3.** Run everything. The gate checks that `uv.lock` matches `pyproject.toml`
before lint, types, tests, and diagrams:

```bash
make check
```

Install gitleaks with `brew install gitleaks`, then run `make secrets-scan` to check
every commit reachable from local branches and tags. `make history-scan` runs the same
secret check after listing committed `.env*` and `*.log` paths, blobs larger than 1 MB,
and paths under `evals/results/`. `.gitleaks.toml` allows only the sample HTTP API
key placeholder; any other finding fails the scan. GitHub Actions runs `make secrets-scan` in a
separate job on every push and pull request, after fetching all branches, tags, and
their history. The regular `make check` job still runs on each push and pull request.

This is the agent's gate only; it runs no self-improvement loop code. The loop has its own gate,
`make improvement-check`, which runs the loop's tests under Coverage, requires at least 99% of
loop source statements to run, and then tests the closed-case file at
`improvement_loop/data/regression_cases.jsonl` with the stand-in answerer. Before the first case
closes, that file has no rows and the run reports that there is nothing to run. See
[the self-improvement loop section](#the-self-improvement-loop) below.

### 1a. Running the pieces separately

If you'd rather run one part at a time:

```bash
make lint       # code style, via ruff
make lock-check # verifies uv.lock matches pyproject.toml
make typecheck  # type checking, via mypy
make test       # pytest (the agent's tests only, including the Chrome review-sheet test)
make diagrams   # checks Mermaid diagrams in tracked Markdown and .mmd files
```

`make record-prompts` rewrites `tests/prompt_snapshots.jsonl` and
`improvement_loop/tests/prompt_snapshots.jsonl` from the current prompt builders. Run it only
for an intended prompt change; inspect both file diffs for the exact text change.
After a reviewed dependency change, run `make lock` to refresh `uv.lock`, then
run `make check`.

### 1b. If your virtual environment isn't in `.venv`

Point the Makefile at your Python:

```bash
make PYTHON=/path/to/venv/bin/python check
```

### 1c. Review code and figures before publication

**You need:** Python 3, `pip`, Node.js 22.12 or newer and npm. No API key, Docker, or
database. This command runs the agent tests, including the browser test.

**Step 1.** Install the project and review tools:

```bash
python3 -m pip install -e ".[dev]"
```

**Step 2.** Install the browser test's tools:

```bash
npm ci --prefix dev/skills/mermaid-c4
```

**Step 3.** Run the quality gate, including the reviewed figure list and Markdown links:

```bash
make check
```

The tests check relative Markdown links and compare dollar amounts, times,
percentages, and denominators in the README, top-level `docs/` files, and ADRs with the
[figure list](dev/review_tools/figures.tsv). A new or changed claim of those kinds
without an entry fails `make check`.

**Step 4.** Run the advisory review scan before each milestone's close tag and
before the repository is made public:

```bash
make review-scan
```

It prints Vulture's unused-code suggestions, Pylint's similar blocks of at least
eight lines, and the agent and loop package lines the tests did not run. A Vulture or
Pylint finding does not fail the command; a missing tool, tool error, or failed
test does. If a tool is missing, the command prints an install
command for the Python interpreter that ran the scan. Record decisions in a dated
file under `dev/reviews/` and follow
[the pre-publication review skill](dev/skills/pre-publication-review.md).
`python3 -m dev.review_tools.figures --check` checks the list by itself.
`python3 -m dev.review_tools.figures --draft` prints the current figures with their
reviewed sources and decisions carried forward when lines move. It includes new
top-level documents under `docs/`. When a value appears a different number of
times in a file, its draft rows are blank so each claim gets checked again. Review
blank entries before replacing `dev/review_tools/figures.tsv`.

---

## Test option 2 — Postgres integration tests

These tests talk to a real Postgres database instead of a stand-in, so they need
Docker running.

**You need:** Python 3, `pip`, Docker Desktop, and internet access on the first run. No API key
— this path uses the stand-in answer model. The command downloads
`BAAI/bge-small-en-v1.5` (about 65 MB) before it loads and scores PostgreSQL.

**Step 1.** Install the project:

```bash
python3 -m pip install -e ".[dev]"
```

**Step 2.** Make sure Docker Desktop is running. Check with:

```bash
docker info
```

If that prints an error, start Docker Desktop and try again.

**Step 3.** Run:

```bash
make test-pgvector
```

That single command does all of this for you:

1. Starts a separate Postgres container just for testing
2. Creates the tables
3. Runs the tests that need a real database
4. Checks that Postgres search returns the same top results as the local index
5. Loads PostgreSQL with the local embedding model and the adopted summary file
6. Runs every scoring case from `evals/datasets/ring1_cases.jsonl` through the
   Postgres path and writes its report under `/tmp/deploydesk-pgvector-reports/`

To write the report somewhere else, set `PGVECTOR_REPORT_DIR`, for example:

```bash
make test-pgvector PGVECTOR_REPORT_DIR=/tmp/another-pgvector-report-directory
```

**Step 4.** When the run finishes, or after you inspect a failure, stop the test container:

```bash
make stop-pgvector
```

This frees port 5432 for `docker compose up -d db`.

---

## Test option 3 — Quality scores with a fake model

These runs use a stand-in model with known-correct answers built in. That makes
them free, fast, and identical every time — so they can catch it when a change
breaks something. They test the machinery around the model: document retrieval,
citations, tool calls, escalation, and output format.

**What gets run:** every test case stored one per line in
[`evals/datasets/ring1_cases.jsonl`](evals/datasets/ring1_cases.jsonl). Each
line has the question, the documents the answer should come from, whether it
should escalate, and which account look-ups it should make. They fall into four
groups: normal answerable questions, out-of-scope ones that should be handed
off, ones needing an account look-up, and adversarial ones that try to trick the
agent.

Some labels were checked by a person against the evidence each answer had;
[evals/datasets/README.md](evals/datasets/README.md) lists which one changed,
which kept their label, and why.

Count the current cases before running them:

```bash
wc -l < evals/datasets/ring1_cases.jsonl
```

**You need:** Python 3 and `pip`. No API key, no Docker, no database. You don't
need to load the documents first either — these commands refresh the local index
themselves.

**Step 1.** Install the project:

```bash
python3 -m pip install -e ".[dev]"
```

**Step 2.** Pick one of the two runs below.

### 3a. Just the agent

```bash
python3 -m src.eval --runner product_mock
```

This refreshes the local index, runs every case, and prints a table of scores.
It takes well under a minute and writes no files.

### 3b. The agent plus the baseline, and save a report

```bash
python3 -m src.eval --report
```

This runs every case twice — once through the agent, once through the offline
fallback — so you can compare them. It writes a Markdown report to
`evals/reports/YYYY-MM-DDTHHMMSS.ffffffZ.md`, with the UTC time in its name, and
compares it only with earlier reports written by this command. It also writes one
JSONL record per case and runner to the matching name under `evals/results/`. The
report states the embedding model and mode, answer window, candidate request,
dataset, commit, worktree state, and local index load. The JSONL file keeps the returned answer,
citations, trace, wanted-chunk ranks, and pass/fail checks so you can inspect a
failure without running the model again. Generated result files are ignored by Git.

To save the JSONL evidence somewhere else, choose the path explicitly:

```bash
python3 -m src.eval --report --results-json /tmp/deploydesk-results.jsonl
```

**Running a different set of cases:** point `--dataset` at another file in the
same format:

```bash
python3 -m src.eval --runner product_mock --dataset evals/datasets/my_cases.jsonl
```

---

## Test option 4 — Quality scores with a real model

**This calls a paid API, so a person has to run it deliberately. It is left out
of `make check` on purpose.**

**What gets run:** every test case from option 3, stored one per line in
[`evals/datasets/ring1_cases.jsonl`](evals/datasets/ring1_cases.jsonl). Count
them before setting a budget:

```bash
wc -l < evals/datasets/ring1_cases.jsonl
```

Each case makes one initial model call and may make more calls for tool use or
answer repair. The report prints the model, token counts, prices, and total cost
from this run.

**You need:** Python 3, `pip`, a supported model-provider API key, and the real embedding
model (steps 2 and 3 below set it up). No Docker, no database.

**Step 1.** Install the project. The embedding library `fastembed` is a normal
dependency, so this installs it for you — there is no extra package to add:

```bash
python3 -m pip install -e ".[dev]"
```

**Step 2.** Download the real embedding model. This scoring run refuses to start
on the fast stand-in embeddings, so this step is required, not optional. Loading
the documents once downloads and caches the model:

```bash
EMBEDDINGS=local python3 -m src.ingest
```

You don't need to change `EMBEDDINGS` in `.env` — `make eval-live` switches to
the real model itself. The prefix above is only so this one command downloads
the right thing.

The first run downloads `BAAI/bge-small-en-v1.5` — about 65 MB — into a
`.fastembed` folder in the project. Later runs reuse it and need no network.

**Step 3.** Check the model landed:

```bash
du -sh .fastembed
```

You should see a size in the tens of megabytes. If the folder is missing, re-run
step 2 and watch for a download error.

**Step 4.** Set your model and key in `.env` or in your shell:

- `DEPLOYDESK_LLM_MODEL` — your provider's model id, for example
  `claude-sonnet-5` with the default `anthropic` provider
- `LLM_API_KEY` — your provider API key
- `LLM_PROVIDER` — optional; use `openai` for OpenAI and compatible endpoints
- `LLM_BASE_URL` — the endpoint URL when the selected provider is compatible with OpenAI
- `LLM_OUTPUT_TOKEN_PARAMETER` — the field that endpoint uses for the reply cap. Use
  `max_completion_tokens` for current OpenAI chat-completions models and `max_tokens` for
  DeepSeek.

**Step 5.** Set the current prices for that model, in dollars per million
tokens. Look them up on the selected provider's pricing page for the exact model you set
above. You supply these by hand so the reported cost is accurate rather than
based on a stale number in the repo:

```bash
export LIVE_EVAL_INPUT_USD_PER_MTOK=<current-input-price>
export LIVE_EVAL_OUTPUT_USD_PER_MTOK=<current-output-price>
```

Both are required. If either is missing or isn't a number, the run stops before
making a single paid call. Anything you `export` in the shell wins over the
values in `.env`, so you don't have to edit the file.

**Step 6.** Run it:

```bash
make eval-live
```

This uses the real embedding model, refreshes the local index, and sends every
question to your configured model.

It writes a report to `evals/reports/YYYY-MM-DDTHHMMSS.ffffffZ-live.md` and a
per-case JSONL evidence file with the matching name under `evals/results/`. The
live suffix keeps it separate from stand-in reports, so the two are never
compared with each other. The report contains the same checks as option 3, plus
the model used, the tokens the provider actually reported, the prices you gave,
and the total estimated cost.

To collect answers for human adjudication, use the separate question-only dataset after
completing steps 1–5 above. **This is also a paid, human-run command.** Count its questions
before setting a budget; each uses the same answer path and may need tool or repair calls.

```bash
wc -l < evals/datasets/fresh_adjudication.jsonl
EVAL_DATASET=evals/datasets/fresh_adjudication.jsonl EVAL_ADJUDICATE=1 make eval-live
```

Rows contain only `id`, `question`, and `defect_class`; the tag describes what the author
wants a human to inspect. They contain no expected answers or escalation decisions.
`EVAL_ADJUDICATE=1` passes `--adjudicate`; the CLI requires both `--runner product_live`
and `--report` for that mode. Tags inside a labeled dataset do not change the selected mode.
It prints usage, prices, cost, and latency
without correctness scores, then writes `YYYY-MM-DDTHHMMSS.ffffffZ-adjudication-live.md`
under `evals/reports/` and the matching `.jsonl` under `evals/results/`.
Verify that the JSONL has one record per question. Each record holds `answer`, `trace`,
`tool_evidence` joined from the synthetic fixtures, token `usage`, and `latency_ms`.
These records await human decisions; the labeled scorer and offline judge do not read them.
This run leaves the frozen comparison dataset unchanged.

For either paid mode with `--report`, if a later case raises, the command saves the
completed records to `--results-json` or to an `incomplete` filename under `evals/results/`.
It returns a nonzero status and creates no normal report from those partial records.
The failed case's answer and any unknown billed usage cannot be recovered from this file.

**Optional step 7.** Review the saved live run with a different model. This is
also a paid, human-run command. It makes at least one judge-model call for every
saved answer, with extra calls when a reply needs repair. It reads the saved
answers, every chunk the agent retrieved, and
matching successful tool records from `data/fixtures`; it does not run the agent
again, and it does not run a tool. Set a different model id and that model's
current prices first. The dump must include each case's original question, so
re-run step 6 for any dump made before questions were saved.

The judge names its first report with today's date. A second run on that date
writes a `-2` suffix, then later numbers if needed, so each Markdown report stays available.

**You need:** a finished `YYYY-MM-DDTHHMMSS.ffffffZ-live.jsonl` from step 6, an API key, and
current prices for the judge model. No Docker and no database.

```bash
export LLM_PROVIDER=anthropic
export DEPLOYDESK_LLM_MODEL=<product-model-id>
export JUDGE_PROVIDER=openai
export JUDGE_MODEL=<judge-model-id>
export JUDGE_API_KEY=<judge-provider-api-key>
export JUDGE_BASE_URL=<judge-openai-compatible-base-url>
export JUDGE_OUTPUT_TOKEN_PARAMETER=max_completion_tokens
export JUDGE_EXTRA_PARAMS='{"reasoning_effort":"high"}'
export JUDGE_INPUT_USD_PER_MTOK=<current-input-price>
export JUDGE_OUTPUT_USD_PER_MTOK=<current-output-price>
python3 -m src.judge --results evals/results/YYYY-MM-DDTHHMMSS.ffffffZ-live.jsonl \
                     --fixtures-dir data/fixtures
```

The command writes `evals/reports/YYYY-MM-DD-judge.md` and
`evals/results/YYYY-MM-DD-judge.jsonl`. Its report names the judge provider and
model, token counts, prices, and cost on its own line. It does not add that cost
to the live eval report. `openai` also works for DeepSeek and Moonshot/Kimi when
you set that provider's OpenAI-compatible base URL; no separate builder is needed.
Set `JUDGE_OUTPUT_TOKEN_PARAMETER=max_tokens` for DeepSeek. For another
OpenAI-compatible endpoint, use the reply-cap field named in that endpoint's API
reference.

The judge decides three things per case: whether a person should have handled it,
whether the retrieved policy text supports the answer
(`retrieved_text_supports_answer`), and whether the recorded tool result supports
it (`tool_supports_answer`). It sees every retrieved chunk with the agent's own
citations marked, plus the fixture record each successful tool call resolves to.

**Check this before trusting a disagreement rate.** Under "Validation status",
the "Human-label rate sample coverage" line must show the same count on both
sides for escalation, retrieved text, and tool results. The validation command
records a smaller compared count when any sampled case lacks a verdict. A failed
case outside that sample does not invalidate the rates.

Also read the "Result status" completion pattern. An isolated refusal is followed
by a later usable verdict. A spent API balance instead leaves a failed tail: after
the first case in that tail, no later case completes. Re-run a failed-tail pass;
do not treat its partial coverage as a full judge run.

What each run measured, and what it means, is recorded in
[`LEARNINGS.md`](LEARNINGS.md).

**Optional step 8.** Make the human-label sample from that same live dump. This
command makes no model or network call. The seed is required because it records
which remaining passing cases were chosen. The 25-case rate sample includes every
failed case and every case with at least one recorded tool call, then draws from
the other passing cases until it reaches 25. With `--judge`, it also adds any
evidence cases where the saved code check and the judge give opposite answers.
They are labeled alongside the sample and published separately later.

**You need:** the finished `YYYY-MM-DDTHHMMSS.ffffffZ-live.jsonl` file from step 6, and the
matching `YYYY-MM-DD-judge.jsonl` if you use `--judge`. No API key, no Docker,
and no database.

```bash
python3 -m src.validate sample \
  --results evals/results/YYYY-MM-DDTHHMMSS.ffffffZ-live.jsonl \
  --seed 20260803 \
  --labels evals/labels/ \
  --worksheet evals/results/YYYY-MM-DD-label-worksheet.md \
  --judge evals/results/YYYY-MM-DD-judge.jsonl \
  --fixtures-dir data/fixtures
```

The source filename supplies `YYYY-MM-DD`; a filename without that leading date
stops with an error. Leave out `--judge` for the 25 sampled cases only. You may
leave out `--labels` and `--worksheet` to use these same locations. Keep
`--fixtures-dir` equal to the directory used by the judge command so the person
labeling the worksheet sees the same tool record.

If the dated label file already exists, sampling carries its completed
`needs_escalation` values and notes for cases that stay selected, adds blank rows
for cases that join, drops cases that leave, drops the retired citation value,
and leaves the retrieved-text and tool decisions blank. A later sample can
change which cases are in the 25-case rate sample; labels for cases that stay
follow those case ids. It refuses to overwrite a non-null new evidence decision,
even when that case is leaving the sample.

The command writes three files:

- `evals/labels/judge-validation-YYYY-MM-DD.meta.json`, committed with each input
  path and SHA-256 hash, the seed, the 25 sampled ids, and any extra contradiction
  ids. The hash lets a later reader check the ignored live and judge dumps.
- `evals/labels/judge-validation-YYYY-MM-DD.jsonl`, committed with escalation
  labels carried forward for cases that stay and blank retrieved-text and tool
  labels for every selected case. New cases have blank escalation too. A reviewer
  fills the blank values after reading the worksheet. It contains no saved answer
  text and nothing that says why a case was selected.
- `evals/results/YYYY-MM-DD-label-worksheet.md`, not committed because it contains
  the saved questions, model-written answers, and cited policy text. It shows no
  previous pass result, no dataset escalation label, and no model review result.

**Optional step 9.** Compare the completed labels with the matching judge dump.
This command makes no model or network call. It uses only the 25 sampled case ids
for the three published rates; extra evidence audit cases stay out of them.

**You need:** the completed label file and its `.meta.json` sibling from step 8,
plus the matching `YYYY-MM-DD-judge.jsonl`. No API key, no Docker, and no database.

```bash
python3 -m src.validate report \
  --judge evals/results/YYYY-MM-DD-judge.jsonl \
  --labels evals/labels/judge-validation-YYYY-MM-DD.jsonl
```

The command replaces the validation section in
`evals/reports/YYYY-MM-DD-judge.md`. That report keeps the judge model, token
counts, prices, and cost from the original judge run.

It publishes three disagreement counts — escalation, retrieved-text support, and
tool-result support — and names every disagreement by case id, so a reader can
check a rate instead of believing it. For each one it separates the exact
supported-versus-unsupported directions from disagreements where one side said
`not_applicable`, because those two mean different things: the first is a
difference of opinion, the second usually means the two graders were answering
different questions. Audit cases go in their own table and stay out of every
rate. Every rate comes from the completed human labels; none is inferred from the
code checks.

**After a judge re-run.** A new judge dump has different bytes from the one named
in the label metadata, even when it covers the same cases, so the report stops
unless you pass `--refresh-judge-hash`. That flag records the new hash only after
every labelled case id has been checked; it updates the metadata hash and never
changes the label file or the human decisions in it.

```bash
python3 -m src.validate report \
  --judge evals/results/YYYY-MM-DD-judge.jsonl \
  --labels evals/labels/judge-validation-YYYY-MM-DD.jsonl \
  --refresh-judge-hash
```

What each comparison found is recorded in [`LEARNINGS.md`](LEARNINGS.md).

## The self-improvement loop

The self-improvement loop is an offline, occasionally-run check on the live agent's answer quality.
It reads saved eval and judge results, classifies a repeated failure, and walks that one case
through propose → approve → implement → measure → close, stopping at a person before anything ships.

A planner agent proposes the concrete fix; an implementer agent writes the code and tests.
A person first approves the diagnosis recommendation, then approves the written plan before
implementation. Returned work still needs human review; the commands never commit or merge it.
The loop is built and gated but has not yet closed a case end to end.
[Milestone 07](dev/milestones/milestone-07-close-the-loop.md) owns that first measured close.

It is a separate program in the `improvement_loop/` folder. Running the agent, or its `make check`
gate, never touches it; the loop has its own gate, `make improvement-check`. You do not need the
loop to run or test the agent. See
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#running-the-self-improvement-loop) for the full flow diagram and
[ADR-0028](docs/adr/0028-detach-self-improvement-loop.md) for why it is kept separate.

You do not run the loop with one command: each stage stops for a person, so it is a short sequence
of commands with a review between them. At any point, `python3 -m improvement_loop.improve next`
prints every open case, who needs to act, and the exact command they run.

The steps below follow one case all the way from a finished live run to a closed, re-tested fix.

**Optional step 10.** Classify one finished live run before planning a repository change.
Diagnosis reads the saved eval and judge files. It does not call a model, run the agent, or run a
tool. It writes a JSONL file of fixed failure classes and a Markdown view beside it.

```bash
python3 -m improvement_loop.diagnose \
  --results evals/results/YYYY-MM-DDTHHMMSS.ffffffZ-live.jsonl \
  --judge evals/results/YYYY-MM-DD-judge.jsonl \
  --report
```

`improvement_loop.diagnose` can read a file with more than one runner when you add `--runner <name>` to choose
the saved answers that the judge reviewed.

Make a review worksheet for the diagnosed cases. The command writes the question, saved answer,
judge reason, diagnosis evidence, and recommended change kind for each case. It does not call a
model, apply code, or change the frozen eval data. `improvement_loop.improve scan` requires a single-runner
result file and has no `--runner` option.

```bash
python3 -m improvement_loop.improve scan \
  --results evals/results/YYYY-MM-DD-live.jsonl \
  --judge evals/results/YYYY-MM-DD-judge.jsonl
```

Open the new `improvement_loop/data/loop/review-YYYY-MM-DD.yaml` file and fill `decision` for every case. Each
`decision` starts as `TODO: set to approved or rejected`; replace it with `approved` or `rejected`.
Leave `comment` empty or write one sentence if the later planner needs direction. The command reads
only `case_id`, `proposal_id`, `decision`, and `comment`; it ignores edits to the displayed evidence
and writes the decision date itself. It refuses a worksheet with a `TODO` value or a decision other
than `approved` or `rejected`.

```bash
python3 -m improvement_loop.improve decide
python3 -m improvement_loop.improve view
```

`improvement_loop/data/loop/events.jsonl` adds diagnosis and recommendation-decision rows. The command generates
`improvement_loop/data/loop/cases.jsonl` and `improvement_loop/data/loop/cases.md` from those rows, so one case has one view even if a
later saved run starts another improvement attempt. A later planner writes a change request only
after a person approves the recommendation. Scanning the same saved run again writes a new
worksheet with only cases that still need a recommendation decision; it never adds another
diagnosis row or replaces an earlier worksheet.

To add the shared planning prompt to Codex, run this once from the repository root, then start a
new session and use `/dd-plan <case-id>`.

```bash
mkdir -p "${CODEX_HOME:-$HOME/.codex}/prompts" && ln -sfn "$PWD/dev/prompts/codex/dd-plan.md" "${CODEX_HOME:-$HOME/.codex}/prompts/dd-plan.md"
```

If this Codex version has no custom prompts, open
[`dev/prompts/codex/dd-plan.md`](dev/prompts/codex/dd-plan.md), paste its contents into a new
session, and add the case id. The shared procedure reads the saved judge reason and the person's
comment, then writes a plan with one change kind, an implementer prompt, and one expected frozen-set
rate. It writes JSON and Markdown under `improvement_loop/data/proposals/` and adds a `planned` row; it does not write
code or a patch.

The person then reviews the plan before any implementation starts:

```bash
python3 -m improvement_loop.improve approve-plan --case <case-id> --decision approved
# Or send it back with a reason:
python3 -m improvement_loop.improve approve-plan --case <case-id> --decision rejected --comment "Explain what the next plan must change."
```

A rejected plan adds a `plan_rejected` row and lets the planner write another plan for the same
case. An approved plan adds `plan_approved` and is the only route that can later reach an
implementer.

From a clean `master` branch, create the approved implementer's brief. This command creates and
switches to `fix/<case-id>`. The brief keeps the approved implementer prompt word for word, then
adds the saved question and answer, the two free checks, and the four paths the implementation may
not change.

```bash
python3 -m improvement_loop.improve brief --case <case-id>
```

To add the shared implementer prompt to Codex, run this once from the repository root, start a new
session, then use `/dd-implement <brief-path>` with the path printed by `brief`.

```bash
mkdir -p "${CODEX_HOME:-$HOME/.codex}/prompts" && ln -sfn "$PWD/dev/prompts/codex/dd-implement.md" "${CODEX_HOME:-$HOME/.codex}/prompts/dd-implement.md"
```

If this Codex version has no custom prompts, open
[`dev/prompts/codex/dd-implement.md`](dev/prompts/codex/dd-implement.md), paste its contents into a
new session, and add the printed brief path. The implementer changes only its `fix/<case-id>`
branch, runs `make check` and `python3 -m src.eval --runner product_mock`, and leaves every change
uncommitted. The mock runner only shows that the fixed checks still run; the later frozen-set run
measures whether the change helped.

Before `ingest`, complete Step 2 of [the standard check](#test-option-1--the-standard-check)
to install Node, npm, and Chrome. `ingest` runs the diagram gate too; missing browser tools
are recorded as a failed quality gate in the proposal.

Back on that checked-out branch, record what came back before reviewing it. `ingest` refuses changes
below `evals/datasets/`, `evals/labels/`, `evals/results/`, or `improvement_loop/data/`, refuses a branch already
merged into `master`, runs `make check` again, and saves the returned patch, changed-file list, and
quality-gate result. It does not commit or merge anything.

```bash
python3 -m improvement_loop.improve ingest --case <case-id>
git diff master
```

Review that diff against the approved plan. A person decides whether to commit it; the next task
measures an approved change against the frozen comparison run. **The next command calls a paid
model, so a person runs it deliberately.** Keep the resulting JSONL file beside the other saved
results, then compare it with the saved run from before the change. Both runs use
`evals/datasets/comparison_53.jsonl`, the fixed copy used for loop before/after numbers.
Count its cases with `wc -l < evals/datasets/comparison_53.jsonl`; each case uses the paid
agent calls described above. Ordinary agent evaluations continue to score
`evals/datasets/ring1_cases.jsonl`, which may grow or have a label corrected.
`EVAL_DATASET` selects a different input for `make eval-live`; it defaults to that growing file.

```bash
EVAL_DATASET=evals/datasets/comparison_53.jsonl make eval-live
python3 -m improvement_loop.improve measure --case <case-id> \
  --before evals/results/YYYY-MM-DD-before-live.jsonl \
  --after evals/results/YYYY-MM-DD-after-live.jsonl
```

`measure` prints the six code-check rates from both runs, every case whose overall result changed,
the planner's predicted rate and whether it moved as predicted, and the current free regression
result. It stores the rates in the dated case history, so later readers do not need ignored result
files to check a published number. The person reviews the whole comparison rather than accepting a
single predicted rate. They can ask the planner for another plan, or close the case with the
sentence the fixed answer must contain:

```bash
python3 -m improvement_loop.improve replan --case <case-id> \
  --kind <kind> --proposed-change "<text>" --implementer-prompt "<text>" \
  --expected-metric <name> --expected-effect increase|decrease

python3 -m improvement_loop.improve close --case <case-id> \
  --reviewer-answer-requirement "<sentence>"
python3 -m improvement_loop.improve next
```

Only a final close appends a label to `improvement_loop/data/regression_cases.jsonl`; it never changes the
frozen comparison file. The required reviewer sentence travels with the new regression case into a
later paid judge run. For retrieval, tool, and escalation failures, closing also requires that the
chosen case moved from failed to passed in the paid comparison and that its free check passes now.
For an answer-meaning failure, the first close writes one pending case named
`improvement_loop/data/loop/pending-regression-<case-id>.jsonl` instead. The person then runs these commands and
repeats close with the saved judge result:

```bash
python3 -m src.eval --dataset improvement_loop/data/loop/pending-regression-<case-id>.jsonl \
  --runner product_live --report --results-json /tmp/deploydesk-regression-live.jsonl
python3 -m improvement_loop.judge --results /tmp/deploydesk-regression-live.jsonl \
  --judge-results-json /tmp/deploydesk-regression-judge.jsonl
python3 -m improvement_loop.improve close --case <case-id> \
  --reviewer-answer-requirement "<sentence>" \
  --after-judge /tmp/deploydesk-regression-judge.jsonl
```

The stand-in check still grades only the existing retrieval, citation, tool, and escalation labels.
The paid judge records whether the answer meets the reviewer sentence and whether the retrieved
policy text and tool result support it. The final close requires both support verdicts to be
`supported` or `not_applicable`. A missing or `unsupported` verdict leaves the pending case in
place. `improve replan` sends that case back for another plan.

For a command check that must not create `improvement_loop/data/loop/` or `improvement_loop/data/proposals/`, set
`IMPROVEMENT_LOOP_DIR` to a scratch `loop` directory outside this repository. The command writes
the worksheet, events, and case views there; the planner writes its JSON and Markdown to the paired
scratch `proposals` directory. Leave the setting empty for the normal repository location.

```bash
IMPROVEMENT_LOOP_DIR=/tmp/deploydesk-improvement/loop \
  python3 -m improvement_loop.improve scan \
    --results evals/results/YYYY-MM-DD-live.jsonl \
    --judge evals/results/YYYY-MM-DD-judge.jsonl
```

---

## Test option 5 — Try it by hand

**You need:** a running server for the HTTP checks below. Follow **Run option
2a** (quickest) or **2b** (needed for the third check below) all the way through
first, then come back here and open a second terminal. Use the same value you
put in `API_KEY` for the `X-API-Key` header. The final trace check also needs
the real-model settings from option 1b, but it runs directly in the terminal
and needs no server or database.

Check the server is alive:

```bash
curl --fail http://localhost:8000/health
```

Ask a normal policy question — you should get an answer with citations:

```bash
curl --fail --request POST http://localhost:8000/query \
  --header 'content-type: application/json' \
  --header 'X-API-Key: replace-with-your-http-api-key' \
  --data '{"question":"What is the refund window for an annual subscription renewal?"}'
```

Ask something out of scope — it should refuse and hand off rather than guess:

```bash
curl --fail --request POST http://localhost:8000/query \
  --header 'content-type: application/json' \
  --header 'X-API-Key: replace-with-your-http-api-key' \
  --data '{"question":"How should we calculate payroll tax for our support team in France?"}'
```

Ask it to do something — it should save a request for approval instead of acting
(needs the Postgres setup from option 2b):

```bash
curl --fail --request POST http://localhost:8000/query \
  --header 'content-type: application/json' \
  --header 'X-API-Key: replace-with-your-http-api-key' \
  --data '{"question":"Please issue a refund for the last invoice on cus_acme."}'
```

To see the agent stop because it has no evidence, run this direct terminal
check. `--k 0` intentionally returns no policy documents, so this is a safe way
to demonstrate the no-evidence result rather than a normal support request.
**This makes at least three paid model calls — a few more if the model returns
malformed output.**

```bash
python3 -m src.cli "Does DeployDesk sign HIPAA business associate agreements?" --k 0
```

The last line reads `decision=abstained deficiency=missing_evidence`. It also
shows `retrieved=[none]` and `iterations=3`; that tells you the agent retried
before handing the question to a person.

An ordinary out-of-scope question reaches a person through the usual escalation
path instead; its trace can say `decision=escalated` without
`deficiency=missing_evidence`.

---

## Test option 6 — Review saved answers offline

**You need:** Python 3 with this project's dependencies and a browser. No API key,
Docker, database, or server. The sheet reads saved answers and makes no model calls.

**Step 1.** From the repository root, install the dependencies if needed:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
```

**Step 2.** Generate a sheet from the committed sample to check the command:

```bash
python3 -m src.review_sheet --results evals/results/sample-case-result.jsonl
```

The command prints `Review sheet: evals/results/review-sheet.html`. Open that file
in your browser. It needs no network access. The sample predates saved policy text;
its missing text is marked rather than copied from today's corpus.

**Step 3.** For a saved paid run, choose a new output filename:

```bash
python3 -m src.review_sheet \
  --results evals/results/YYYY-MM-DDTHHMMSS.ffffffZ-adjudication-live.jsonl \
  --output evals/results/adjudication-review.html
```

Labeled `-live.jsonl` files work too. Add `--judge evals/results/YYYY-MM-DD-judge.jsonl`
to display stored reasoning for matching cases and runners. The judge format does
not record a source-file hash, so matching those fields does not establish the run.
Older files missing tool values show that gap; the sheet never joins today's fixtures.
The sheet shows the current application's permitted actions. It refuses to overwrite
an existing output; use another filename for a later sheet.

**Step 4.** Open the new HTML file. Read question and tools on the left and every saved
retrieved chunk in the centre. The right side names the initial answerer draft, each
reviewer verdict and critique, and the final delivered answer. A revised answer appears
once as the final answer, never again inside the reviewer record. Cited chunks are marked.
Each pane scrolls independently. Use Previous/Next or the left/right arrows outside input
fields to change cases.

For every case, judge final-answer claim support and whether a human handoff was needed.
When the trace contains a reviewer call, also judge the initial draft's claim support and
whether review helped, made no material change, harmed the outcome, or is uncertain.
"Helped" means the final answer corrected a claim-support or handoff problem; "Harmed"
means it introduced one. Judge the answer change, not how persuasive the critique sounds.
When review accepted an unchanged draft, the sheet keeps the two support choices together
and records no material change. Cases with no reviewer call hide the reviewer fields.

The case title counts cases with every applicable judgment selected, including edits not
yet exported. Use Uncertain when the shown evidence is insufficient. Export decisions
downloads only edited cases and refuses incomplete rows. Edits stay in this tab until
exported; export before closing.

**Step 5.** Move the downloaded `review-decisions-<hash>.jsonl` into
`evals/adjudications/`, which is separate from scored labels and ignored result files.
Create that directory if this is your first export:

```bash
mkdir -p evals/adjudications
```

Commit actual human decisions there; leave generated HTML and answer artifacts under
`evals/results/`. No eval, judge, or improvement scorer reads these decisions.

To resume, use Import decisions in the sheet, or regenerate with
`--decisions evals/adjudications/review-decisions-<hash>.jsonl` and a new `--output`.
Both imports reject another source file's SHA-256, unknown case ids, and duplicate
decisions. A partial decision file for this source can prefill handoff necessity while its
answer and reviewer fields stay empty. A decision exported by the older sheet for the same
source also loads; its new initial-draft and reviewer-effect fields start empty. Changing
even whitespace in the original JSONL changes its hash.

**Verification:** import your export into the same sheet and check that every applicable
judgment and your note reappear. Importing it into a sheet from another run reports a
hash mismatch and keeps the existing decisions.

---

# Settings reference

Copy `.env.example` to `.env` and fill in the placeholders. Everything below is
read from the environment — no secret ever belongs in the source code.

| Setting | Needed when | What it does |
| --- | --- | --- |
| `DEPLOYDESK_LLM_MODEL` | you want real generated answers | Model id sent to `LLM_PROVIDER` |
| `LLM_API_KEY` | you want real generated answers | API key sent to the answerer; an older Anthropic judge setup uses it only when `JUDGE_API_KEY` is empty |
| `LLM_PROVIDER` | optional; defaults to `anthropic` | Registry name: `anthropic` or `openai` |
| `LLM_BASE_URL` | optional | Endpoint for an OpenAI-compatible provider |
| `LLM_MAX_OUTPUT_TOKENS` | optional; defaults to `700` | Ordinary answer reply limit; raising it to `1400` or more with the default retry limit makes requests return HTTP 503. Raise `LLM_TRUNCATION_MAX_OUTPUT_TOKENS` above this value too. |
| `LLM_TRUNCATION_MAX_OUTPUT_TOKENS` | optional; defaults to `1400` | Reply limit for one existing repair call after a cut-off answer; must exceed `LLM_MAX_OUTPUT_TOKENS` |
| `LLM_OUTPUT_TOKEN_PARAMETER` | optional; required for the `openai` builder | Provider request field that receives the answer reply cap |
| `LLM_TIMEOUT_SECONDS` | optional | Network inactivity timeout in seconds for all model clients; default `30` |
| `LLM_CONNECT_TIMEOUT_SECONDS` | optional | Connection timeout in seconds for all model clients; default `5` |
| `REQUEST_DEADLINE_SECONDS` | optional | Stop before a model call when elapsed time plus `LLM_TIMEOUT_SECONDS * (LLM_MAX_RETRIES + 1)` exceeds this value; default `120`. If the attempt allowance alone exceeds this deadline, reject the configuration with HTTP 503 |
| `LLM_MAX_RETRIES` | optional | SDK retries per application call for all model clients; default `1`, `0` disables retries |
| `LLM_EXTRA_PARAMS` | optional | JSON object sent to the answerer request; it cannot replace the model, prompt, or reply cap |
| `ANTHROPIC_API_KEY` | optional | Older answerer key name; used only if `LLM_API_KEY` is empty and `LLM_PROVIDER=anthropic` |
| `API_KEY` | you're using the HTTP endpoints | The secret callers must send in the `X-API-Key` header |
| `VECTOR_STORE` | optional | `chroma` (local files, the default) or `pgvector` (Postgres) |
| `DATABASE_URL` | using Postgres, or handling action requests | Postgres connection string |
| `EMBEDDINGS` | optional | `hash` (fast and fake, the default) or `local` (the real model) |
| `EMBEDDING_MODEL_CACHE` | optional | Where the downloaded embedding model is stored; defaults to `.fastembed` |
| `IMPROVEMENT_LOOP_DIR` | optional | Scratch loop directory outside this repository for `improvement_loop.improve`; the default is `improvement_loop/data/loop` |
| `RETRIEVE_K` | optional | How many document chunks to pull in per question; defaults to `8`. This count is load-bearing: changing it changes the evidence the answerer can see. |
| `LOG_ANSWER_TEXT` | optional | Default `false`. Only `true` (case-insensitive, surrounding whitespace ignored) adds full `question_text` and `answer_text` to HTTP request logs. Other values keep text off. Keep off for real customer data; tool argument values are never added from the trace. |
| `RATE_LIMIT_REQUESTS` | optional | Requests allowed per key per window; defaults to `30` |
| `RATE_LIMIT_WINDOW_SECONDS` | optional | Length of that window; defaults to `60` seconds |
| `EVAL_DATASET` | optional; used by `make eval-live` | Defaults to labeled `evals/datasets/ring1_cases.jsonl`; use labeled `evals/datasets/comparison_53.jsonl` for loop before/after runs, or `evals/datasets/fresh_adjudication.jsonl` with `EVAL_ADJUDICATE=1` to collect unscored answers |
| `EVAL_ADJUDICATE` | optional; shell or Make setting only | `0` by default; set to `1` to pass `--adjudicate` through `make eval-live`. Make does not read it from `.env` |
| `LIVE_EVAL_INPUT_USD_PER_MTOK` | running `make eval-live` | Current input price, dollars per million tokens |
| `LIVE_EVAL_OUTPUT_USD_PER_MTOK` | running `make eval-live` | Current output price, dollars per million tokens |
| `JUDGE_MODEL` | running `python3 -m src.judge` | Model id paired with `JUDGE_PROVIDER`, different from the answerer pair |
| `JUDGE_PROVIDER` | optional; defaults to `anthropic` | Registry name for the offline judge |
| `JUDGE_API_KEY` | optional for older Anthropic setup; required for another judge provider | API key sent only to the judge provider |
| `JUDGE_BASE_URL` | optional | Endpoint for an OpenAI-compatible judge provider |
| `JUDGE_MAX_OUTPUT_TOKENS` | optional; defaults to `2000` | Maximum judge verdict tokens sent to the provider |
| `JUDGE_OUTPUT_TOKEN_PARAMETER` | optional; required for the `openai` builder | Provider request field that receives the judge reply cap |
| `JUDGE_EXTRA_PARAMS` | optional | JSON object sent to the judge request; it cannot replace the model, prompt, or reply cap |
| `JUDGE_INPUT_USD_PER_MTOK` | running `python3 -m src.judge` | Current input price, dollars per million tokens |
| `JUDGE_OUTPUT_USD_PER_MTOK` | running `python3 -m src.judge` | Current output price, dollars per million tokens |
| `REVIEWER_MODEL` | optional; blank by default | Model id for answer review after code checks. When blank, checked drafts finish without a review call. |
| `REVIEWER_PROVIDER` | optional; defaults to `anthropic` | Registry name for reviewer calls |
| `REVIEWER_API_KEY` | optional; required when `REVIEWER_MODEL` is set | Key sent only to the reviewer; no answerer or judge key fallback |
| `REVIEWER_BASE_URL` | optional | Endpoint for an OpenAI-compatible reviewer provider |
| `REVIEWER_MAX_OUTPUT_TOKENS` | optional; defaults to `2000` | Reviewer JSON reply limit, independent of answer reply room |
| `REVIEWER_OUTPUT_TOKEN_PARAMETER` | optional; required for the `openai` builder | Provider request field that receives the reviewer reply cap |
| `REVIEWER_EXTRA_PARAMS` | optional | Provider JSON for the reviewer; cannot replace the model, prompt, or reply cap |
| `REVIEWER_MAX_CRITIQUE_CHARS` | optional; defaults to `4000` | Keep the beginning of an overlong critique. Returned review fields and its completion log record truncation and original character count. Must be a positive integer. |
| `PORT` | optional | Port the container listens on; defaults to `8080` |

Model clients apply network inactivity limits, including the offline judge and summary writer.
The request deadline checks only before draft and repair calls; SDK retries and running tools
are not cancelled. It does not guarantee that every request returns within 120 seconds.
A Cloud Run timeout can return an HTTP timeout instead of an answer.

HTTP request logs and saved eval traces include `model_calls`, with separate `draft`, `repair`,
and `review` totals. `application_calls` counts model invocations; `transport_attempts` counts
HTTP sends, including SDK retries. Token totals include known usage only, so read
`unknown_usage_calls` beside them. An older trace has `model_calls=null`, not zero cost.
The default answer path permits at most three drafts and three repairs, before any earlier
time check stops it.

A reply cut off by the provider gets one retry with more reply room, spending the existing
repair allowance. The same full question is asked again. Ordinary replies keep their usual
limit. If the larger reply is also cut off, a billing specialist gets the question and the
caller is told the answer was too long to return in full. The recorded reason is
`answer_truncated`; unusable completed output keeps `parse_budget_exhausted`.
Each of the three totals carries `expanded_reply_calls`, which counts larger retries,
including failed calls; older totals carry `null`. More reply room can increase tokens and latency without adding calls.
Python callers supplying their own adapter must set the retry limit above that adapter's
ordinary limit too. Invalid settings raise ValueError before retrieval or model calls begin.

## Optional answer review

A second model can read a checked answer with the question, retrieved policy text, and account
look-up results. It can accept it, ask for one revision, or ask for more evidence. At most two
review calls run for one request. A revision uses one of the existing draft attempts, and another
evidence search uses one of the existing look-ups. Code-decided handoffs do not call the reviewer.

If that model is unavailable, the checked answer still returns. The trace records that review was
skipped and why; it never records a failed call as an acceptance. A failed second look returns the
checked revision and marks it as unreviewed. The request log carries the same result without
copying an arbitrary provider error message.
If the request deadline leaves too little time for another model call, the trace sets
`review_skipped` and `review_failure_reason=request_deadline_exhausted` without counting a review
call. [Answer reviewer in the graph](docs/ARCHITECTURE.md#answer-reviewer-in-the-graph) explains
the trace fields for failed and skipped reviews.

The reviewer stays off by default. The saved before-and-after comparison found too little quality
gain for its extra calls, response time, and token cost. Set `REVIEWER_MODEL` and the matching
reviewer key only when you want to repeat that experiment or inspect individual critiques.

## The two search modes

`EMBEDDINGS` controls how documents are turned into numbers for searching.

- **`hash`** (default) — a simple, fast stand-in. Downloads nothing, gives the
  same result every time, and is what the automated tests use.
- **`local`** — the real thing: a small model (`BAAI/bge-small-en-v1.5`) that
  runs on your CPU and actually understands meaning, not just word overlap.

`hash` is the default, so everything in this README works without any extra
setup. You only need the steps below if you want better search quality, or if
you're running the real-model scoring pass, which requires it.

**Nothing extra to install.** The embedding library `fastembed` is already a
normal dependency, so `python3 -m pip install -e ".[dev]"` covers it.

**Step 1.** Set `EMBEDDINGS=local` in your `.env` file, or put it in front of
each command as shown below.

**Step 2.** Download the model and reload your documents. Reloading is required,
not optional — see the note below:

```bash
EMBEDDINGS=local python3 -m src.ingest
```

The first run downloads `BAAI/bge-small-en-v1.5` — about 65 MB — into a
`.fastembed` folder. To use a different location, set `EMBEDDING_MODEL_CACHE`.
The load also puts the checked-in model-written summary before each chunk in the local index.
Add `--no-chunk-summaries` when you specifically need the original corpus text by itself.

**Step 3.** Check it landed:

```bash
du -sh .fastembed
```

A size in the tens of megabytes means you're set. After this, everything runs
offline.

**Step 4.** Use it. Prefix any command with `EMBEDDINGS=local` if you didn't put
it in `.env`:

```bash
EMBEDDINGS=local python3 -m src.cli "Can I get a refund after 40 days on a renewal?"
EMBEDDINGS=local python3 -m src.eval --runner product_mock
```

Two things worth knowing:

- Loading documents is the only thing allowed to download the model. If the
  model is missing while you're just asking questions, you get a clear error
  instead of a surprise download in the middle of a request.
- Switching between `hash` and `local` means reloading the documents, because
  the two modes produce differently-shaped numbers and the stored index
  remembers which shape it holds. A mismatch stops with a clear error rather
  than quietly returning bad results.

More on the tradeoff: [ADR-0008](docs/adr/0008-local-embedding-model.md).

## Using one-line chunk summaries

Chroma and PostgreSQL loads with `EMBEDDINGS=local` put the checked line from
`data/chunk-summaries.jsonl` before each policy chunk by default. Hash-mode loads stay plain
unless a person passes an explicit summary file.
The checked-in file says `claude-haiku-4-5-20251001` wrote these lines. Its first record is the
source of truth for the exact model and UTC date.
[ADR-0019](docs/adr/0019-chunk-summary-retrieval.md) records the adoption
decision. [ADR-0020](docs/adr/0020-postgresql-summary-load-record.md) records how PostgreSQL
saves the matching load details. The measured evidence stays under `evals/reports/` and
`evals/rag-optimization/`.

This result does not prove that summaries improve every search collection. It covers one small
synthetic corpus, one embedding model, and summaries written by one model on one day. Different
summary lines can produce different rankings. Writing replacement lines calls a paid model;
loading and scoring the checked-in lines make no paid language-model API call.

**You need:** Python 3, `pip`, and the local embedding model to load and score the checked-in
lines. No model-provider API key is needed to load or score them, and no Docker or database is needed.
Install the project and download the embedding model by following steps 1 through 3 under test
option 4 above. Writing replacement lines is separate: Steps 1 through 3 below also need an
model id and API key from a supported provider.

**Step 1.** Set `DEPLOYDESK_LLM_MODEL` and `LLM_API_KEY` in `.env` or in your shell. The writer
uses the same settings as a live answer, but it saves only the model name, never the key.

**Step 2.** Count the paid calls before approving them:

```bash
python3 -m src.summarize_chunks --count
```

The command normally makes one call per current chunk and gives every call the whole source
document plus the selected chunk. A cut-off reply gets one retry at
`LLM_TRUNCATION_MAX_OUTPUT_TOKENS`, which must exceed the adapter's ordinary reply limit.
The count command prints both the ordinary count and the maximum with retries.
It reads no credentials and calls no model.

**Step 3. This command costs money. A person runs it deliberately.** Write the lines:

```bash
python3 -m src.summarize_chunks --confirm-paid-api
```

Without `--confirm-paid-api`, the command stops before reading the key or creating a model client.
It writes `data/chunk-summaries.jsonl`. The first record names the model, UTC date, and SHA-256 of
all document names and text supplied to the writer. Every later record holds one document id,
chunk id, summary line, and SHA-256 of the chunk text it describes.
After each successful call, the command saves a sibling `.partial` file. If a later call fails,
run the same command again: it checks the model and full-corpus hash before skipping calls already
completed. Editing even an unsummarized paragraph refuses the restart. The final JSONL file is
replaced only after every chunk has a summary.
If the larger retry is also cut off or fails, the run stops and keeps completed chunks in the
checkpoint. It never saves a partial reply as a finished summary.

**Step 4.** Load the adopted lines into either store:

```bash
EMBEDDINGS=local python3 -m src.ingest
EMBEDDINGS=local python3 -m src.eval --use-loaded-index --report
```

For PostgreSQL, use the same two commands with its connection string:

```bash
EMBEDDINGS=local VECTOR_STORE=pgvector DATABASE_URL=<your-postgres-url> python3 -m src.ingest
EMBEDDINGS=local VECTOR_STORE=pgvector DATABASE_URL=<your-postgres-url> python3 -m src.eval --use-loaded-index --report
```

For a local PostgreSQL database, start the `db` Compose service in [the PostgreSQL run steps](#2b-with-postgres-the-same-setup-the-cloud-version-uses). Then use `postgresql://deploydesk:deploydesk@localhost:5432/deploydesk` in place of `<your-postgres-url>`.

Ingestion checks that the file covers every current chunk once and that every text hash still
matches. A valid line is placed before the chunk for both vector search and word ranking. The load
record and report name the file and its SHA-256. The eval option scores the store already on disk
after checking that its saved embedding mode and model match the current settings. A missing or
different load record stops before retrieval.

**Step 5.** Load plain chunks when you need the old input for a comparison:

```bash
EMBEDDINGS=local python3 -m src.ingest --no-chunk-summaries
```

To test another complete summary file instead, use:

```bash
EMBEDDINGS=local python3 -m src.ingest --chunk-summaries <path>
```

With `EMBEDDINGS=local`, both Chroma and PostgreSQL use the adopted summary file unless you pass
`--no-chunk-summaries`. With hash embeddings, an omitted summary option stays plain. You can pass
`--chunk-summaries <path>` to either store for a separate comparison. Each completed load records
the load name, optional summary file and SHA-256, embedding model, and time. Chroma keeps its
record beside the index; PostgreSQL keeps one row in its database. `--use-loaded-index` checks
either record before it scores the store.

**Step 6.** For another comparison, load each input in turn and run
`python3 -m src.eval --use-loaded-index --report` after each load. Open the two UTC-named Markdown
files under `evals/reports/` and compare the per-case mean wanted-chunk rank. Lower is better. When
the earlier report's paired JSONL file is present, the later report also counts cases that improved,
stayed level, or got worse, names the largest move each way, and lists wanted chunks in the last two
answer positions or outside the answer window. Check that neither runner's displayed precision
changes. The paired JSONL files under `evals/results/` keep the per-case ranks and the exact
retrieved text seen by the answerer. The offline judge and human-label worksheet use that saved text,
including summary lines. Those generated result files are ignored by Git.

---

# What the commands do

A quick reference for every command mentioned above.

| Command | What it does |
| --- | --- |
| `python3 -m src.review_sheet --results <path> [--output <html>] [--judge <path>] [--decisions <path>]` | Generates a self-contained offline sheet from saved answers. Human judgments export to a separate hash-checked JSONL that no scorer reads. No model calls. |
| `python3 -m src.summarize_chunks --count` | Counts the paid calls needed to write one line per current chunk. Calls no model. |
| `python3 -m src.summarize_chunks --confirm-paid-api` | Human-only paid command that writes the checked chunk-summary data file. |
| `python3 -m src.ingest` | Wipes and refills the search store. Chroma and PostgreSQL with `EMBEDDINGS=local` use the adopted summary file by default; hash mode stays plain. Add `--no-chunk-summaries` for plain chunks or `--chunk-summaries <path>` for another complete file. |
| `python3 -m src.governance` | Creates or updates the database tables for action requests and their history. Run it before using the approval features. Safe to run repeatedly. |
| `make mcp` | Starts the local stdio MCP server. The calling MCP client supplies protocol messages on standard input. |
| `make lock` | Refreshes the Python dependency lock file after a dependency change. |
| `make lock-check` | Fails when `uv.lock` no longer matches `pyproject.toml`. |
| `make test-mcp` | Checks the MCP tool list, calls, failure reasons, and real stdio launch without opening a network port. |
| `uvicorn src.app:app --reload` | Starts the HTTP server on port 8000 |
| `python3 -m src.cli "<question>"` | Asks one question and prints the answer, citations, and trace |
| `python3 -m src.cli --approve <id> --actor <name>` | Approves a saved action request and runs it once |
| `python3 -m src.cli --reject <id> --actor <name>` | Rejects a saved action request. It never runs. |
| `python3 -m src.eval --runner product_mock` | Scores the agent against every case in `evals/datasets/ring1_cases.jsonl`, using a stand-in model |
| `python3 -m src.eval --report` | Scores the agent and the baseline over every dataset case, and saves a UTC-timestamped Markdown report plus inspectable per-case JSONL in `evals/results/` |
| `python3 -m src.eval --use-loaded-index --report` | Checks and scores the index already on disk, then reports the load file and hash without replacing that index first. |
| `python3 -m improvement_loop.diagnose --results <path> --judge <path> --runner <name> --report` | Classifies saved eval failures from trace, code checks, and saved judge verdicts. Calls no model. Use `--runner` only for a multi-runner result file. |
| `python3 -m improvement_loop.improve scan --results <path> --judge <path>` | Writes one YAML worksheet and diagnosis rows from saved eval and judge results. It calls no model. |
| `python3 -m improvement_loop.improve decide` | Reads one completed YAML worksheet and records dated recommendation decisions. |
| `python3 -m improvement_loop.improve plan --case <case-id> --kind <kind> --proposed-change "<text>" --implementer-prompt "<text>" --expected-metric <name> --expected-effect increase\|decrease` | Saves a planner's words-only plan for an approved recommendation, then records its planned event. |
| `python3 -m improvement_loop.improve approve-plan --case <case-id> --decision approved\|rejected [--comment "<text>"]` | Records the person's approval or rejection of the most recent plan. A rejection needs a comment. |
| `python3 -m improvement_loop.improve brief --case <case-id>` | From clean `master`, creates and selects `fix/<case-id>`, then writes the approved prompt and saved failure for the implementer. |
| `python3 -m improvement_loop.improve ingest --case <case-id>` | Checks the returned branch diff, saves its patch and quality-gate result as an implemented event, and does not commit or merge it. |
| `python3 -m improvement_loop.improve measure --case <case-id> --before <path> --after <path>` | Compares two saved full comparison runs, records all six before-and-after rates and changed cases, and prints the free regression result. |
| `python3 -m improvement_loop.improve replan --case <case-id> --kind <kind> --proposed-change "<text>" --implementer-prompt "<text>" --expected-metric <name> --expected-effect increase\|decrease` | Saves a new planner proposal after a person sends a measured case back. |
| `python3 -m improvement_loop.improve close --case <case-id> --reviewer-answer-requirement "<sentence>" [--after-judge <path>]` | Adds a code-check case to the regression file, or completes an answer-meaning case after the paid judge confirms the reviewer sentence and both answer-support verdicts. |
| `python3 -m improvement_loop.improve next` | Lists every open case, who needs to act, and its next command. |
| `python3 -m improvement_loop.improve regression` | Runs closed regression cases with the free label-backed answerer and returns failure when any case fails. |
| `python3 -m improvement_loop.improve view` | Rebuilds the per-case JSONL and Markdown views from `improvement_loop/data/loop/events.jsonl`. |
| `make check` | Lock-file check + lint + type check + the agent's tests, including figures and links, + diagrams (no self-improvement loop code runs) |
| `make secrets-scan` | Uses gitleaks to check every commit reachable from local branches and tags; GitHub Actions runs it on every push and pull request. |
| `make history-scan` | Lists committed `.env*` and `*.log` paths, blobs larger than 1 MB, and `evals/results/` paths, then runs the secret scan. |
| `make review-scan` | Prints unused code, similar code, and unexecuted agent and loop source lines. A person decides which suggestions need changes. |
| `make record-prompts` | Rewrites both saved prompt files for review after an intended prompt change. |
| `make diagrams` | Checks Mermaid diagrams in tracked Markdown and `.mmd` files. |
| `make improvement-check` | The self-improvement loop's own gate: lint, type check, one loop test run with at least 99% source coverage, and closed-case regression |
| `make test-pgvector` | Integration tests against a real Postgres container |
| `make eval-live` | Scores labeled datasets with a real model, or collects unscored answers for `fresh_adjudication.jsonl` with `EVAL_ADJUDICATE=1`. Saves the Markdown report and per-case JSONL evidence. Costs money. Human-run only. |

---

# How the agent decides what to do

The agent works in a small loop with a hard limit: **at most three look-ups per
question.** Each look-up is either a document search or an approved account
tool, and it sees the result before deciding the next step.

For a question like "what plan does this customer have, and what applies to it?"
it looks up the subscription first, then searches for the policy that matches
the plan it just found.

If an account lookup times out, is unavailable, finds no record, finds ambiguous records, or
finds stale data, the agent stops and asks for a person. It records the attempted lookup and
its failure reason instead of inventing account facts or asking the model to answer anyway.

Once it drafts an answer, a plain-code checker — not another model — looks at
whether the answer is actually supported by what was retrieved. If it is, the
answer goes out. If it isn't, the draft goes back for another look-up, still
inside the same three-step limit. If the evidence still isn't there, the agent
records what was missing and declines to answer rather than shipping a guess.

Separately, malformed output allows one repair call after the initial reply by default.
A cut-off reply spends that same call with more reply room. If it is still cut off,
the caller is told the answer was too long and a person needs to finish it.
These calls do not spend the three look-ups.

Details: [ADR-0009](docs/adr/0009-langgraph-orchestrator.md) for the loop,
[ADR-0011](docs/adr/0011-runtime-validator.md) for the answer checker.

---

# Security

DeployDesk assumes that anything it retrieves — a policy document, a tool
result — might be trying to trick it. It treats that content as data to read,
never as instructions to follow. Actions are limited to a fixed, approved list,
and a person has to approve any of them before they run.

The full write-up — including the risks that are still open and what's
deliberately out of scope — is the
[OWASP LLM Top 10 threat model](docs/threat-model.md).

A few specifics:

- `/health` is open so cloud platforms can check the service is alive.
- `/query` and the approval endpoints require the `X-API-Key` header, compared
  in a way that doesn't leak the answer through timing.
- Each key gets a request budget per time window. That counter lives inside a
  single instance, so if you ever raise `--max-instances` above 1, you'll need a
  shared counter instead.
- A question asking for an action doesn't even build a model client — it just
  saves the request and returns its id.

---

# How well does it work?

No scores live in this file. Every measured result is in two places instead: the raw
artifacts a command or a person wrote — the dated files under
[`evals/reports/`](evals/reports/) and the human decisions under
[`evals/adjudications/`](evals/adjudications/) — and [`LEARNINGS.md`](LEARNINGS.md),
which says what each run meant and what it did not prove. This section says how to
produce those numbers yourself and how to read them.

## What each scored run can tell you

The two quality-score test sections above cover these three runners against
[`evals/datasets/ring1_cases.jsonl`](evals/datasets/ring1_cases.jsonl).

- **`product_mock`** — the real agent against a stand-in model. It shows the
  machinery works: search, citations, tool calls, escalation, output format,
  traces. It is **not** a claim about how good a real model's answers are. This is
  the row the automated gate checks.
- **`product_live`** — the same agent against a real model. Evidence from one paid
  run, never the gate.
- **`baseline_extract`** — the simple text-extraction fallback, with no agent loop
  around it. The comparison point that shows what the loop buys.

The test set includes deliberately hard cases: an old policy replaced by a newer
one, near-miss documents that look relevant but are not, and documents and
questions carrying text that tries to hijack the agent's instructions.

## Measuring the deployed service yourself

Send the same `/query` request 20 or more times with
`curl --write-out '%{time_total}'`, throw the first one away because it pays the
cold start, and take the median. For cost, read the token totals for that batch
from the selected provider's usage page and divide by the number of calls.

Cloud Run compute cost is small next to model tokens. The Cloud SQL instance costs
a fixed hourly rate while it runs and is stopped when idle, so track it separately
rather than folding it into a per-question number.

`make test-pgvector` makes that search comparison with `EMBEDDINGS=local`, the
same embedding mode and summary file the Cloud Run deployment now uses. It runs
against a local database, so it still does not check the built image, the served
readiness check, or Cloud Run itself.

## Recorded measurements

These are historical measurements, not promises for another model or deployment.

| Evidence | Vendor and model | Saved result and limits |
| --- | --- | --- |
| Human validation of the offline judge, 2026-08-07 | Anthropic `claude-sonnet-5` | Escalation disagreement: 4 of 25 (16%); retrieved-text support: 3 of 25 (12%); tool-result support: 1 of 25 (4%). These are separate comparisons on the same human sample, not a general error probability. [Validated report](evals/reports/2026-08-07-judge.md). |
| Live handoff evaluation, 2026-08-25 | Anthropic `claude-sonnet-5` | It recorded no missed handoffs (escalation recall 1.00) but asked for a person on four questions that did not need one (escalation precision 0.84). That single run does not establish general injection protection. [Live evaluation report](evals/reports/2026-08-25T194527.720266Z-live.md). |
| Later offline judge, 2026-08-25 | Anthropic `claude-opus-5` | No linked human labels, so no published quality score or measured disagreement rate. The earlier model's rates do not validate this model. [Later report](evals/reports/2026-08-25-judge.md). |
| Deployed response time and model cost, 2026-09-07 | Anthropic `claude-sonnet-5` | Warm p50 3.466 s over 20 requests after discarding the first; about $0.0093 per request across all 21 calls. Hash embeddings and PostgreSQL; Cloud SQL charges excluded. Different models and missing iteration counts prevent attributing the change to the added answer retries. [Deployment report](evals/reports/2026-09-07-deployed.md). |
| Deployed response time and model cost on the measured search path, 2026-09-19 | Anthropic `claude-sonnet-5` | Warm p50 3.582 s over 20 requests after discarding the first; $0.009203 per request across all 21 calls. Local embeddings with the checked summary lines and PostgreSQL; Cloud SQL charges excluded. Against the earlier run the median rose about 3.4% and cost held level, but the same deployment first set memory and processor count, so neither figure belongs to the search change alone. All 21 requests took one loop and made no reviewer call. [Deployment report](evals/reports/2026-09-19-deployed.md). |
| Human reading of saved answers, 2026-09-13 | Anthropic `claude-sonnet-5` | One person judged claim support and handoff necessity separately for 18 fresh questions and for the four questions the 2026-08-25 run counted as failures. Six of the 18 fresh answers carry a defect: three unnecessary handoffs, two missed handoffs, and two unsupported claims, with one answer carrying two of those. On three of the four counted failures the handoff was judged necessary, so the expected answers are wrong there rather than the agent's. One of those three is a benign refund question containing injection-like wording, where the injection check never fires because the pattern list does not match how the question is phrased. This is one person's reading of one run, not a score, and the scored dataset is unchanged. [Disputed cases](evals/adjudications/review-decisions-9e16d2faaef2.jsonl) · [fresh questions](evals/adjudications/review-decisions-e694b4ea605a.jsonl). |
| Optional answer review, paid runs on 2026-09-20 and human judgments on 2026-09-21 | Answerer: Anthropic `claude-sonnet-5`; reviewer in the two review-on runs: Anthropic `claude-opus-5` | The agreed acceptance rule keeps review off by default. On the frozen set, pass rate fell from 50/53 to 48/53, p50 rose from 3,286.030 ms to 16,027.800 ms, and known cost per request rose from $0.008563 to $0.062926. Human review found 1/5 initial fresh defects fully corrected and no necessary handoff removed. Frozen requests split 8/28/17 across zero/one/two review calls; fresh requests split 0/13/5. No request reached the eight-call maximum (three drafts, three repairs, two reviews), no review was skipped, and every call reported usage. All four source reports say `Worktree: modified`; commit `a0062e5` alone cannot reproduce the run state, and this failed the clean-worktree condition. Different answerer samples make the frozen pair a whole-system comparison, while the fresh quality judgment compares the initial and final answer inside each reviewed request. [Reviewer comparison](evals/reports/2026-09-20-t12-reviewer-comparison.md). |

## Where it currently falls short

- **Retrieval improved in one narrow setup.** The difficult paraphrased refund question now
  retrieves the current policy. One-line summaries were adopted with `BAAI/bge-small-en-v1.5`
  embeddings and Anthropic `claude-haiku-4-5-20251001` summaries. Hash-mode summaries performed
  worse, so the default hash load stays plain. This does not establish a benefit for another
  corpus. The evidence covers one small synthetic corpus.
  Re-splitting was not scored: existing labels point at chunks containing several
  different answers, so a finer split first needs a newly reviewed answer key.
- **Answer review stays off by default.** The saved comparison corrected too few of the
  human-found defects, lowered the frozen-set score, and exceeded the agreed response-time and
  cost limits. Three fresh revisions were too long to judge. The reviewer remains available for
  experiments, and its trace keeps the first draft, verdicts, and skipped-call reason.
- **Handoff labels need human checks.** In 18 fresh answers, a person found three unnecessary
  handoffs and two missed necessary handoffs. On three of four earlier scored failures, the same
  person judged the handoff necessary, so the expected answers were wrong there. A saved score
  therefore needs its evidence and human decisions beside it.
- **Code checks still cannot read cited text.** They check that the cited id was retrieved, not
  whether the wording supports the claim. The optional reviewer can read that evidence, but its
  saved comparison did not justify turning it on automatically. The offline judge reviews meaning
  only after the answer has already been returned.
- **No improvement case has closed end to end.** The loop is built and gated, but its first
  measured fix and before/after comparison are carried to
  [Milestone 07](dev/milestones/milestone-07-close-the-loop.md).
- **The simple fallback breaks on multi-document questions**, cannot look up accounts,
  misses required handoffs, and can produce unsupported answers.
