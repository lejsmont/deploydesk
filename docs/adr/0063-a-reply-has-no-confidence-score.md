# ADR-0063: A reply has no confidence score

- **Status:** Accepted
- **Date:** 2026-12-11
- **Supersedes:** In part, ADR-0046: its item that the log line holds the answer's confidence. The
  log line's other fields still hold.

## Context

A support agent asks DeployDesk a question over HTTP, with `POST /query`. The question goes
through named steps:

- **Plan the next step** starts a search or an account look-up;
- **Search the policies** returns **chunks**, short pieces of the policy documents;
- **Write a draft** asks the **answer model**, the language model that drafts each answer, for a
  reply in JSON, with named fields;
- **Check the result** is code that tests the reply against those fields. This record calls it the
  **check**. A reply that fails gets a **repair**: the check asks the answer model to fix it
  ([ADR-0058](0058-two-repairs-each-told-the-reason.md));
- **answer review**, off by default, has a second language model read the draft before it goes
  out.

Until 2026-12-11, the reply had four fields: the text, the citations, a **confidence**, and the
**handoff flag**, `needs_escalation`, which says whether a billing specialist must answer. The
prompt asked for the confidence only as a number, and never said what it measured. The check
required a value from 0 to 1, and no step decided anything on it. A reply that code wrote carried
0, as in a **decline**, where DeployDesk says it can't answer. The **offline fallback**, which
answers without a language model, worked out its own from shared words and the search score.

Still, the number went out. It was in the reply of `POST /query`, in the **request log**, in the
command-line trace and in each **eval result**, the row that a scoring run writes for each
question. The request log is one line for each answered `POST /query` request, and
`LOG_ANSWER_TEXT=true` adds the answer to it. On the demo site, the pages for Write a draft and
Answer showed it beside a recorded answer. A reader could take it for a measured probability,
which it never was. Defining it would need labels and a measurement.

## Decision

The answer model's reply has three fields: the text, the citations and the handoff flag. No
answer that DeployDesk returns, logs or saves holds a confidence.

**What changes:**

- the draft, repair and revision prompts ask for the three fields. `answer.py` holds the list of
  fields, so no prompt file changes;
- the reply of `POST /query`, the request log line, the command-line trace and each new eval
  result leave the confidence out;
- the offline fallback no longer works one out, and a reply that code writes carries none.

**What stays the same:** the check reads the text, the citations and the handoff flag as before.
The repairs and their limits don't change.

**Edge cases:**

- A reply that still sends a confidence doesn't fail for it. The check ignores the field, and the
  answer that goes out holds none:
  `tests/test_answer.py::test_answer_check_accepts_replies_with_or_without_confidence`.
- An answer saved with a confidence still loads:
  `prompt_loop/tests/test_saved_answers.py::test_real_old_answer_keeps_evidence_and_defaults`.
- An eval result with `answer_confidence` still loads:
  `tests/test_schema.py::test_case_result_loads_an_old_score_with_answer_confidence`.
- A request log line written with a confidence still becomes a saved answer:
  `prompt_loop/tests/test_read_logs.py::test_text_on_capture_saves_every_logged_field[old-log]`.

**What it records:** nothing new. Files written before the change keep the field, and code reads
past it.

## Before and after

```mermaid
---
title: Before - the fields of a draft
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: Write a draft asks the answer model for four fields, a confidence among them. The check reads the form, the citations, and a confidence from 0 to 1. A reply that fails gets a repair while one is left, and the repaired reply is checked again. A reply that passes goes out with its confidence, in the reply and in the log line.
  draft["Write a draft:<br>4 fields"]
  check["Check the result:<br>form, citations,<br>confidence from 0 to 1"]
  repair["Repair, while<br>one is left"]
  reply["Reply and log line,<br>with the confidence"]
  draft --> check
  check -- "Passes" --> reply
  check -- "Fails" --> repair
  repair -- "Repaired reply" --> check
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class draft,check,reply focus
  class repair container
```

```mermaid
---
title: After - the fields of a draft
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: Write a draft asks the answer model for three fields, with no confidence. The check reads the form and the citations, and ignores a confidence if a reply sends one. A reply that fails gets a repair while one is left, and the repaired reply is checked again. A reply that passes goes out with no confidence, in the reply and in the log line.
  draft["Write a draft:<br>3 fields"]
  check["Check the result:<br>form and citations"]
  repair["Repair, while<br>one is left"]
  reply["Reply and log line,<br>with no confidence"]
  draft --> check
  check -- "Passes" --> reply
  check -- "Fails" --> repair
  repair -- "Repaired reply" --> check
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class draft,check,reply focus
  class repair container
```

