# ADR-0022: Choose model providers at run time

- **Status:** Accepted
- **Date:** 2026-08-22
- **Builds on:** ADR-0015 and ADR-0016 for the offline judge input
- **Number chain:** T4b adopted ADR-0019, T4c added ADR-0020, T5a added ADR-0021, and this T5b change adds ADR-0022.

## Context

`cli.py`, `app.py`, `eval.py`, `judge.py`, and `chunk_summaries.py` each needed a model client.
The first four came from the earlier task plan, and chunk summaries became the fifth caller in
T4b. Each caller could name Anthropic directly. Adding a provider therefore required editing every
caller. The judge also used the answerer's key, which prevents a clean provider comparison.

## Decision

`llm.py` keeps a registry from a provider name to a client builder. The answerer, live eval,
offline judge, and chunk-summary command pass complete settings to `build_llm_client` and do not
construct provider classes themselves. The first builders are `anthropic` and `openai`.

The environment supplies the provider, model, API key, base URL, reply cap, the reply-cap request
field for OpenAI-format endpoints, and a JSON object of extra request values for the answerer and
for the judge. `JUDGE_API_KEY` is sent only to the judge. Older Anthropic judge setup may still use
the existing answerer key when no judge key is set. A judge may use a model name that the answerer
also uses only when the provider name differs.

DeepSeek and Moonshot/Kimi use the `openai` builder with their OpenAI-compatible base URL. They do
not need a new builder. The environment selects the field that carries the reply cap, so an endpoint
that expects `max_tokens` does not need a fork of the builder. Each adapter sends its required
request fields with the SDK's named arguments. It sends the JSON object from `LLM_EXTRA_PARAMS` or
`JUDGE_EXTRA_PARAMS` through the SDK's `extra_body` argument. The OpenAI-format reply-cap field
also goes in that object because compatible endpoints use different names for it. An adapter rejects
an extra key that would replace its configured model, assembled prompt, or reply cap. Neither
builder adds thinking, reasoning, or an effort value.

## Alternatives considered

- **Choose a provider in every caller** — rejected because adding one provider would change five
  callers and could leave a path behind.
- **Create a class for every provider and model pair** — rejected because model names would turn
  into source edits and duplicate request code.
- **Keep one provider** — rejected because a judge could not compare another provider and would
  keep using the answerer's credentials.
- **Keep builder defaults for thinking or reasoning** — rejected because one model can reject a
  value intended for another model, and omitting it keeps the selected vendor's documented default.
- **Add every provider field as a Python argument** — rejected because new provider fields would
  require source edits and most fields are not accepted by both SDKs.

## Consequences

- Adding a request format means adding one builder and registering its name.
- Live-eval and judge reports record both the provider and model behind their token and cost rows.
- A person selects all optional model behavior in the answerer or judge JSON setting. Empty extra
  JSON sends no Anthropic optional model setting and no OpenAI reasoning setting.
- A client rejects an extra `model`, `messages`, or selected reply-cap field before an SDK starts.
  Other unknown extra values reach the provider; the application does not maintain a local list of
  values accepted by each provider.
- Tests inspect `extra_body` and the installed SDK method signatures, so a future SDK change fails
  before a paid run.
- The judge stops after repeated client errors before its first usable verdict, writes the paid
  case records, and returns a nonzero command result.
