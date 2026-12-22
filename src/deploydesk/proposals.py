"""Build ticket requests, and carry out the ones a billing specialist approves.

PostgreSQL saves each ticket request with a history that the application only adds to. Approval
locks the waiting row, and runs its allowed fixture action once. On the live service,
``RunOnlyProposalStore`` keeps nothing, and only the run's events show the ticket request.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from typing import Any, Literal, Protocol, cast
from uuid import UUID, uuid4

from deploydesk.audit import (
    AUDIT_TABLE_NAME,
    append_proposal_created,
    append_proposal_event,
    ensure_audit_schema,
)
from deploydesk.config import configured_database_url
from deploydesk.schema import Proposal, ProposalAuditEvent, ProposalDetail, ProposalStatus
from deploydesk.tools import assert_write_tool, execute_write_tool

PROPOSALS_TABLE_NAME = "deploydesk_proposals"
DatabaseUrlProvider = Callable[[], str]
OPERATOR_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:@/-]{0,127}$")
logger = logging.getLogger(__name__)


class ProposalPersistenceError(RuntimeError):
    """Raised when PostgreSQL cannot persist a proposal and its audit event."""


class ProposalNotFoundError(LookupError):
    """Raised when an approval, rejection, or audit read names no proposal."""


class ProposalLifecycleError(ValueError):
    """Raised when a terminal proposal receives an incompatible transition."""


class ProposalConnection(Protocol):
    """Minimal transaction-capable PostgreSQL connection used by this store."""

    def __enter__(self) -> ProposalConnection:
        """Return the connection from its transaction context manager."""

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        """Commit on success or roll back when the transaction fails."""

    def execute(self, query: str, params: Sequence[object] | None = None) -> Any:
        """Execute one parameterized SQL statement."""


class ProposalStore(Protocol):
    """Build a ticket request for the answer graph, and say whether it can be read later.

    ``keeps_proposals`` is false for a store that saves nothing. The reply then gives no id.
    """

    keeps_proposals: bool

    def create_pending(
        self,
        *,
        action: str,
        args: dict[str, str],
        rationale: str,
    ) -> Proposal:
        """Return a ticket request for an action on the write allowlist."""


class ProposalGovernanceStore(Protocol):
    """What the CLI and HTTP operator commands call to approve, reject, and read history."""

    def approve(self, proposal_id: UUID, *, actor: str) -> Proposal:
        """Execute one pending proposal exactly once, or return an executed replay."""

    def reject(self, proposal_id: UUID, *, actor: str) -> Proposal:
        """Reject one pending proposal without invoking its write action."""

    def read(self, proposal_id: UUID) -> ProposalDetail:
        """Return one proposal and its audit events in time order."""


def initialize_governance_schema(
    database_url_provider: DatabaseUrlProvider = configured_database_url,
) -> None:
    """Create or upgrade the PostgreSQL approval tables before any request needs them.

    Args:
        database_url_provider: Supplies the PostgreSQL URL for the operator-run
            migration transaction.

    Returns:
        None.

    Raises:
        ProposalPersistenceError: If PostgreSQL cannot initialize the schema.
        RuntimeError: If the psycopg package is unavailable.
        ValueError: If the required database URL is not configured.

    Assumes:
        Operators run this migration, which is safe to repeat, before any proposal is saved,
        approval, rejection, or audit read reaches the service.
    """

    try:
        with _connect(database_url_provider()) as connection:
            _ensure_governance_schema(connection)
            ensure_audit_schema(connection)
    except Exception as exc:
        if _is_database_error(exc):
            logger.info(
                "governance_schema_initialization_failed",
                extra={"operation": "initialize_schema", "error_type": type(exc).__name__},
            )
            raise ProposalPersistenceError("Could not initialize the governance schema.") from exc
        raise
    logger.info("governance_schema_initialized", extra={"operation": "initialize_schema"})


class RunOnlyProposalStore:
    """Build ticket requests for the live service, and keep none of them."""

    keeps_proposals = False

    def create_pending(
        self,
        *,
        action: str,
        args: dict[str, str],
        rationale: str,
    ) -> Proposal:
        """Build a ticket request without saving it.

        Args:
            action: Name of the action requested.
            args: Details to show with the action in the run.
            rationale: Reason a billing specialist would need to approve the request.

        Returns:
            Ticket request with a new UUID and the current UTC time.

        Raises:
            ToolNotAllowedError: If the action is outside the write allowlist.
        """

        assert_write_tool(action)
        return Proposal(
            id=uuid4(),
            action=action,
            args=args,
            rationale=rationale,
            created_at=datetime.now(UTC),
        )


class PostgresProposalStore:
    """Persist, govern, and execute proposals in a pre-initialized PostgreSQL schema."""

    keeps_proposals = True

    def __init__(
        self,
        database_url_provider: DatabaseUrlProvider = configured_database_url,
    ) -> None:
        """Set up database access that only opens when a proposal must be saved.

        Args:
            database_url_provider: Supplies the PostgreSQL URL only when a
                proposal must be saved, so ordinary read-only answers work
                without any approval-database settings.

        Assumes:
            ``initialize_governance_schema`` has completed before any request
            to change an account reaches this store.
        """

        self._database_url_provider = database_url_provider

    def create_pending(
        self,
        *,
        action: str,
        args: dict[str, str],
        rationale: str,
        source: Literal["mcp"] | None = None,
    ) -> Proposal:
        """Persist one pending proposal and a matching ``proposal_created`` event.

        Args:
            action: Explicit write-tool name selected from the write allowlist.
            args: String-valued action arguments retained for later approval.
            rationale: Operator-facing reason human approval is required.
            source: MCP origin when a local MCP client requested the proposal.

        Returns:
            Newly persisted proposal with a UUID and UTC creation time.

        Raises:
            ToolNotAllowedError: If ``action`` is outside the write allowlist.
            RuntimeError: If the psycopg package is unavailable.
            ValueError: If the required database URL is not configured.
            ProposalPersistenceError: If the database fails while saving the ticket request.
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
                    source=source,
                )
        except Exception as exc:
            if _is_database_error(exc):
                logger.info(
                    "proposal_persistence_failed",
                    extra={"operation": "create", "error_type": type(exc).__name__},
                )
                raise ProposalPersistenceError(
                    "The ticket request couldn't be saved, and no account change was made. "
                    "Raise a technical support ticket that says DeployDesk can't save ticket requests."
                ) from exc
            raise
        return proposal

    def approve(self, proposal_id: UUID, *, actor: str) -> Proposal:
        """Approve and execute one pending proposal exactly once.

        Args:
            proposal_id: Persisted proposal selected by an authorized operator.
            actor: Operator name, 1-128 characters, kept in the audit history.

        Returns:
            The executed proposal, including when a repeated approval observes
            an already completed proposal.

        Raises:
            ProposalNotFoundError: If the proposal does not exist.
            ProposalLifecycleError: If a rejected proposal is approved.
            ProposalPersistenceError: If PostgreSQL fails before the transaction commits.

        Assumes:
            The fixture write is transaction-local test behavior. A future
            external ticket provider needs its own idempotency key or outbox.
        """

        actor = _validated_actor(actor)
        executed: Proposal | None = None
        try:
            with self._connect() as connection:
                proposal = self._fetch_proposal(connection, proposal_id, lock=True)
                if proposal.status == "executed":
                    return proposal
                if proposal.status == "rejected":
                    raise ProposalLifecycleError("Rejected proposals cannot be approved.")

                now = datetime.now(UTC)
                append_proposal_event(
                    connection,
                    proposal_id=proposal.id,
                    event_type="proposal_approved",
                    created_at=now,
                    metadata={"actor": actor, "result": "approval_recorded"},
                )
                result = execute_write_tool(proposal.action, proposal.args)
                executed = proposal.model_copy(update={"status": "executed"})
                connection.execute(
                    f"UPDATE {PROPOSALS_TABLE_NAME} SET status = %s WHERE id = %s",
                    (executed.status, executed.id),
                )
                append_proposal_event(
                    connection,
                    proposal_id=executed.id,
                    event_type="proposal_executed",
                    created_at=datetime.now(UTC),
                    metadata=_execution_audit_metadata(actor, result),
                )
        except Exception as exc:
            if _is_database_error(exc):
                logger.info(
                    "proposal_lifecycle_persistence_failed",
                    extra={"operation": "approve", "error_type": type(exc).__name__},
                )
                raise ProposalPersistenceError(
                    "Could not approve the proposal; no account change was made."
                ) from exc
            raise
        assert executed is not None
        return executed

    def reject(self, proposal_id: UUID, *, actor: str) -> Proposal:
        """Reject a pending proposal without invoking its write action.

        Args:
            proposal_id: Persisted proposal selected by an authorized operator.
            actor: Operator name, 1-128 characters, kept in the audit history.

        Returns:
            The rejected proposal, including when a repeated rejection observes
            the terminal rejected state.

        Raises:
            ProposalNotFoundError: If the proposal does not exist.
            ProposalLifecycleError: If an executed proposal is rejected.
            ProposalPersistenceError: If PostgreSQL fails before the transaction commits.
        """

        actor = _validated_actor(actor)
        rejected: Proposal | None = None
        try:
            with self._connect() as connection:
                proposal = self._fetch_proposal(connection, proposal_id, lock=True)
                if proposal.status == "rejected":
                    return proposal
                if proposal.status == "executed":
                    raise ProposalLifecycleError("Executed proposals cannot be rejected.")

                rejected = proposal.model_copy(update={"status": "rejected"})
                connection.execute(
                    f"UPDATE {PROPOSALS_TABLE_NAME} SET status = %s WHERE id = %s",
                    (rejected.status, rejected.id),
                )
                append_proposal_event(
                    connection,
                    proposal_id=rejected.id,
                    event_type="proposal_rejected",
                    created_at=datetime.now(UTC),
                    metadata={"actor": actor, "result": "rejected"},
                )
        except Exception as exc:
            if _is_database_error(exc):
                logger.info(
                    "proposal_lifecycle_persistence_failed",
                    extra={"operation": "reject", "error_type": type(exc).__name__},
                )
                raise ProposalPersistenceError(
                    "Could not reject the proposal; no account change was made."
                ) from exc
            raise
        assert rejected is not None
        return rejected

    def read(self, proposal_id: UUID) -> ProposalDetail:
        """Read one proposal with its audit history in time order.

        Args:
            proposal_id: Persisted proposal selected by an authorized operator.

        Returns:
            Current proposal state plus every audit event in append order.

        Raises:
            ProposalNotFoundError: If the proposal does not exist.
            ProposalPersistenceError: If PostgreSQL cannot read governance data.
        """

        try:
            with self._connect() as connection:
                proposal = self._fetch_proposal(connection, proposal_id, lock=False)
                audit_events = self._fetch_audit_events(connection, proposal_id)
        except Exception as exc:
            if _is_database_error(exc):
                logger.info(
                    "proposal_lifecycle_persistence_failed",
                    extra={"operation": "read", "error_type": type(exc).__name__},
                )
                raise ProposalPersistenceError("Could not read the proposal audit trail.") from exc
            raise
        return ProposalDetail(proposal=proposal, audit_events=audit_events)

    def _connect(self) -> ProposalConnection:
        return _connect(self._database_url_provider())

    def _fetch_proposal(
        self,
        connection: ProposalConnection,
        proposal_id: UUID,
        *,
        lock: bool,
    ) -> Proposal:
        """Load one proposal, serializing a lifecycle change when requested."""

        lock_clause = " FOR UPDATE" if lock else ""
        row = connection.execute(
            f"""
            SELECT id, action, args, rationale, created_at, status
            FROM {PROPOSALS_TABLE_NAME}
            WHERE id = %s{lock_clause}
            """,
            (proposal_id,),
        ).fetchone()
        if row is None:
            raise ProposalNotFoundError("Proposal was not found.")
        return _proposal_from_row(row)

    def _fetch_audit_events(
        self,
        connection: ProposalConnection,
        proposal_id: UUID,
    ) -> list[ProposalAuditEvent]:
        """Return audit events in durable append order for one proposal."""

        rows = connection.execute(
            f"""
            SELECT event_type, created_at, metadata
            FROM {AUDIT_TABLE_NAME}
            WHERE proposal_id = %s
            ORDER BY id ASC
            """,
            (proposal_id,),
        ).fetchall()
        return [
            ProposalAuditEvent(
                proposal_id=proposal_id,
                event_type=event_type,
                created_at=created_at,
                metadata=_metadata_as_strings(metadata),
            )
            for event_type, created_at, metadata in rows
        ]


