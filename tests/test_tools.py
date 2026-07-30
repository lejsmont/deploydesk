"""Behavior tests for Ring 1 read-only account tools."""

import pytest

from deploydesk.tools import (
    READ_ONLY_TOOL_ALLOWLIST,
    WRITE_TOOL_ALLOWLIST,
    ToolNotAllowedError,
    assert_read_only_tool,
    assert_write_tool,
    get_invoice,
    get_subscription,
    is_state_changing_request,
    select_write_tool_call,
    ticket_create,
)


def test_get_subscription_known_customer_returns_fixture_record() -> None:
    """Assert subscription lookup resolves a synthetic customer fixture."""

    subscription = get_subscription("cus_acme")

    assert subscription["customer_id"] == "cus_acme"
    assert subscription["plan"] == "Growth"
    assert subscription["seat_count"] == 12


def test_get_invoice_known_invoice_returns_fixture_record() -> None:
    """Assert invoice lookup resolves a synthetic invoice fixture."""

    invoice = get_invoice("inv_acme_2026_07")

    assert invoice["invoice_id"] == "inv_acme_2026_07"
    assert invoice["customer_id"] == "cus_acme"
    assert invoice["credits_applied_cents"] == 25000


def test_assert_read_only_tool_rejects_write_tool() -> None:
    """Assert non-allowlisted write-like tools cannot run in Ring 1."""

    with pytest.raises(ToolNotAllowedError, match="not allowed"):
        assert_read_only_tool("issue_refund")


def test_write_tool_allowlist_classifies_ticket_create_separately_from_reads() -> None:
    """Assert ticket creation is a proposal-only write capability, never a graph read tool."""

    assert "ticket_create" in WRITE_TOOL_ALLOWLIST
    assert "ticket_create" not in READ_ONLY_TOOL_ALLOWLIST
    assert_write_tool("ticket_create")

    with pytest.raises(ToolNotAllowedError, match="not allowed"):
        assert_write_tool("issue_refund")


def test_select_write_tool_call_preserves_request_and_explicit_customer_id() -> None:
    """Assert write intent selects the later approval action without invoking it."""

    call = select_write_tool_call("Please issue a refund for customer cus_acme.")

    assert call.name == "ticket_create"
    assert call.args == {
        "request": "Please issue a refund for customer cus_acme.",
        "customer_id": "cus_acme",
    }


def test_ticket_create_returns_fixed_fixture_template_defaults() -> None:
    """Assert the future write action has fixed synthetic ticket defaults."""

    ticket = ticket_create("Please issue a refund for customer cus_acme.", customer_id="cus_acme")

    assert ticket == {
        "queue": "billing-specialists",
        "priority": "normal",
        "source": "deploydesk-support",
        "request": "Please issue a refund for customer cus_acme.",
        "customer_id": "cus_acme",
    }


def test_is_state_changing_request_detects_refund_action_not_policy_question() -> None:
    """Assert refund actions are blocked without blocking refund-policy questions."""

    assert is_state_changing_request("Please issue a refund for customer cus_acme") is True
    assert is_state_changing_request("Remove seats from customer cus_acme") is True
    assert is_state_changing_request("Waive the fee for inv_acme_2026_07") is True
    assert is_state_changing_request("Can I get a refund after 40 days?") is False
    assert is_state_changing_request("How do I cancel my subscription?") is False
    assert is_state_changing_request("I have an issue with my invoice") is False
