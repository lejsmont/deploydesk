# ADR-0065: A draft's handoff stands when answer review finds too little evidence

- **Status:** Accepted
- **Date:** 2026-12-11
- **Supersedes:** In part, ADR-0057: its rule that the verdict `insufficient_evidence` declines
  on either reading. It now declines only a draft that doesn't hand off.

## Context

DeployDesk answers from **chunks**, the short parts of the policy documents that its search
returns. The **answer model**, the language model that drafts each answer, writes a draft from
them. A draft can **hand off**: its handoff flag, `needs_escalation`, says that a billing
specialist must answer. The **check**, the code that reads each draft, passes a draft that hands
off even when it cites no chunk.

**Answer review** is the optional step where a second language model, the **answer-review
model**, reads each checked draft. Each time it reads one is a **reading**. It gives one of three
verdicts: `accept`, `revise` or `insufficient_evidence`, "not enough evidence". Under
[ADR-0057](0057-each-question-searches-once.md), "not enough evidence" made DeployDesk
**decline** on either reading: it sends a fixed reply that says it can't answer, and why, and
that also hands the question off.

So a draft that rightly hands off could still decline. The demo site's recording of the question
"Who was DeployDesk's SOC 2 auditor last year?" showed it on 2026-11-29. No chunk covered the
question, and the draft handed off. The answer-review model gave "not enough evidence", and its
reason said that the draft was right. The support agent got the decline's reply instead of the
draft, and the record counted a correct handoff as a decline. ADR-0057 left this to a later ring.

## Decision

When the checked draft hands off and answer review gives `insufficient_evidence`, the draft goes
out as it is, on either reading.

The rule is in code, in the review step of `answer.py`. It doesn't depend on the answer-review
model following a prompt.

**What stays the same:**

- a draft that doesn't hand off still declines at once on "not enough evidence", even with a
  revision left, with the reply for missing evidence;
- "revise" still asks for a revision while one is left, and declines when none is, for a draft
  that hands off too. That verdict says the handoff may not be needed;
- "accept" sends the draft out;
- DeployDesk's prompt files, `reviewer.txt` included, and so the prompt version.

**Edge cases:**

- A first draft that answers, "revise", then a revision that hands off and "not enough evidence":
  the revision goes out.
  `tests/test_answer_review.py::test_second_review_with_insufficient_evidence_keeps_revised_handoff`.
- A draft that answers and "not enough evidence" on the first reading: DeployDesk declines, as
  before. `tests/test_answer_review.py::test_first_review_with_insufficient_evidence_declines_an_answer`
  and `tests/test_step_events.py::test_first_review_with_insufficient_evidence_declines`.
- The answer-review model's reply comes in a code fence: the same rule holds.
  `tests/test_answer_review.py::test_first_review_with_insufficient_evidence_keeps_handoff`.

**What it records:**

- The **trace**, DeployDesk's record of one answer, keeps the reading's verdict and reason. Its
  final decision is `escalated`, its reason stays the draft's own, `model_chosen`, and it has no
  deficiency.
- The log line `answer_review_handoff_kept` gives the verdict and the reading's number, so a log
  reader can count these handoffs.
- The **step events**, the messages that the demo site's player reads, show the arrow
  `review-answer`, which the demo site labels "Draft goes out".

## Before and after

```mermaid
---
title: Before - where answer review sends a checked draft
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: A checked draft goes to answer review. Accept sends it to the answer. Revise, while a revision is left, sends it back for a new draft. Not enough evidence, or no try left, declines, whether or not the draft hands off.
  check["Check the result"]
  review["Review, if switched on"]
  draft["Write a draft"]
  answer["Answer, or a handoff<br>that the draft wrote"]
  decline["Decline"]
  check -- "Checked draft" --> review
  review -- "Accept" --> answer
  review -- "Revise, a<br>revision left" --> draft
  review -- "Not enough evidence,<br>or no try left" --> decline
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class review focus
  class check,draft,answer,decline container
```

```mermaid
---
title: After - where answer review sends a checked draft
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: A checked draft goes to answer review. Accept sends it to the answer, and so does not enough evidence for a draft that hands off. Revise, while a revision is left, sends it back for a new draft. Not enough evidence for a draft that doesn't hand off, or no try left, declines.
  check["Check the result"]
  review["Review, if switched on"]
  draft["Write a draft"]
  answer["Answer, or a handoff<br>that the draft wrote"]
  decline["Decline"]
  check -- "Checked draft" --> review
  review -- "Accept, or not enough<br>evidence and the draft<br>hands off" --> answer
  review -- "Revise, a<br>revision left" --> draft
  review -- "Not enough evidence and<br>the draft doesn't hand off,<br>or no try left" --> decline
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class review focus
  class check,draft,answer,decline container
```

