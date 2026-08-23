# ADR-0023: Split a proposed change from an applied change

- **Status:** Accepted
- **Date:** 2026-08-23
- **Supersedes:** ADR-0021

## Context

ADR-0021 put the patch a reviewer would apply inside the proposal and used
`dev/loop/ledger.jsonl` for every improvement step. The newer review flow starts before anyone
writes code, so the proposal cannot truthfully include a patch. A person also needs a short
worksheet that asks only whether the recommendation should proceed and, optionally, how a later
plan should look. The full answer record, judge evidence, and diagnosis belong in saved events, not
in a file the person edits.

## Decision

`ImprovementProposal` records the planner's requested change: its class, change kind, evidence,
proposed change, expected metric, and expected effect. `AppliedChange` records the later
implementer result: approved change kind, patch, branch, changed files, and `make check` result.

`dev/loop/review-<date>.yaml` shows the case, answer, judge evidence, diagnosis, and recommended
change kind. A person edits only `decision` and optional `comment`; `improve decide` reads only
those two values plus the copied case and lifecycle ids. It records either
`recommendation_approved` or `recommendation_rejected` with a command-written date.

`dev/loop/events.jsonl` records each dated step. The lifecycle has two human approval points:
recommendation approval before planning and plan approval before implementation. A rejected plan,
or a measurement that made results worse, returns to planning. `improve view` rebuilds each
per-case JSONL and Markdown view from the saved rows. `dev/loop/ledger.jsonl` remains for older
patch-first records; the new flow does not add rows to it.

## Alternatives considered

- **Keep the patch inside the proposal** — rejected because a person or an agent would need to
  write code before the human chooses whether the request should proceed.
- **Put full evidence in the editable worksheet** — rejected because a person can change text the
  command does not use, and large JSONL rows hide the two answers the person must provide.
- **Store a separately edited case record** — rejected because it could disagree with the dated
  diagnosis and decision rows.
- **Replace the older ledger** — rejected because existing patch-first records still need their
  original reader.

## Consequences

- A reviewer can decide whether a recommendation is worth planning before code exists, then review
  the plan before an implementer writes a patch.
- A case view is safe to regenerate and does not need manual history edits.
- New and old improvement records have different readers until the older lifecycle is retired.
