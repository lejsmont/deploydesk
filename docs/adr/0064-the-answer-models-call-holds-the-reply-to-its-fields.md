# ADR-0064: The answer model's call holds the reply to its fields

- **Status:** Accepted
- **Date:** 2026-12-11
- **Supersedes:** In part, ADR-0022: its item that each adapter sends the extra settings in the
  SDK's `extra_body`. On a call that carries the schema, the Anthropic adapter now sends
  `output_config` as a named argument, with the schema in it.

## Context

A support agent asks DeployDesk a question. The question goes through named steps:

- **Plan the next step** starts a search or an account look-up;
- **Search the policies** returns **chunks**, short pieces of the policy documents;
- **Write a draft** fills the draft prompt and hands it to the **model client** in `llm.py`. The
  model client sends it to the provider's API, and the **answer model**, the language model that
  drafts each answer, replies;
- **Check the result** is code that tests the reply. This record calls it the **check**. A reply
  that fails gets a **repair**: the check asks the answer model to fix it, at most twice by
  default ([ADR-0058](0058-two-repairs-each-told-the-reason.md)). With no repair left, DeployDesk
  **declines**: it says it can't answer, and why. A reply cut off at its output limit gets a
  larger reply in place of a repair, at most once for each question.

The reply has three fields: the text, the citations and the **handoff flag**,
`needs_escalation`, which says whether a billing specialist must answer
([ADR-0063](0063-a-reply-has-no-confidence-score.md)). Until 2026-12-11, only the prompt asked
for them. A reply could leave one out, or not be JSON, and spend a repair.

A provider's API can hold a reply to a **JSON schema**: a description of the reply's fields and
their types, sent beside the prompt. The Anthropic API takes it in `output_config.format`, and
OpenAI's request format in `response_format`. Not every endpoint that accepts OpenAI's request
format accepts the schema, and code can't tell which do.

Three things made this awkward:

- the schema can't say that the text isn't empty, since the Anthropic API doesn't support
  `minLength`. Nor can it say that a reply that doesn't hand off must cite a chunk;
- `LLM_EXTRA_PARAMS`, the setting for extra request fields, may set `output_config` too, for
  example `{"effort": "low"}`. The SDK lets `extra_body` replace a named argument, so it would
  drop the schema with no error;
- the **chunk-summary writer**, the command that writes a summary line for each chunk, reads the
  answer model's settings, and may set its own `response_format`.

## Decision

Each call to the answer model carries the reply's three fields as a JSON schema: always with the
Anthropic API, and with an OpenAI-format provider when `LLM_JSON_SCHEMA=true`.

**What changes:**

- `ANSWER_REPLY_SCHEMA` in `answer.py` lists the text, the citations, each with a `doc_id` and a
  `chunk_id`, and the handoff flag, and allows no other field. A test holds it to the list of
  fields in the prompt;
- the draft, each revision, each repair and the larger reply after a cut-off carry it;
- the Anthropic adapter puts an `output_config` from `LLM_EXTRA_PARAMS` and the schema in one
  `output_config`. An extra `format` in it stops the answer model's client from starting;
- with `LLM_JSON_SCHEMA=true`, the OpenAI-format adapter sends a strict `response_format`, and
  refuses one in `LLM_EXTRA_PARAMS`. Blank or `false` sends no schema of DeployDesk's own, as
  before. Any other value stops with an error.

**What stays the same:** the prompt's words, and so the prompt version, `f5650de87f82`. The check
and the repairs, for both providers. The judge model, the answer-review model and the
chunk-summary writer never send the reply's schema, and the writer ignores `LLM_JSON_SCHEMA`.

**Edge cases:**

- `LLM_EXTRA_PARAMS` sets an effort, and the call carries both:
  `tests/test_llm.py::test_anthropic_sends_reply_schema_and_keeps_caller_output_settings`.
- An OpenAI-format call carries the schema only with the setting on:
  `tests/test_llm.py::test_openai_sends_the_reply_schema_only_when_enabled_and_supplied`.
- `LLM_JSON_SCHEMA=yes` stops with an error that names the setting:
  `tests/test_config.py::test_answerer_reply_schema_setting_rejects_non_boolean_value`.
- A cut-off reply's larger retry carries the schema:
  `tests/test_answer.py::test_cut_off_draft_requests_the_same_schema_with_more_reply_room`.
- The chunk-summary writer keeps its own format with the setting on:
  `tests/offline/test_chunk_summaries.py::test_summary_writer_keeps_its_request_format_with_an_answer_schema_setting`.

**What it records:** nothing new. No saved field says whether a call carried the schema.

## Before and after

```mermaid
---
title: Before - how a draft asks for its fields
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: Write a draft sends the prompt, which alone asks for the three fields. The answer model's reply may leave a field out or not be JSON. The check tests the reply. A reply that fails gets a repair while one is left, and the repaired reply is checked again. With answer review off, a reply that passes becomes the answer.
  draft["Write a draft:<br>the prompt asks<br>for 3 fields"]
  model["Answer model"]
  check["Check the result"]
  repair["Repair, while<br>one is left"]
  answer["Answer"]
  draft -- "The prompt" --> model
  model -- "A reply that may miss<br>a field or not be JSON" --> check
  check -- "Passes, with<br>answer review off" --> answer
  check -- "Fails" --> repair
  repair -- "Repaired reply" --> check
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class draft,model focus
  class check,repair,answer container
```

