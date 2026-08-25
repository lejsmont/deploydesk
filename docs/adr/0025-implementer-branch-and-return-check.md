# ADR-0025: Keep implementer work on an uncommitted branch until a person reviews it

- **Status:** Accepted
- **Date:** 2026-08-25

## Context

The approved plan is words, but the implementer can write anywhere in the repository. A prompt
cannot stop it from changing the comparison cases or the saved loop history. A new worktree would
also need the local Python environment, vector index, and settings copied before the free checks
could run.

## Decision

`improve brief` writes the planner's exact approved prompt with the saved question and answer,
then starts a clean `fix/<case-id>` branch. The implementer leaves its changes uncommitted.
`improve ingest` reads that working-tree patch, rejects changes under the four protected paths,
refuses a branch that already merged into `master`, runs `make check`, and records the patch and
changed files as an `implemented` event. A person reviews the diff and chooses whether to commit.

## Alternatives considered

- **A separate worktree** — rejected because every fix would have to rebuild local dependencies and
  the search index before its free checks could run.
- **Trust the brief's path list** — rejected because an instruction cannot check the files an
  implementer actually changed.
- **Let the implementer commit** — rejected because it would put the review decision after a new
  repository history entry.

## Consequences

- One fix uses the existing local environment without copying ignored files.
- `ingest` records the actual uncommitted patch, so a later case view can name what the implementer
  returned even before a person commits it.
- `ingest` runs `make check` on the implementer's source and tests before the person reads the
  diff. The protected-path check is not a sandbox, so this is an accepted local contributor risk;
  an outside-code hand-off needs an isolated runner.
- Two simultaneous fixes need a later design; this branch flow starts one fix at a time.
