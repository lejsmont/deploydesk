"""Set the telemetry default and share fixtures across tests."""

import os
from unittest.mock import Mock

import pytest

# why: Some tests import Chroma before they import DeployDesk.
os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")


@pytest.fixture
def no_ticket_database(monkeypatch: pytest.MonkeyPatch) -> Mock:
    """Leave the database URL unset and fail if a ticket request opens a connection."""

    from deploydesk import proposals

    monkeypatch.delenv("DATABASE_URL", raising=False)
    connect = Mock(side_effect=AssertionError("Unexpected ticket database connection"))
    monkeypatch.setattr(proposals, "_connect", connect)
    return connect


@pytest.fixture
def failed_ticket_save_message(monkeypatch: pytest.MonkeyPatch) -> str:
    """Simulate a PostgreSQL outage and give the expected text for a failed save."""

    from psycopg import OperationalError

    from deploydesk.proposals import PostgresProposalStore

    monkeypatch.setattr(PostgresProposalStore, "_connect", Mock(side_effect=OperationalError("database offline")))
    return (
        "The ticket request couldn't be saved, and no account change was made. "
        "Raise a technical support ticket that says DeployDesk can't save ticket requests."
    )
