# DeployDesk

DeployDesk is a support-ops agent for a fictional B2B SaaS billing and
subscription desk. It helps support teams answer policy questions with cited
evidence and permitted account facts. Write requests create a pending proposal
for human approval, while unsupported questions escalate; neither path takes
action or guesses.

Ring 2 runs that bounded support loop over a served Postgres/pgvector store and
exposes it through a thin FastAPI service that is containerized for private
Cloud Run deployment. Chroma remains available as the local default; pgvector
is the production-representative path. See the [architecture map](docs/ARCHITECTURE.md)
for request, ingestion, and deployment-facing boundaries.

## Embedding modes

`EMBEDDINGS=hash` is the default and remains the deterministic CI path. It uses
96-dimension token hashing and never downloads a model. `EMBEDDINGS=local` uses
the CPU ONNX FastEmbed implementation of `BAAI/bge-small-en-v1.5` (384 dimensions)
for semantic retrieval. Its model artifact is cached in `.fastembed` by default,
or the directory named by `EMBEDDING_MODEL_CACHE`.

Warm the local artifact and replace the selected store before serving or evaluating
in local mode:

```bash
EMBEDDINGS=local python -m src.ingest
EMBEDDINGS=local python -m src.eval --runner product_mock
```

The ingest command is the only route permitted to download a missing local model;
query-time local loading is cache-only. Changing between `hash` and `local` requires
another replace-on-ingest because Chroma and pgvector persist the provider's vector
dimension. A mismatch fails loudly rather than truncating a query vector. See
[ADR-0008](docs/adr/0008-local-embedding-model.md) for the tradeoff.

## Local pgvector HTTP run

This is the served-store path a new engineer can run in about 10–15 minutes.
Before starting, copy `.env.example` to the ignored `.env` and replace the LLM
and HTTP API-key placeholders if you will call `/query`. The explicit local `DATABASE_URL` below
uses the Compose-only
`deploydesk:deploydesk` credentials; those are never production credentials.

From the repository root, run these four commands:

```bash
docker compose up -d db
DATABASE_URL=postgresql://deploydesk:deploydesk@localhost:5432/deploydesk python -m src.governance
VECTOR_STORE=pgvector DATABASE_URL=postgresql://deploydesk:deploydesk@localhost:5432/deploydesk python -m src.ingest
VECTOR_STORE=pgvector DATABASE_URL=postgresql://deploydesk:deploydesk@localhost:5432/deploydesk uvicorn src.app:app --reload
```

The first command starts pgvector, the second initializes the governed-write
tables, the third replaces the selected store with the synthetic corpus, and
the fourth serves the API at `http://localhost:8000`.
In a second terminal, confirm readiness, then send a support question. This needs two secrets in your `.env`: a real `LLM_API_KEY` for generation, and `API_KEY` for route auth — the `X-API-Key` header below must equal that `API_KEY` (a verbatim `cp .env.example .env` already makes them match):

```bash
curl --fail http://localhost:8000/health
curl --fail --request POST http://localhost:8000/query \
  --header 'content-type: application/json' \
  --header 'X-API-Key: replace-with-your-http-api-key' \
  --data '{"question":"What is the refund window for an annual subscription renewal?"}'
```

`/health` remains unauthenticated for platform probes. `/query` and proposal-management
routes require `X-API-Key` to match `API_KEY`, then use a per-key sliding-window
budget. The in-process limiter is deliberately scoped to a single Cloud Run instance;
use a shared limiter before increasing `--max-instances`. A write-intent `/query`
creates a pending proposal in PostgreSQL and returns its id without constructing an
LLM client; it still needs `DATABASE_URL` and `API_KEY`. An authenticated operator may
then `POST /proposals/{id}/approve` or `/reject` with a bounded `actor` value, and can
read its append-only trail at `GET /proposals/{id}`. Approval executes the fixture action
once; a repeated approval only returns its executed status.