The prompt asks for one field fewer, the check no longer reads it, and no reply or log line
carries it.

## Worked example

### A reply that still sends a confidence

This is the case the change could break: an answer model may keep sending the field it was once
asked for.

```mermaid
sequenceDiagram
  accDescr: A support agent sends POST /query about a refund after 40 days on a renewal. Plan the next step starts the search, which returns chunks. Write a draft sends the draft prompt, which asks for the text, the citations and the handoff flag. The answer model replies with those three fields and a confidence as well. The check ignores the confidence and passes the reply. POST /query writes the request log line, which holds no confidence, then returns the answer with none.
  actor Agent as Support agent
  participant Query as POST /query
  participant Plan as Plan the next step
  participant Search as Search the policies
  participant Draft as Write a draft
  participant Model as Answer model
  participant Check as Check the result
  participant Log as Request log
  Agent->>Query: Can I get a refund after 40 days on a renewal?
  Query->>Plan: The question
  Plan->>Search: No search has run yet
  Search-->>Plan: Chunks
  Plan->>Draft: The search has run
  Draft->>Model: The draft prompt, asking for 3 fields
  Model-->>Check: The 3 fields, and a confidence
  Check-->>Query: The answer, with no confidence
  Query->>Log: One line, with no confidence
  Query-->>Agent: The answer, with no confidence
```

1. A support agent sends "Can I get a refund after 40 days on a renewal?" to `POST /query`.
   Answer review is off, as by default, and the service runs with `LOG_ANSWER_TEXT=true`.
2. Plan the next step starts the search, which returns chunks such as
   `refunds-policy.md::chunk-0`. Write a draft sends the draft prompt to the answer model. It
   asks for three fields: the text, the citations and the handoff flag.
3. The answer model replies with the three fields, and with a `confidence`, which the prompt no
   longer asks for.
4. The check reads the text, the citations and the handoff flag, and the reply passes. It ignores
   the confidence, so it spends no repair on it. The trace records the verdict `sufficient`.
5. Before it replies, `POST /query` writes the request log line. The line holds the question, the
   answer and its citations, and no confidence.
6. The support agent gets the answer as JSON: `text`, `citations`, `needs_escalation` and
   `proposal_id`, which is `null`. It has no `confidence`.

Test: `tests/test_answer.py::test_answer_check_accepts_replies_with_or_without_confidence[old-reply]`
checks steps 3 and 4. It asks "When is payment due?" in place of this question, and pins a search
that returns one chunk. `tests/test_app.py::test_post_query_logs_prompt_evidence_and_request_identity`
checks steps 5 and 6, with a reply that sends no confidence.

## Alternatives considered

- **Define the confidence and measure it.** It would need labels for right and wrong answers, and
  a paid run to show that the number follows them. No step would read it yet.
- **Keep the field, and say wherever it shows that it is the model's own guess.** The number would
  still go out with every reply, and a caller could still act on it.
- **Keep asking for it, and leave it out of the reply.** The answer model would still write a
  field that nobody reads, and a reply without it would still cost a repair.

## Consequences

- The reply of `POST /query` loses a field. A caller that reads `confidence` finds it missing.
- A reply that leaves the confidence out, or gives one outside 0 to 1, no longer costs a repair.
- Saved answers, eval results and log lines from before the change still load. The demo site's
  recordings still hold the field, and its pages don't show it.
- The prompts that DeployDesk sends changed, but the **prompt version** didn't. It is a
  12-character hash of DeployDesk's 4 prompt files, and `answer.py` holds the list of fields. So
  answers from before and after the change share the version `f5650de87f82`. The **prompt loop**,
  which improves DeployDesk's prompt files, counts both as answers to today's prompts. Its retest
  of a prompt edit may compare with a run from before. No paid run has measured the change yet.
- The parked coding-agent loop still reads `answer_confidence` from each eval result, and code no
  longer keeps that field, so the loop fails there.
  [ADR-0043](0043-park-coding-agent-loop-and-improve-prompts.md) leaves that to whoever restarts it.
- Revisit this when a step needs to act on how sure the answer model is, such as handing off
  below a threshold. That needs labels and a measurement first.
