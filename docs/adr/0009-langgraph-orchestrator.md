# ADR-0009: LangGraph orchestrator for Ring 3

- **Status:** Accepted (supersedes ADR-0002)
- **Date:** 2026-07-19
- **Ring:** 3

## Context
Ring 1 deliberately used a framework-free, single-pass loop because it had no
meaningful orchestration branch. Ring 3 introduces the write-path and tool-chaining
work that makes explicit orchestration the committed direction, but changing both
the orchestration mechanism and product behavior at once would make regressions
hard to attribute. The existing fail-closed gate, typed trace, CLI, HTTP, and eval
callers must remain behaviorally stable during the port.

## Decision
DeployDesk uses LangGraph's `StateGraph` for the product answer path. Its compiled
graph is the only product route and wraps the existing gate → retrieve → tools →
generate → validate sequence. Request-scoped dependencies and the typed `AnswerRun`
trace travel in graph state, so callers keep the same public answer interfaces and
do not reconstruct execution behavior at the transport edge. This T3a graph is
single-pass: it adds neither planner iteration, tool chaining, persistence, nor a
managed LangGraph service; T3b adds bounded plan→act→observe behavior separately.

## Alternatives considered
- **Keep the hand-rolled loop and add ad-hoc branches** — avoids a dependency now,
  but makes the imminent multi-step write and tool flows harder to inspect, bound,
  and extend consistently.
- **Adopt another orchestration framework** — would reverse the LangGraph direction
  pre-committed in ADR-0002 and add framework comparison churn without a product need.
- **Add planning, persistence, or tool iteration in this port** — would mix a
  behavior change with the orchestration migration, weakening the parity proof.

## Consequences
- The service gains a LangGraph runtime dependency and graph state becomes the home
  of the returned typed trace.
- The fail-closed gate remains the graph's first node; tests and the deterministic
  eval report must keep proving no metric delta at recorded precision.
- T3b can add bounded iteration to an explicit graph rather than growing a new
  hand-rolled control flow, but it must not use this parity port as evidence that
  chaining behavior already exists.
