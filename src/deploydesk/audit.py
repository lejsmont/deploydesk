"""Append-only PostgreSQL audit records for governed support actions.

This module owns the immutable audit-table DDL and insert statement. Proposal
lifecycle transitions are owned by the proposal store, which calls this narrow
append boundary inside the same database transaction.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

AUDIT_TABLE_NAME = "deploydesk_proposal_audit"


class AuditConnection(Protocol):
    """Minimal PostgreSQL execution surface needed for audit persistence."""

    def execute(self, query: str, params: Sequence[object] | None = None) -> Any:
        """Execute one parameterized SQL statement."""


def ensure_audit_schema(connection: AuditConnection) -> None:
    """Create the immutable audit table when it is not present.

    Args:
        connection: Active PostgreSQL connection sharing the proposal transaction.

    Returns:
        None.
    """

    connection.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {AUDIT_TABLE_NAME} (
            id bigserial PRIMARY KEY,
            proposal_id uuid NOT NULL REFERENCES deploydesk_proposals(id),
            event_type text NOT NULL,
            created_at timestamptz NOT NULL,
            metadata jsonb NOT NULL
        )
        """
    )


def append_proposal_created(
    connection: AuditConnection,
    *,
    proposal_id: UUID,
    action: str,
    created_at: datetime,
) -> None:
    """Append the initial audit event for a persisted pending proposal.

    Args:
        connection: Active PostgreSQL connection sharing the proposal transaction.
        proposal_id: Identifier of the newly created proposal.
        action: Allowlisted write-tool name recorded without request arguments.
        created_at: UTC timestamp shared with the proposal creation.

    Returns:
        None.
    """

    # why: Audit metadata deliberately excludes raw action arguments, which can contain customer text.
    connection.execute(
        f"""
        INSERT INTO {AUDIT_TABLE_NAME} (proposal_id, event_type, created_at, metadata)
        VALUES (%s, %s, %s, %s::jsonb)
        """,
        (proposal_id, "proposal_created", created_at, json.dumps({"action": action})),
    )
