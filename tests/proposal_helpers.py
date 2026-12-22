"""A stand-in database connection that records what the ticket-request store writes."""

from __future__ import annotations

from collections.abc import Sequence


class FakeCursor:
    """Minimal cursor result for proposal-selection statements."""

    def __init__(
        self,
        row: tuple[object, ...] | None = None,
        rows: Sequence[tuple[object, ...]] = (),
    ) -> None:
        """Store configured row data returned by PostgreSQL cursor methods."""

        self._row = row
        self._rows = rows

    def fetchone(self) -> tuple[object, ...] | None:
        """Return the configured proposal row."""

        return self._row

    def fetchall(self) -> Sequence[tuple[object, ...]]:
        """Return the configured chronological audit rows."""

        return self._rows

class FakeConnection:
    """Transaction-shaped connection that records PostgreSQL persistence statements."""

    def __init__(
        self,
        proposal_row: tuple[object, ...] | None = None,
        audit_rows: Sequence[tuple[object, ...]] = (),
    ) -> None:
        """Initialize SQL capture plus configured proposal and audit query results."""

        self.executed: list[tuple[str, Sequence[object] | None]] = []
        self.proposal_row = proposal_row
        self.audit_rows = audit_rows

    def __enter__(self) -> FakeConnection:
        """Return the connection from its transaction context."""

        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        """Close the fake transaction context."""

        return None

    def execute(self, query: str, params: Sequence[object] | None = None) -> FakeCursor:
        """Record a parameterized statement and return configured selection data."""

        self.executed.append((query, params))
        if "SELECT id, action, args, rationale, created_at, status" in query:
            return FakeCursor(self.proposal_row)
        if "SELECT event_type, created_at, metadata" in query:
            return FakeCursor(rows=self.audit_rows)
        return FakeCursor()
