"""Tests for structured request logging."""

from __future__ import annotations

import json

import pytest

from deploydesk.obs import log_request_trace
from deploydesk.schema import Answer, AnswerRun, AnswerTrace, TraceToolCall


def test_log_request_trace_emits_json_without_raw_query_or_tool_args(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Assert request logs preserve trace fields without sensitive raw values.

    Args:
        caplog: Pytest log capture fixture for structured request fields.
    """

    run = AnswerRun(
        answer=Answer(
            text="The account is on Pro.",
            citations=[{"doc_id": "subscriptions.md", "chunk_id": "subscriptions.md::chunk-0"}],
            confidence=0.9,
            needs_escalation=False,
        ),
        trace=AnswerTrace(
            retrieved_chunk_ids=["subscriptions.md::chunk-0"],
            tool_calls=[
                TraceToolCall(
                    name="get_subscription",
                    args={"customer_id": "cus_acme", "email": "ada@example.com"},
                )
            ],
            final_decision="answered",
        ),
    )
    raw_query = "What is the plan for\n  ada@example.com customer cus_acme?"
    normalized_query = "What is the plan for ada@example.com customer cus_acme?"
    caplog.set_level("INFO", logger="deploydesk.obs")

    log_request_trace(
        query=raw_query,
        run=run,
        latency_ms=12.345,
    )

    records = [record for record in caplog.records if record.name == "deploydesk.obs"]
    assert len(records) == 1
    payload = json.loads(records[0].message)
    assert payload == {
        "event": "request_completed",
        "query": {"length": len(normalized_query), "sha256_16": payload["query"]["sha256_16"]},
        "retrieved_chunk_ids": ["subscriptions.md::chunk-0"],
        "tool_calls": [{"name": "get_subscription", "arg_keys": ["customer_id", "email"]}],
        "act_observe_iterations": 0,
        "escalated": False,
        "latency_ms": 12.35,
    }
    assert "ada@example.com" not in records[0].message
    assert "cus_acme" not in records[0].message