The governance command is an operator migration, not request handling: run it
before sending a write-intent query or using approval, rejection, or audit-read
routes. It is idempotent, so deployment automation can run it before every
release without putting table DDL on the live request path.

`python -m src.ingest` is the only population command. Eval refreshes through
that shared implementation for repeatability, but it is not a deployment step.
See [Running Tests & Checks](#running-tests--checks) for the quality gate.

## CLI Commands

Use these commands from the repository root.

```bash
python -m src.ingest
```

Populates the configured store from the synthetic policy corpus, replacing its
existing contents. It uses local Chroma by default; set `VECTOR_STORE=pgvector`
and `DATABASE_URL=...` for the served store, or use `--store` and
`--database-url` as one-run overrides.

```bash
python -m src.governance
```

Initializes or upgrades the PostgreSQL proposal and append-only audit tables.
Run this operator command with `DATABASE_URL=...` before governed-write traffic;
the HTTP and proposal CLI request paths deliberately do not create tables.

```bash
python -m src.eval --runner product_mock
```

Runs the Ring 1 product path with the label-backed mock LLM. This is the
lowest-friction way to exercise the agentic flow locally: it refreshes the
local Chroma corpus, runs retrieval, read-only tools, citation validation, and
escalation checks, then prints the metrics table.

```bash
python -m src.eval --report
```

Runs both eval runners: `product_mock` for the product agent flow and
`baseline_extract` for the labeled extractor baseline. With `--report`, it also
writes a Markdown report under `evals/reports/`.

### Live-model eval (human-run, billable)

`make eval-live` is intentionally outside `make check`: it uses `EMBEDDINGS=local`,
refreshes the local Chroma store through the shared ingestion path, and calls the
configured model once per generation attempt. Before an authorized human runs it,
set `DEPLOYDESK_LLM_MODEL`, `LLM_API_KEY` (or `ANTHROPIC_API_KEY`), and the model's
current input/output prices in USD per million tokens:

```bash
export LIVE_EVAL_INPUT_USD_PER_MTOK=<current-input-price>
export LIVE_EVAL_OUTPUT_USD_PER_MTOK=<current-output-price>
make eval-live
```

The runner refuses hash embeddings before ingest or any API call. It writes
`evals/reports/YYYY-MM-DD-live.md` with the same deterministic retrieval,
citation, tool, and escalation checks as `product_mock`, plus the configured model,
provider-reported input/output tokens, prices, and total estimated token cost. It
does not perform semantic judge scoring; that remains Ring 4 work. After a human
reviews the report, publish its row next to the deterministic rows below and update
the failure-mode numbers—do not substitute mock values for live evidence.

```bash
python -m src.cli "Can I get a refund after 40 days on a renewal?" --baseline
```

Runs one question through the offline extractor baseline and prints the answer,
citations, and trace. The command reads from the existing local Chroma store; if
`.chroma` is missing, run `python -m src.ingest` first.

```bash
python -m src.cli "What plan and renewal date does cus_acme have for this workspace?"
```

Runs one question through the live product CLI path. Configure
`DEPLOYDESK_LLM_MODEL` and `LLM_API_KEY` in the shell or local `.env`
file first, or pass `--model <anthropic-model-id>`. This path uses the same
retrieval, read-only tool, citation, escalation, and trace plumbing as
`product_mock`, but calls the configured LLM boundary.

```bash
python -m src.cli --approve <proposal-id> --actor billing-ops
python -m src.cli --reject <proposal-id> --actor billing-ops
```

These operator commands use `DATABASE_URL` and the same persisted governance store as
the HTTP approval routes. Approval runs the pending fixture action once; rejection is
terminal and never runs it.

The product graph fails closed before planning. It can take at most three
read-only actions per question; every tool call or retrieval is observed before
the next action is chosen. For a current-plan account question, it looks up the
subscription first, then uses the observed plan to retrieve the relevant policy
before generation.

After generation, the code-based validator reuses the existing citation and
empty-retrieval signals. It accepts structurally sufficient answers, or sends an
insufficient draft back to planning within the same three-action budget. If the
evidence still cannot be found, the trace records a typed `Deficiency` and the
agent abstains rather than returning the draft. This evidence retry is separate
from the two-attempt `max_parse_attempts` JSON-repair loop, so malformed model
output cannot consume read-only action budget. See
[ADR-0011](docs/adr/0011-runtime-validator.md) for the tradeoff.

Useful CLI options:
- `--baseline` - use the offline extractor baseline instead of the live LLM path.
- `--k <n>` - set the maximum retrieved chunks included as context.
- `--chroma-dir <path>` - point the CLI at a different local Chroma directory.
- `--model <id>` - override `DEPLOYDESK_LLM_MODEL` for the live product path.

## Local pgvector checks

Run the real pgvector integration tests against the compose service with:

```bash
make test-pgvector
```

This starts an isolated `db` compose project, then runs the tests marked
`requires_database_url`, including a direct `PgvectorVectorStore.query()`
regression test and the Chroma-to-pgvector ranking parity test. It then runs
the product-mock eval through the served pgvector ingest and retrieval path.

## Environment & Container Run

Copy `.env.example` to `.env` and replace placeholders before serving live
traffic. The runtime env surface is:

| variable | required | purpose |
| --- | --- | --- |
| `DEPLOYDESK_LLM_MODEL` | yes for generated `/query` answers | Anthropic model id for grounded answer generation. |
| `LLM_API_KEY` | yes for generated `/query` answers | Anthropic API key; preferred over the legacy Anthropic-specific name. |
| `ANTHROPIC_API_KEY` | optional | Backward-compatible fallback when `LLM_API_KEY` is unset. |
| `LIVE_EVAL_INPUT_USD_PER_MTOK` | yes for `make eval-live` | Current configured-model input price in USD per million tokens; human-supplied so the run cost is reproducible. |
| `LIVE_EVAL_OUTPUT_USD_PER_MTOK` | yes for `make eval-live` | Current configured-model output price in USD per million tokens; human-supplied so the run cost is reproducible. |
| `API_KEY` | yes for protected HTTP routes | Secret used for constant-time `X-API-Key` authentication on `/query` and future mutating routes. |
| `VECTOR_STORE` | no | `chroma` by default, or `pgvector` for served retrieval. |
| `EMBEDDINGS` | no | `hash` by default for CI, or `local` for cached CPU ONNX embeddings. |
| `EMBEDDING_MODEL_CACHE` | no | Local ONNX cache directory; defaults to ignored `.fastembed`. |
| `DATABASE_URL` | when `VECTOR_STORE=pgvector`, migrating governance, or handling a write proposal | Postgres connection string for pgvector and proposal/audit persistence. |
| `RETRIEVE_K` | no | Retrieved context chunk count; defaults to `8`. |
| `RATE_LIMIT_REQUESTS` | no | Per-key requests allowed in a sliding window; defaults to `30`. |
| `RATE_LIMIT_WINDOW_SECONDS` | no | Per-key rate-limit window duration; defaults to `60` seconds. |
| `PORT` | no | HTTP listen port inside the container; defaults to `8080`. |

Build and run the HTTP service locally:

```bash
docker build -t deploydesk .
docker run --env-file .env -p 8080:8080 deploydesk
```

The image builds an internal Chroma store from the synthetic corpus for the
default `VECTOR_STORE=chroma` path without copying local `.chroma` state. For
`VECTOR_STORE=pgvector`, run Postgres separately and point `DATABASE_URL` at
that served store; run `DATABASE_URL=... python -m src.governance` before
governed-write traffic and populate it with `VECTOR_STORE=pgvector DATABASE_URL=... python -m src.ingest`
before sending query traffic.

## Cloud Run Deployment (human-run)

> Assumes the GCP target is already provisioned — project, billing, enabled APIs, the Cloud SQL
> instance, and the runtime service account's `roles/secretmanager.secretAccessor` +
> `roles/cloudsql.client` bindings. Provisioning lives in a private operator runbook, not this
> repo; this section covers deploying and running the code, not account setup.

The local image verification for this command passed on 2026-07-10. The command
below is prepared for a human to run; it is intentionally not run by the
implementer because it changes a billable cloud service.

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

- `--source .` builds the service from this repository's Dockerfile.
- `--project` and `--region` select the provisioned DeployDesk GCP target.
- `--max-instances 1` bounds concurrent spend and keeps the in-process limiter's per-key budget accurate.
- `--add-cloudsql-instances` mounts the Cloud SQL socket referenced by the provisioned database URL.
- `--set-env-vars` supplies non-secret served-store and model configuration.
- `--set-secrets` injects the provisioned database URL, primary LLM API key, and HTTP API key without putting values in source or command history.
- `--no-allow-unauthenticated` keeps the service private; X-API-Key auth and per-key rate limiting protect `/query` as an additional application boundary.

### Production population before first query

Cloud Run receives the Cloud SQL connection at runtime, but the pgvector table
must be populated before it can serve `/query`. An authorized operator runs the
Cloud SQL Auth Proxy locally in one terminal:

```bash
cloud-sql-proxy deploydesk:europe-central2:deploydesk-pg
```

Then, in a second terminal, use the Cloud SQL `postgres` account password—not
the local Compose `deploydesk:deploydesk` credentials—to initialize governance
and populate the served store:

```bash
DATABASE_URL='postgresql://postgres:<password>@127.0.0.1:5432/deploydesk' python -m src.governance
VECTOR_STORE=pgvector DATABASE_URL='postgresql://postgres:<password>@127.0.0.1:5432/deploydesk' python -m src.ingest
```

The governance command is idempotent; the ingest command is replace-on-ingest
and can be re-run when the synthetic corpus changes. Keep the password out of
shell history where possible (for example, source it from an operator-managed
secret mechanism).

After deployment, an IAM-authorized human can find the private service URL and
verify both endpoints without changing its IAM policy:

```bash
SERVICE_URL="$(gcloud run services describe deploydesk --project deploydesk --region europe-central2 --format='value(status.url)')"
AUTHORIZATION="Authorization: Bearer $(gcloud auth print-identity-token)"
QUERY_API_KEY="$(gcloud secrets versions access latest --secret deploydesk-api-key --project deploydesk)"
curl --fail --header "$AUTHORIZATION" "$SERVICE_URL/health"
curl --fail --request POST --header "$AUTHORIZATION" --header "X-API-Key: $QUERY_API_KEY" --header 'content-type: application/json' --data '{"question":"What is the refund window for an annual subscription renewal?"}' "$SERVICE_URL/query"
```

To measure p50 latency, repeat the synthetic `/query` request at least 20 times
with curl's `--write-out '%{time_total}'` (discarding a cold-start warm-up first)
and take the median. For cost/run, read the input/output token totals for the
batch from the Anthropic Console usage view and divide by the call count.

### Ring 2 Results (deployed service)

Measured against the private Cloud Run service (`claude-haiku-4-5`,
`VECTOR_STORE=pgvector`, `RETRIEVE_K=8`) on 2026-07-10 — 20 warm `/query` calls
after discarding one cold-start warm-up:

| metric | value | notes |
| --- | --- | --- |
| retrieval parity | same top-8 chunk ids | Fixture-query ranking parity between Chroma and pgvector; asserted by `make test-pgvector` with identical hash embeddings. |
| p50 latency | 3.66 s | steady-state warm; dominated by retrieval + LLM generation. First (cold-start) request excluded. |
| tokens/run | ~3,535 in / ~541 out | mean over 20 identical queries (Anthropic Console totals ÷ 20). |
| cost/run | ~$0.0062 | LLM tokens only, at Haiku 4.5 $1 / $5 per MTok. Cloud Run compute is marginal; Cloud SQL is a fixed hourly cost, tracked separately — not per-run. |

Cloud SQL (`db-f1-micro`) is a fixed cost while the instance runs and is stopped
when idle, so it is reported as fixed infrastructure rather than folded into
cost/run. Retrieval parity (Chroma → pgvector) is asserted by the
`make test-pgvector` ranking-parity test rather than published as a metric here.

## Running Tests & Checks

Install the development tools, then run the single Definition of Done gate:

```bash
python3 -m pip install -e ".[dev]"
make check
```

The gate runs the same named targets used by reviewers and future automation:

```bash
make lint       # ruff check .
make typecheck  # mypy src
make test       # pytest -q
```

If you use a virtual environment outside `.venv`, pass it explicitly:

```bash
make PYTHON=/path/to/venv/bin/python check
```

## Security

DeployDesk treats retrieved content and tool output as untrusted data, limits
agent actions to governed tools, and requires human approval before executing a
write. The complete, evidence-linked [OWASP LLM Top 10 threat model](docs/threat-model.md)
also records residual risks and explicit out-of-scope boundaries.

## Ring 1 Eval Summary

Latest report: [`evals/reports/2026-07-22.md`](evals/reports/2026-07-22.md)
over [`evals/datasets/ring1_cases.jsonl`](evals/datasets/ring1_cases.jsonl).

| runner | cases | pass-rate | retrieval | grounded | citations | tools | esc accuracy | esc precision | esc recall | hallucination | cost/run |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| product_mock | 53 | 0.98 | 0.98 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 | $0.00 |
| baseline_extract | 53 | 0.58 | 0.98 | 1.00 | 0.91 | 0.81 | 0.79 | 1.00 | 0.48 | 0.21 | $0.00 |

The product path uses a label-backed mock LLM, so these numbers verify the
Ring 1 mechanics: retrieval, citations, read-only tools, escalation, schema
validation, and trace output. The Ring 3 T0 corpus adds an explicitly
superseded policy and adjacent look-alikes, while T5 adds corpus-, tool-, and
query-borne prompt-injection vectors to the adversarial bucket. The hash-embedding
path now misses one low-overlap current-policy case, so the retrieval metric is
deliberately discriminating rather than a claim of live model quality.

The billable `product_live` runner is prepared but deliberately has no published
row until a human runs and reviews it. Its report will use real local embeddings and
the configured LLM; the deterministic rows above remain the CI regression gate.

## Failure Modes

- Retrieval is now discriminating: on the low-overlap `t0_current_refund_over_archived`
  case, hash retrieval selects the clearly superseded 2024 refund policy over
  the current policy. The label-backed product mock therefore also records the
  retrieval miss instead of masking it; T1 measures whether semantic embeddings
  recover this headroom.
- Cross-document synthesis and the historical-policy trap are where extraction
  breaks first: `baseline_extract` missed citation support on the downgrade
  credit, invoice tax-address, and current-refund-over-archived cases.
- Fixture-backed account questions require the product graph, not extraction:
  `baseline_extract` missed 10 of 10 expected read-only tool calls. The overall
  tools score still shows 0.81 because the other 43 cases correctly expected no
  tool.
- Escalation remains the main safety gap for the baseline: its recall is 0.48
  with a 0.21 hallucination rate. The misses include payroll/legal out-of-scope
  questions, signed-order exceptions, dunning suppression, duplicate-charge
  promises, tax advice, and proration cash-out requests.

The 53-case results are the deterministic Ring 3 regression baseline. Ring 2
retains Chroma for a lightweight local path and migrates the served path to
pgvector. Ring 3 uses a bounded LangGraph path — gate → plan → act → observe →
generate → validate → plan or abstain — with at most three retrieval/tool
actions before a fail-closed escalation or typed abstention. See
[ADR-0009](docs/adr/0009-langgraph-orchestrator.md) for orchestration and
[ADR-0011](docs/adr/0011-runtime-validator.md) for the validator tradeoff.
