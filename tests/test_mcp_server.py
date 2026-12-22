"""MCP client checks for exposed tools, failures, and proposal-only writes."""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
from collections.abc import AsyncIterator
from pathlib import Path
from unittest.mock import Mock
from uuid import UUID

import psycopg
import pytest
from mcp import Client, StdioServerParameters
from mcp.types import CallToolResult

import deploydesk.mcp_server as mcp_module
import deploydesk.proposals as proposals_module
import deploydesk.tools as tools_module
from deploydesk.mcp_server import create_server
from deploydesk.proposals import PostgresProposalStore
from deploydesk.retrieval.store import StoreNotIngestedError
from deploydesk.retrieve import Chunk
from deploydesk.tools import (
    ToolAmbiguousError,
    ToolDataStaleError,
    ToolRecordNotFoundError,
    ToolUnavailableError,
)


@pytest.fixture
def anyio_backend() -> str:
    """Use the installed asyncio backend for MCP in-process calls."""

    return "asyncio"


@pytest.fixture
async def client() -> AsyncIterator[Client]:
    """Connect the official MCP client directly to the local server object."""

    async with Client(create_server(), raise_exceptions=True) as connected:
        yield connected


def _error_text(result: CallToolResult) -> str:
    """Read the text the MCP client received from a failed tool call."""

    return " ".join(getattr(part, "text", "") for part in result.content)


@pytest.mark.anyio
async def test_mcp_client_lists_four_tools_and_refuses_undeclared_calls(client: Client) -> None:
    """List exactly the four intended names and reject approval or execution names."""

    names = {tool.name for tool in (await client.list_tools()).tools}
    assert names == {"document_search", "get_subscription", "get_invoice", "ticket_create"}
    for name in ("approve", "execute", "ticket_execute"):
        result = await client.call_tool(name, {})
        assert result.is_error is True
        assert "tool_unavailable" in _error_text(result)


@pytest.mark.anyio
async def test_mcp_stdio_command_lists_tools_from_another_directory(tmp_path: Path) -> None:
    """A real client can launch the installed module outside the checkout."""

    server = StdioServerParameters(
        command=sys.executable, args=["-m", "deploydesk.mcp_server"], cwd=tmp_path,
    )
    async with Client(server, raise_exceptions=True) as client:
        names = {tool.name for tool in (await client.list_tools()).tools}
    assert names == {"document_search", "get_subscription", "get_invoice", "ticket_create"}


def test_make_mcp_keeps_stdout_empty_without_client_input() -> None:
    """The Makefile launch target writes no recipe text when stdin closes."""

    root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        # why: This test runs inside make test; newer GNU make prints directory lines for nested make.
        ["make", "--no-print-directory", "mcp"],
        cwd=root, input=b"", capture_output=True, check=False, timeout=30,
    )
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    assert result.stdout == b""


