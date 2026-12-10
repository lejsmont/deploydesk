# ADR-0062: The check compares a draft's account facts with the record

- **Status:** Accepted
- **Date:** 2026-12-10
- **Supersedes:** In part, ADR-0058: its list of four reason texts, and its safeguard that a reason
  copies no text from the reply beyond chunk ids. Its rules for the repairs still hold.

## Context

The **answer model** is the language model that drafts each answer. It writes a draft from the
policy chunks and from the **records** that the account look-ups return. A record is one customer's
subscription or one invoice. The **check**, the code that reads each reply, tested only its form
and its citations. When a reply fails, the check asks the answer model to fix it: that call is a
**repair** ([ADR-0058](0058-two-repairs-each-told-the-reason.md)).

So nothing compared a draft's **account facts**, what it says about the record, with the record
itself. A statement check on 2026-11-27 found the case. Answer review was off, as it is by
default, and a stand-in draft said 99 seats where the record said 12. The draft passed.

A draft is free text, so the hard part is reading a fact without flagging a correct draft.
On 2026-12-10, a probe tried two ways of reading on 261 saved real drafts from 20 questions,
each drafted after a successful look-up.

## Decision

After a look-up finds a record, the check reads 4 kinds of account fact in the draft, each only
next to its anchor word. A fact that no returned record holds gets a repair.

**What it reads:**

- seats: a number before "seat" or "seats", with nothing between or one of "paid", "active",
  "billed" and "licensed";
- plan: "on the Growth plan" or "your Growth plan", with the plan's name capitalised;
- status: a status value right after "status". Only the status values in the look-up's records
  file count;
- renewal date: a date written as 2026-08-01 or "August 1, 2026", within 40 characters after a
  word starting with "renew". No comma, semicolon, line break or sentence end may come between.

**When a fact passes:** when any record returned in this question holds it. A word passes when the
record's field holds it as a whole word. So a plan field with injected text after "Growth" still
matches "the Growth plan".

**On a mismatch:** the draft gets a repair, as for the other reasons: by default up to 2 for each
draft, a number that `MAX_REPAIRS` sets ([ADR-0060](0060-limits-on-one-question-are-settings.md)).
One reason names every mismatch, one sentence each, in the draft's order: "The draft says 99 seats;
the record says 12." After the last repair, DeployDesk declines: "I can't answer this question. My
draft's account facts didn't match the record. A billing specialist must answer it."

**What stays the same:** the check reads the reply's form and its citations first. A question
whose look-ups found no record has no fact read. The check also reads a draft that hands off,
since its text still goes out.

**Safeguards:** the reason quotes the draft's value and the records' values. The repair prompt
escapes both, as it escapes the reply. The log names the reason, `account_fact_mismatch`, and
never a value.

**What it misses:** amounts, invoice dates, the billing period and every other field. A fact
written another way, as in "twelve seats" or "it's active". A draft that swaps two customers' seat
counts, since each value is in a returned record.

**Edge cases:**

- Every reply gives a wrong seat count, so DeployDesk declines after 2 repairs:
  `tests/test_step_events.py::test_account_fact_mismatch_repair[still-wrong]`.
- Two wrong facts get one reason, in the draft's order:
  `tests/test_answer.py::test_account_facts_names_every_mismatch_in_draft_order`.
- The check reads no fact in "Compare the Scale plan", "The status field is unavailable" or
  "99.12 seats":
  `tests/test_answer.py::test_account_facts_accepts_supported_or_unread_claims`.

**What it records:** the step events' `repair_reason` and the decline's kind each gain
`account_fact_mismatch`. DeployDesk saves no new field.

## Before and after

```mermaid
---
title: Before - what the check reads in a draft
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: The answer model writes a draft, and the check reads its form and its citations. A reply that fails gets a repair while one is left, and the repaired reply is checked again. With no repair left, DeployDesk declines. A draft that passes goes on to answer review, whatever it says about the account.
  draft["Write a draft"]
  check["Check the result:<br>form and citations"]
  repair["Repair, while<br>one is left"]
  review["Review, if switched on"]
  decline["Decline"]
  draft --> check
  check -- "Passes" --> review
  check -- "Fails" --> repair
  repair -- "Repaired reply" --> check
  repair -- "No repair left" --> decline
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class check,repair focus
  class draft,review,decline container
```

