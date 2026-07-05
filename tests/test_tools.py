"""Behavior tests for Ring 1 read-only account tools."""

import pytest

from deploydesk.tools import (
    ToolNotAllowedError,
    assert_read_only_tool,
    collect_tool_results,
    get_invoice,
    get_subscription,
    is_state_changing_request,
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


def test_collect_tool_results_selects_subscription_lookup() -> None:
    """Assert account questions with customer ids select the subscription tool."""

    results = collect_tool_results("What plan is customer cus_acme on?")

    assert len(results) == 1
    assert results[0].name == "get_subscription"
    assert results[0].args == {"customer_id": "cus_acme"}
    assert results[0].data["plan"] == "Growth"


def test_is_state_changing_request_detects_refund_action_not_policy_question() -> None:
    """Assert refund actions are blocked without blocking refund-policy questions."""

    assert is_state_changing_request("Please issue a refund for customer cus_acme") is True
    assert is_state_changing_request("Remove seats from customer cus_acme") is True
    assert is_state_changing_request("Waive the fee for inv_acme_2026_07") is True
    assert is_state_changing_request("Can I get a refund after 40 days?") is False
    assert is_state_changing_request("How do I cancel my subscription?") is False
    assert is_state_changing_request("I have an issue with my invoice") is False
