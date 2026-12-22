"""Set the telemetry default and share fixtures across tests."""

import os
from pathlib import Path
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


@pytest.fixture
def gateway_env() -> dict[str, str]:
    """Read the gateway's suggested settings from `.env.example`, and fill its four blank ones for tests."""

    from pathlib import Path

    example = Path(__file__).resolve().parents[1] / ".env.example"
    values = dict(
        line.split("=", 1) for line in example.read_text().splitlines()
        if line.startswith(("GATEWAY_", "QUESTION_MAX_CHARS="))
    )
    assert {name for name, value in values.items() if not value} == {
        "GATEWAY_WORKER_SECRET", "GATEWAY_ADDRESS_HASH_SECRET", "GATEWAY_LIVE_SERVICE_URL",
        "GATEWAY_LIVE_SERVICE_API_KEY",
    }
    return values | {
        "GATEWAY_WORKER_SECRET": "worker-only-test-value-" * 2,
        "GATEWAY_ADDRESS_HASH_SECRET": "address-test-value-" * 2,
        "GATEWAY_LIVE_SERVICE_URL": "http://upstream.test",
        "GATEWAY_LIVE_SERVICE_API_KEY": "upstream-only-test-value",
    }


@pytest.fixture(scope="module")
def hash_index(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Load the policy documents once with the test suite's default search model."""

    from deploydesk.ingest import ingest_corpus

    path = tmp_path_factory.mktemp("step-events-chroma")
    with pytest.MonkeyPatch.context() as settings:
        settings.delenv("EMBEDDINGS", raising=False)
        ingest_corpus(chroma_dir=path, vector_store="chroma")
    return path
