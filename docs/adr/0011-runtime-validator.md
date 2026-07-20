# ADR-0011: Runtime structural validator for bounded retries

- **Status:** Accepted
- **Date:** 2026-07-19
- **Ring:** 3

## Context
The target architecture names a Validator, but the LangGraph port left its runtime
grounding contract open: validation only repaired malformed model JSON before
returning a single-pass escalation. DeployDesk needs to retry when a structurally
insufficient draft can be improved by another retrieval, while keeping semantic
entailment and tool-choice judging out of the request path until Ring 4.

## Decision
The runtime validator reuses the existing citation-subset check, grounded-answer
citation requirement, and empty-retrieval signal. It routes a retryable structural
rejection back to the existing planner, where the existing action budget bounds the
new retrieval or tool action; when that budget is spent, it returns a typed
`Deficiency` abstention. The JSON-repair `max_parse_attempts` loop remains separate,
and no LLM judge or new semantic grounding check runs at request time.

## Alternatives considered
- **Runtime LLM-judge validator** — would pull Ring 4 forward, add per-request cost and
  latency, and introduce an unvalidated judge as a safety gate.
- **Planner-driven fetch only** — cannot react to a complete but structurally
  insufficient draft after generation.
- **Separate retry counter or a shared JSON/action counter** — creates another runaway
  path or lets malformed model output consume the evidence-action budget.

## Consequences
- The typed trace records validator rejections, the cause of each observed action, and
  a deficiency for terminal abstentions.
- The two existing budgets stay deliberately distinct: action observations bound
  evidence retries, while `max_parse_attempts` bounds JSON repair.
- Citation structure is checked at runtime, but claim entailment and tool-choice
  quality remain offline Ring 4 concerns.
