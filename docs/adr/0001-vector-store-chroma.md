# ADR-0001: Chroma with local hash embeddings for Ring 1 retrieval

- **Status:** Accepted (expected to be superseded in Ring 2 by a pgvector ADR)
- **Date:** 2026-07-03
- **Ring:** 1

## Context
Ring 1 is a vertical slice: a support agent that retrieves from a small synthetic corpus
and answers only from it. The slice must run and be tested with no external infrastructure
and no network dependency, so the test suite stays deterministic and anyone can
clone-and-run. The production target is a served/managed vector store, but Ring 1's job is
to prove the retrieve → ground → answer path, not to stand up infrastructure.

## Decision
We use Chroma in local persistent mode as the Ring 1 vector store, with deterministic local
hash embeddings plus a lexical re-rank over the retrieved candidates. No embedding model is
downloaded and no vector-DB server is run.

## Alternatives considered
- **Postgres + pgvector** — the production target, but it needs Docker/Postgres running
  before the slice is even proven. Pulling that infra into Ring 1 violates vertical-slice-first
  and adds setup that isn't the thing being validated. Deferred to Ring 2.
- **Hosted / API embeddings** — better retrieval quality, but adds a network call, a cost, a
  secret, and non-determinism to the tests. Rejected for a slice that must be hermetic.
- **A local embedding model (e.g. sentence-transformers)** — stronger semantics than hash
  embeddings, but requires a model download and heavier dependencies, and makes tests slower
  and less reproducible. Rejected for Ring 1; it is the most likely first retrieval-quality
  upgrade.
- **FAISS / in-memory** — no persistence and a lower-level API; Chroma gives persistence and a
  simpler collection API for the same effort.

## Consequences
- Ring 1 runs and tests with zero infra, no network, no secrets, fully deterministic.
- Retrieval quality is deliberately capped: hash embeddings are lexical, not semantic, so the
  lexical re-rank is doing real work — "retrieval quality" numbers here are a floor, not a
  ceiling, and should be reported as such.
- Two upgrades are now explicitly deferred and must be done **separately**: the vector-store
  migration (Chroma → pgvector, Ring 2) and any embedding-model upgrade. Changing both at once
  would make retrieval-metric deltas unattributable — so each gets its own change and its own
  before/after numbers.
- Supersede this ADR when the pgvector migration lands (new ADR); add a separate embeddings ADR
  if/when the hash embeddings are replaced.
