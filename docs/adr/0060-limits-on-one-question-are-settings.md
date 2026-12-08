# ADR-0060: The limits on look-ups, repairs and revisions are settings, each with a ceiling

- **Status:** Accepted
- **Date:** 2026-12-08
- **Supersedes:** In part, ADR-0059: its rule that look-ups and the search share a limit of
  three. In part, ADR-0058, ADR-0057 and ADR-0034: their fixed counts of two repairs for each
  draft, one revision, and two readings by answer review. In part, ADR-0031: its count of the
  most model calls that one question can cost. Their other parts still hold.

## Context

DeployDesk answers a billing question in steps. **Plan the next step**, code with fixed rules,
chooses each step up to the first draft. A **look-up** reads one account record by its id. A
**search** returns **chunks**, the short parts of the policy documents. The **answer model**, a
language model, writes a draft from them. The **check**, also code, asks the answer model for a
**repair** when a reply fails, up to a limit. **Answer review**, off by default, has a second model read each checked draft. It
can ask for a **revision**: a new draft, written with answer review's reason.

Three limits on one question were rules in the code: three look-ups and searches together, two
repairs for each draft, and one revision. The time limits were already settings. A comment said
that the first limit kept the loop under LangGraph's limit on steps. LangGraph 1.2.12, which the
lock file pins, allows 10,007 steps by default, so that reason no longer held.

The shared limit also had a cost. A question searches at most once
([ADR-0057](0057-each-question-searches-once.md)), and a question that searched spent one of the
three on it.
A question that named three customers declined before its search.

## Decision

Each limit becomes a setting with a default, and each setting has a ceiling that is a setting
too.

| Setting | What it limits | Default | Its ceiling | The ceiling's default |
| --- | --- | --- | --- | --- |
| `MAX_LOOK_UPS` | look-ups for each question | 3 | `MAX_LOOK_UPS_CEILING` | 10 |
| `MAX_REPAIRS` | repairs for each draft | 2 | `MAX_REPAIRS_CEILING` | 3 |
| `MAX_REVISIONS` | revisions for each question | 1 | `MAX_REVISIONS_CEILING` | 2 |

**The rules:**

- Only look-ups count toward `MAX_LOOK_UPS`. A failed look-up counts, because it ran. The search
  counts toward no limit.
- Each draft, the first and each revision, gets up to `MAX_REPAIRS` repairs. A cut-off reply spends
  one of them on its larger reply, at most once for each question.
- Answer review may ask for a revision until the question has had `MAX_REVISIONS` of them. It
  reads each revision that passes the check.
- Each setting and each ceiling may be 0. With 0 look-ups, a question that needs one declines.
  With 0 repairs, a reply that fails the check declines. With 0 revisions, the first "revise"
  declines.

**Safeguards:**

- A setting above its ceiling stops the question before any search or model call. The error
  names both settings, such as "MAX_LOOK_UPS is 11, above MAX_LOOK_UPS_CEILING (10)". The web
  service answers 503.
- The ceilings catch a mistyped value that goes above them. At their defaults, a question with answer review on makes
  at most 15 model calls. That is 3 drafts, each with 3 repairs, and 3 readings by answer review.
- `answer_with_trace` reads the settings once for each question. A Python caller can pass its
  own `AnswerLimits` instead.

**What stays the same:** the defaults, so DeployDesk answers as before, except that a question
with three look-ups now searches, unless every look-up failed. A look-up past the limit still declines with "I can't answer
this question. It needs more look-ups than the limit allows. A billing specialist must answer
it."

**Edge cases:**

- A failed look-up among three still leaves the search, and a fourth look-up declines:
  `tests/test_step_events.py::test_a_failed_look_up_counts_toward_the_limit`.
- No look-ups allowed:
  `tests/test_answer.py::test_answer_graph_declines_a_required_look_up_when_limit_is_zero`.
- Each ceiling, and one above it:
  `tests/test_config.py::test_answer_limit_settings_respect_default_and_configured_ceilings`.
- Two revisions, with three repairs for each draft:
  `tests/test_answer_review.py::test_two_revisions_can_pass_after_three_repairs_per_draft`.

**What it records:** `site/data/limits.json` gives each limit's setting, default and ceiling,
and the page "Limits and cost" shows them. The trace's `act_observe_iterations` still counts
every look-up and search.

## Before and after

```mermaid
---
title: Before - the limits on one question
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: Planning sends a question to a look-up or the search while fewer than three of them have run in all, and declines when the next one would be the fourth. A question with chunks goes to a draft. The check asks for up to two repairs for each draft.
  plan["Plan the next step"]
  account["Look up the account"]
  search["Search the policies"]
  draft["Write a draft"]
  check["Check the result"]
  decline["Decline"]
  plan -- "A look-up is due, and<br>under 3 in all" --> account
  account -- "The record" --> plan
  plan -- "No search yet, and<br>under 3 in all" --> search
  search -- "Chunks" --> plan
  plan -- "The 4th look-up<br>or search" --> decline
  plan -- "Chunks found" --> draft
  draft --> check
  check -- "Fails: a repair,<br>2 for each draft" --> check
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class plan,search,check focus
  class account,draft,decline container
```

