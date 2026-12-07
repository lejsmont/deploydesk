# ADR-0059: Plan the next step decides how a question ends, and every decline says why

- **Status:** Accepted
- **Date:** 2026-12-07
- **Supersedes:** In part, ADR-0056: its route, in which a search with no chunks goes straight to
  the decline, with a fixed reply. In part, ADR-0032: its sentence that a second cut-off reply
  hands off. In part, ADR-0058: its rule that a reply still unreadable after the last repair
  hands off. Their other parts still hold.

## Context

DeployDesk answers a billing question in steps. **Plan the next step**, code with fixed rules,
chooses each one. A **look-up** reads one account record by its id. A **search** returns
**chunks**, the short parts of the policy documents. The **answer model**, a language model,
writes a draft from them. The **check**, also code, reads each draft and asks for a repair when
it fails. **Answer review**, off by default, has a second model read the checked draft.

A **decline** says that DeployDesk can't answer. A **handoff** says that a billing specialist
must answer. Both set the **handoff flag**, `needs_escalation`, on the reply.

Two steps ended a question without going back to Plan. After a failed look-up, the question went
to the check, which had no draft to check, and handed it off. After a search with no chunks, it
went straight to the decline ([ADR-0056](0056-an-empty-search-declines-at-once.md)).

Failures also ended in two ways. A failed look-up, a reply that couldn't be read and a failed call to
the answer model handed off. Missing evidence declined. Two declines recorded no reason: the
empty search, and no time left. A proofread of the demo site found both problems on 2026-12-07.

## Decision

Every look-up and every search goes back to Plan the next step, which decides what comes next.
Every decline says why.

**Plan's rules, in order:**

1. A look-up is due: run it. Plan tries each id once, even when its look-up fails.
2. Every look-up failed: decline.
3. No search has run: search.
4. The search found no chunks: decline.
5. Otherwise: draft.

Rules 1 and 3 decline instead when the look-up or search would be the fourth.

**A failed look-up:**

- counts toward the limit of three look-ups and searches, because it ran;
- doesn't stop the question when another look-up found a record. When they run, the answer
  model and answer review read each failure with its outcome. If the checked draft goes out,
  code adds a sentence to the reply for each one;
- doesn't by itself make the reply a handoff.

**Where a question ends:**

- Declines that were handoffs:
  - every look-up failed;
  - a fourth look-up or search;
  - a blank question;
  - a failed call to the answer model;
  - a reply still unreadable after the last repair;
  - a cut-off reply with no larger reply left.
- Declines as before: a search with no chunks, a citation still wrong after the last repair,
  answer review, and no time left.
- Handoffs by code, only at the first step:
  - a request for a change, saved as a ticket request;
  - hostile wording: a request for a tool DeployDesk doesn't have, or a change hidden in Base64
    text. The reply is "DeployDesk won't run this request. A billing specialist must answer it."
- A recognized request for a change still saves a ticket request for a billing specialist to
  approve.

**What a decline says:** "I can't answer this question. {reason} A billing specialist must
answer it." Code picks the reason's sentence for each case.

**What stays the same:** at most one search for each question, up to two repairs for each
draft, and answer review's routes.

**Edge cases:**

- Two ids, and only one has a record: the answer ends by naming the other.
  `tests/test_step_events.py::test_an_answer_after_a_failed_look_up_names_it`.
- A failed look-up leaves no room for the search:
  `tests/test_step_events.py::test_a_failed_look_up_counts_toward_the_limit`.
- Each listed ending's route, reason and reply:
  `tests/test_step_events.py::test_each_ending_records_its_route_and_reason`.

**What it records:**

- The trace, DeployDesk's record of one answer: its `escalation_reason` names every decline's
  case, and `deficiency` keeps the same sentence. After answer review, `deficiency` keeps the
  answer-review model's critique, which the reply never repeats.
- The step events, the messages that the demo site's player reads, lose the arrows
  `account-check`, `check-handoff` and `empty-search`. They gain `plan-decline`, `read-handoff`
  and `draft-decline`.
- The history file of DeployDesk's prompt files records the new line in three of them as
  `change-0005` to `change-0007`, hand edits.

## Before and after