```mermaid
---
title: After - how a draft asks for its fields
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart LR
  accDescr: Write a draft sends the prompt and the JSON schema, which both ask for the three fields. The answer model's reply holds the three fields as JSON, unless it is refused or cut off. The check still tests the reply. A reply that fails gets a repair while one is left, and the repaired reply is checked again. With answer review off, a reply that passes becomes the answer.
  draft["Write a draft:<br>the prompt and the schema<br>ask for 3 fields"]
  model["Answer model"]
  check["Check the result"]
  repair["Repair, while<br>one is left"]
  answer["Answer"]
  draft -- "The prompt<br>and the schema" --> model
  model -- "The 3 fields as JSON,<br>unless refused or cut off" --> check
  check -- "Passes, with<br>answer review off" --> answer
  check -- "Fails" --> repair
  repair -- "Repaired reply" --> check
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class draft,model focus
  class check,repair,answer container
```

The request now holds the schema, so the reply holds the three fields. With an OpenAI-format
provider, the second diagram holds only when `LLM_JSON_SCHEMA=true`.

## Worked example

### A draft that the schema holds to its fields

This is the call the decision changes: an ordinary first draft, with the default provider.

```mermaid
sequenceDiagram
  accDescr: A support agent asks about a refund after 40 days on a renewal. Plan the next step starts the search, which returns chunks. Write a draft hands the draft prompt and the schema to the model client, which sends both to the Anthropic API. The answer model replies with the three fields as JSON and nothing else. The check passes the reply, and the support agent gets the answer.
  actor Agent as Support agent
  participant Plan as Plan the next step
  participant Search as Search the policies
  participant Draft as Write a draft
  participant Client as Model client
  participant Model as Answer model
  participant Check as Check the result
  Agent->>Plan: Can I get a refund after 40 days on a renewal?
  Plan->>Search: No search has run yet
  Search-->>Plan: Chunks
  Plan->>Draft: The search has run
  Draft->>Client: The draft prompt and the schema
  Client->>Model: The prompt, with the schema in output_config
  Model-->>Check: The 3 fields as JSON, and nothing else
  Check-->>Agent: The answer, with its citation
```

1. A support agent asks "Can I get a refund after 40 days on a renewal?". DeployDesk runs with
   its defaults: `LLM_PROVIDER=anthropic`, and answer review off.
2. Plan the next step starts the search, which returns chunks such as
   `refunds-policy.md::chunk-0`.
3. Write a draft fills the draft prompt, which asks for the three fields. It hands the prompt and
   `ANSWER_REPLY_SCHEMA` to the model client.
4. The model client sends the prompt to the Anthropic API, with the schema in
   `output_config.format`.
5. The answer model replies with only the three fields, as JSON: the text, a citation of
   `refunds-policy.md::chunk-0`, and the handoff flag set to `false`.
6. The check reads the reply, and it passes, so no repair call follows. The support agent gets
   the answer, which cites `refunds-policy.md`.

Test: `tests/test_answer.py::test_answer_with_trace_invokes_compiled_graph_and_llm_client_for_product_path`
checks the question in step 1, and steps 3 and 6. A stand-in answer model takes the place of the
Anthropic API: one call, carrying the schema, and an answer that cites `refunds-policy.md`. The
check passes it only if the search returned `refunds-policy.md::chunk-0`, as in step 2.
`tests/test_llm.py::test_anthropic_sends_reply_schema_and_keeps_caller_output_settings` checks
the request in step 4. No free test can show step 5, the API holding the reply to the schema.

## Alternatives considered

- **Leave it to the prompt and the check.** A reply that leaves a field out still spends a repair
  call, and declines when none is left.
- **Ask for the reply as a tool call with a strict schema.** Sonnet 5.5, the answer model that
  DeployDesk uses ([ADR-0044](0044-answer-with-sonnet-5-5.md)), refuses a forced tool call. Without one,
  the model may not call the tool at all.
- **Build the schema from the `Answer` model.** It holds `proposal_id`, which only code may set,
  and a minimum text length, which the Anthropic API doesn't support.
- **Send the schema to every OpenAI-format endpoint.** An endpoint that doesn't accept it would
  fail every call. Trying it and falling back would send a second request each time an endpoint
  turned the schema down. The setting decides before the first call.
- **Make the prompt version cover the schema too.** Answers from before and after the change
  would then differ in version. No saved answer that the prompt loop reads has today's version,
  so nothing needs it yet. The milestone guide carries it to before the prompt loop's next pass.

## Consequences

- A reply from the Anthropic API holds the three fields. A missing field or broken JSON no longer
  costs a repair, unless the reply was refused or cut off. No paid run has measured how often
  that happened. F11's reference run gives the scores after all of this milestone's fixes, not
  this change's share of them.
- The check still reads every whole reply: its fields, its citations and, after a look-up that
  found a record, its account facts.
- Anthropic's documentation says that the first call with a new schema takes longer, and that
  the API keeps the schema ready for 24 hours. No run has measured that time against
  `LLM_TIMEOUT_SECONDS`.
- The prompt version stays `f5650de87f82`, as in ADR-0063. The prompt loop can't tell an answer
  from before this change from one after it.
- No saved field says whether an OpenAI-format run sent the schema. Comparing two such runs needs
  the setting from whoever ran them.
- A model client written outside this repository must accept the new `reply_schema` argument.
- The Anthropic adapter has no setting to leave the schema out. A service at `LLM_BASE_URL` that
  takes Anthropic's request format but rejects `output_config` would fail every answer-model call.
- Revisit this when a provider in use can't take the schema, or when a run shows that it lowers
  the scores.
