# ADR-0058: A failed reply gets up to two repairs, each told the check's reason

- **Status:** Accepted
- **Date:** 2026-12-06
- **Supersedes:** In part, ADR-0057 (its part "After the check": the new draft from the same
  chunks). Its rule for answer review still holds.

## Context

DeployDesk answers from **chunks**, the short parts of the policy documents that its search
returns. The **answer model**, the language model that drafts each answer, writes a draft from
them. The **check**, the code that reads each reply, tests its form and its citations. When a
reply fails, the check asks the answer model to fix it: that call is a **repair**.

Until now, each draft got one repair. When the repaired reply still cited a chunk that the search
hadn't returned, or cited none without handing off, the question went back to planning:

- [ADR-0011](0011-runtime-validator.md) sent it back for a second search.
- [ADR-0057](0057-each-question-searches-once.md) removed that search, because it always found
  the same chunks. It kept a **new draft** from those chunks, up to three drafts.

The new draft sent the first draft's prompt again, unchanged. It had no new evidence, and no word
on what had failed. The repair's own note was one fixed sentence, which didn't describe a reply
that cites nothing. ADR-0057 counted 6 saved runs out of 2,829 traces that took this route. The
new draft passed 3 times and handed off once. Nothing compared it with a second repair.

## Decision

When a reply fails the check, each draft gets up to two repairs, and each repair says why the
reply failed. The check no longer starts a new draft.

**What a repair sends:**

- the draft's own prompt: the question, every chunk and every look-up result;
- the latest failed reply, and no earlier one;
- the check's reason for that reply.

**The reason** is one of four texts that code writes:

- the cited chunks that the search didn't return;
- that the reply cites no chunk and doesn't hand off;
- the fields that don't fit the answer's form;
- that the reply isn't valid JSON.

**After the last repair:**

- if the reply still can't be read, code hands the question off;
- if its evidence is still missing, DeployDesk declines: it says it can't answer.

**What stays the same:**

- Each question searches at most once.
- A reply cut off at its length limit gets no repair and no reason. In place of a repair, the
  check asks again with a larger reply limit, at most once for each question.
- Answer review, when it is on, can ask for one revision. The revision gets its own repairs.
- The time budget, and at most 6 calls to the answer model for each question.

**Safeguards:**

- The chunk ids in a reason come from the model's reply, so the prompt escapes them, as it
  escapes the reply.
- A reason never copies the reply's text beyond those ids.

**Edge cases:**

- Both repairs fail, and the reply still can't be read, or still cites a chunk the search didn't
  return: `tests/test_step_events.py::test_after_the_last_repair`.
- No time is left for the second repair, so DeployDesk declines:
  `tests/test_step_events.py::test_deadline_stops_the_second_repair`.
- A revision's replies keep failing, so it gets 2 repairs and declines:
  `tests/test_answer_review.py::test_revision_gets_its_repairs_then_declines`.

**What it records:**

- The trace, DeployDesk's record of one answer, counts up to 2 repair calls for each draft.
- The step events lose the arrow `check-plan` and the field `loop_again_rule`. A rejected
  reply's `repair_reason` names the failed rule instead. Recordings that hold the old field
  still load.
- The history file of DeployDesk's prompt files records the new `answer_repair.txt` as
  `change-0004`, a hand edit.

## Before and after

```mermaid
---
title: Before - a reply that fails the check
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: The answer model writes a draft, and the check reads it. A reply that fails gets one repair. If its evidence is still missing and a draft is left, the question goes back to planning, which asks for a new draft from the same chunks. With no draft left, DeployDesk declines. A reply that still can't be read is handed off.
  plan["Plan the next step"]
  draft["Write a draft"]
  check["Check the result"]
  repair["Repair"]
  review["Review, if switched on"]
  decline["Decline"]
  handoff["Hand off"]
  plan -- "Search done" --> draft
  draft --> check
  check -- "Fails, no repair yet" --> repair
  repair --> check
  check -- "Evidence missing,<br>a draft left" --> plan
  check -- "Evidence missing,<br>no draft left" --> decline
  check -- "Still can't be read" --> handoff
  check --> review
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class plan,check,repair focus
  class draft,review,decline,handoff container
```

