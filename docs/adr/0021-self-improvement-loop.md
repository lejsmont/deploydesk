# ADR-0021: Keep diagnosis and review changes as saved files

- **Status:** Accepted
- **Date:** 2026-08-19
- **Builds on:** ADR-0015 and ADR-0016 for saved judge input

## Context

The eval JSONL now keeps the trace, code checks, and the answer that a person or the offline judge
reviewed. A failed case can therefore be classified from saved facts, but nothing previously joined
that classification to a review request, the human decision, the applying commit, and a later
measurement. The request-time approval table is not the right home: it controls account changes
while a customer waits, whereas repository changes already require a human review and commit.

## Decision

Use rule-based diagnosis over the saved eval and judge JSONL files. Write each requested repository
change as JSON plus Markdown under `dev/proposals/`, with one of five reviewed change kinds, the
evidence fields, and the patch a reviewer will apply. Keep the human commit as the approval point.
Record each lifecycle step in `dev/loop/ledger.jsonl`; each command adds a new row and rejects a
skipped or repeated transition. A re-test row reads before and after JSONL files to save both
aggregate rates and the case ids whose pass result changed.

## Alternatives considered

- **Ask a model to classify failures** — rejected because the needed signals are already saved,
  while a model could give a different class for the same files and add another paid call.
- **Reuse the request-time approval table** — rejected because a repository patch is not an
  account action, and it would put development review data in the service database.
- **Let a tool apply source changes or edit eval labels** — rejected because it would bypass the
  reviewer and could change the comparison set used to measure the patch.

## Consequences

- A reviewer can inspect the source fields, patch, commit, and re-test without a running service
  or database.
- The process cannot apply its own patch, edit an earlier ledger row, or change evaluation labels.
- A real lifecycle still needs a person to approve the patch and run the paid live evaluation.
