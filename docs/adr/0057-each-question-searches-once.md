# ADR-0057: Each question searches at most once

- **Status:** Accepted
- **Date:** 2026-11-29

## Context

DeployDesk answers from **chunks**, the short parts of the policy documents that its search
returns. The **answer model**, the language model that drafts each answer, writes a draft from
them. Then the **check**, the code that reads each draft, tests its citations. A draft that fails
gets one **repair**: the check asks the answer model once more to fix it.

Two routes sent a question back to Plan the next step, the step that chooses the next look-up,
search or draft, for more evidence:

- the check, when a draft still cited a chunk that the search hadn't returned after its repair,
  or cited none without handing off ([ADR-0011](0011-runtime-validator.md));
- **answer review**, the optional step where a second language model, the **answer-review
  model**, reads each checked draft. Each time it reads one is a **reading**. Its verdict
  `insufficient_evidence`, "not enough evidence", on the first reading sent the question back
  ([ADR-0034](0034-review-after-code-checks.md)).

Both routes set the chunks aside, so planning searched again. The search words come from the
question and the account look-ups, and neither had changed. Nor had the index. So the second
search returned the same chunks, in the same order.

The saved runs in `evals/results/` show it. Of 2,829 saved traces, 9 searched twice, the last on
2026-09-20. All 9 used the same words and found the same chunks. After the check, in 6 runs, the
new draft passed 3 times and handed off once, and 2 runs declined. After answer review, in 3 runs,
every question declined after its second reading anyway. The reference run of 2026-11-05 is the
3 runs of the frozen 53 eval questions kept to compare scores. None of its questions took either
route.

## Decision

Each question searches at most once: the answer model redrafts from the chunks already found when the
check sends a draft back, and DeployDesk declines at once on answer review's verdict
`insufficient_evidence`.

**After the check.** When a draft and its repair still fail the citation check, the question
goes back to Plan the next step, as before. That step now asks for a new draft from the same
chunks and look-up results. It runs no search or look-up. So only the draft limit decides: a new
draft while fewer than 3 have been written, and otherwise a **decline**, with the check's reason.
A decline is DeployDesk's fixed reply that it can't answer, which also hands the question off.
Each new draft still gets its own repair.

**After answer review.** The verdict `insufficient_evidence` declines on either reading, with the
fixed reply for missing evidence. The verdict "revise" is unchanged: after the first reading, while
a draft is left, the answer model rewrites the draft once from answer review's reason, and a second
reading follows.

**What stays the same.** DeployDesk's prompt files, the search and its settings, the limits, the
time budget and the replies' texts.

**What it records.**

- The **trace**, DeployDesk's record of one answer, holds at most one search. Its
  `iteration_causes`, why each search or look-up ran, now records only `planner_fetch`, an
  ordinary step. A saved answer that records `validator_rejection` or
  `review_evidence_request` as a cause, or two searches, still loads.
- The **step events**, the messages the demo site's player reads, lose the path
  `review-asks-evidence`. A draft sent back takes the arrows `check-plan`, then `plan-draft`.

**What it removes.** The retry state that set the chunks aside, the planner's refusal to draft
before a new search, and answer review's route back to planning.

**Edge cases.**

- A draft that fails, with its repair, and a new draft that passes: one search, two drafts, an
  answer. Test:
  `tests/test_answer.py::test_answer_graph_redrafts_from_the_same_chunks_after_a_failed_repair`.
- Three drafts that each fail after their repair: one search, three drafts, three repairs, a
  decline. Test:
  `tests/test_request_calls.py::test_graph_counts_drafts_repairs_and_http_attempts_at_six_call_limit`.
- `insufficient_evidence` on the second reading, after a revision, declines as before. Test:
  `tests/test_answer_review.py::test_hostile_review_revises_once_then_reaches_terminal_abstain`.
- ADR-0056's edge case, a search with no chunks after answer review asked for more evidence,
  can't happen now. This change removes its test.

## Before and after

```mermaid
---
title: Before - a draft sent back for more evidence
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: Planning starts a search, and the answer model writes a draft. The check sends a draft whose evidence is still missing back to planning, which sets the chunks aside and searches again. Answer review's not-enough-evidence verdict on its first reading does the same. Other verdicts with no tries left decline.
  plan["Plan the next step"]
  search["Search the policies"]
  draft["Write a draft"]
  check["Check the result"]
  review["Review, if switched on"]
  decline["Decline"]
  plan -- "No search yet" --> search
  search -- "Chunks" --> plan
  plan -- "Search done" --> draft
  draft --> check
  check -- "Evidence missing, tries left:<br>chunks set aside" --> plan
  check --> review
  review -- "Not enough evidence,<br>first reading" --> plan
  review -- "No tries left" --> decline
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class plan,check,review focus
  class search,draft,decline container
```