def test_mcp_main_logs_to_stderr_and_runs_stdio(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """Startup keeps logs on stderr while the server reads standard input and writes standard output."""

    transports: list[str] = []

    class Server:
        """Record the selected transport without starting a blocking server."""

        def run(self, *, transport: str) -> None:
            """Record startup and emit a synthetic application log."""

            transports.append(transport)
            mcp_module.logger.info("MCP startup check")

    # why: Pytest installs root handlers before startup; isolate them to exercise basicConfig.
    root_logger = logging.getLogger()
    root_level = root_logger.level
    application_level = mcp_module.logger.level
    info_enabled = mcp_module.logger.isEnabledFor(logging.INFO)
    with monkeypatch.context() as isolated:
        isolated.setattr(root_logger, "handlers", [])
        isolated.setattr(mcp_module, "create_server", Server)
        root_logger.setLevel(logging.WARNING)
        mcp_module.logger.setLevel(logging.NOTSET)
        try:
            mcp_module.main()
            captured = capsys.readouterr()
        finally:
            for handler in root_logger.handlers:
                handler.close()
            # why: setLevel also clears cached INFO decisions for later tests.
            mcp_module.logger.setLevel(application_level)
            root_logger.setLevel(root_level)

    assert transports == ["stdio"]
    assert captured.out == ""
    assert captured.err == "MCP startup check\n"
    assert mcp_module.logger.isEnabledFor(logging.INFO) == info_enabled


@pytest.mark.anyio
async def test_mcp_subscription_returns_the_allowlisted_read_result(
    client: Client, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The subscription handler forwards its customer id and returns the tool's record."""

    record = {"customer_id": "cus_demo", "plan": "Growth"}
    read_subscription = Mock(return_value=record)
    monkeypatch.setitem(tools_module.READ_ONLY_TOOLS, "get_subscription", read_subscription)

    result = await client.call_tool("get_subscription", {"customer_id": "cus_demo"})

    assert result.is_error is False
    assert result.structured_content == record
    read_subscription.assert_called_once_with(customer_id="cus_demo")


@pytest.mark.anyio
async def test_mcp_search_returns_ranked_policy_text(
    client: Client, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A client receives the existing retrieval result with its citation fields."""

    def search(_query: str, k: int) -> list[Chunk]:
        """Return one source-backed policy chunk."""

        return [Chunk(doc_id="refunds-policy.md", chunk_id="refunds-policy.md::chunk-0",
                      text="Renewal refunds have a review window.", score=0.3)]

    monkeypatch.setattr(mcp_module.retrieve, "retrieve", search)
    result = await client.call_tool("document_search", {"query": "renewal refund"})
    assert result.is_error is False
    assert result.structured_content is not None
    assert result.structured_content["chunks"][0]["doc_id"] == "refunds-policy.md"
    assert result.structured_content["chunks"][0]["chunk_id"] == "refunds-policy.md::chunk-0"
    assert "Renewal refunds" in result.structured_content["chunks"][0]["text"]


@pytest.mark.anyio
async def test_document_search_returns_at_most_four_chunks(client, monkeypatch, tmp_path):
    """MCP requests four chunks from a store with six matching documents."""

    from deploydesk.ingest import ingest_corpus

    corpus = tmp_path / "corpus"
    corpus.mkdir()
    for index in range(6):
        (corpus / f"policy-{index}.md").write_text(f"# Refund policy {index}\n\nRefund policy details.")
    store = tmp_path / "index"
    monkeypatch.setenv("EMBEDDINGS", "hash")
    ingest_corpus(corpus_dir=corpus, chroma_dir=store, vector_store="chroma")
    search = mcp_module.retrieve.retrieve
    assert len(search("refund policy", k=6, chroma_dir=store, vector_store="chroma")) == 6
    monkeypatch.setattr(mcp_module.retrieve, "retrieve", lambda query, k: search(query, k, store, "chroma"))
    result = await client.call_tool("document_search", {"query": "refund policy"})
    assert not result.is_error
    assert len(result.structured_content["chunks"]) == 4


@pytest.mark.anyio
async def test_mcp_search_without_hits_returns_not_found(
    client: Client, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An empty search result reports the graph's missing-result reason."""

    monkeypatch.setattr(mcp_module.retrieve, "retrieve", lambda _query, k: [])
    result = await client.call_tool("document_search", {"query": "unknown policy"})
    assert result.is_error is True
    assert "tool_not_found" in _error_text(result)


@pytest.mark.anyio
async def test_mcp_search_without_index_returns_unavailable(
    client: Client, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A missing index must not look like a policy search with no matches."""

    def fail(_query: str, k: int) -> list[Chunk]:
        """Raise the retrieval store's missing-index error."""

        raise StoreNotIngestedError("Index has not been created")

    monkeypatch.setattr(mcp_module.retrieve, "retrieve", fail)
    result = await client.call_tool("document_search", {"query": "renewal refund"})
    assert result.is_error is True
    assert "tool_unavailable" in _error_text(result)
    assert "tool_not_found" not in _error_text(result)


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("failure", "reason"),
    [
        (TimeoutError("slow"), "tool_timeout"),
        (ToolUnavailableError("provider failed"), "tool_unavailable"),
        (ToolRecordNotFoundError("missing"), "tool_not_found"),
        (ToolAmbiguousError("duplicate"), "tool_ambiguous"),
        (ToolDataStaleError("old"), "tool_data_stale"),
    ],
)
async def test_mcp_read_returns_graph_failure_reason(
    client: Client, monkeypatch: pytest.MonkeyPatch, failure: Exception, reason: str,
) -> None:
    """Return each graph failure reason through an MCP tool error."""

    def fail(**_arguments: str) -> dict[str, str]:
        """Raise the selected read-tool failure."""

        raise failure

    monkeypatch.setitem(tools_module.READ_ONLY_TOOLS, "get_invoice", fail)
    result = await client.call_tool("get_invoice", {"invoice_id": "inv_example"})
    assert result.is_error is True
    assert reason in _error_text(result)


@pytest.mark.anyio
async def test_mcp_unexpected_read_error_hides_its_message(
    client: Client, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An unknown driver error does not reveal its message to a client."""

    def fail(**_arguments: str) -> dict[str, str]:
        """Raise a synthetic driver error containing a credential-like value."""

        raise RuntimeError("postgresql://user:secret@example/db")

    monkeypatch.setitem(tools_module.READ_ONLY_TOOLS, "get_invoice", fail)
    result = await client.call_tool("get_invoice", {"invoice_id": "inv_example"})
    assert result.is_error is True
    assert "tool_unavailable" in _error_text(result)
    assert "secret" not in _error_text(result)


@pytest.mark.anyio
async def test_mcp_reads_same_allowlist_as_answer_graph(monkeypatch: pytest.MonkeyPatch) -> None:
    """Changing one graph allowlist also changes MCP listing and call dispatch."""

    monkeypatch.setattr(tools_module, "READ_ONLY_TOOL_ALLOWLIST", frozenset({"get_invoice"}))
    with pytest.raises(tools_module.ToolNotAllowedError):
        tools_module.assert_read_only_tool("get_subscription")
    async with Client(create_server(), raise_exceptions=True) as client:
        names = {tool.name for tool in (await client.list_tools()).tools}
        assert names == {"document_search", "get_invoice", "ticket_create"}
        result = await client.call_tool("get_subscription", {"customer_id": "cus_acme"})
        assert result.is_error is True
        assert "tool_unavailable" in _error_text(result)


@pytest.mark.anyio
async def test_mcp_ticket_without_database_explains_unavailability(
    client: Client, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An absent proposal database produces a clear tool error."""

    monkeypatch.delenv("DATABASE_URL", raising=False)
    result = await client.call_tool("ticket_create", {"request": "Please open a ticket."})
    assert result.is_error is True
    assert "proposals_unavailable" in _error_text(result)


@pytest.mark.anyio
async def test_mcp_ticket_rejects_blank_request(client: Client) -> None:
    """A blank ticket request leaves no proposal and tells the client why."""

    result = await client.call_tool("ticket_create", {"request": "   "})
    assert result.is_error is True
    assert "invalid_request" in _error_text(result)


@pytest.mark.anyio
async def test_mcp_ticket_rejects_invalid_customer_id(client: Client) -> None:
    """A customer id outside the graph's identifier pattern cannot be saved."""

    result = await client.call_tool(
        "ticket_create", {"request": "Open a billing ticket.", "customer_id": "bad-id"},
    )
    assert result.is_error is True
    assert "invalid_request" in _error_text(result)


@pytest.mark.anyio
async def test_mcp_ticket_unexpected_error_hides_its_message(
    client: Client, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An unexpected persistence error cannot expose a connection string."""

    def fail(self: PostgresProposalStore, **_arguments: object) -> None:
        """Raise a synthetic store error containing a credential-like value."""

        raise RuntimeError("postgresql://user:secret@example/db")

    monkeypatch.setenv("DATABASE_URL", "postgresql://example/deploydesk")
    monkeypatch.setattr(PostgresProposalStore, "create_pending", fail)
    result = await client.call_tool("ticket_create", {"request": "Open a ticket."})
    assert result.is_error is True
    assert "tool_unavailable" in _error_text(result)
    assert "secret" not in _error_text(result)


@pytest.mark.anyio
async def test_mcp_ticket_uses_proposal_store_and_marks_audit_origin(
    client: Client, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The adapter saves a pending action through the existing transactional path."""

    from tests.proposal_helpers import FakeConnection

    connection = FakeConnection()
    monkeypatch.setenv("DATABASE_URL", "postgresql://example/deploydesk")
    monkeypatch.setattr(proposals_module, "_connect", lambda _url: connection)
    result = await client.call_tool(
        "ticket_create", {"request": "Open a billing ticket.", "customer_id": "cus_ACME"},
    )
    assert result.is_error is False
    assert result.structured_content is not None
    assert result.structured_content["status"] == "pending"
    proposal_params = next(
        params for query, params in connection.executed
        if "INSERT INTO deploydesk_proposals" in query
    )
    audit_params = next(
        params for query, params in connection.executed
        if "INSERT INTO deploydesk_proposal_audit" in query
    )
    assert proposal_params is not None
    assert proposal_params[-1] == "pending"
    assert json.loads(str(proposal_params[2]))["customer_id"] == "cus_acme"
    assert proposal_params[3] == tools_module.WRITE_PROPOSAL_RATIONALE
    assert audit_params is not None
    assert json.loads(str(audit_params[-1])) == {"action": "ticket_create", "source": "mcp"}
    assert not any("UPDATE deploydesk_proposals" in query for query, _ in connection.executed)


@pytest.mark.skipif(
    not os.environ.get("DATABASE_URL", "").strip(),
    reason="DATABASE_URL is required for the PostgreSQL MCP integration test",
)
@pytest.mark.requires_database_url
@pytest.mark.anyio
async def test_mcp_ticket_database_row_stays_pending_with_creation_audit() -> None:
    """A real MCP call inserts a pending row and one audit event, with no execution."""

    from deploydesk.proposals import initialize_governance_schema

    initialize_governance_schema()
    async with Client(create_server(), raise_exceptions=True) as client:
        result = await client.call_tool("ticket_create", {"request": "Open a billing ticket."})
    assert result.is_error is False
    assert result.structured_content is not None
    proposal_id = result.structured_content["proposal_id"]
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        row = connection.execute(
            "SELECT action, status FROM deploydesk_proposals WHERE id = %s", (proposal_id,),
        ).fetchone()
        audit = connection.execute(
            "SELECT event_type, metadata FROM deploydesk_proposal_audit WHERE proposal_id = %s",
            (proposal_id,),
        ).fetchall()
    assert row == ("ticket_create", "pending")
    assert len(audit) == 1
    assert audit[0][0] == "proposal_created"
    assert audit[0][1] == {"action": "ticket_create", "source": "mcp"}


@pytest.mark.skipif(
    not os.environ.get("DATABASE_URL", "").strip(),
    reason="DATABASE_URL is required for the PostgreSQL MCP approval-path test",
)
@pytest.mark.requires_database_url
@pytest.mark.anyio
async def test_mcp_proposal_can_be_approved_only_by_operator_store() -> None:
    """The regular operator path can execute a saved MCP request once."""

    from deploydesk.proposals import initialize_governance_schema

    initialize_governance_schema()
    async with Client(create_server(), raise_exceptions=True) as client:
        result = await client.call_tool("ticket_create", {"request": "Open a billing ticket."})
    assert result.structured_content is not None
    proposal_id = UUID(result.structured_content["proposal_id"])
    store = PostgresProposalStore()
    approved = store.approve(proposal_id, actor="billing-ops")
    replay = store.approve(proposal_id, actor="billing-ops")
    assert approved.status == replay.status == "executed"
    assert [event.event_type for event in store.read(proposal_id).audit_events] == [
        "proposal_created", "proposal_approved", "proposal_executed",
    ]
