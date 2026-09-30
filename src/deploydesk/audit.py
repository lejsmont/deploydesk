"""PostgreSQL history rows for approved support actions; nothing here edits or deletes one.

The operator-run migration calls this module's table setup. The proposal store owns the
status changes and calls this narrow add-a-row function inside the same transaction as
each change.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import datetime
from typing import Any, Literal, Protocol
from uuid import UUID

from deploydesk.schema import ProposalAuditEventType

AUDIT_TABLE_NAME = "deploydesk_proposal_audit"


class AuditConnection(Protocol):
    """The one PostgreSQL method this module needs in order to write history rows."""

    def execute(self, query: str, params: Sequence[object] | None = None) -> Any:
        """Execute one parameterized SQL statement."""


def ensure_audit_schema(connection: AuditConnection) -> None:
    """Create the audit table when it is not present.

    Args:
        connection: Active PostgreSQL connection sharing the governance
            migration transaction.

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
    source: Literal["mcp"] | None = None,
) -> None:
    """Append the initial audit event for a persisted pending proposal.

    Args:
        connection: Active PostgreSQL connection sharing the proposal transaction.
        proposal_id: Identifier of the newly created proposal.
        action: Allowlisted write-tool name recorded without request arguments.
        created_at: UTC timestamp shared with the proposal creation.
        source: MCP origin when a local MCP client requested the proposal.

    Returns:
        None.
    """

    append_proposal_event(
        connection,
        proposal_id=proposal_id,
        event_type="proposal_created",
        created_at=created_at,
        metadata={"action": action, **({"source": source} if source is not None else {})},
    )


def append_proposal_event(
    connection: AuditConnection,
    *,
    proposal_id: UUID,
    event_type: ProposalAuditEventType,
    created_at: datetime,
    metadata: dict[str, str],
) -> None:
    """Append one lifecycle event without permitting audit-history mutation.

    Args:
        connection: Active PostgreSQL connection sharing the lifecycle transaction.
        proposal_id: Identifier of the proposed account change.
        event_type: Fixed lifecycle event describing the state transition.
        created_at: UTC timestamp assigned during the transition.
        metadata: Safe action, actor, or result fields; raw proposal arguments
            are excluded to avoid duplicating customer request text in the audit log.

    Returns:
        None.
    """

    # why: Audit metadata deliberately excludes raw action arguments, which can contain customer text.
    connection.execute(
        f"""
        INSERT INTO {AUDIT_TABLE_NAME} (proposal_id, event_type, created_at, metadata)
        VALUES (%s, %s, %s, %s::jsonb)
        """,
        (proposal_id, event_type, created_at, json.dumps(metadata, sort_keys=True)),
    )
