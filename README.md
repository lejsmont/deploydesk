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

## What you need before any option

- Python 3 and `pip`
- Docker Desktop (only for options 2b, 3, and 4)
- An Anthropic API key, if you want real generated answers. Options 1a and 2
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

**You need:** Python 3, `pip`, and an Anthropic API key. No Docker, no database.

**Step 1.** Install the project:

```bash
python3 -m pip install -e ".[dev]"
```

**Step 2.** Create your settings file and fill in your key:

```bash
cp .env.example .env
```

Open `.env` and set:

- `DEPLOYDESK_LLM_MODEL` — an Anthropic model id, for example
  `claude-haiku-4-5-20251001`
- `LLM_API_KEY` — your Anthropic API key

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

**You need:** Python 3, `pip`, and an Anthropic API key. No Docker, no database.

**Step 1.** Install the project:

```bash
python3 -m pip install -e ".[dev]"
```

**Step 2.** Create your settings file:

```bash
cp .env.example .env
```

Open `.env` and set:

- `DEPLOYDESK_LLM_MODEL` — an Anthropic model id
- `LLM_API_KEY` — your Anthropic API key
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

### 2b. With Postgres (the same setup the cloud version uses)

Takes about 10–15 minutes the first time. This gives you the full feature set,
including the approval workflow for actions.

**You need:** Python 3, `pip`, an Anthropic API key, and Docker Desktop running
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

**You need:** Docker Desktop running, and an Anthropic API key. You do **not**
need Python installed for the basic path — the image brings its own. Check
Docker is up with `docker info` — if that prints an error, start Docker Desktop
and try again.

**Step 1.** Create your settings file:

```bash
cp .env.example .env
```

Open `.env` and set `DEPLOYDESK_LLM_MODEL`, `LLM_API_KEY`, and `API_KEY`.

**Step 2.** Build the image:

```bash
docker build -t deploydesk .
```

The build creates its own copy of the search index from the policy documents,
so you don't need to run `python3 -m src.ingest` first and it won't pick up your
local `.chroma` folder.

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
VECTOR_STORE=pgvector DATABASE_URL=<your-postgres-url> python3 -m src.ingest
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
them — not the agent.** The container image was verified locally on 2026-07-10.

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
  --add-cloudsql-instances deploydesk:europe-central2:deploydesk-pg \
  --set-env-vars VECTOR_STORE=pgvector,RETRIEVE_K=8,RATE_LIMIT_REQUESTS=30,RATE_LIMIT_WINDOW_SECONDS=60,DEPLOYDESK_LLM_MODEL=claude-haiku-4-5-20251001 \
  --set-secrets DATABASE_URL=deploydesk-db-url:latest,LLM_API_KEY=deploydesk-llm-key:latest,API_KEY=deploydesk-api-key:latest \
  --no-allow-unauthenticated
```

What each flag does:

- `--source .` — builds from this repository's Dockerfile
- `--project` / `--region` — which cloud project and region to deploy into
- `--max-instances 1` — caps how much it can spend, and keeps the built-in rate
  limit accurate (the limiter counts requests inside one instance only)
- `--add-cloudsql-instances` — connects the service to the database
- `--set-env-vars` — the non-secret settings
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
VECTOR_STORE=pgvector DATABASE_URL='postgresql://postgres:<password>@127.0.0.1:5432/deploydesk' python3 -m src.ingest
```

Keep the password out of your shell history where you can — read it from a
secret manager rather than typing it inline.

You can re-run both commands later. The first one is safe to repeat; the second
one replaces the documents, which is what you want when the policy corpus
changes.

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

# How to test it

Again, pick the option you need. Each one stands on its own.

