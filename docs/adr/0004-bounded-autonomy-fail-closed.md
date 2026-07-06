# ADR-0004: Bounded autonomy fails closed before retrieval, tools, or the model

- **Status:** Accepted (extended, not superseded, by the Ring 3 governed-write ADR)
- **Date:** 2026-07-05
- **Ring:** 1

## Context
Ring 1 exposes read-only account lookups (subscriptions, invoices) over synthetic fixtures, but
forbids refunds and any other state-changing action — the machinery for governed writes
(approval + audit log) doesn't arrive until Ring 3. The loop needs a rule for when a request is
unsafe and how early to stop it.

## Decision
Any state-changing (write) intent fails closed to escalation *before* retrieval, tool execution,
or model generation runs. Read-only lookups flow through an explicit tool allowlist over
synthetic fixtures. Write-intent is detected by request framing — is the user asking us to
perform an action? — not by loose verb/noun co-occurrence. Tool selection is explicit-id only:
no natural-language account resolution in Ring 1.

## Alternatives considered
- **Gate after retrieval or after generation** — rejected: wastes work, is harder to audit, and
  lets the model see or act on an unsafe request before the guard. Failing closed before any work
  is the auditable, testable position.
- **Loose verb/noun write detection** (e.g. flag anything mentioning "refund") — rejected:
  over-escalates ordinary policy questions like "how does cancellation work," which should be
  answered normally. Detection is request-framed instead.
- **Allow writes with post-hoc approval in Ring 1** — rejected: the approval + audit-log path
  doesn't exist yet (Ring 3). Until it does, writes escalate.

## Consequences
- Unsafe intents never reach retrieval, tools, or the model — the safety boundary is trivial to
  test and audit.
- Policy questions about write-topics (cancellation, refund policy) still answer normally, because
  the gate keys on request framing, not keywords.
- Explicit-id-only tool selection means Ring 1 evals must not expect natural-language account
  resolution yet.
- Ring 3 adds a governed write path (propose → human-approve → execute → audit); that *extends*
  this decision with a new ADR rather than reversing it — "fail closed" stays the default for
  anything without an approved path.
