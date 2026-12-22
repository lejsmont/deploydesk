"""Expose local policy search and allowlisted tool calls over MCP stdio.

The server can't approve a ticket request or create a ticket. It only saves the ticket request.
A billing specialist approves or rejects it later, through the command line or the service's
`/proposals/` routes.
"""

from __future__ import annotations

import json
import logging
import sys
from typing import Any, NoReturn

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import CallToolResult, InputRequiredResult
from mcp.types import Tool as MCPTool

from deploydesk import retrieve, tools
from deploydesk.proposals import PostgresProposalStore, ProposalPersistenceError

logger = logging.getLogger(__name__)


class DeployDeskMCPServer(MCPServer):
    """Publish only the current tool-layer allowlist plus document search."""

    async def list_tools(self) -> list[MCPTool]:
        """List search and the tool names currently allowed by the graph.

        Returns:
            Registered MCP tools whose names appear in the current tool allowlists.
        """

        return [tool for tool in await super().list_tools() if tool.name in _allowed_names()]

    async def call_tool(
        self, name: str, arguments: dict[str, Any], context: Any = None,
    ) -> CallToolResult | InputRequiredResult:
        """Refuse names outside the graph's current allowlists before dispatch.

        Args:
            name: Name supplied by the MCP client.
            arguments: Values supplied for that tool's declared parameters.
            context: SDK request context, when one is present.

        Returns:
            MCP result from the registered tool.

        Raises:
            ToolError: If the name is outside the current allowlists.
        """

        if name not in _allowed_names():
            raise ToolError("tool_unavailable")
        return await super().call_tool(name, arguments, context)


def _allowed_names() -> set[str]:
    """Return search and the current graph read and write allowlists."""

    return {"document_search"} | tools.READ_ONLY_TOOL_ALLOWLIST | tools.WRITE_TOOL_ALLOWLIST


def create_server() -> DeployDeskMCPServer:
    """Build a stdio-capable server with search, two reads, and proposal creation.

    Returns:
        An MCP server with only the four reviewed tool handlers registered.
    """

    server = DeployDeskMCPServer("DeployDesk")

    @server.tool(description="Search the policy documents for a billing question.")
    def document_search(query: str) -> dict[str, Any]:
        """Return ranked policy chunks for a billing question."""

        try:
            # why: Search's first default, kept for MCP clients; nothing has measured it.
            # Measure what an MCP client reads before changing it.
            chunks = retrieve.retrieve(query, k=4)
        except Exception as exc:
            # why: A failed index query says nothing about whether policy text matches.
            logger.info(json.dumps({"event": "mcp_tool_failed", "tool": "document_search",
                                    "reason": "tool_unavailable", "error_type": type(exc).__name__},
                                   sort_keys=True))
            raise ToolError("tool_unavailable") from exc
        if not chunks:
            raise ToolError("tool_not_found")
        return {"chunks": [chunk.model_dump() for chunk in chunks]}

    @server.tool(description="Read one synthetic customer's subscription record.")
    def get_subscription(customer_id: str) -> dict[str, Any]:
        """Return one subscription record using the graph's read-only function."""

        return _read_tool("get_subscription", customer_id=customer_id)

    @server.tool(description="Read one synthetic invoice record.")
    def get_invoice(invoice_id: str) -> dict[str, Any]:
        """Return one invoice record using the graph's read-only function."""

        return _read_tool("get_invoice", invoice_id=invoice_id)

    @server.tool(description="Save a ticket request for a billing specialist to approve or reject.")
    def ticket_create(request: str, customer_id: str | None = None) -> dict[str, str]:
        """Save a ticket request and return its identifier and status."""

        if not request.strip():
            raise ToolError("invalid_request")
        if customer_id is not None and tools.CUSTOMER_ID_PATTERN.fullmatch(customer_id) is None:
            raise ToolError("invalid_request")
        try:
            args = {"request": request}
            if customer_id is not None:
                args["customer_id"] = customer_id.lower()
            proposal = PostgresProposalStore().create_pending(
                action="ticket_create",
                args=args,
                rationale=tools.WRITE_PROPOSAL_RATIONALE,
                source="mcp",
            )
            logger.info(json.dumps({"event": "mcp_proposal_created", "proposal_id": str(proposal.id),
                                    "status": proposal.status}, sort_keys=True))
            return {"proposal_id": str(proposal.id), "status": proposal.status}
        except (ValueError, ProposalPersistenceError) as exc:
            logger.info(json.dumps({"event": "mcp_proposal_failed", "reason": "proposals_unavailable",
                                    "error_type": type(exc).__name__}, sort_keys=True))
            raise ToolError("proposals_unavailable") from exc
        except Exception as exc:
            logger.info(json.dumps({"event": "mcp_proposal_failed", "reason": "tool_unavailable",
                                    "error_type": type(exc).__name__}, sort_keys=True))
            raise ToolError("tool_unavailable") from exc

    return server


def _read_tool(name: str, **arguments: str) -> dict[str, Any]:
    """Run one allowlisted read and translate its failure to a graph reason."""

    try:
        tools.assert_read_only_tool(name)
        return tools.READ_ONLY_TOOLS[name](**arguments)
    except Exception as exc:
        _raise_tool_failure(exc, name)


def _raise_tool_failure(error: Exception, name: str) -> NoReturn:
    """Raise an MCP tool error with the graph's named failure reason."""

    _outcome, reason = tools.tool_failure_details(error)
    logger.info(json.dumps({"event": "mcp_tool_failed", "tool": name, "reason": reason,
                            "error_type": type(error).__name__}, sort_keys=True))
    raise ToolError(reason) from error


def main() -> None:
    """Run the local MCP server on standard input and output.

    Returns:
        None after the MCP client closes the input stream.
    """

    # why: Standard output carries only MCP messages; logs belong on standard error.
    logging.basicConfig(level=logging.INFO, stream=sys.stderr, format="%(message)s")
    create_server().run(transport="stdio")


if __name__ == "__main__":
    main()
