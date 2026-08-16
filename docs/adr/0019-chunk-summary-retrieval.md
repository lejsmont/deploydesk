# ADR-0019: Put one checked summary line before each indexed chunk

- **Status:** Accepted for attempt 3
- **Date:** 2026-08-16
- **Builds on:** ADR-0017 and ADR-0018 remain in force

## Context

With the local embedding model used for the adoption decision, the frozen evaluation already
retrieved every wanted chunk, but some wanted chunks sat close to the edge of the eight-chunk
answer window. The remaining question was whether indexing one short description before each
chunk would move wanted text nearer the top without pushing another wanted chunk out of that
window.

F2 tried three changes and one earlier change that was removed. All three measured attempts used
`BAAI/bge-small-en-v1.5`:

1. Attempt 1 reads replacement links from the policy documents and moves a replaced policy below
   its current replacement. It removed the retired policy from the top, but the wanted current
   refund chunk remained at rank 10, outside the answer window. ADR-0017 records that partial win.
2. Attempt 2 ranks candidates once by vector meaning and once by rare matching words, then merges
   the two positions. It moved the per-case mean wanted-chunk rank from 2.410256 to 1.987179. Eight
   cases got worse, including three whose wanted chunks moved from rank 1 to rank 3 or 4. Every
   wanted chunk still fit inside the answer window. ADR-0018 records the ranking rule.
3. Attempt 3 writes one line about each chunk and puts that line before the unchanged policy text
   when the chunk enters the index. The checked-in file says model
   `claude-haiku-4-5-20251001` wrote the lines on `2026-08-16`. The measurement used 32 chunks
   across ten documents with `BAAI/bge-small-en-v1.5`.

Before attempt 1, an undone try wrote the retired and current policy filenames directly into the
ranking code and adjusted their scores. It moved the number, but it was turned down on a code rule,
not on its result. The pair of filenames repeated a replacement fact already stored in the policy
documents. Every future policy replacement would therefore need both a data edit and a source edit,
with two places that could disagree.

## Decision

Adopt attempt 3 for Chroma loads with `EMBEDDINGS=local`, the configuration used for all three
attempts. With no summary option, that configuration reads `data/chunk-summaries.jsonl`, checks
every chunk id and text hash, and places the matching line before the chunk for both vector search
and word ranking. Hash-mode and PostgreSQL loads stay plain when the option is omitted. Loading a
prepared file makes no model call. `--no-chunk-summaries` keeps the plain load available, and
`--chunk-summaries <path>` tests a different complete file with Chroma in either embedding mode.

PostgreSQL continues to load plain chunks when no summary option is given. Passing a summary file
with PostgreSQL stops before loading because PostgreSQL does not yet save which summary file and
hash its index contains.

The ranking steps from attempts 1 and 2 remain unchanged. The summary line changes the text those
steps receive; vector rank, word rank, their reciprocal-position sum, and replacement ordering
still decide the final order.

The two human-run reports compare the [plain load](../../evals/reports/2026-08-14T175123.971252Z.md)
with the [summary load](../../evals/reports/2026-08-16T144004.914459Z.md). The per-case mean rank
improved from 1.987179 to 1.653846, while retrieval remained 53 of 53 for both runners. The
[paired shape table](../../evals/rag-optimization/2026-08-16-t4-attempt-3.md) records 11 cases that
improved, 26 that stayed level, and two that got worse by one position each. The largest gain was
`t0_current_refund_over_archived`, from rank 5 to rank 2. The largest loss was
`ans_dunning_update_card`, from rank 1 to rank 2. No wanted chunk left the window. The only wanted
chunk near its edge moved inward from rank 8 to rank 7, and all 106 paired pass and fail records
were unchanged.

## Alternatives considered

- **Keep plain chunks for every Chroma load** — rejected for the measured local embedding model
  because the agreed adoption measure improved and no wanted chunk left the answer window. Plain
  chunks remain the omitted hash-mode behavior because the summary file made that result worse.
- **Keep the filename-based score adjustment** — rejected before adoption. It stored one policy
  replacement fact in both data and code, so each new replacement required a release. A test could
  catch disagreement between the two copies but could not remove the second place to edit.
- **Stop after replacement ordering or rank fusion** — rejected because both rules remain useful,
  but the third attempt improved the selected mean again and had fewer, smaller losses than attempt
  2. Each step was measured from a different starting mean, so the sizes of their mean improvements
  are not compared. The three changes work at different points and can remain together.
- **Split documents into paragraphs** — measured but not adopted. A temporary 95-chunk index put
  the answering paragraph at rank 3, but adopting that split would renumber stored chunk ids and
  require changing the frozen labels. ADR-0017 records the throwaway measurement.
- **Use person-written summaries** — supported by the file format but not selected by this result.
  The measured file was written by one model, so a person-written file would be a different
  experiment.

## Consequences

- A local-embedding Chroma load, including an eval reload made with `EMBEDDINGS=local`, now uses
  the checked-in summary file. A person must ask for `--no-chunk-summaries` to reproduce its plain
  comparison load. The container build does not set `EMBEDDINGS`, so it continues to bake a plain
  hash-mode index into the image.
- Search still returns the original policy text with one model-written line in front. Saved eval
  records keep that exact text so later review sees what the answerer saw.
- The result describes one small synthetic corpus, one embedding model, and summaries written by
  one model on one day. Different lines can produce different rankings and need another measured
  comparison before they replace this file.
- The fast hash stand-in ranks the summary file worse than its plain load. The adoption decision
  rests on the local-model reports, so the hash default remains plain and an automated test keeps
  that behavior from drifting.
- PostgreSQL does not receive the adopted lines today and does not save a completed load record.
  A later change must add those load details before PostgreSQL can accept a summary file.
