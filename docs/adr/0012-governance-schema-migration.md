# ADR-0012: Run governance schema migration outside request handling

- **Status:** Accepted
- **Date:** 2026-07-21
- **Ring:** Ring 3

## Context

Governed proposal create, approval, rejection, and audit-read requests initially
created or upgraded the proposal and audit tables themselves. PostgreSQL table
DDL can take table-level locks, so an ordinary audit read could serialize with
other governance work and contend with the lifecycle row locks.

## Decision

Use the explicit `python -m src.governance` / `make migrate-governance`
operator command to initialize and idempotently upgrade governance tables before
traffic. Proposal request paths issue only lifecycle DML. The compose-backed
PostgreSQL test target runs the same migration before its integration tests.

## Alternatives considered

- **Lazy DDL in each request** — rejected because table-level migration locks
  belong outside the request hot path, especially for audit reads.
- **Service-startup migration** — rejected because ordinary Chroma and
  read-only runs do not need PostgreSQL, and startup should not silently gain a
  database migration dependency.

## Consequences

- Deployment automation must run the named command before governed-write
  traffic and surface any migration failure.
- The migration retains the one-time lifecycle-constraint upgrade for existing
  T4a proposal tables, but it removes the obsolete constraint-drop step.
- A future migration framework can supersede this command when schema changes
  require versioned coordination across multiple service instances.
