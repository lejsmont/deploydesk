# ADR-0017: Carry replacement labels into retrieval ordering

- **Status:** Accepted for attempt 1; the wanted refund chunk still misses the eight-result window
- **Date:** 2026-08-10

## Context

The local embedding model ranked a retired policy chunk first for a question that needed the
current policy. The source document already says which document replaced it, but the search
stores did not carry that fact beside each chunk. A case-level retrieval check only says whether
the wanted chunk is in the returned eight chunks; it cannot show whether the retired chunk was
first or had already been moved to the end.

## Decision

The corpus carries a machine-readable `replaced_by` field beside the existing prose sentence.
Ingest reads that field, resolves chains to the last active document, and writes `status` and
`replaced_by` with every chunk in Chroma and pgvector. Retrieval keeps the score from the vector
and word-match calculation, records its score order as `base_rank`, and moves a replaced chunk
below the other candidates when a chunk from its replacement is present. The rule adds no score
number.

This is a partial win for attempt 1. It moves the retired chunk away from the top of the result
set, but it does not guarantee that the wanted chunk enters the answer window. No second ranking
attempt is part of this change.

## Measured result

The run used the local FastEmbed model `BAAI/bge-small-en-v1.5` with 384 dimensions. Retrieval
asked for 32 candidates and returned an answer window of 8 chunks.

### Frozen-set retrieval rate — BAAI/bge-small-en-v1.5, answer window 8

| Embedding model | Runner | Before | After |
| --- | --- | ---: | ---: |
| `BAAI/bge-small-en-v1.5` | `product_mock` | 52/53 (0.98) | 52/53 (0.98) |
| `BAAI/bge-small-en-v1.5` | `baseline_extract` | 52/53 (0.98) | 52/53 (0.98) |

### Wanted-chunk ranks — BAAI/bge-small-en-v1.5, 32 candidates and answer window 8

| Embedding model | Case | Wanted rank before | Wanted rank after | Room before | Room after |
| --- | --- | ---: | ---: | --- | --- |
| `BAAI/bge-small-en-v1.5` | `t0_current_refund_over_archived` | 11 | 10 | outside by 3 | outside by 2 |
| `BAAI/bge-small-en-v1.5` | `t0_scale_features_over_concierge` | 1 | 1 | 7 positions | 7 positions |
| `BAAI/bge-small-en-v1.5` | `t0_proration_credit_over_service_credit` | 4 | 4 | 4 positions | 4 positions |

### Window-edge scores — BAAI/bge-small-en-v1.5, answer window 8

| Embedding model | Wanted score | Rank 9 score | Gap below rank 9 | Rank 8 score | Gap below rank 8 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `BAAI/bge-small-en-v1.5` | 0.7440 | 0.7458 | 0.0018 | 0.7620 | 0.0180 |

The retired policy's chunk-0 had score `1.4023`, the highest score in the 32 candidates. It was
rank 1 before ordering and rank 31 after ordering. The wanted refund chunk had score `0.7440`
at rank 10. Rank 9 scored `0.7458`, only `0.0018` higher; rank 8 scored `0.7620`, `0.0180`
higher. The code check remains false because rank 10 is outside the eight-chunk window. That
false result cannot distinguish the old rank-1 failure from the new rank-31 versus rank-10
ordering.

### Throwaway paragraph split

A temporary Chroma index with one chunk per paragraph contained 95 chunks. With the same local
model and the eight-chunk answer window, the paragraph containing the 14-day eligibility rule
landed at rank 3. The source chunking, stored chunk ids, and evaluation labels were not changed;
this was a measurement only.

## Alternatives considered

- **Put a lookup table in `retrieve.py`** — rejected. The table would repeat a fact already owned
  by the corpus, and every future policy replacement would need a source edit and a release. The
  undone attempt also changed scores with a hand-picked adjustment. Its test kept the duplicate
  fact in sync, but did not make the rule work for a new document pair.
- **Raise `RETRIEVE_K` to 11** — rejected. That makes this one wanted chunk appear by increasing
  the answer size until its rank is included. It changes latency and prompt size for every
  question, and it does not improve the ordering rule. The setting is load-bearing and must stay
  tied to a measured run.

## Consequences

- Adding or retiring a policy changes the corpus field and reloads both stores; it does not edit
  retrieval code.
- Operators can see the score, the old score rank, the new rank, and the two stored labels in a
  saved trace.
- A replaced chunk can still be followed by no current answer when its replacement is below the
  answer window. The README records that `RETRIEVE_K` changes this result.
- The baseline uses the same `retrieve()` function as the product path, so its retrieved text can
  change when this ordering rule changes. The dated report and the new LEARNINGS entry record
  the baseline movement separately from the product retrieval rate.

The structure and module ownership are recorded in [ARCHITECTURE.md](../ARCHITECTURE.md).
