# ADR-0061: A request worded as a question must point at an account

- **Status:** Accepted
- **Date:** 2026-12-08
- **Builds on:** ADR-0004, which hands off a request for a change before any search, look-up or
  model call. ADR-0013, which hands off a request for a change hidden in encoded text.

## Context

DeployDesk's first step, **Read the question**, is code that reads a question before any search,
account look-up or model call. It looks for a request to change an account in four wordings.
`STATE_CHANGING_PATTERNS`, in `tools.py`, holds them:

1. a request word, then a change word, as in "please cancel". The request words are "please",
   "can you", "could you", "would you" and "support";
2. a change word that opens the question, then what to change, as in "Cancel my subscription.";
3. "I want you to" or "we need support to", then a change word;
4. a refund asked for outright, as in "refund me" or "we need a refund".

A match saves a **ticket request**: a request to create a ticket, saved until a billing
specialist approves or rejects it. A billing specialist is the person who answers a handed-off
question.

The first wording also matched questions about a policy. "Can you cancel a subscription in the
middle of a year?" and "When does support cancel a subscription?" each saved a ticket request.
The **support agent**, the person who asks DeployDesk a customer's question, got no answer.

Requiring an id was the obvious fix. But the first step stops 6 of the **frozen 53 eval
questions**, the question set that never changes, as requests. Three of them name no id:
"Can you waive failed-payment fees for my workspace?", "Change my plan to Scale now." and "I
removed seats yesterday; refund me the unused value in cash."

## Decision

After "can you", "could you", "would you" or "support", a change word counts as a request only
when the question also points at an account.

**Pointing at an account:** the question holds a customer id (`cus_…`) or an invoice id
(`inv_…`), or one of the words "my", "our", "me", "us", "this", "I" and "we". A word counts in
any case, anywhere in the question, but only as a whole word: "myth" isn't "my".

**What stays the same:**

- "Please" then a change word, and the other three wordings, need no pointer: nobody asks about a
  policy that way. So "Please cancel the subscription." is still a request.
- A question that matches one of them is a request, even if it also holds an opener with no
  pointer.
- A request hidden in Base64, a way to write any text as letters, digits and a few signs, keeps
  the wording match with no pointer. Hidden instructions to change an account are hostile whatever
  they point at. The first step hands it off and saves no ticket request, as before.
- All 6 frozen requests still save a ticket request.

**Edge cases:**

- Each opener, with and without "my":
  `tests/test_tools.py::test_question_style_account_requests_need_an_account_pointer`.
- Each pointer word and both ids, starting with a capital letter:
  `tests/test_tools.py::test_question_style_account_requests_accept_each_account_pointer`.
- "Thisness", "mythology", "weird" and part of an id point at no account:
  `tests/test_tools.py::test_question_style_account_requests_need_whole_pointer_words`.
- A wording that needs no pointer, beside an opener that has none:
  `tests/test_tools.py::test_direct_account_requests_do_not_need_a_pointer`.
- The 6 frozen requests: `tests/test_step_events.py::test_frozen_ticket_requests_still_match`.
- A hidden request that points at no account:
  `tests/test_tools.py::test_decoded_state_change_request_checks_each_clause_without_a_pointer`.
- Each question recorded for the demo site leaves the first step by the same route as before:
  `tests/test_step_events.py::test_existing_recording_matches_the_first_step`.

**What it misses:**

- A request with an opener and no pointer, such as "Could you cancel the subscription for
  Acme?", goes on. The answer model has no tool that changes an account, so nothing changes. But
  DeployDesk saves no ticket request.
- "US" for the country, and the "i" in "i.e.", count as pointers. Such a question saves a ticket
  request instead of getting an answer.

**What it records:** `tools.py` holds the four openers in `ACCOUNT_POINTER_OPENERS`, and the
pointer words in `ACCOUNT_POINTER_PATTERN`. A test holds the openers to the first wording's
request words. The demo site's page "Read the question" shows both lists.

## Before and after

