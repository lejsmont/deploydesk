# ADR-0010: Governed write-path approval and execute-once lifecycle

- **Status:** Accepted
- **Date:** 2026-07-21
- **Ring:** Ring 3

## Context

DeployDesk's first side-effecting capability is a fixture-backed ticket creation
request. The graph can recognize a write request, but it must not let the model,
the requester, or an ordinary retry execute it. Operators also need a durable
record of who approved or rejected a proposal and what execution returned.

## Decision

We use propose -> persist -> human-approve -> execute-once -> append-only audit.
An authenticated approval route or CLI command row-locks the pending PostgreSQL
proposal, records approval, invokes only the write allowlist, marks it executed,
and records the safe result in the same transaction. Rejections are terminal;
repeating an executed approval returns its existing state without another call.

## Alternatives considered

- **Allowlist auto-execution** — rejected because allowlisting constrains which
  action can run but does not establish human consent for a customer change.
- **TTL auto-approval** — rejected because passage of time is not an accountable
  approval decision and turns a delayed retry into an unreviewed write.
- **Human-only manual operations outside the service** — rejected because it
  loses the proposal-to-result audit chain and cannot prove execute-once behavior.

## Consequences

- Approval, rejection, and audit reads are explicit protected surfaces with a
  testable lifecycle and durable history.
- The current static API key controls service access but does not verify the
  operator-supplied actor identity; identity-bound authorization is required
  before multi-user operator access.
- The fixture action is transaction-local. Before replacing it with an external
  ticket provider, supersede this ADR with an outbox or provider idempotency-key
  design that preserves execute-once semantics across commit failures.