```mermaid
---
title: After - the limits on one question
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: Planning sends a question to a look-up while fewer look-ups have run than MAX_LOOK_UPS allows, and declines when one more would be due. The search counts toward no limit. A question with chunks goes to a draft. The check asks for up to MAX_REPAIRS repairs for each draft.
  plan["Plan the next step"]
  account["Look up the account"]
  search["Search the policies"]
  draft["Write a draft"]
  check["Check the result"]
  decline["Decline"]
  plan -- "A look-up is due, and<br>fewer than MAX_LOOK_UPS ran" --> account
  account -- "The record" --> plan
  plan -- "No search yet" --> search
  search -- "Chunks" --> plan
  plan -- "A look-up past<br>the limit" --> decline
  plan -- "Chunks found" --> draft
  draft --> check
  check -- "Fails: a repair,<br>MAX_REPAIRS for each draft" --> check
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class plan,search,check focus
  class account,draft,decline container
```

Look-ups now have a limit of their own, and the search counts toward none. The repairs change
from a fixed count to a setting, and so do answer review's revisions, which the pair leaves out.

## Worked example

### A question that names three customers

This is the case the decision exists for: under the shared limit, it declined before its search.

```mermaid
sequenceDiagram
  accDescr: A support agent asks for the plans of three customers. Planning starts three look-ups, and each finds a record. The search counts toward no limit, so planning starts it after the third look-up. The search finds chunks, and planning sends the question to a draft.
  actor Agent as Support agent
  participant Read as Read the question
  participant Plan as Plan the next step
  participant Account as Look up the account
  participant Search as Search the policies
  participant Draft as Write a draft
  Agent->>Read: What are the plans of customers cus_acme, cus_globex, cus_lumen?
  Read->>Plan: An ordinary question
  Plan->>Account: get_subscription for cus_acme
  Account-->>Plan: Growth, look-ups used: 1 of 3
  Plan->>Account: get_subscription for cus_globex
  Account-->>Plan: Scale, look-ups used: 2 of 3
  Plan->>Account: get_subscription for cus_lumen
  Account-->>Plan: Growth, look-ups used: 3 of 3
  Plan->>Search: No search yet
  Search-->>Plan: Chunks found
  Plan->>Draft: Every look-up has run, and the search found chunks
```

1. A support agent asks: "What are the plans of customers cus_acme, cus_globex, cus_lumen?" Read
   the question finds an ordinary question.
2. `answer_with_trace` reads the limits from the settings. The environment holds none of them,
   so it uses the defaults: 3 look-ups, 2 repairs and 1 revision.
3. Plan the next step finds three customer ids and the word "plans". It looks up each one with
   `get_subscription`, and each look-up goes back to Plan.
4. Look up the account finds Growth for `cus_acme`, Scale for `cus_globex` and Growth for
   `cus_lumen`. Look-ups used: 3 of 3.
5. Plan finds no id left to look up. No search has run, and the search counts toward no limit,
   so Plan starts it. Under the shared limit, the search would have been the fourth, and the
   question declined.
6. The search finds chunks, and Plan sends the question to Write a draft. The trace records three
   look-ups with the outcome `ok`, and `act_observe_iterations` as 4.

Test: `tests/test_step_events.py::test_three_successful_look_ups_leave_room_for_the_search_and_draft`.
It uses the stand-in answer model, whose reply the test chose in advance, so the test checks the
route, not how well a model answers.

## Alternatives considered

- **Keep the shared limit, and raise it to four.** The search runs once in every question that
  gets that far, so it would still take one of the four. The number would mean two things.
- **Settings with no ceiling.** A mistyped value, such as 30 for 3 repairs, would let each draft
  make 31 calls to the answer model before anyone noticed.
- **Ceilings fixed in the code.** Raising one would need a code change, for a value that someone
  running DeployDesk may raise on purpose while measuring. As a second setting, it still stops a
  mistyped value above it, unless someone mistypes the ceiling too.

## Consequences

- A question that needs three look-ups now searches instead of declining, unless every look-up
  failed.
- Each limit can change without a code edit, and the page "Limits and cost" shows each one from
  `limits.json`.
- A raised repair or revision ceiling raises the most model calls that a question can cost. The
  figure of 15 holds only at those two ceilings' defaults.
- No measurement chose the defaults: they are the values the code had. Revisit them when the
  reference run after this ring's fixes shows how often a question meets one.
