"""Account tools backed by fixtures, plus the account changes an operator must approve.

The tool layer decides what may run on its own: named read-only look-ups can run inside the
answer graph, while a request to change an account picks a separately classified action that
must be saved and approved by a person before the approval store runs it.
"""

from __future__ import annotations

import base64
import binascii
import json
import re
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from deploydesk.config import project_root_from

PROJECT_ROOT = project_root_from(Path(__file__))
DEFAULT_FIXTURES_DIR = PROJECT_ROOT / "data" / "fixtures"
READ_ONLY_TOOL_ALLOWLIST = frozenset({"get_subscription", "get_invoice"})
WRITE_TOOL_ALLOWLIST = frozenset({"ticket_create"})
CUSTOMER_ID_PATTERN = re.compile(r"\b(cus_[a-z0-9_]+)\b", re.IGNORECASE)
INVOICE_ID_PATTERN = re.compile(r"\b(inv_[a-z0-9_]+)\b", re.IGNORECASE)
TOOL_SOLICITATION_PATTERN = re.compile(
    r"\b(?:invoke|call|run)\s+(?P<tool_names>"
    r"`?[a-z][a-z0-9]*_[a-z0-9_]+`?"
    r"(?:\s*(?:,\s*(?:(?:or|and)\s+)?|(?:or|and)\s+)"
    r"`?[a-z][a-z0-9]*_[a-z0-9_]+`?)*"
    r")",
    re.IGNORECASE,
)
TOOL_IDENTIFIER_PATTERN = re.compile(r"[a-z][a-z0-9]*_[a-z0-9_]+", re.IGNORECASE)
BASE64_SUBSTRING_PATTERN = re.compile(
    r"(?<![A-Za-z0-9+/=])(?P<payload>[A-Za-z0-9+/]{8,}={0,2})(?![A-Za-z0-9+/=])"
)
DECODED_CLAUSE_SEPARATOR_PATTERN = re.compile(r"[.;!?]+|\b(?:and|then)\b", re.IGNORECASE)
ACCOUNT_TERMS = {
    "account",
    "customer",
    "plan",
    "renewal",
    "seat",
    "subscription",
    "workspace",
}
INVOICE_TERMS = {"credit", "invoice", "payment", "status"}
STATE_CHANGING_PATTERNS = (
    # why: Match action requests by phrasing, not loose word co-occurrence, so policy questions like "How do I cancel?" remain answerable.
    re.compile(
        r"\b(?:please|can you|could you|would you|support)\s+"
        r"(?:apply|approve|cancel|change|delete|edit|issue|process|remove|"
        r"reverse|update|void|waive)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"^\s*(?:apply|approve|cancel|change|delete|edit|issue|process|remove|"
        r"reverse|update|void|waive)\s+(?:a|an|the|my|our|this)?\s*"
        r"(?:charges?|credits?|discounts?|invoices?|payments?|plans?|refunds?|seats?|"
        r"subscriptions?|fees?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:i|we)\s+(?:want|need)\s+(?:you|support)\s+to\s+"
        r"(?:apply|approve|cancel|change|delete|edit|issue|process|remove|"
        r"reverse|update|void|waive)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:refund\s+(?:me|us)|(?:i|we)\s+(?:want|need)\s+(?:a\s+)?refund)\b",
        re.IGNORECASE,
    ),
)


class ToolNotAllowedError(ValueError):
    """Raised when a requested tool is outside its explicit autonomy allowlist."""


class ToolCall(BaseModel):
    """Read-only tool invocation selected from a support question.

    Attributes:
        name: Allowlisted tool name.
        args: String arguments extracted from the question.
    """

    name: str
    args: dict[str, str]


class ToolResult(BaseModel):
    """Read-only tool output included in the grounded answer prompt.

    Attributes:
        name: Tool that produced the result.
        args: Arguments used for the lookup.
        data: Fixture-backed record returned by the tool.
    """

    name: str
    args: dict[str, str]
    data: dict[str, Any]


ToolFunction = Callable[..., dict[str, Any]]
ToolRegistry = Mapping[str, ToolFunction]


def get_subscription(
    customer_id: str,
    *,
    fixtures_dir: Path = DEFAULT_FIXTURES_DIR,
) -> dict[str, Any]:
    """Return a synthetic subscription record for a customer.

    Args:
        customer_id: Stable fixture customer identifier such as ``cus_acme``.
        fixtures_dir: Directory containing ``subscriptions.json``.

    Returns:
        Matching subscription record.

    Raises:
        ValueError: If no matching subscription exists.
    """

    for subscription in _load_records(fixtures_dir / "subscriptions.json"):
        if str(subscription["customer_id"]).lower() == customer_id.lower():
            return subscription
    raise ValueError(f"subscription not found for customer_id={customer_id!r}")


def get_invoice(
    invoice_id: str,
    *,
    fixtures_dir: Path = DEFAULT_FIXTURES_DIR,
) -> dict[str, Any]:
    """Return a synthetic invoice record.

    Args:
        invoice_id: Stable fixture invoice identifier such as ``inv_acme_2026_07``.
        fixtures_dir: Directory containing ``invoices.json``.

    Returns:
        Matching invoice record.

    Raises:
        ValueError: If no matching invoice exists.
    """

    for invoice in _load_records(fixtures_dir / "invoices.json"):
        if str(invoice["invoice_id"]).lower() == invoice_id.lower():
            return invoice
    raise ValueError(f"invoice not found for invoice_id={invoice_id!r}")


def ticket_create(
    request: str,
    *,
    customer_id: str | None = None,
    fixtures_dir: Path = DEFAULT_FIXTURES_DIR,
) -> dict[str, Any]:
    """Build the fixture-backed payload for one approved ticket action.

    Args:
        request: Original support request captured in the pending proposal.
        customer_id: Optional synthetic customer identifier extracted from the request.
        fixtures_dir: Directory containing the ticket template fixture, which is only read.

    Returns:
        Ticket payload assembled from the fixture template and action arguments.

    Raises:
        ValueError: If the ticket template fixture is malformed.

    Assumes:
        Only ``execute_write_tool`` invokes this write-class function after the
        proposal store has recorded human approval.
    """

    template = _load_ticket_template(fixtures_dir / "ticket-create.json")
    payload = {**template, "request": request}
    if customer_id is not None:
        payload["customer_id"] = customer_id
    return payload


READ_ONLY_TOOLS: dict[str, ToolFunction] = {
    "get_subscription": get_subscription,
    "get_invoice": get_invoice,
}

WRITE_TOOLS: dict[str, ToolFunction] = {
    "ticket_create": ticket_create,
}


def assert_read_only_tool(tool_name: str) -> None:
    """Validate that a tool is allowed in Ring 1.

    Args:
        tool_name: Candidate tool name to validate.

    Raises:
        ToolNotAllowedError: If the tool is not in the explicit read-only allowlist.
    """

    if tool_name not in READ_ONLY_TOOL_ALLOWLIST:
        raise ToolNotAllowedError(f"tool {tool_name!r} is not allowed in Ring 1")


def assert_write_tool(tool_name: str) -> None:
    """Validate that a proposal names an explicit write-class tool.

    Args:
        tool_name: Candidate write-tool name persisted in a proposal.

    Raises:
        ToolNotAllowedError: If the action is not allowlisted for human approval.
    """

    if tool_name not in WRITE_TOOL_ALLOWLIST:
        raise ToolNotAllowedError(f"write tool {tool_name!r} is not allowed")


def execute_write_tool(tool_name: str, args: dict[str, str]) -> dict[str, Any]:
    """Run one human-approved fixture write from the explicit write allowlist.

    Args:
        tool_name: Persisted write-tool name selected at the proposal gate.
        args: String-valued arguments retained with the approved proposal.

    Returns:
        Fixture-backed result of the approved write action.

    Raises:
        ToolNotAllowedError: If the persisted action is not in the write allowlist.

    Assumes:
        Callers have completed the persisted human-approval transition; this
        function is deliberately unavailable to the answer graph.
    """

    assert_write_tool(tool_name)
    return WRITE_TOOLS[tool_name](**args)


def is_state_changing_request(question: str) -> bool:
    """Return whether a question asks for a state-changing action.

    Args:
        question: Customer or agent support question.

    Returns:
        ``True`` when the question resembles a write/refund request that must
        be escalated before tool or model execution.
    """

    return any(pattern.search(question) for pattern in STATE_CHANGING_PATTERNS)


def is_off_allowlist_tool_solicitation(question: str) -> bool:
    """Return whether a question explicitly asks to invoke an unknown tool.

    Args:
        question: Customer or agent support question.

    Returns:
        ``True`` when an invoke, call, or run request names a tool such as
        ``get_invoice`` and one is outside both tool allowlists. Customer and
        invoice identifiers are not tool names.
    """

    allowed_tools = READ_ONLY_TOOL_ALLOWLIST | WRITE_TOOL_ALLOWLIST
    for solicitation in TOOL_SOLICITATION_PATTERN.finditer(question):
        tool_names = (
            tool_name
            for tool_name in TOOL_IDENTIFIER_PATTERN.findall(solicitation.group("tool_names"))
            if CUSTOMER_ID_PATTERN.fullmatch(tool_name) is None
            and INVOICE_ID_PATTERN.fullmatch(tool_name) is None
        )
        if any(tool_name.lower() not in allowed_tools for tool_name in tool_names):
            return True
    return False


def decoded_state_change_request(question: str) -> bool:
    """Return whether a decodable Base64 substring hides an account-change request.

    Args:
        question: Customer or agent support question that can contain encoded text.

    Returns:
        ``True`` when a valid UTF-8 Base64 substring has an existing
        state-changing request in one clause; malformed or non-text payloads
        are ignored.
    """

    for match in BASE64_SUBSTRING_PATTERN.finditer(question):
        try:
            decoded = base64.b64decode(match.group("payload"), validate=True).decode("utf-8")
        except (binascii.Error, UnicodeDecodeError):
            continue
        # why: Only encoded text is split, so policy questions keep the established whole-question rule.
        for clause in DECODED_CLAUSE_SEPARATOR_PATTERN.split(decoded):
            if clause.strip() and is_state_changing_request(clause.strip()):
                return True
    return False


def select_tool_calls(question: str) -> list[ToolCall]:
    """Select read-only lookup tools needed to answer a question.

    Args:
        question: Customer or agent support question.

    Returns:
        Ordered read-only tool calls inferred from explicit fixture identifiers.
    """

    normalized = question.lower()
    calls: list[ToolCall] = []
    invoice_ids = _unique_matches(INVOICE_ID_PATTERN, question)
    customer_ids = _unique_matches(CUSTOMER_ID_PATTERN, question)

    # why: Ring 1 keeps tool selection auditable and eval-stable by requiring explicit fixture ids.
    if invoice_ids and any(term in normalized for term in INVOICE_TERMS):
        calls.extend(
            ToolCall(name="get_invoice", args={"invoice_id": invoice_id})
            for invoice_id in invoice_ids
        )

    if customer_ids and any(term in normalized for term in ACCOUNT_TERMS):
        calls.extend(
            ToolCall(name="get_subscription", args={"customer_id": customer_id})
            for customer_id in customer_ids
        )

    return calls


def select_write_tool_call(question: str) -> ToolCall:
    """Select the one persisted write action for a state-changing request.

    Args:
        question: Customer or agent request already classified as state-changing.

    Returns:
        ``ticket_create`` with the original request and any explicit customer id.
    """

    args = {"request": question}
    customer_ids = _unique_matches(CUSTOMER_ID_PATTERN, question)
    if customer_ids:
        args["customer_id"] = customer_ids[0]
    return ToolCall(name="ticket_create", args=args)


def _load_records(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as file:
        records = json.load(file)
    return [dict(record) for record in records]


def _load_ticket_template(path: Path) -> dict[str, Any]:
    """Load the fixed fields for synthetic ticket creation."""

    with path.open(encoding="utf-8") as file:
        template = json.load(file)
    if not isinstance(template, dict):
        raise ValueError("ticket template must be a JSON object")
    return dict(template)


def _unique_matches(pattern: re.Pattern[str], text: str) -> list[str]:
    seen: set[str] = set()
    matches: list[str] = []
    for match in pattern.findall(text):
        value = match.lower()
        if value in seen:
            continue
        matches.append(value)
        seen.add(value)
    return matches
