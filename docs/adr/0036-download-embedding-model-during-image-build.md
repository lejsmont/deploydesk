# ADR-0036: Download the embedding model during the image build

- **Status:** Accepted
- **Date:** 2026-09-19
- **Ring:** 5

## Context

Local embeddings need an ONNX model file before the service can search policy text. A running
service refuses to download that file because its first request must not depend on an outside
model host. The Docker build context also excludes the developer's model cache, so copying a
workstation download into the image would not work.

## Decision

The Docker build selects local embeddings and downloads the FastEmbed model into
`/app/.fastembed` after it copies the synthetic data and switches to the application user. The
build creates the image's Chroma index with the same model and cache path. The running service
uses that cache without network access.

## Worked examples

### A normal build prepares the model before the index

1. An engineer starts the Docker build with no local model cache in the build context.
2. The build downloads the configured local model as the application user, then ingestion writes
   the Chroma index with that model.
3. The finished image contains both the model cache and the matching index.

Test: `test_dockerfile_fetches_local_embedding_model_before_ingesting_corpus` in
[`tests/test_container.py`](../../tests/test_container.py).

### An ignored workstation cache cannot become a hidden build input

1. An engineer has a `.fastembed` directory beside the Dockerfile.
2. Docker excludes that directory from the build context.
3. The Dockerfile still fetches the model itself, so the image does not depend on the engineer's
   untracked files.

Test: `test_dockerignore_excludes_local_state_and_secrets` in
[`tests/test_container.py`](../../tests/test_container.py).

### A build without model-host access stops before startup

1. An engineer starts a Docker build with no cached model layer and no route to the model host.
2. The required model-fetch step cannot download its files, so the step exits with an error.
3. Docker produces no finished image; no container reaches a cold start that waits for the
   download.

Test: `test_dockerfile_model_fetch_is_a_required_build_step` in
[`tests/test_container.py`](../../tests/test_container.py) pins the unguarded fetch step before
ingestion.

## Alternatives considered

- **Copy the workstation cache:** `.dockerignore` and `.gitignore` exclude that untracked state,
  and a source deployment can generate another ignore file from Git's rules.
- **Download when the container starts:** a cold start would depend on outbound network access and
  could receive traffic before the model was usable.
- **Keep hash embeddings in the image:** the local fallback and PostgreSQL deployment would use
  different search settings from the documented service.

## Consequences

- A cold container can load the embedding model without reaching an outside model host.
- Every image build downloads the model when that Docker layer is not cached, and the image grows
  by the model files.
- The build now depends on the model host. Replace this decision if builds need a reviewed model
  artifact with its own checksum or if image transfer time becomes an operating problem.
- Selecting local embeddings also makes the build read `data/chunk-summaries.jsonl`, because a
  local load takes the adopted summaries by default. The build stops when a chunk id or text
  hash disagrees with the corpus, so a corpus edit needs regenerated summaries before the image
  will build. `make check` already refuses the same disagreement, so the build is the second
  place it is caught, not the first.
