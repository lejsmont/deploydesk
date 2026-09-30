# ADR-0040: Offer local MCP calls without action approval

- **Status:** Accepted
- **Date:** 2026-09-29
- **Ring:** 6

## Context

Another local agent needs policy search and account facts without using the HTTP answer
endpoint. The account tool layer already separates look-ups from a ticket action that
requires an operator's approval. An MCP client may choose tool calls on its own, so the
server must not expose the approval operation. The answer graph is the path that plans
answers to customer questions. `retrieve.py` searches policy text, and `proposals.py`
saves and approves account-change requests.

## Decision

DeployDesk runs an MCP server on standard input and output. It offers document search,
the two allowlisted account look-ups, and a ticket request that only saves a pending
proposal. The server reads the graph's tool allowlists and calls the same failure
mapping function. It has no approval, rejection, or execution tool. The ticket
request records `source: mcp` in its creation audit event.

## Worked examples

### A client searches policy text

1. A local MCP client calls `document_search` with a renewal refund question.
2. `mcp_server.py` calls `retrieve.py` and returns a ranked chunk with its document id,
   chunk id, and text.
3. The client sees the policy text and its source fields.

Test: `test_mcp_search_returns_ranked_policy_text` in
[`tests/test_mcp_server.py`](../../tests/test_mcp_server.py).

### A client requests a ticket

1. The MCP client calls `ticket_create` with a billing request.
2. `mcp_server.py` asks `proposals.py` to save a pending `ticket_create` proposal.
3. PostgreSQL stores the pending row and one `proposal_created` audit row with
   `source: mcp`. No ticket function runs.
4. The client receives the pending proposal id for an operator to review elsewhere.

Tests: `test_mcp_ticket_uses_proposal_store_and_marks_audit_origin` and
`test_mcp_ticket_database_row_stays_pending_with_creation_audit` in
[`tests/test_mcp_server.py`](../../tests/test_mcp_server.py).

### A client asks for an unavailable action

1. The client lists the server's four tools. The list has no approval or execution name.
2. The client still calls `approve` directly.
3. The server answers with `tool_unavailable` before it calls the proposal store.

Test: `test_mcp_client_lists_four_tools_and_refuses_undeclared_calls` in
[`tests/test_mcp_server.py`](../../tests/test_mcp_server.py).

## Alternatives considered

- Add MCP routes to the HTTP service: the new network entry point would need an
  authentication design before it could be offered to another machine.
- Offer only read tools: a local client would still need a separate answer request
  to save a ticket proposal, even though the existing proposal store can do it safely.
- Expose the proposal store's approval method as another tool: a client model could
  execute its own request without an operator's separate decision.
- Copy the graph allowlist into MCP code: a later tool change could leave the graph and
  the MCP server offering different actions.

## Consequences

Local MCP clients can inspect policy and synthetic account facts and request a ticket
without acquiring approval rights. The process needs the local policy index for search
and PostgreSQL for proposals. The server cannot decide how the client's model treats
returned text, and stdio alone does not authenticate the local process that launches it.
A network transport would require a separate access design before adoption.
