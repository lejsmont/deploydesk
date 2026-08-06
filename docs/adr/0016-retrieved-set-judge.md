# ADR-0016: Judge the retrieved set and saved tool evidence

- **Status:** Accepted; supersedes the input decision in [ADR-0015](0015-offline-llm-judge.md)
- **Date:** 2026-08-05
- **Ring:** Ring 4

## Context

The first offline judge saw only the chunks the agent cited. That view could call an answer
supported when the right passage was retrieved but the agent cited a different passage. It also
had no returned tool data, so it could not judge an answer produced from an account look-up.
Human labels could not be compared with those verdicts because the two reviewers were seeing
different evidence.

## Decision

The judge receives every chunk in `retrieved_chunk_ids` and marks the chunks the agent cited.
It judges that set with the answer and question, while the code-based `retrieval_hit` check
continues to own whether the gold chunk was retrieved. Successful recorded tool calls are
resolved offline from the matching synthetic fixture record using their saved arguments; the
judge never executes a tool and the stored case schema does not grow a second copy of the
payload.

The citation verdict becomes `retrieved_text_supports_answer`, and the tool verdict becomes
`tool_supports_answer`. Each uses `supported`, `unsupported`, or `not_applicable`. The human
worksheet shows the same retrieved chunks, citation marks, and fixture records. The report
publishes the two rates only after their human labels are checked, and keeps the three audit
cases outside both rates in a separate table.

## Alternatives considered

- **Give the judge the full corpus** — rejected because it blurs an agent error into a retrieval
  error. `retrieval_hit` and the later retrieval work already own whether the right chunk was
  fetched.
- **Persist tool payloads in every stored case** — rejected because it changes the retained
  schema and requires a fresh billable eval run before old evidence can be judged.
- **Leave the judge citation-only** — rejected because the T3b citation comparison stays
  impossible and the agent error remains invisible.

## Consequences

- A judge prompt contains about eight retrieved chunks instead of about two cited chunks, so a
  run costs more and carries more untrusted text.
- The judge can separate a retrieved-but-unused passage from a retrieval miss and can inspect
  successful tool answers without running the customer path.
- One human relabeling pass is required before retrieved-text or tool rates are published.