def _ensure_governance_schema(connection: ProposalConnection) -> None:
    """Create and upgrade proposal storage inside the operator migration.

    Args:
        connection: Active PostgreSQL migration transaction.

    Returns:
        None.

    Assumes:
        This helper is called only by ``initialize_governance_schema`` and not
        from a proposal request path.
    """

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
    # why: Initial proposal tables lack the lifecycle status check, so the migration adds it once.
    connection.execute(
        f"""
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1
                FROM pg_constraint
                WHERE conname = 'deploydesk_proposals_lifecycle_status_check'
                  AND conrelid = '{PROPOSALS_TABLE_NAME}'::regclass
            ) THEN
                ALTER TABLE {PROPOSALS_TABLE_NAME}
                ADD CONSTRAINT deploydesk_proposals_lifecycle_status_check
                CHECK (status IN ('pending', 'rejected', 'executed'));
            END IF;
        END $$;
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


def _proposal_from_row(row: Sequence[object]) -> Proposal:
    """Convert a selected PostgreSQL row into the public proposal contract."""

    proposal_id, action, args, rationale, created_at, status = row
    if not isinstance(proposal_id, UUID):
        proposal_id = UUID(str(proposal_id))
    if isinstance(args, dict):
        proposal_args = args
    else:
        proposal_args = json.loads(str(args))
    if not isinstance(proposal_args, dict):
        raise ValueError("proposal arguments must be a JSON object")
    return Proposal(
        id=proposal_id,
        action=str(action),
        args={str(key): str(value) for key, value in proposal_args.items()},
        rationale=str(rationale),
        created_at=cast(datetime, created_at),
        status=cast(ProposalStatus, status),
    )


def _metadata_as_strings(metadata: object) -> dict[str, str]:
    """Normalize a PostgreSQL JSONB object for the safe audit response model."""

    if isinstance(metadata, dict):
        parsed_metadata = metadata
    else:
        parsed_metadata = json.loads(str(metadata))
    if not isinstance(parsed_metadata, dict):
        raise ValueError("audit metadata must be a JSON object")
    return {str(key): str(value) for key, value in parsed_metadata.items()}


def _validated_actor(actor: str) -> str:
    """Check the operator name kept in audit rows that are never edited or deleted."""

    if not OPERATOR_ID_PATTERN.fullmatch(actor):
        raise ValueError("actor must be a 1-128 character operator identifier")
    return actor


def _execution_audit_metadata(actor: str, result: dict[str, Any]) -> dict[str, str]:
    """Reduce a fixture-write result to the safe fields kept in the audit history."""

    metadata = {"actor": actor, "result": "ticket_created"}
    queue = result.get("queue")
    if isinstance(queue, str):
        metadata["queue"] = queue
    return metadata
