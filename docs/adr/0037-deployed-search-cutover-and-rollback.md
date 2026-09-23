# ADR-0037: Cut over the deployed search store during a maintenance window

- **Status:** Accepted
- **Date:** 2026-09-22
- **Ring:** 5

## Context

The deployed service used fast hash embeddings over plain policy chunks. Published quality runs
used `BAAI/bge-small-en-v1.5` embeddings with the checked lines in
`data/chunk-summaries.jsonl`. Ingestion drops and recreates the PostgreSQL chunk table on every
load. The two modes use different vector lengths, so the earlier revision cannot query the table
after the new load. The private service has one instance and no users, so keeping two searchable
generations would add machinery with no current customer benefit.

## Decision

DeployDesk searches PostgreSQL with `BAAI/bge-small-en-v1.5` and the checked summary lines. An
operator replaces the old vectors during a maintenance window. PostgreSQL stores a load record
with the embedding mode, model name, and hash of the summary file used to build the chunk table.
The `/health` readiness check compares that record with the running settings before searching the
store. The operator resumes requests only after the readiness check accepts the new load record.
If the change fails, the operator routes requests to the previous Cloud Run revision and
re-ingests the corpus with hash embeddings before resuming service. The Docker image stores the
local model under `/app/.fastembed`, so startup does not download it.

## Worked examples

### A normal deployment uses the measured search text

1. An engineer builds the image. The build downloads the local embedding model into
   `/app/.fastembed` before the service starts.
2. An operator loads PostgreSQL with `BAAI/bge-small-en-v1.5` and the checked lines from
   `data/chunk-summaries.jsonl`. The load record saves the model name and summary-file hash.
3. Cloud Run starts the image without contacting the model host. The readiness check finds a
   policy row and a matching load record before the service receives a question.

Tests: `test_dockerfile_fetches_local_embedding_model_before_ingesting_corpus` in
[`tests/test_container.py`](../../tests/test_container.py) and
`test_check_store_health_degrades_before_querying_local_load_without_summaries` in
[`tests/test_app.py`](../../tests/test_app.py). The second test shows the same summary check by
removing the saved summary identity and observing the refusal.

### Changing vector lengths needs a quiet service

1. The earlier service has 96-number hash vectors in PostgreSQL. The new service needs
   384-number local-model vectors in that table.
2. The operator starts a maintenance window before ingestion recreates the table for the new
   vector length and replaces every policy row.
3. The operator deploys the local-embedding settings, checks readiness, and resumes requests only
   after the load record matches those settings.

Test: `test_pgvector_replace_chunks_recreates_table_for_new_embedding_dimension` in
[`tests/test_pgvector_store.py`](../../tests/test_pgvector_store.py). It uses smaller vector
lengths to keep the test fast while pinning the same replacement rule.

### A mismatched search load receives no request

1. Cloud Run starts with local embeddings selected while the load record still reports hash
   embeddings, a different local model, or no checked summary-file hash.
2. The readiness check compares the load record with the running settings before making a search
   query.
3. The readiness check reports the service as degraded, and the operator does not resume customer
   requests to that revision.

Tests: `test_check_store_health_degrades_before_querying_pgvector_loaded_with_other_settings` and
`test_check_store_health_degrades_before_querying_local_load_without_summaries` in
[`tests/test_app.py`](../../tests/test_app.py).

### A failed change returns to the earlier search mode

1. The operator sees that the new revision or its load record cannot pass the readiness check.
2. The operator routes the service to the previous Cloud Run revision and re-ingests every policy
   with hash embeddings. That ingestion recreates the table with 96-number vectors.
3. The operator resumes requests only after the previous revision accepts the new load record
   for hash embeddings.

Test: `test_pgvector_replace_chunks_recreates_table_for_new_embedding_dimension` in
[`tests/test_pgvector_store.py`](../../tests/test_pgvector_store.py). The test uses smaller vector
lengths and proves replacement in one direction; the same store operation accepts the selected
embedder's length on the recovery load.

## Alternatives considered

- **Keep two index generations and switch between them:** the private, single-instance service has
  no current users who justify another table, load selector, and cleanup rule.
- **Download the model when a container starts:** every cold start would depend on an outside
  model host. [ADR-0036](0036-download-embedding-model-during-image-build.md) records the image
  choice.
- **Keep hash embeddings in the deployed service:** the running service would continue searching
  different text with a different embedding method from the published quality runs.

## Consequences

The deployed service now searches the policy text used by its published quality runs. The
readiness check stops a revision whose load record names another embedding mode, model, or
summary file. The one-table cutover pauses requests while PostgreSQL replaces the chunks. The
vector-length change makes the earlier revision's search queries incompatible with the new table.
Recovery replaces that table again, so the operator keeps requests quiet until the previous
revision and the load record for hash embeddings agree.
The image is larger and its build needs access to the model host. A second serving instance or
the first real users would justify revisiting two searchable chunk tables so requests can continue
during replacement. The [deployment report](../../evals/reports/2026-09-19-deployed.md) records
the first checked revision and the measured result; it does not prove that the search change alone
caused the observed response time.