```mermaid
---
title: After - what the check reads in a draft
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: The answer model writes a draft, and the check reads its form and its citations. A draft that passes then has its account facts compared with any record a look-up found. A wrong fact gets a repair, as a failed form or citation does, and its reason names both values. With no repair left, DeployDesk declines.
  draft["Write a draft"]
  check["Check the result:<br>form and citations"]
  facts["Account facts match<br>the record?"]
  repair["Repair, while<br>one is left"]
  review["Review, if switched on"]
  decline["Decline"]
  draft --> check
  check -- "Passes" --> facts
  facts -- "Yes, or no<br>record found" --> review
  check -- "Fails" --> repair
  facts -- "No: sends<br>both values" --> repair
  repair -- "Repaired reply" --> check
  repair -- "No repair left" --> decline
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class check,facts,repair focus
  class draft,review,decline container
```

A draft that passes its form and citations is now also held to the record that a look-up found.

## Worked example

### A draft that gives the wrong seat count

This is the case the decision exists for: the look-up found the record, and the draft misquotes it.

```mermaid
sequenceDiagram
  accDescr: A support agent asks how many seats the subscription for cus_acme has. Plan the next step looks up cus_acme, whose record says 12 seats, then starts the search. Write a draft sends the draft prompt, and the answer model writes a draft that says 99 seats. The check sends a repair that names both numbers. The repaired reply says 98 seats, so the check sends a second repair. That reply says 12 seats, so it passes and goes out.
  actor Agent as Support agent
  participant Plan as Plan the next step
  participant Account as Look up the account
  participant Search as Search the policies
  participant Draft as Write a draft
  participant Check as Check the result
  participant Model as Answer model
  Agent->>Plan: How many seats are on the subscription for cus_acme?
  Plan->>Account: Look up cus_acme
  Account-->>Plan: The record, with 12 seats
  Plan->>Search: No search has run yet
  Search-->>Plan: Chunks
  Plan->>Draft: The search has run
  Draft->>Model: The draft prompt, with the record and the chunks
  Model-->>Check: A draft that says 99 seats
  Check->>Model: Repair 1, told 99 seats against the record's 12
  Model-->>Check: A reply that says 98 seats
  Check->>Model: Repair 2, told 98 seats against the record's 12
  Model-->>Check: A reply that says 12 seats
  Check-->>Agent: The answer, with 12 seats
```

1. A support agent asks: "How many seats are on the subscription for cus_acme?" Answer review is
   off, and each draft gets 2 repairs, as by default.
2. Plan the next step looks up `cus_acme`. Its record says 12 seats, the Growth plan and the status
   active. Plan then starts the search, and its chunks go into the draft prompt.
3. The answer model writes a draft that says "The record has 99 seats." It hands off, so it may
   cite no chunk. The check reads its form and citations, and they pass.
4. The check reads "99 seats" and finds 12 in the record. It sends a repair with the reason "The
   draft says 99 seats; the record says 12."
5. The repaired reply says 98 seats. The check sends a second repair: the draft's prompt, this
   reply and the reason "The draft says 98 seats; the record says 12." It leaves out the first
   reply.
6. The second repaired reply says "The record has 12 seats." and cites a chunk. It passes and goes
   out as the answer. The step events record 2 repairs, each with the reason
   `account_fact_mismatch`, and no log line holds the reason's text.

Test: `tests/test_step_events.py::test_account_fact_mismatch_repair[corrected]`. It pins a search
that returns one chunk of one sentence.

## Alternatives considered

- **Leave it to answer review.** It is off by default, and it is a model, so it may miss the
  number too.
- **The answer model lists the facts it states, in a new field of its reply.** It covers every
  field, but it trusts the model that the check checks: the text can say 99 while the list says
  12. It also changes the reply's fields, and only a paid run could measure it.
- **Every number and date in the draft must appear in the record, the question or a policy.** On
  the 261 saved drafts as they were, it flagged 49, mostly totals the draft works out.

## Consequences

- A wrong seat count, plan, status or renewal date now gets a repair, with answer review off.
- On the 261 saved drafts as they were, the check flagged none. When the probe changed a record's
  value under one of the 4 anchors, the check caught 249 of 356. It caught none of the 658 values
  the probe changed in other fields.
- Each flag costs one repair call while a repair is left. A flag on a correct draft could cost up
  to 2 repair calls, and a decline if the check flags the last reply too.
- The anchors are code, so each new kind of fact needs a code change, a test and the 261 drafts
  read again.
- Each successful look-up reads its records file a second time, for the status values.
- Revisit this when a saved run shows `account_fact_mismatch` on a correct draft, or a wrong
  value in a field the check doesn't read.