```mermaid
---
title: After - a reply that fails the check
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: The answer model writes a draft, and the check reads it. A reply that fails gets a repair that names the reason, up to two for each draft. If its evidence is still missing after the last repair, DeployDesk declines. A reply that still can't be read is handed off. Nothing goes back to planning.
  plan["Plan the next step"]
  draft["Write a draft"]
  check["Check the result"]
  repair["Repair"]
  review["Review, if switched on"]
  decline["Decline"]
  handoff["Hand off"]
  plan -- "Search done" --> draft
  draft --> check
  check -- "Fails, a repair left:<br>sends the reason" --> repair
  repair -- "Repaired reply" --> check
  check -- "Evidence still missing<br>after the last repair" --> decline
  check -- "Still can't be read<br>after the last repair" --> handoff
  check --> review
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class plan,check,repair focus
  class draft,review,decline,handoff container
```

A failed reply now stays in the check, with a second repair and a reason, instead of going back
to planning for a new draft.

## Worked example

### A draft that cites a chunk the search didn't return

This is the case the decision exists for: the evidence is there, and only the citation is wrong.

```mermaid
sequenceDiagram
  accDescr: A support agent asks when a late fee applies to an invoice paid by bank transfer. Planning starts the search. The answer model writes a draft that cites a chunk the search didn't return. The check sends a repair with the reason, and the repaired reply cites it again. The check sends a second repair with the same reason. That reply cites only a chunk the search returned, so it passes and goes out.
  actor Agent as Support agent
  participant Plan as Plan the next step
  participant Search as Search the policies
  participant Draft as Write a draft
  participant Check as Check the result
  participant Model as Answer model
  Agent->>Plan: When does a late fee apply to a bank-transfer invoice?
  Plan->>Search: No search has run yet
  Search-->>Plan: Chunks, late-payment-fees.md::chunk-1 among them
  Plan->>Draft: The search has run
  Draft->>Model: The draft prompt
  Model-->>Check: A draft that also cites late-payment-fees.md::chunk-9
  Check->>Model: Repair 1: the prompt, the reply, the reason
  Model-->>Check: A reply that still cites chunk-9
  Check->>Model: Repair 2: the prompt, the latest reply, the reason
  Model-->>Check: A reply that cites only chunk-1
  Check-->>Agent: The answer, citing late-payment-fees.md::chunk-1
```

1. A support agent asks: "When does a late fee apply to an invoice paid by bank transfer?"
   Answer review is off, as it is by default.
2. Plan the next step finds no customer or invoice id, so it starts the search. Among the chunks
   it returns is `late-payment-fees.md::chunk-1`. That chunk says a late fee applies to an
   invoice paid by bank transfer that is still unpaid 30 days after its due date.
3. The answer model, `claude-sonnet-5-5`, writes a draft. It cites `late-payment-fees.md::chunk-1`
   and `late-payment-fees.md::chunk-9`. The search didn't return the second.
4. Check the result sends a repair. The reason reads: "The response cites chunks that are not in
   the context: late-payment-fees.md::chunk-9 (late-payment-fees.md)".
5. The repaired reply still cites chunk-9. The check sends a second repair, with the same reason
   and only this latest reply.
6. The second repaired reply cites only chunk-1, and passes. It goes out as the answer. The trace
   counts 1 draft call and 2 repair calls, and the check's verdict `sufficient`.

Test: `tests/test_step_events.py::test_second_repair_can_pass`. It pins a shorter question and a
search that returns one chunk.

## Alternatives considered

- **Keep the new draft, and give it the check's reason.** It would then be a second repair that
  throws its failed reply away, at the cost of up to 2 calls.
- **Keep the new draft as it was** ([ADR-0057](0057-each-question-searches-once.md)). It costs up
  to 2 calls for each try, and tells the answer model nothing about what failed.
- **Decline after one failed repair.** ADR-0057 rejected it: in its 6 runs, a second try passed 3
  times and handed off once.
- **Search again with other words.** That could find new evidence, but it is a new behavior that
  nobody has measured.

## Consequences

- A second try costs 1 call, not up to 2, and the check tells the answer model what to fix.
- The check never sends a question back to planning, so the loop and its pictures lose a route.
- Nobody has measured the gain. The route is rare: none of the frozen 53 eval questions took it in the
  reference run of 2026-11-05.
  The reference run after this ring's fixes checks that the scores didn't fall.
- `answer_repair.txt`, one of DeployDesk's prompt files, changed outside the prompt loop.
- Revisit this if saved runs show second repairs failing where a fresh draft would have passed.
  Revisit it, too, if DeployDesk gets a way to search with other words.
