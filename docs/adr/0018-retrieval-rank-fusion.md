# ADR-0018: Merge vector and word rankings by position

- **Status:** Accepted for attempt 2
- **Date:** 2026-08-10
- **Supersedes:** ADR-0017's score-ordering description; its replacement-ordering rule remains
  in force.

## Context

Attempt 1 moved a replaced policy below the other candidates, but the wanted current refund
chunk still sat outside the eight-chunk answer window. Before attempt 2, retrieval added a vector
score and a word-match score even though their sizes were different. The vector score was about
0.5 to 1.4, while the word score was much smaller, so the word list could not change the result.

The corpus also repeats words such as `payment` and `days`. A word list that treats every match
the same keeps selecting chunks with those common words and gives too little weight to a word such
as `resolved` that appears in very few chunks.

## Decision

Retrieval asks the store for its over-fetched candidate set, then makes two lists over those
candidates:

1. vector scores in descending order;
2. word-match scores in descending order, with an inverse-document-frequency weight for each
   matched query word. The weight is `log((N + 1) / (df + 1)) + 1`, where `N` is the number of
   candidate chunks and `df` is the number of chunks containing that word. A word's term
   frequency is scaled to `log(1 + count)` so repeating a common word cannot overpower a rare
   word.

The final score is Reciprocal Rank Fusion with the published constant 60:

```text
1 / (60 + vector rank) + 1 / (60 + word rank)
```

The [original Reciprocal Rank Fusion paper](https://doi.org/10.1145/1571941.1572114) supplies
the constant. Equal scores in either list share one position, so adapter return order cannot make
one tied word match look better than another. Equal fused values use the stable chunk id as the
final tie-breaker. Retrieval stores this fused value in `Chunk.score` and in the trace. It records
the fused score order as `base_rank`, then keeps attempt 1's rule: a replaced chunk moves below
the other candidates when a chunk from its replacement is present. The score does not change when
that second ordering rule moves the chunk.

## Alternatives considered

- **Add the two scores** — rejected because the vector score's larger unit makes the word list
  irrelevant.
- **Add a special score nudge for the known refund documents** — rejected because the corpus owns
  the replacement fact and a source edit would be needed for every future policy change.
- **Keep raw repeated-word counts in the word score** — rejected because common repeated words
  moved a frozen gold chunk out of the answer window. Log-scaled term frequency keeps the method
  useful on the other frozen cases without letting repetition dominate.
- **Use a cross-encoder or a model during retrieval** — rejected because this attempt must stay
  CPU-cheap and a reload must not make a model call.

## Consequences

- `Chunk.score` no longer has the old vector-distance scale. A reader must interpret it as the
  sum of two reciprocal positions, as its field docstring states.
- The same ranker serves the product graph and `baseline_extract`, so both paths can retrieve a
  different top eight. The attempt-2 delta table records both rows.
- Adding a candidate chunk changes word rarity and can change the word ranking. The frozen case
  set and the local embedding model must be named beside every measurement.
- Attempt 1's replacement labels remain data loaded into both stores; this change adds no document
  names, case ids, or score nudges to source code.
