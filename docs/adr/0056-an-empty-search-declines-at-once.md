# ADR-0056: A search that finds no chunks declines at once

- **Status:** Accepted
- **Date:** 2026-11-23

## Context

DeployDesk answers from **chunks**, the short parts of the policy documents that its search
returns. When a search returned none, DeployDesk still asked the **answer model**, the language
model that drafts each answer, for a draft. The **check**, the code that reads each draft before
it goes out, then found the evidence missing. While the limits allowed, it sent the question back
for another search ([ADR-0011](0011-runtime-validator.md)). That search found nothing again. So up
to 3 paid draft calls were thrown away before DeployDesk **declined**: said that it can't answer,
and that evidence is missing.

A search finds no chunks only when the index holds none, or when the command line asks for 0
chunks or fewer with `--k`. On today's 79 chunks, no question's wording empties it.

## Decision

When a search returns no chunks, DeployDesk declines straight away, with missing evidence, and
makes no model call.

**Scope.** Every search: the first one, and one made after the check or answer review sent the
question back for more evidence. It applies to any search function, including one that a test
passes in.

**What stays the same.**

- The decline's text, and its reason: kind `missing_evidence`, with the detail "No retrieved
  policy evidence covers the requested support information."
- The check still sends a draft back when its citations fail, within the same limits.
- A search that finds chunks goes on to planning, as before.

**What it records.**

- The **trace**, DeployDesk's record of one answer, keeps the search, with no chunks, and the
  decline.
- The search isn't counted in `act_observe_iterations`, the trace's count of searches and
  look-ups. The question ends before the step that counts them, as it does after a failed account
  look-up.
- The **step events**, the messages the demo site's player reads, show Search the policies, then
  Decline. They take a new path that the README's diagram leaves out, `empty-search`. No check
  step runs.

**What it removes.**

- The check's own rule for a search with no chunks, which no question can reach now.
- The exception that made a cut-off reply after an empty search hand off instead of declining
  ([ADR-0032](0032-cut-off-replies-and-repair-allowances.md)). No reply is asked for now.

**Edge cases.**

- An empty search after answer review asked for more evidence declines at once, and the earlier
  review stays in the trace. Test:
  `tests/test_step_events.py::test_empty_retry_search_declines_without_another_model_call`.
- `--k 0` on the command line makes one search, no model call, and a decline. Test:
  `tests/test_cli.py::test_cli_with_zero_retrieval_limit_prints_typed_abstention_trace`.

## Before and after

```mermaid
---
title: Before - a search that finds no chunks
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: Planning starts a search. Its result goes back to planning, with chunks or without. Planning asks the answer model for a draft, and the check reads it. When the search found no chunks, the check sends the question back to planning while tries are left, and declines when none are.
  plan["Plan the next step"]
  search["Search the policies"]
  draft["Write a draft:<br>a paid model call"]
  check["Check the result"]
  decline["Decline"]
  plan --> search
  search -- "Chunks, or none" --> plan
  plan --> draft
  draft --> check
  check -- "No chunks, tries left" --> plan
  check -- "No chunks, no tries left" --> decline
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class search,check focus
  class plan,draft,decline container
```

```mermaid
---
title: After - a search that finds no chunks
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: Planning starts a search. A search that found chunks goes back to planning, which asks the answer model for a draft, and the check reads it. A search that found no chunks goes straight to the decline.
  plan["Plan the next step"]
  search["Search the policies"]
  draft["Write a draft:<br>a paid model call"]
  check["Check the result"]
  decline["Decline"]
  plan --> search
  search -- "Chunks found" --> plan
  search -- "No chunks" --> decline
  plan --> draft
  draft --> check
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class search,check focus
  class plan,draft,decline container
```

The search now decides: with no chunks, the question goes straight to the decline, and the check
never sees it.

## Worked example

### A policy question asked of an index with no chunks

It is the flow this decision exists for: an ordinary question, and nothing to answer it from.

```mermaid
sequenceDiagram
  accDescr: A support agent asks whether a refund is possible after a renewal charge. Planning starts a search. The search asks the Chroma index for candidates and gets none. It records missing evidence and goes straight to the decline. The decline replies that a billing specialist must answer. The answer model is never called.
  actor Agent as Support agent
  participant Plan as Plan the next step
  participant Search as Search the policies
  participant Index as Chroma index, with no chunks
  participant Decline
  Agent->>Plan: Can I get a refund after my renewal charge was captured?
  Plan->>Search: No search has run yet
  Search->>Index: Find 32 candidates
  Index-->>Search: No chunks
  Search->>Decline: Evidence is missing
  Decline-->>Agent: A billing specialist must answer
```

1. A support agent asks: "Can I get a refund after my renewal charge was captured?" The search
   index exists, but holds no chunks.
2. Planning finds no customer or invoice id in the question, and no search yet, so it starts one.
3. The search asks the Chroma index for 32 candidates, four for each of the 8 chunks an answer
   reads. It gets none. The trace records the search with no chunks.
4. The search records the reason, `missing_evidence`, and the question goes straight to the
   decline. The answer model isn't called, so the trace counts no draft call.
5. The decline sets the trace's final decision to `abstained`.
6. The agent reads: "I do not have the retrieved policy evidence required to answer this safely.
   This needs escalation to a human billing specialist."

Before this decision, the same question made 3 searches and 3 draft calls before the same reply.
In that run, the answer model was replaced by a stand-in. Each time, it returned a draft that
hands off and cites no chunk, as the draft prompt asks when the evidence doesn't cover a question.

Test: `tests/test_answer.py::test_empty_chroma_declines_renewal_refund_without_a_model_call`. It
uses the hash search model, the one for tests. With no chunks in the index, the search model
changes nothing.

## Alternatives considered

- **Send the empty search to the check, and decline there without a draft.** The result is the
  same, but the step events would show a check step that checked nothing.
- **Search again before declining.** The same words, on the same index, find the same nothing.
- **Keep the draft, and let the answer model say it can't answer.** That is the old behavior. It
  costs up to 3 draft calls, and the check throws each one away.

## Consequences

- A question asked of an empty index costs no model call, and ends after one search.
- The trace keeps the empty search, but doesn't count it. With `--k 0` and no look-up, the
  command line's trace shows `iterations=0`.
- The check has no rule for an empty search now, and no reply can be cut off after one.
- Revisit this if a question could be answered with no policy chunk, from an account record
  alone. Today, planning always searches before a draft.
