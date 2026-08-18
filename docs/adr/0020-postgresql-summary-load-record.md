# ADR-0020: Keep one completed-load record with PostgreSQL chunks

- **Status:** Accepted
- **Date:** 2026-08-17
- **Supersedes:** The PostgreSQL limits in ADR-0019. Its Chroma and hash-mode decisions remain.

## Context

ADR-0019 adopted one checked summary line before each chunk for local embeddings. Chroma saves
which file it used beside its index, but PostgreSQL had no matching record. It could not safely
accept the adopted summary file because a later report would not name the text it ranked.

A record belongs to a whole corpus load, not to one chunk. Adding its fields to the chunk table
would repeat the same values for every chunk and would leave nowhere to store a load with no
chunks.

## Decision

PostgreSQL keeps `deploydesk_corpus_chunks_load_record` beside its chunk table. It permits one
row. Each corpus load replaces that row in the same database transaction that replaces the chunks.
The row holds the load name, optional added-file path and SHA-256, embedding model and mode, store
name, and UTC load time.

With local embeddings, both Chroma and PostgreSQL use the adopted summary file by default. Hash
mode stays plain when no summary option is named because the existing comparison did not support
turning that default on. An explicit summary file remains available for a separate comparison.

The eval runner reads the completed record from either store before `--use-loaded-index` runs. It
stops if the record is absent or if its embedding settings disagree with the current command.

The chunk and load tables are created during corpus loading, so this change adds no migration
command. The next PostgreSQL corpus load creates the new table and saves its first row.

## Alternatives considered

- **Keep refusing PostgreSQL summary loads** — rejected because it leaves the deployed store with
  different text from the local-embedding load that was measured.
- **Repeat load fields on every chunk** — rejected because one load fact would have many copies
  and an empty load would have no copy.
- **Put the PostgreSQL record in a local file** — rejected because the file could describe a
  different database from the one that answers the query.
- **Use summaries by default in hash mode too** — rejected because the recorded hash-mode
  comparison performed worse. That mode stays plain until another comparison changes the result.

## Consequences

- Chroma keeps its JSON record beside the local index; PostgreSQL keeps one database row.
- A failed chunk or record write rolls back the complete PostgreSQL load, so a report cannot name
  new metadata for old chunks.
- `make test-pgvector` now uses local embeddings, loads the adopted summary file, and writes a
  PostgreSQL report. A person still runs the Docker command and compares its saved rank evidence
  with the committed local report.
- The container still builds a plain hash-mode local index. It does not claim that the unmeasured
  hash-mode summary input is safe to adopt.