```mermaid
---
title: After - a draft sent back for more evidence
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: Planning starts a search, and the answer model writes a draft. The check sends a draft whose evidence is still missing back to planning, which asks for a new draft from the same chunks. Answer review's not-enough-evidence verdict goes straight to the decline, as does any verdict with no tries left.
  plan["Plan the next step"]
  search["Search the policies"]
  draft["Write a draft"]
  check["Check the result"]
  review["Review, if switched on"]
  decline["Decline"]
  plan -- "No search yet" --> search
  search -- "Chunks" --> plan
  plan -- "Search done" --> draft
  draft --> check
  check -- "Evidence missing,<br>a draft left" --> plan
  check --> review
  review -- "Not enough evidence,<br>or no try left" --> decline
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class plan,check,review focus
  class search,draft,decline container
```

Planning no longer sets the chunks aside. The answer model redrafts from the same chunks, and
"not enough evidence" goes straight to the decline.

## Worked example

### A question that no policy covers, with answer review on

It shows what the second search cost: the earlier recording of this question spent a second
search, draft and reading on the same chunks.

```mermaid
sequenceDiagram
  accDescr: A support agent asks who DeployDesk's SOC 2 auditor was last year. Planning starts the search, which finds 8 chunks, none about an auditor. The answer model writes a draft that hands off. The check passes it. The answer-review model gives not enough evidence. DeployDesk declines at once with the fixed reply for missing evidence.
  actor Agent as Support agent
  participant Plan as Plan the next step
  participant Search as Search the policies
  participant Draft as Write a draft
  participant Check as Check the result
  participant Review as Review, if switched on
  participant Decline
  Agent->>Plan: Who was DeployDesk's SOC 2 auditor last year?
  Plan->>Search: No search has run yet
  Search-->>Plan: 8 chunks, none about an auditor
  Plan->>Draft: The search has run
  Draft->>Check: A draft that hands off and cites no chunk
  Check->>Review: The draft passes
  Review->>Decline: Not enough evidence
  Decline-->>Agent: The fixed reply for missing evidence
```

1. A support agent asks: "Who was DeployDesk's SOC 2 auditor last year?" Answer review is on,
   with `claude-opus-5-5` as the answer-review model.
2. Plan the next step finds no customer or invoice id, so it starts the search. The search
   returns 8 chunks about billing roles, refunds, taxes and payments. None mentions an auditor.
3. The answer model, `claude-sonnet-5-5`, writes a draft that hands off and cites no chunk. The
   check passes it, because a draft that hands off may cite none.
4. The answer-review model reads the draft beside the chunks and gives `insufficient_evidence`.
   Its reason says that no chunk mentions SOC 2, audits or auditors.
5. DeployDesk declines at once. The trace records one search, one draft call and one review
   call, the final decision `abstained`, and the reason `review_rejected`.
6. The agent reads: "I do not have the retrieved policy evidence required to answer this safely.
   This needs escalation to a human billing specialist."

The demo site's recording of this run, made on 2026-11-29 at commit `2282601`, took 7 arrows and
cost $0.035363. The recording made on 2026-11-28, before this decision, took 13 arrows and cost
$0.066926. It searched again with the same words, found the same 8 chunks, drafted and read once
more, and declined with the same reply.

Test: `tests/test_step_events.py::test_first_review_with_insufficient_evidence_declines`. It asks
another question, with stand-in models, and checks one search, one draft call, one review call,
the decline's reply and the arrow `review-decline`.

## Alternatives considered

- **Search again with other words, or ask for more chunks.** That could find new evidence, but
  it is a new behavior with its own cost, and nothing has measured it.
- **Decline at once after a failed repair, too.** In the 6 saved runs, the new draft passed 3
  times and handed off once. Declining would have lost those.
- **Send "not enough evidence" back for a new draft, as "revise" does.** The new draft would read
  the same chunks, which answer review has just found lacking.
- **Keep the second search.** It costs a search, and with answer review on, a draft and a
  reading, for chunks that DeployDesk already has.

## Consequences

- Each question searches at most once. With answer review on, "not enough evidence" on the first
  reading no longer costs a second search, draft and reading.
- No new reference run is needed, because none of its questions took either route.
- A draft that rightly hands off still declines when answer review gives "not enough evidence".
  This decision doesn't change that; the milestone 12 guide carries it to a later ring.
- Revisit this if DeployDesk gets a way to search with other words. A second search could then
  find chunks that the first missed.