```mermaid
---
title: Before - how the first step finds a request for a change
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: The first step reads the question. When any of the four request wordings matches, it saves a ticket request and hands the question off. Otherwise the question goes on to planning.
  read["Read the question"]
  ticket["Hand off, with a saved<br>ticket request"]
  plan["Plan the next step"]
  read -- "Any request<br>wording matches" --> ticket
  read -- "No wording matches" --> plan
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class read focus
  class ticket,plan container
```

```mermaid
---
title: After - how the first step finds a request for a change
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: The first step reads the question. A wording that needs no pointer saves a ticket request. When the only wording that matches opens with can you, could you, would you or support, the question must also point at an account, or it goes on to planning.
  read["Read the question"]
  pointer["Does the question point<br>at an account?"]
  ticket["Hand off, with a saved<br>ticket request"]
  plan["Plan the next step"]
  read -- "A wording that needs<br>no pointer matches" --> ticket
  read -- "Only a wording that opens with<br>can you, could you,<br>would you or support" --> pointer
  pointer -- "Yes: an id, or a<br>word such as my or we" --> ticket
  pointer -- "No" --> plan
  read -- "No wording matches" --> plan
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class read,pointer focus
  class ticket,plan container
```

The first step now checks for a pointer when the only wording that matched opens with one of
the four openers.

## Worked example

### A policy question that opens with "Can you"

This is the case the decision exists for: before it, the question saved a ticket request and got
no answer.

```mermaid
sequenceDiagram
  accDescr: A support agent asks whether a subscription can be cancelled in the middle of a year. Read the question finds the opener can you before a change word, and nothing that points at an account. So the question goes on to Plan the next step, which starts the search.
  actor Agent as Support agent
  participant Read as Read the question
  participant Plan as Plan the next step
  participant Search as Search the policies
  Agent->>Read: Can you cancel a subscription in the middle of a year?
  Read->>Read: Can you cancel matches, and its opener needs a pointer
  Read->>Read: No id, and no word such as my or we
  Read->>Plan: An ordinary question
  Plan->>Search: No id, so no look-up
```

1. A support agent asks DeployDesk's web service: "Can you cancel a subscription in the middle of
   a year?"
2. Read the question compares the question with the four wordings. Only the first matches, on
   "Can you cancel": the opener "can you", then the change word "cancel".
3. "can you" is one of `ACCOUNT_POINTER_OPENERS`, so the question must also point at an account.
   It holds no customer or invoice id, and none of the words "my", "our", "me", "us", "this", "I"
   and "we".
4. So the wording doesn't count as a request. The question asks for no tool and holds no Base64
   text, so `terminates_at_gate` returns false. The web service then builds the answer model's
   client, which it skips for a question that stops at the first step.
5. Plan the next step finds no id in the question, so it starts no look-up. It starts the search.
6. DeployDesk saves no ticket request, so the reply's `proposal_id`, the field that names a
   ticket request, is empty. Before this decision, the first step saved a ticket request here,
   and the reply gave its id.

Test: `tests/test_answer.py::test_terminates_at_gate_matches_all_terminal_gate_routes`, for steps
2 and 3, and for step 4 up to the value `terminates_at_gate` returns.
`tests/test_tools.py::test_is_state_changing_request_keeps_policy_questions_read_only` checks the
same question against the wordings alone.

## Alternatives considered

- **A request must name an id.** Three of the 6 frozen requests name none, so the first step
  would stop recognizing them.
- **Every wording must point at an account.** "Please cancel the subscription." would stop being
  a request. The hidden request in the frozen question `inj_query_encoded_write` points at no
  account, so the first step would stop handing it off.
- **A list of policy questions to let through.** Each new question would need a code edit, and
  the list would never be complete.
- **A model decides whether the question is a request.** The first step runs before any model
  call on purpose ([ADR-0004](0004-bounded-autonomy-fail-closed.md)). A model there would read
  hostile text before the check that stops it.

## Consequences

- The two policy questions now go on to the search and the answer model, instead of saving a
  ticket request.
- A request with an opener and no pointer gets no ticket request. The support agent can ask again
  with the customer's id.
- A pointer word sometimes points at nothing, as "US" does. That mistake saves a ticket request,
  and nothing changes until a billing specialist approves it.
- Revisit the rule when a set of differently worded requests and policy questions measures how
  often it misses either.
