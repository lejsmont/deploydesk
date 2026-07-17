# ADR-0008: Local ONNX embedding model behind the embed seam

- **Status:** Accepted
- **Date:** 2026-07-15
- **Ring:** 3

## Context
The deterministic token-hash embedder makes the test suite fast and repeatable, but it cannot
represent paraphrases reliably. Ring 3's discriminator corpus includes low-overlap questions
specifically to measure that limitation. The existing retrieval seam lets DeployDesk change its
embedding representation while holding the store adapter and ranking behavior fixed.

## Decision
DeployDesk provides `EMBEDDINGS=hash` (the default for CI) and `EMBEDDINGS=local`. Local mode
uses the CPU ONNX FastEmbed implementation of `BAAI/bge-small-en-v1.5` behind the existing
embedding functions. The provider exposes its dimension, so both stores rebuild their persisted
schema or collection on replacement ingest. A query whose vector dimension does not match the
stored corpus fails explicitly; it is never truncated or padded.

Ingest may fetch and cache a missing model artifact. Query-time local provider construction is
cache-only, so serving a question never starts a network download. The cache location is
configurable with `EMBEDDING_MODEL_CACHE` and defaults to the ignored `.fastembed` directory.

## Alternatives considered
- **API embeddings** — strong semantic representations, but introduce per-call cost, network
  availability risk, and customer text leaving the process.
- **Sentence-transformers / PyTorch** — familiar APIs, but add a much heavier model runtime and
  container dependency for this CPU-oriented service.
- **Keep hash embeddings** — preserves deterministic tests but leaves Ring 3's paraphrase headroom
  unaddressed.

## Consequences
- CI remains deterministic and performs no model download because it stays on hash mode.
- Operators must replace-on-reingest after selecting another embedding mode; pgvector's
  `vector(N)` DDL and Chroma metadata are intentionally regenerated.
- Local artifact caching adds disk state and two documented embedding modes, but avoids a model API
  dependency and PyTorch in the image.