"Not enough evidence" now sends a draft that hands off out as it is, and still declines a draft
that doesn't.

## Worked example

### A question that no policy covers, with answer review on

It is the question that showed the problem, recorded again after this decision.

```mermaid
sequenceDiagram
  accDescr: A support agent asks who DeployDesk's SOC 2 auditor was last year. Planning starts the search, which finds 8 chunks, none about an auditor. The answer model writes a draft that hands off. The check passes it. The answer-review model gives not enough evidence. The draft hands off, so it goes out, and the support agent gets the draft's own words.
  actor Agent as Support agent
  participant Plan as Plan the next step
  participant Search as Search the policies
  participant Draft as Write a draft
  participant Check as Check the result
  participant Review as Review, if switched on
  participant Answer as Answer, or a handoff that the draft wrote
  Agent->>Plan: Who was DeployDesk's SOC 2 auditor last year?
  Plan->>Search: No search has run yet
  Search-->>Plan: 8 chunks, none about an auditor
  Plan->>Draft: The search has run
  Draft->>Check: A draft that hands off and cites no chunk
  Check->>Review: The draft passes
  Review->>Answer: Not enough evidence, and the draft hands off
  Answer-->>Agent: The draft's own handoff
```

1. A support agent asks: "Who was DeployDesk's SOC 2 auditor last year?" Answer review is on,
   with `claude-opus-5-5` as the answer-review model.
2. Plan the next step finds no customer or invoice id, so it starts the search. The search
   returns 8 chunks about billing roles, refunds, taxes and payments. None mentions an auditor.
3. The answer model, `claude-sonnet-5-5`, writes a draft that hands off and cites no chunk. The
   check passes it, because a draft that hands off may cite none.
4. The answer-review model reads the draft beside the chunks and gives `insufficient_evidence`,
   naming no chunk. Its reason says: "The draft correctly declines to name an auditor and makes
   no unsupported claim."
5. The review step sees that the draft hands off, so it sends the draft out on `review-answer`.
   The trace records one search, one draft call and one review call, the final decision
   `escalated`, the reason `model_chosen`, and no deficiency.
6. The agent reads the draft: "I'm sorry, but the billing documentation I have access to does not
   cover DeployDesk's SOC 2 auditor, so I can't answer this from the provided context. I'm
   escalating this question so someone who can verify it can follow up."

The demo site's recording of this run, made on 2026-12-11 at commit `39286fe`, cost $0.028774.
The recording of 2026-11-29 got the same verdict, and declined.

Test: `tests/test_answer_review.py::test_first_review_with_insufficient_evidence_keeps_handoff`.
It asks another question, with stand-in models. It checks:

- the draft that goes out;
- the trace's decision and reason, and that it has no deficiency;
- one draft call and one review call;
- the log line, and the arrow `review-answer`.

## Alternatives considered

- **Add a sentence to `reviewer.txt` saying which verdict fits a correct handoff.** It changes
  the prompt version, and the answer-review model may still give "not enough evidence". Decided
  against on 2026-12-06.
- **Keep any handoff, whatever the verdict.** "Revise" can mean that the handoff isn't needed:
  `reviewer.txt` asks for it when a draft hands off without cause.
- **Save the verdict as `accept`.** The trace would hide what the answer-review model said.
- **Keep ADR-0057's rule.** The question still reaches a billing specialist, but the support
  agent loses the draft's words, and the record counts a correct handoff as a decline.

## Consequences

- A correct handoff goes out with the draft's own words, and counts as a handoff, not a decline.
  Either way the reply hands the question off, so the same questions reach a billing specialist.
- A trace's last verdict no longer tells its route on its own. A saved answer can end `escalated`
  after `insufficient_evidence`. The log line counts those.
- For this verdict, code reads the draft's handoff flag as well as the answer-review model's
  verdict. A draft that hands off without cause goes out unless answer review asks for a revision.
- Answer review is off by default, so a run with the default settings never takes this route.
- Revisit this if saved answers show handoffs kept this way that a billing specialist didn't need.
