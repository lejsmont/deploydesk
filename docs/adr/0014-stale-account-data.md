# ADR-0014: Compare account records with their fixture snapshot

- **Status:** Accepted
- **Date:** 2026-07-31

## Context

Account look-ups read JSON fixture files that carry an `as_of` date on every record. A check
against the computer's current date made unchanged source data fail after enough calendar days
had passed. That would change the frozen eval set without a code or fixture edit. The agent also
needs to stop when one record is much older than the other records from the same fixture source.

## Decision

Each read-only fixture file supplies its own reference date: the newest valid `as_of` value in
that file. A selected account or invoice record is stale when its date is more than 90 days older
than that reference date. The read-only tool checks the date while it reads the record and raises
`ToolDataStaleError`; the answer graph records the failed call and hands the request to a person.

Every record must carry an ISO calendar date. A missing or invalid date makes the fixture source
unavailable instead of letting the agent answer from a record whose age it cannot check. The
90-day limit is a source constant because the fixtures and eval run need one repeatable rule.

## Alternatives considered

- **Use the computer's current date** — rejected because a day passing changes eval behavior with
  no repository change.
- **Accept records with no date, or never check dates** — rejected because the agent would answer
  from a source whose age is unknown.
- **Set a reference date in an environment variable** — rejected because a machine setting can
  make one fixture file pass in one run and fail in the next.

## Consequences

- The same committed fixture files produce the same tool result regardless of when a test runs.
- A stale test fixture needs a newer record in the same file to show that its target record lags
  the source snapshot.
- This check detects one record lagging its source file. Detecting an entire source snapshot that
  is old in the real world needs a source refresh process and a separate reviewed decision.
