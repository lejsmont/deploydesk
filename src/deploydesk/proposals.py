"""PostgreSQL persistence for pending governed write proposals.

Write intent becomes a durable approval candidate instead of an executable tool
call. This module creates the proposal and its initial audit record in one
transaction; no approval, rejection, or execution behavior exists in Ring 3
T4a.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from typing import Any, Protocol, cast
from uuid import uuid4

from deploydesk.audit import append_proposal_created, ensure_audit_schema
from deploydesk.config import configured_database_url
from deploydesk.schema import Proposal
from deploydesk.tools import assert_write_tool

PROPOSALS_TABLE_NAME = "deploydesk_proposals"
DatabaseUrlProvider = Callable[[], str]


class ProposalPersistenceError(RuntimeError):
    """Raised when PostgreSQL cannot persist a proposal and its audit event."""


class ProposalConnection(Protocol):
    """Minimal transaction-capable PostgreSQL connection used by this store."""

    def __enter__(self) -> ProposalConnection:
        """Return the connection from its transaction context manager."""

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        """Commit on success or roll back when the transaction fails."""

    def execute(self, query: str, params: Sequence[object] | None = None) -> Any:
        """Execute one parameterized SQL statement."""


class ProposalStore(Protocol):
    """Creation boundary used by the answer graph for pending write actions."""

    def create_pending(
        self,
        *,
        action: str,
        args: dict[str, str],
        rationale: str,
    ) -> Proposal:
        """Persist one pending proposal and its initial immutable audit record."""


class PostgresProposalStore:
    """Persist allowlisted write proposals and audit entries in PostgreSQL."""

    def __init__(
        self,
        database_url_provider: DatabaseUrlProvider = configured_database_url,
    ) -> None:
        """Configure deferred database access for write-intent requests.

        Args:
            database_url_provider: Supplies the PostgreSQL URL only when a
                proposal must be persisted, leaving ordinary read-only answers
                independent of governance database configuration.
        """

        self._database_url_provider = database_url_provider

    def create_pending(
        self,
        *,
        action: str,
        args: dict[str, str],
        rationale: str,
    ) -> Proposal:
        """Persist one pending proposal and a matching ``proposal_created`` event.

        Args:
            action: Explicit write-tool name selected from the write allowlist.
            args: String-valued action arguments retained for later approval.
            rationale: Operator-facing reason human approval is required.

        Returns:
            Newly persisted proposal with a UUID and UTC creation time.

        Raises:
            ToolNotAllowedError: If ``action`` is outside the write allowlist.
            RuntimeError: If the psycopg package is unavailable.
            ValueError: If the required database URL is not configured.
        """

        assert_write_tool(action)
        proposal = Proposal(
            id=uuid4(),
            action=action,
            args=args,
            rationale=rationale,
            created_at=datetime.now(UTC),
        )
        try:
            with self._connect() as connection:
                self._ensure_schema(connection)
                ensure_audit_schema(connection)
                connection.execute(
                    f"""
                    INSERT INTO {PROPOSALS_TABLE_NAME}
                        (id, action, args, rationale, created_at, status)
                    VALUES (%s, %s, %s::jsonb, %s, %s, %s)
                    """,
                    (
                        proposal.id,
                        proposal.action,
                        json.dumps(proposal.args, sort_keys=True),
                        proposal.rationale,
                        proposal.created_at,
                        proposal.status,
                    ),
                )
                append_proposal_created(
                    connection,
                    proposal_id=proposal.id,
                    action=proposal.action,
                    created_at=proposal.created_at,
                )
        except Exception as exc:
            if _is_database_error(exc):
                raise ProposalPersistenceError(
                    "Could not persist the write proposal; no account change was made."
                ) from exc
            raise
        return proposal

    def _connect(self) -> ProposalConnection:
        return _connect(self._database_url_provider())

    def _ensure_schema(self, connection: ProposalConnection) -> None:
        connection.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {PROPOSALS_TABLE_NAME} (
                id uuid PRIMARY KEY,
                action text NOT NULL,
                args jsonb NOT NULL,
                rationale text NOT NULL,
                created_at timestamptz NOT NULL,
                status text NOT NULL
            )
            """
        )


def _connect(database_url: str) -> ProposalConnection:
    """Open a PostgreSQL transaction connection without vector-store coupling."""

    try:
        import psycopg
    except ImportError as exc:
        raise RuntimeError(
            "psycopg is required for PostgreSQL-backed write proposals; install project dependencies"
        ) from exc
    return cast(ProposalConnection, psycopg.connect(database_url))


def _is_database_error(exc: Exception) -> bool:
    """Return whether an exception came from psycopg database access."""

    try:
        import psycopg
    except ImportError:
        return False
    return isinstance(exc, psycopg.Error)