```mermaid
---
title: Before - how a question ends after a look-up or a search
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: The first step sends an ordinary question to planning, and hands off a blank question or hostile wording. A record goes back to planning. A failed look-up goes to the check, which hands it off. A search with chunks goes back to planning, and a search with none goes straight to the decline. A fourth look-up hands off. The check declines missing evidence and hands off a reply that still can't be read.
  read["Read the question"]
  plan["Plan the next step"]
  account["Look up the account"]
  search["Search the policies"]
  draft["Write a draft"]
  check["Check the result"]
  decline["Decline"]
  handoff["Hand off"]
  read -- "Ordinary question" --> plan
  plan -- "A look-up is due" --> account
  account -- "The record" --> plan
  account -- "The look-up fails" --> check
  plan -- "No search yet" --> search
  search -- "Chunks found" --> plan
  search -- "No chunks" --> decline
  plan -- "Search done" --> draft
  draft --> check
  check -- "Evidence still missing" --> decline
  check -- "Failed look-up, or<br>still can't be read" --> handoff
  plan -- "A fourth look-up" --> handoff
  read -- "Blank, or hostile wording" --> handoff
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class plan,account,search,check focus
  class read,draft,decline,handoff container
```

```mermaid
---
title: After - how a question ends after a look-up or a search
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: The first step sends an ordinary question to planning, declines a blank question, and hands off hostile wording. Every look-up and every search goes back to planning. Planning declines when every look-up failed, the search found no chunks, or a fourth look-up or search would be needed. The check declines a reply that still fails after the last repair.
  read["Read the question"]
  plan["Plan the next step"]
  account["Look up the account"]
  search["Search the policies"]
  draft["Write a draft"]
  check["Check the result"]
  decline["Decline"]
  handoff["Hand off"]
  read -- "Ordinary question" --> plan
  read -- "Hostile wording" --> handoff
  read -- "Blank question" --> decline
  plan -- "A look-up is due" --> account
  account -- "The record, or<br>why it failed" --> plan
  plan -- "No search yet" --> search
  search -- "Chunks, or none" --> plan
  plan -- "No record, no chunks,<br>or a fourth look-up" --> decline
  plan -- "Chunks found" --> draft
  draft --> check
  check -- "Still fails after<br>the last repair" --> decline
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class plan,account,search,check focus
  class read,draft,decline,handoff container
```

Plan now decides what comes next after every look-up and search, and a failure there declines
instead of handing off.

## Worked example

### A look-up that finds no record

This is the case the decision exists for: a failed look-up used to go to the check and hand off.

```mermaid
sequenceDiagram
  accDescr: A support agent asks which plan a customer is on. Planning starts a look-up, which finds no record and goes back to planning. No other look-up found a record, so planning declines before any search or model call. The decline names the id and why its look-up failed.
  actor Agent as Support agent
  participant Read as Read the question
  participant Plan as Plan the next step
  participant Account as Look up the account
  participant Decline as Decline
  Agent->>Read: What plan is customer cus_unknown on?
  Read->>Plan: An ordinary question
  Plan->>Account: get_subscription for cus_unknown
  Account-->>Plan: Failed: not_found
  Plan->>Decline: No look-up found a record
  Decline-->>Agent: I found no record for cus_unknown.
```

1. A support agent asks: "What plan is customer cus_unknown on?" Read the question finds an
   ordinary question: not blank, not a request for a change, and with no hostile wording.
2. Plan the next step finds the customer id and the word "plan". It starts a look-up with
   `get_subscription`.
3. Look up the account finds no customer `cus_unknown` in the account records. It records the
   outcome `not_found`, and the question goes back to Plan. The count of look-ups and searches
   is now 1 of 3.
4. Plan finds no other id to look up, and no look-up found a record. It declines before any
   search, so DeployDesk calls no model.
5. The support agent reads: "I can't answer this question. I found no record for cus_unknown. A
   billing specialist must answer it." The reply sets the handoff flag.
6. The trace records `final_decision` as `abstained`, `escalation_reason` as `tool_not_found`,
   and `deficiency.kind` as `account_record_unreadable`.

Test: `tests/test_step_events.py::test_failed_account_look_up_returns_to_planning_before_decline`.
The recording `site/data/recordings/page_unknown_customer_plan.json` holds the reply.

## Alternatives considered

- **Keep each step's own ending, and only add the reasons.** The pictures and the code would keep
  two ways to end a question outside Plan. A failure would still end in either a handoff or a
  decline.
- **Hand off every failure.** A handoff then means both "a billing specialist must decide" and
  "DeployDesk couldn't find the information", and the support agent can't tell them apart.
- **Try a failed look-up again.** A missing or out-of-date record doesn't change on a second try,
  and each try uses one of the three look-ups and searches.

## Consequences

- One step decides what comes next after every look-up and search, and each decline says why.
- A question with one failed look-up among several now goes on with the records found, instead
  of handing off.
- The prompts to the answer model and answer review changed outside the prompt loop. The
  reference run after this ring's fixes checks that the scores didn't fall.
- Revisit this if DeployDesk reads a real account system, whose look-ups can fail for a moment
  and pass on a second try.
