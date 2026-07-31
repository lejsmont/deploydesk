"""Tests for structured request logging."""

from __future__ import annotations

import json

import pytest

from deploydesk.obs import log_request_trace
from deploydesk.schema import Answer, AnswerRun, AnswerTrace, Deficiency, TraceToolCall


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
        "tool_calls": [
            {"name": "get_subscription", "arg_keys": ["customer_id", "email"], "outcome": "ok"}
        ],
        "act_observe_iterations": 0,
        "iteration_causes": [],
        "validation_verdicts": [],
        "deficiency_kind": None,
        "final_decision": "answered",
        "escalation_reason": None,
        "escalated": False,
        "latency_ms": 12.35,
    }
    assert "ada@example.com" not in records[0].message
    assert "cus_acme" not in records[0].message


def test_log_request_trace_records_validator_abstention_without_deficiency_detail(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Assert HTTP observability exposes abstention state without request details.

    Args:
        caplog: Pytest log capture fixture for the JSON request event.
    """

    run = AnswerRun(
        answer=Answer(
            text="I do not have the retrieved policy evidence required to answer this safely.",
            citations=[],
            confidence=0.0,
            needs_escalation=True,
        ),
        trace=AnswerTrace(
            retrieved_chunk_ids=[],
            tool_calls=[],
            act_observe_iterations=2,
            iteration_causes=["planner_fetch", "validator_rejection"],
            validation_verdicts=["validator_rejection", "validator_rejection", "abstained"],
            deficiency=Deficiency(
                kind="missing_evidence",
                detail="No retrieved policy evidence covers the requested support information.",
            ),
            final_decision="abstained",
        ),
    )
    caplog.set_level("INFO", logger="deploydesk.obs")

    log_request_trace(query="Does DeployDesk sign a HIPAA agreement?", run=run, latency_ms=4.0)

    payload = json.loads(caplog.records[-1].message)
    assert payload["final_decision"] == "abstained"
    assert payload["escalation_reason"] is None
    assert payload["validation_verdicts"][-1] == "abstained"
    assert payload["deficiency_kind"] == "missing_evidence"
    assert "No retrieved policy evidence" not in caplog.records[-1].message
