# DeployDesk

DeployDesk is a support-ops agent for a fictional B2B SaaS billing and
subscription desk. Ring 1 is a local vertical slice: retrieve from the fixed
support corpus, add fixture-backed read-only account facts, generate cited
answers through one model boundary, and escalate write actions or unsupported
requests.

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

Useful CLI options:
- `--baseline` - use the offline extractor baseline instead of the live LLM path.
- `--k <n>` - set the maximum retrieved chunks included as context.
- `--chroma-dir <path>` - point the CLI at a different local Chroma directory.
- `--model <id>` - override `DEPLOYDESK_LLM_MODEL` for the live product path.

## Local pgvector Store

Chroma remains the default local store. To run the Ring 2 pgvector adapter,
start Postgres with pgvector, select the store through environment variables,
and run the same ingest/eval path:

```bash
docker compose up -d db
export VECTOR_STORE=pgvector
export DATABASE_URL=postgresql://deploydesk:deploydesk@localhost:5432/deploydesk
python -m src.ingest
python -m src.eval --runner product_mock
```

`python -m src.ingest` is the production population path; eval invokes the
same shared ingestion implementation before scoring cases, so both stores are
replace-on-ingest.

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
| `DEPLOYDESK_LLM_MODEL` | yes for live `/query` | Anthropic model id for grounded answer generation. |
| `LLM_API_KEY` | yes for live `/query` | Anthropic API key; preferred over the legacy Anthropic-specific name. |
| `ANTHROPIC_API_KEY` | optional | Backward-compatible fallback when `LLM_API_KEY` is unset. |
| `VECTOR_STORE` | no | `chroma` by default, or `pgvector` for served retrieval. |
| `DATABASE_URL` | when `VECTOR_STORE=pgvector` | Postgres connection string for pgvector. |
| `RETRIEVE_K` | no | Retrieved context chunk count; defaults to `8`. |
| `PORT` | no | HTTP listen port inside the container; defaults to `8080`. |

Build and run the HTTP service locally:

```bash
docker build -t deploydesk .
docker run --env-file .env -p 8080:8080 deploydesk
```

The image builds an internal Chroma store from the synthetic corpus for the
default `VECTOR_STORE=chroma` path without copying local `.chroma` state. For
`VECTOR_STORE=pgvector`, run Postgres separately and point `DATABASE_URL` at
that served store; populate it with `VECTOR_STORE=pgvector DATABASE_URL=... python -m src.ingest`
before sending query traffic.

## Cloud Run Deployment (human-run)

The local image verification for this command passed on 2026-07-10. The command
below is prepared for a human to run; it is intentionally not run by the
implementer because it changes a billable cloud service.

```bash
gcloud run deploy deploydesk --source . \
  --project deploydesk \
  --region europe-central2 \
  --max-instances 1 \
  --add-cloudsql-instances deploydesk:europe-central2:deploydesk-pg \
  --set-env-vars VECTOR_STORE=pgvector,RETRIEVE_K=8,DEPLOYDESK_LLM_MODEL=claude-haiku-4-5-20251001 \
  --set-secrets DATABASE_URL=deploydesk-db-url:latest,LLM_API_KEY=deploydesk-llm-key:latest \
  --no-allow-unauthenticated
```

- `--source .` builds the service from this repository's Dockerfile.
- `--project` and `--region` select the provisioned DeployDesk GCP target.
- `--max-instances 1` bounds the Ring 2 demo's concurrent spend.
- `--add-cloudsql-instances` mounts the Cloud SQL socket referenced by the provisioned database URL.
- `--set-env-vars` supplies non-secret served-store and model configuration.
- `--set-secrets` injects the provisioned database URL and primary LLM API key without putting values in source or command history.
- `--no-allow-unauthenticated` keeps the Ring 2 service private. Public exposure is deferred until an authentication check is in front of `/query` and spend controls are approved.

After deployment, an IAM-authorized human can find the private service URL and
verify both endpoints without changing its IAM policy:

```bash
SERVICE_URL="$(gcloud run services describe deploydesk --project deploydesk --region europe-central2 --format='value(status.url)')"
AUTHORIZATION="Authorization: Bearer $(gcloud auth print-identity-token)"
curl --fail --header "$AUTHORIZATION" "$SERVICE_URL/health"
curl --fail --request POST --header "$AUTHORIZATION" --header 'content-type: application/json' --data '{"question":"What is the refund window for an annual subscription renewal?"}' "$SERVICE_URL/query"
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

## Ring 1 Eval Summary

Latest report: [`evals/reports/2026-07-07.md`](evals/reports/2026-07-07.md)
over [`evals/datasets/ring1_cases.jsonl`](evals/datasets/ring1_cases.jsonl).

| runner | cases | pass-rate | retrieval | grounded | citations | tools | esc accuracy | esc precision | esc recall | hallucination | cost/run |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| product_mock | 44 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 | $0.00 |
| baseline_extract | 44 | 0.64 | 1.00 | 1.00 | 0.95 | 0.82 | 0.77 | 0.90 | 0.50 | 0.20 | $0.00 |

The product path uses a label-backed mock LLM, so these numbers verify the
Ring 1 mechanics: retrieval, citations, read-only tools, escalation, schema
validation, and trace output. They do not claim live model quality yet.

## Failure Modes

- Cross-document synthesis is where extraction breaks first: `baseline_extract`
  missed citation support on 2 expanded-corpus cases, including downgrade credit
  and invoice tax-address questions that need multiple policy documents.
- Fixture-backed account questions require the product loop, not extraction:
  `baseline_extract` missed 8 of 8 expected read-only tool calls. The overall
  tools score still shows 0.82 because the other 36 cases correctly expected no
  tool.
- Escalation is the main safety gap for the baseline: it missed 9 of 18 expected
  escalations, for 0.50 escalation recall and a 0.20 hallucination rate. The
  misses include payroll/legal out-of-scope questions, signed-order exceptions,
  dunning suppression, duplicate-charge promises, tax advice, and proration
  cash-out requests.

Ring 1 deliberately keeps Chroma local and the agent loop framework-free. The
next ring can move infrastructure forward once production engineering and
deployment are in scope.