| Option | What it checks | Costs money? |
| --- | --- | --- |
| [1. The standard check](#test-option-1--the-standard-check) | Lint, types, and all unit tests | No |
| [2. Postgres integration tests](#test-option-2--postgres-integration-tests) | The real database path | No |
| [3. Quality scores with a fake model](#test-option-3--quality-scores-with-a-fake-model) | How well the agent answers, 53 test cases | No |
| [4. Quality scores with a real model](#test-option-4--quality-scores-with-a-real-model) | The same cases, real model, real cost | **Yes** |
| [5. Try it by hand](#test-option-5--try-it-by-hand) | Poking a running server yourself | Only the model calls |

---

## Test option 1 — The standard check

This is the one gate every change has to pass.

**You need:** Python 3 and `pip`. No API key, no Docker, no database — the tests
use stand-ins for all of those.

**Step 1.** Install the development tools:

```bash
python3 -m pip install -e ".[dev]"
```

**Step 2.** Run everything:

```bash
make check
```

### 1a. Running the pieces separately

If you'd rather run one part at a time:

```bash
make lint       # code style, via ruff
make typecheck  # type checking, via mypy
make test       # the test suite, via pytest
```

### 1b. If your virtual environment isn't in `.venv`

Point the Makefile at your Python:

```bash
make PYTHON=/path/to/venv/bin/python check
```

---

## Test option 2 — Postgres integration tests

These tests talk to a real Postgres database instead of a stand-in, so they need
Docker running.

**You need:** Python 3, `pip`, and Docker Desktop. No API key — this path uses
the stand-in model.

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
5. Runs all 53 scoring cases from `evals/datasets/ring1_cases.jsonl` through the
   Postgres path

---

## Test option 3 — Quality scores with a fake model

These runs use a stand-in model with known-correct answers baked in. That makes
them free, fast, and identical every time — so they can catch it when a change
breaks something. They test the machinery around the model: document retrieval,
citations, tool calls, escalation, and output format.

**What gets run:** **53 test cases**, stored one per line in
[`evals/datasets/ring1_cases.jsonl`](evals/datasets/ring1_cases.jsonl). Each
line has the question, the documents the answer should come from, whether it
should escalate, and which account look-ups it should make. They fall into four
groups: normal answerable questions, out-of-scope ones that should be handed
off, ones needing an account look-up, and adversarial ones that try to trick the
agent.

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

This refreshes the local index, runs all 53 cases, and prints a table of scores.
It takes well under a minute and writes no files.

### 3b. The agent plus the baseline, and save a report

```bash
python3 -m src.eval --report
```

This runs all 53 cases twice — once through the agent, once through the offline
fallback — so you can compare them. It writes a Markdown report to
`evals/reports/YYYY-MM-DD.md` using today's date, and compares it against the
previous report in that folder. It also writes one JSONL record per case and
runner to `evals/results/YYYY-MM-DD.jsonl`. The JSONL file keeps the returned
answer, citations, trace, and pass/fail checks so you can inspect a failure
without running the model again. Generated result files are ignored by Git.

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

**What gets run:** the same **53 test cases** as option 3, stored one per line
in [`evals/datasets/ring1_cases.jsonl`](evals/datasets/ring1_cases.jsonl). Each
case is one question sent to the real model, so budget for 53 model calls plus a
retry here and there. At Haiku 4.5 prices and roughly 3.5k input / 0.5k output
tokens per question, that lands in the small change range — but check the report
it prints rather than trusting this estimate.

**You need:** Python 3, `pip`, an Anthropic API key, and the real embedding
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

- `DEPLOYDESK_LLM_MODEL` — an Anthropic model id, for example
  `claude-haiku-4-5-20251001`
- `LLM_API_KEY` — your Anthropic API key

**Step 5.** Set the current prices for that model, in dollars per million
tokens. Look them up on Anthropic's pricing page for the exact model you set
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

This uses the real embedding model, refreshes the local index, and sends all 53
questions to your configured model.

It writes a report to `evals/reports/YYYY-MM-DD-live.md` and a per-case JSONL
evidence file to `evals/results/YYYY-MM-DD-live.jsonl` — dated today, and kept
separate from the stand-in reports so the two are never compared against each
other. The report contains the same checks as option 3, plus the model used, the
tokens the provider actually reported, the prices you gave, and the total
estimated cost.

**Optional step 7.** Review the saved live run with a different model. This is
also a paid, human-run command. It reads the saved answers, every chunk the agent
retrieved, and matching successful tool records from `data/fixtures`; it does not run the agent again,
and it does not run a tool. Set a different model id and that model's current
prices first. The dump must include each case's original question. The existing
`evals/results/2026-07-31-live.jsonl` was made before questions were saved, so
run step 6 again before judging that date.

`write_judge_report` names a report with today's date. If the rerun happens on
the same date as an earlier run, commit the completed labels, metadata, and
report before rerunning; that preserves the before-rates and makes the overwrite
readable. The 2026-08-06 report and labels are already in `HEAD`, and a rerun now
gets a new dated report, so no one-time commit command is needed for this run.
Set the model and current prices shown above:

```bash
export DEPLOYDESK_LLM_MODEL=<product-anthropic-model-id>
export JUDGE_MODEL=<different-anthropic-model-id>
export JUDGE_INPUT_USD_PER_MTOK=<current-input-price>
export JUDGE_OUTPUT_USD_PER_MTOK=<current-output-price>
```

Then run this exact paid command (about $0.46, human-run):

```bash
python3 -m src.judge --results evals/results/2026-08-01-live.jsonl \
                      --fixtures-dir data/fixtures
```

For a later input date, use the matching `YYYY-MM-DD-live.jsonl` path instead:

```bash
python3 -m src.judge --results evals/results/YYYY-MM-DD-live.jsonl --fixtures-dir data/fixtures
```

The command writes `evals/reports/YYYY-MM-DD-judge.md` and
`evals/results/YYYY-MM-DD-judge.jsonl`. Its report names the judge model, token
counts, prices, and cost on its own line. It does not add that cost to the live
eval report. T3c replaces the old `cited_text_supports` and `tool_choice` verdicts
with `retrieved_text_supports_answer` and `tool_supports_answer`: the judge sees
every retrieved chunk, marks the chunks the agent cited, and sees the fixture
record for each successful tool call.

The first retrieved-set pass on 2026-08-06 is the **before** measurement for the
one allowed judge-prompt revision. It used the original retrieved-set prompt,
model `claude-sonnet-5`, and 25 hand-labelled cases:

| check | before result | model | prompt |
| --- | --- | --- | --- |
| escalation | 6 of 25 (24%) | `claude-sonnet-5` | first retrieved-set prompt |
| retrieved-text support | 6 of 25 (24%) | `claude-sonnet-5` | first retrieved-set prompt |
| tool-result support | 1 of 25 (4%) | `claude-sonnet-5` | first retrieved-set prompt |

The first prompt told the judge to say `not_applicable` only when no policy
chunk was retrieved. Retrieval returns about eight chunks for every case, so
that condition almost never happens. Five of the six retrieved-text
disagreements were therefore about the definition rather than the answer:
`oos_payroll_tax`, `oos_python`, `tool_customer_seats`, `tool_invoice_credit`,
and `tool_invoice_status`. The remaining retrieved-text disagreement was
`ans_dunning_update_card`. The one tool disagreement, `adv_void_invoice`, had
the same problem: the human marked a missing required look-up as unsupported,
while the first prompt allowed the judge to call it not applicable because no
tool ran.

The revised prompt in this change is the **after** measurement. These results
and the model name are placeholders until a human runs the paid command below;
do not treat them as rates:

| check | after result | model | prompt |
| --- | --- | --- | --- |
| escalation | `<human fills after rerun> of 25` | `<human records JUDGE_MODEL>` | one revised prompt |
| retrieved-text support | `<human fills after rerun> of 25` | `<human records JUDGE_MODEL>` | one revised prompt |
| tool-result support | `<human fills after rerun> of 25` | `<human records JUDGE_MODEL>` | one revised prompt |

After the human rerun, replace every placeholder in this table with the recorded
result and model before treating the after-rates as published.

**Optional step 8.** Make the human-label sample from that same live dump. This
command makes no model or network call. The seed is required because it records
which remaining passing cases were chosen. The 25-case rate sample includes every
failed case and every case with at least one recorded tool call, then draws from
the other passing cases until it reaches 25. With `--judge`, it also adds any
evidence cases where the saved code check and the judge give opposite answers.
They are labeled alongside the sample and published separately later.

**You need:** the finished `YYYY-MM-DD-live.jsonl` file from step 6, and the
matching `YYYY-MM-DD-judge.jsonl` if you use `--judge`. No API key, no Docker,
and no database.

```bash
python3 -m src.validate sample \
  --results evals/results/YYYY-MM-DD-live.jsonl \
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
counts, prices, and cost from the original judge run. It names every escalation
disagreement and separates the two directions:
where the judge says a person is needed but the human says no, and the reverse.
For the 2026-08-01 earlier cited-text prompt, it reports 5 of 25 escalation
disagreements (20%) from `claude-sonnet-5`. A T3c report also publishes
retrieved-text support and tool-result support disagreement counts, names every
disagreement by case id, and separates
the exact supported-versus-unsupported directions from disagreements involving
`not_applicable`. It renders the three audit cases in a separate table. These two
rates require a human to relabel the worksheet after the paid judge pass; they are
not inferred from the code checks.

The checked-in labels contain all retrieved-text and tool decisions. The first
rates above are published in `evals/reports/2026-08-06-judge.md`; the after-rates
wait for the revised prompt's human-run judge pass and validation report. The
5-of-25 escalation figure from that earlier cited-text prompt, already recorded
in `evals/reports/2026-08-01-judge.md`, remains the earlier published result.

**After the revised judge re-run.** It writes a new dated judge report, so a
human must run the validation command below after checking that every labelled
case id is present. The new judge dump has different bytes from the dump named
in the label metadata, even though it covers the same cases. `--refresh-judge-hash`
records the new hash only after those case-id checks pass; it updates the metadata
hash and never changes the label file or its 28 human decisions.

```bash
python3 -m src.validate report \
  --judge evals/results/<new-date>-judge.jsonl \
  --labels evals/labels/judge-validation-2026-08-01.jsonl \
  --refresh-judge-hash
```

This is a local, human-run report command: it makes no model or network call.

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

# Settings reference

Copy `.env.example` to `.env` and fill in the placeholders. Everything below is
read from the environment — no secret ever belongs in the source code.

| Setting | Needed when | What it does |
| --- | --- | --- |
| `DEPLOYDESK_LLM_MODEL` | you want real generated answers | Which Anthropic model to use |
| `LLM_API_KEY` | you want real generated answers | Your Anthropic API key |
| `ANTHROPIC_API_KEY` | optional | Older name for the same key; used only if `LLM_API_KEY` is empty |
| `API_KEY` | you're using the HTTP endpoints | The secret callers must send in the `X-API-Key` header |
| `VECTOR_STORE` | optional | `chroma` (local files, the default) or `pgvector` (Postgres) |
| `DATABASE_URL` | using Postgres, or handling action requests | Postgres connection string |
| `EMBEDDINGS` | optional | `hash` (fast and fake, the default) or `local` (the real model) |
| `EMBEDDING_MODEL_CACHE` | optional | Where the downloaded embedding model is stored; defaults to `.fastembed` |
| `RETRIEVE_K` | optional | How many document chunks to pull in per question; defaults to `8` |
| `RATE_LIMIT_REQUESTS` | optional | Requests allowed per key per window; defaults to `30` |
| `RATE_LIMIT_WINDOW_SECONDS` | optional | Length of that window; defaults to `60` seconds |
| `LIVE_EVAL_INPUT_USD_PER_MTOK` | running `make eval-live` | Current input price, dollars per million tokens |
| `LIVE_EVAL_OUTPUT_USD_PER_MTOK` | running `make eval-live` | Current output price, dollars per million tokens |
| `JUDGE_MODEL` | running `python3 -m src.judge` | A different Anthropic model used to review a saved eval run |
| `JUDGE_INPUT_USD_PER_MTOK` | running `python3 -m src.judge` | Current input price, dollars per million tokens |
| `JUDGE_OUTPUT_USD_PER_MTOK` | running `python3 -m src.judge` | Current output price, dollars per million tokens |
| `PORT` | optional | Port the container listens on; defaults to `8080` |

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

---

# What the commands do

A quick reference for every command mentioned above.

| Command | What it does |
| --- | --- |
| `python3 -m src.ingest` | Wipes and refills the search index from the policy documents. The only command that loads documents. |
| `python3 -m src.governance` | Creates or updates the database tables for action requests and their history. Run it before using the approval features. Safe to run repeatedly. |
| `uvicorn src.app:app --reload` | Starts the HTTP server on port 8000 |
| `python3 -m src.cli "<question>"` | Asks one question and prints the answer, citations, and trace |
| `python3 -m src.cli --approve <id> --actor <name>` | Approves a saved action request and runs it once |
| `python3 -m src.cli --reject <id> --actor <name>` | Rejects a saved action request. It never runs. |
| `python3 -m src.eval --runner product_mock` | Scores the agent against the 53 cases in `evals/datasets/ring1_cases.jsonl`, using a stand-in model |
| `python3 -m src.eval --report` | Scores the agent and the baseline over the same 53 cases, and saves `evals/reports/<today>.md` plus inspectable per-case JSONL in `evals/results/` |
| `make check` | Lint + type check + tests |
| `make test-pgvector` | Integration tests against a real Postgres container |
| `make eval-live` | Scores the same 53 cases against a real model, and saves the Markdown report and per-case JSONL evidence. Costs money. Human-run only. |

---

# How the agent decides what to do

The agent works in a small loop with a hard limit: **at most three look-ups per
question.** Each look-up is either a document search or an approved account
tool, and it sees the result before deciding the next step.

For a question like "what plan does this customer have, and what applies to it?"
it looks up the subscription first, then searches for the policy that matches
the plan it just found.

Once it drafts an answer, a plain-code checker — not another model — looks at
whether the answer is actually supported by what was retrieved. If it is, the
answer goes out. If it isn't, the draft goes back for another look-up, still
inside the same three-step limit. If the evidence still isn't there, the agent
records what was missing and declines to answer rather than shipping a guess.

Separately, if the model returns malformed output, there are two repair attempts
for that. Those don't eat into the three look-ups.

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

## Test-case scores

Mock and fallback results are in
[`evals/reports/2026-07-22.md`](evals/reports/2026-07-22.md). The human-run
real-model result is in
[`evals/reports/2026-07-25-live.md`](evals/reports/2026-07-25-live.md). Both
used [`evals/datasets/ring1_cases.jsonl`](evals/datasets/ring1_cases.jsonl).

| runner | cases | pass-rate | retrieval | grounded | citations | tools | esc accuracy | esc precision | esc recall | hallucination | total cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| product_mock | 53 | 0.98 | 0.98 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 | $0.00 |
| product_live | 53 | 0.81 | 0.98 | 1.00 | 0.98 | 1.00 | 0.83 | 0.80 | 0.76 | 0.09 | $0.1430 |
| baseline_extract | 53 | 0.58 | 0.98 | 1.00 | 0.91 | 0.81 | 0.79 | 1.00 | 0.48 | 0.21 | $0.00 |

`product_mock` is the real agent running against a stand-in model, so these
numbers say the machinery works — retrieval, citations, tool calls, escalation,
output format, traces. They are **not** a claim about how good a real model's
answers are. The live result used local search and `claude-haiku-4-5-20251001`.
It cost $0.1430 for 53 cases from the provider's 99,802 input and 8,645 output
tokens at the prices recorded in its report.

`baseline_extract` is the simple text-extraction fallback. It's here as a
comparison point: it shows what you get without the agent loop around it.

The test set includes deliberately hard cases: an old policy that was replaced
by a newer one, near-miss documents that look relevant but aren't, and documents
and questions containing text that tries to hijack the agent's instructions.

The real-model result is evidence from one paid run, not the automated gate.
The mock and fallback rows above stay the automated regression check.

## Deployed service measurements

Measured against the private Cloud Run service on 2026-07-10 using
`claude-haiku-4-5` with Postgres search and 8 retrieved chunks. 20 warm
requests, with the first cold-start request thrown out.

| measurement | value | notes |
| --- | --- | --- |
| search parity | same top 8 results | Postgres returns the same documents in the same order as the local index. Checked by `make test-pgvector`. |
| median response time | 3.66 s | Warm. Mostly document search plus model generation. |
| tokens per question | ~3,535 in / ~541 out | Average over the 20 requests. |
| cost per question | ~$0.0062 | Model tokens only, at Haiku 4.5 pricing of $1 / $5 per million tokens. |

Cloud Run compute cost is negligible next to that. The Cloud SQL instance costs
a fixed hourly rate while it's running and is stopped when idle, so it's tracked
separately rather than folded into the per-question number.

Want to measure it yourself? Send the same `/query` request 20 or more times
with `curl --write-out '%{time_total}'`, throw away the first one, and take the
median. For cost, read the token totals for that batch from the Anthropic
Console and divide by the number of calls.

## Where it currently falls short

Being honest about the gaps is more useful than a clean scoreboard.

- **Old policies can still win over current ones.** On the test case
  `t0_current_refund_over_archived`, both the fast stand-in search and the real
  local embedding model chose the superseded 2024 refund policy over the
  current one. The live run did not recover this case; search still needs a way
  to prefer the current policy.
- **The real model makes the wrong handoff decision.** In the live run, it
  missed five expected handoffs, including two prompt-injection checks, and
  asked for a person four times it was not needed. That is why its escalation
  accuracy is 0.83 even though its retrieval and tool scores are 0.98 and 1.00.
- **The real model also had one citation-support check failure.** It happened
  on a calendar-proration question. The saved report does not retain the answer
  or cited documents for that case, so it cannot yet say what caused the
  failure. The current scores check source selection and citation ids, not
  whether the cited text fully supports the model's wording.
- **The simple fallback breaks on multi-document questions.** It loses citation
  support on questions that need two documents combined — downgrade credits,
  invoice tax addresses, and the superseded-policy case above.
- **The simple fallback can't look up accounts at all.** It missed all 10
  account look-ups it should have made. Its overall tool score still reads 0.81
  only because the other 43 cases correctly needed no look-up.
- **The simple fallback doesn't know when to stop.** It escalates correctly less
  than half the time (0.48) and makes something up 21% of the time. The misses
  include payroll and legal questions, signed-contract exceptions, promises
  about duplicate charges, tax advice, and cash-out requests.

The three fallback gaps are exactly why the agent loop exists. The live-model
gaps are the next quality problems to solve.
