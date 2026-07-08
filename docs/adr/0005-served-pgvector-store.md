# ADR-0005: Served pgvector store behind a VectorStore seam

- **Status:** Accepted
- **Date:** 2026-07-08
- **Ring:** 2
- **Supersedes:** ADR-0001 for the production vector-store direction

## Context
Ring 1 used a local Chroma collection so retrieval could run with no external infrastructure.
Ring 2 needs production-representative retrieval: a served store with deployment and latency
numbers, while holding query embeddings constant so any metric delta is attributable to the
store migration rather than an embedding change.

The current retrieval code instantiated Chroma inline, so there was no stable boundary where a
served store could be introduced.

## Decision
DeployDesk will serve retrieval from Postgres + pgvector behind a `VectorStore` seam. The seam
is a candidate-retrieval boundary: `retrieve()` embeds the query, over-fetches raw candidates,
applies DeployDesk's lexical rerank, slices top-k, and logs the retrieval result. Store adapters
only turn an embedding into raw candidates with lower-is-better distances.

The first implementation behind the seam is the existing Chroma store, moved into an adapter as
a behavior-preserving step. The pgvector implementation will land next, using the same embeddings
and the same candidate contract.

## Alternatives considered
- **Stay on Chroma in served mode** — keeps the library but still adds a separate vector service
  to operate. It is less aligned with the Ring 2 deploy target, where Postgres is already the
  simplest durable dependency to run.
- **Qdrant or Weaviate** — purpose-built vector databases with strong retrieval features, but
  they add another production dependency for a portfolio-scale support desk.
- **FAISS** — simple and fast locally, but not a served durable store by itself.
- **Migrate Chroma inline directly to pgvector** — smaller immediate diff, but it would couple
  query embedding, store query shape, Chroma result unpacking, and reranking in one change, making
  parity failures harder to isolate.

## Consequences
- Retrieval behavior can be regression-tested across store implementations while query
  embeddings and reranking stay fixed.
- Chroma remains available as the local adapter until pgvector lands and reaches parity.
- Postgres is one dependency to run in local and deployed environments; Cloud SQL is the target
  for deployment, with private IP + VPC connector and IAM auth deferred as hardening after the
  demo path is proven.
- pgvector parity must account for distance semantics: Chroma's default `l2` space reports
  squared L2, while pgvector's `<->` reports Euclidean L2. T2b must square the pgvector distance
  before it reaches reranking, or explicitly prove that only monotonic ranking is used.
