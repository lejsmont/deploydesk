"""Tests for pending proposal and append-only audit persistence."""

from __future__ import annotations

import ast
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

import deploydesk.proposals as proposals_module
from deploydesk.proposals import PostgresProposalStore, ProposalPersistenceError
from deploydesk.tools import ToolNotAllowedError

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class FakeConnection:
    """Transaction-shaped connection that records PostgreSQL persistence statements."""

    def __init__(self) -> None:
        """Initialize an empty SQL execution record."""

        self.executed: list[tuple[str, Sequence[object] | None]] = []

    def __enter__(self) -> FakeConnection:
        """Return the connection from its transaction context."""

        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        """Close the fake transaction context."""

        return None

    def execute(self, query: str, params: Sequence[object] | None = None) -> Any:
        """Record a parameterized statement without interpreting SQL."""

        self.executed.append((query, params))
        return None


def test_create_pending_persists_pending_proposal_and_initial_audit_event(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert proposal and audit inserts share one transaction and timestamp."""

    connection = FakeConnection()
    monkeypatch.setattr(proposals_module, "_connect", lambda database_url: connection)
    store = PostgresProposalStore(database_url_provider=lambda: "postgresql://example/deploydesk")

    proposal = store.create_pending(
        action="ticket_create",
        args={"request": "Please issue a refund for customer cus_acme.", "customer_id": "cus_acme"},
        rationale="A human must approve this account change.",
    )

    proposal_insert = next(
        params for query, params in connection.executed if "INSERT INTO deploydesk_proposals" in query
    )
    audit_insert = next(
        params
        for query, params in connection.executed
        if "INSERT INTO deploydesk_proposal_audit" in query
    )
    rendered_sql = "\n".join(query for query, _params in connection.executed)

    assert proposal.status == "pending"
    assert proposal.action == "ticket_create"
    assert proposal.args["customer_id"] == "cus_acme"
    assert proposal.created_at.tzinfo is not None
    assert "CREATE TABLE IF NOT EXISTS deploydesk_proposals" in rendered_sql
    assert "CREATE TABLE IF NOT EXISTS deploydesk_proposal_audit" in rendered_sql
    assert proposal_insert == (
        proposal.id,
        "ticket_create",
        '{"customer_id": "cus_acme", "request": "Please issue a refund for customer cus_acme."}',
        "A human must approve this account change.",
        proposal.created_at,
        "pending",
    )
    assert audit_insert == (
        proposal.id,
        "proposal_created",
        proposal.created_at,
        '{"action": "ticket_create"}',
    )


def test_create_pending_rejects_non_allowlisted_action_before_opening_connection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert proposals cannot persist arbitrary tool names for later execution."""

    monkeypatch.setattr(proposals_module, "_connect", lambda database_url: pytest.fail("unexpected connect"))
    store = PostgresProposalStore(database_url_provider=lambda: "postgresql://example/deploydesk")

    with pytest.raises(ToolNotAllowedError, match="not allowed"):
        store.create_pending(action="issue_refund", args={}, rationale="Not an allowlisted action.")


def test_create_pending_translates_psycopg_failure_to_fail_closed_domain_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert database failures do not escape as unhandled driver exceptions."""

    import psycopg

    def unavailable_connection(database_url: str) -> object:
        """Raise the driver failure that a lost PostgreSQL connection would expose."""

        raise psycopg.OperationalError("database offline")

    monkeypatch.setattr(proposals_module, "_connect", unavailable_connection)
    store = PostgresProposalStore(database_url_provider=lambda: "postgresql://example/deploydesk")

    with pytest.raises(ProposalPersistenceError, match="Could not persist"):
        store.create_pending(
            action="ticket_create",
            args={"request": "Please issue a refund."},
            rationale="A human must approve this account change.",
        )


def test_governance_source_has_no_execution_or_mutating_lifecycle_path() -> None:
    """Assert T4a stores a proposal but does not run ticket creation or alter audit history."""

    production_sources = {
        path: path.read_text(encoding="utf-8")
        for path in (PROJECT_ROOT / "src" / "deploydesk").rglob("*.py")
    }
    ticket_create_calls = [
        (path, node)
        for path, source in production_sources.items()
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "ticket_create"
    ]
    executor_references = [
        path
        for path, source in production_sources.items()
        if path.name != "tools.py" and ("ticket_create" in source or "WRITE_TOOLS" in source)
    ]
    audit_source = (PROJECT_ROOT / "src" / "deploydesk" / "audit.py").read_text(encoding="utf-8")

    assert ticket_create_calls == []
    assert executor_references == []
    assert re.search(r"\b(?:UPDATE|DELETE)\b", audit_source) is None
