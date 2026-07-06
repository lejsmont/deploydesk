# ADR-0003: LLM-grounded answerer; extractor retained as a labeled baseline

- **Status:** Accepted
- **Date:** 2026-07-05
- **Ring:** 1

## Context
The Ring 1 answerer must answer support questions strictly from retrieved corpus context, cite
it, and escalate when the context doesn't support an answer. An initial version used a
deterministic term-overlap extractor, accepted at first as the T2 baseline. Once the eval work
started, it became clear the extractor could not exhibit — or let us measure — the failures
Ring 1 exists to catch.

## Decision
The product answerer is an LLM that generates an answer only from retrieved context and cites
the chunk ids, escalating when the context doesn't support an answer. The deterministic
term-overlap extractor is retained, but only as a labeled baseline row in the eval table —
never as the product path.

## Alternatives considered
- **Deterministic extractive answerer as the product path** — rejected: by construction it can
  neither hallucinate nor synthesize across chunks, so it cannot produce (or let us measure) the
  grounding and faithfulness failures Ring 1 is built to catch. Faithfulness/hallucination
  metrics over an extractor pass trivially and mean nothing.
- **Retrieval-only, no generation** — rejected: returns chunks, not answers.

## Consequences
- Real grounding failures (ungrounded claims, weak cross-chunk synthesis) become observable and
  measurable — which is the point of the ring's evals.
- The product path now needs a live model (API key, cost, non-determinism). Handled by keeping
  the model behind a single injected `LLMClient`, so tests mock it and stay hermetic while the
  product still calls a real model.
- Done-when for generation must assert the *mechanism*, not just output shape: the LLM client is
  invoked (mock-verified) and at least one case requires cross-chunk synthesis, which single-span
  extraction cannot pass. (This is the anti-substitution gate from the done-when lesson.)
- The extractor stays as a labeled baseline that quantifies the gap between lexical extraction
  and grounded generation.
