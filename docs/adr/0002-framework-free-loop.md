# ADR-0002: Framework-free agent loop for Ring 1; LangGraph deferred to Ring 3

- **Status:** Accepted (expected to be superseded in Ring 3 by a LangGraph orchestrator ADR)
- **Date:** 2026-07-01
- **Ring:** 1

## Context
Ring 1 needs an agent loop that ties retrieval, an optional read-only tool call, and grounded
answering into one entrypoint. The target end-state architecture is a LangGraph orchestrator
(Planner → Executor → Validator). The question is whether to adopt that framework now or run
the Ring 1 slice framework-free.

## Decision
Ring 1 uses a framework-free Python loop — a single-pass retrieve → (optional read-only tool)
→ generate → typed `Answer` path, with no orchestration framework. LangGraph is deferred to
Ring 3, where multi-step branching (tool chaining, the propose → approve → execute → audit
write path) first becomes real.

## Alternatives considered
- **Adopt LangGraph in Ring 1** — rejected: the Ring 1 flow is single-pass with no branching to
  orchestrate, so the framework would wrap a straight line. It adds a dependency and an
  abstraction layer before there is any decision the graph needs to make, and it makes the slice
  harder to instrument and evaluate directly. Rule: don't adopt the orchestration framework until
  branching is real.
- **CrewAI / AutoGen** — rejected: avoid framework-hopping; commit to one orchestrator (LangGraph)
  when one is actually needed.

## Consequences
- Full control over the loop; trivial to instrument (the trace is a typed return value) and to
  test end to end.
- The loop is single-pass — no plan→act→observe, no tool chaining. Acceptable for a slice;
  insufficient once governance and self-improvement need multi-step reasoning.
- Ring 3 replaces this loop with the LangGraph orchestrator (a new ADR supersedes this one).
  Ring 4's self-improvement loop depends on that multi-step agent existing, so the orchestrator
  cannot slip past Ring 3.
