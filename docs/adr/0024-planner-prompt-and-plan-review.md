# ADR-0024: Give the implementer the planner's exact prompt

- **Status:** Accepted
- **Date:** 2026-08-24
- **Supersedes:** ADR-0023

## Context

ADR-0023 records the worksheet and the first human decision. Planning now happens after that
decision and before an implementer writes code. The person reviewing the plan needs to see the
same words that the later implementer will receive.

## Decision

`ImprovementProposal` also records `implementer_prompt`. The planner writes that prompt with the
change kind, proposed change, expected metric, and expected effect. The generated Markdown shows
the prompt in a text block so its headings and lists stay part of the prompt.

`improve approve-plan` records the second human decision. The implementer receives no patch from
the planner: the prompt is words only until the person approves the plan.

## Alternatives considered

- **Add the prompt to ADR-0023** — rejected because ADR-0023 was already committed before this
  later decision.
- **Write a new implementation prompt after plan approval** — rejected because a second summary
  could change what the person approved.

## Consequences

- The plan file gives the reviewer and implementer one shared description of the requested work.
- Patch-first proposal records with `increase` or `decrease` remain readable without an
  implementer prompt.
