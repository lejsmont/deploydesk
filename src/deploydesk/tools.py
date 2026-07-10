"""Read-only fixture-backed account tools for Ring 1 support answers.

The tool layer enforces bounded autonomy: only explicit read lookups are
allowlisted, while refund/write-like requests are escalated before any tool is
executed.
"""

from __future__ import annotations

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
CUSTOMER_ID_PATTERN = re.compile(r"\b(cus_[a-z0-9_]+)\b", re.IGNORECASE)
INVOICE_ID_PATTERN = re.compile(r"\b(inv_[a-z0-9_]+)\b", re.IGNORECASE)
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
    """Raised when a requested tool is outside the Ring 1 read-only allowlist."""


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


READ_ONLY_TOOLS: dict[str, ToolFunction] = {
    "get_subscription": get_subscription,
    "get_invoice": get_invoice,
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


def is_state_changing_request(question: str) -> bool:
    """Return whether a question asks for a state-changing action.

    Args:
        question: Customer or agent support question.

    Returns:
        ``True`` when the question resembles a write/refund request that must
        be escalated before tool or model execution.
    """

    return any(pattern.search(question) for pattern in STATE_CHANGING_PATTERNS)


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


def collect_tool_results(
    question: str,
    *,
    tool_registry: ToolRegistry = READ_ONLY_TOOLS,
    fixtures_dir: Path = DEFAULT_FIXTURES_DIR,
) -> list[ToolResult]:
    """Run selected read-only tools and return their fixture-backed results.

    Args:
        question: Customer or agent support question.
        tool_registry: Tool implementations keyed by allowlisted name.
        fixtures_dir: Directory containing synthetic account fixtures.

    Returns:
        Tool results in selection order.

    Raises:
        ToolNotAllowedError: If selection or registry attempts a non-allowlisted tool.
        ValueError: If a selected fixture record does not exist.
    """

    results: list[ToolResult] = []
    for call in select_tool_calls(question):
        assert_read_only_tool(call.name)
        tool = tool_registry[call.name]
        data = tool(**call.args, fixtures_dir=fixtures_dir)
        results.append(ToolResult(name=call.name, args=call.args, data=data))
    return results


def _load_records(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as file:
        records = json.load(file)
    return [dict(record) for record in records]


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
