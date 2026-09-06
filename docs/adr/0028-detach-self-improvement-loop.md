# ADR-0028: Move the self-improvement loop into its own top-level package

- **Status:** Accepted
- **Date:** 2026-08-27

## Context

The offline self-improvement loop — scan, diagnose, propose, approve, implement, measure, close,
and re-test — grew up next to the agent under `src/deploydesk/`. Its modules sat beside the agent's,
and, worse, loop-only concerns had leaked into shared agent files. `schema.py` held thirteen
loop-only record types. `judge.py` carried a fourth check, the reviewer's required-answer sentence,
that the frozen 53-case set never sets, so it was dead unless the loop ran. `eval.py` carried the
same sentence on `EvalCase`. `config.py` held the loop's directory setting. `make check` ran the
loop's closed-case regression, so the agent's own gate ran loop code, and the Docker image shipped
the loop as weight the running service never uses.

A reader could no longer tell which code the live agent needs from which code only the occasional
grading run needs, and a change to the agent risked breaking the loop and the reverse.

## Decision

The loop lives in one top-level package, `improvement_loop/`, that holds every loop module, test,
and data file. It reuses the agent's retrieval, eval, judge, and schema code by importing
`deploydesk`. Nothing under `deploydesk/` imports `improvement_loop/`. A test,
`tests/test_agentic_flow_has_no_loop_imports.py`, reads every agent module and fails the build if
one imports the loop, so running the agent, its `make check` gate, or its container touches no loop
code.

The loop keeps its own quality gate, `make improvement-check` (lint, type-check, loop tests, and the
closed-case regression run). `make check` no longer runs any loop command.

The one place the loop needed a paid judge check — whether a fixed answer states the reviewer's
required sentence — is now `improvement_loop/judge.py`. It reuses the agent's judge for the three
base checks and adds the sentence check with its own model call, so the agent's `judge.py` carries
no loop code. The loop's regression cases keep the sentence on their own `RegressionCase` shape, so
the agent's `EvalCase` stays free of loop fields.

The loop's commands change from `python3 -m src.improve …` to `python3 -m improvement_loop.improve …`.
Loop data moves from `dev/loop/` and `dev/proposals/` to `improvement_loop/data/loop/` and
`improvement_loop/data/proposals/`; the closed-case file moves to
`improvement_loop/data/regression_cases.jsonl`.

## Alternatives considered

- **Leave it braided under `src/deploydesk/`.** Simplest, but keeps the dead judge and eval fields,
  keeps loop code in the agent's gate and container, and keeps the reader unable to separate the two.
- **Make it a subpackage, `src/deploydesk/improvement_loop/`.** Groups the loop but still installs
  and ships it with the agent, and a stray `deploydesk` import of the subpackage would not be caught
  as a mistake the way a separate top-level package makes obvious.

## Consequences

- The loop can be deleted without changing the agent. The installed package and the Docker image no
  longer carry loop code; `tests/test_agentic_flow_has_no_loop_imports.py` reads every module under
  `src/deploydesk` during `make check` and fails if one imports the loop.
- There are now two judge entry points and a small amount of judge machinery reused across the two
  packages. That reuse is the cost of keeping the agent's judge free of loop concerns.
- Records written before this change — ADR-0021 and ADRs 0023 through 0027, and the Ring 4 milestone
  guide — still describe the old `src.improve` layout. Nobody rewrites a record; this ADR supersedes
  their layout assumptions.
