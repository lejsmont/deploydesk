"""Structured request logging for proto-observability.

This module owns the single JSON request log emitted by HTTP callers. It keeps
customer-supplied text out by default and tool argument values out always, preserving the
trace fields needed for debugging request behavior.
"""

from __future__ import annotations

import hashlib
import json
import logging

from deploydesk.config import configured_log_answer_text
from deploydesk.schema import AnswerRun, AnswerTrace, TraceToolCall

logger = logging.getLogger(__name__)


def log_request_trace(*, query: str, run: AnswerRun, latency_ms: float) -> None:
    """Emit one JSON log line for a completed support request.

    Args:
        query: Customer or agent support question. Raw text is logged only with LOG_ANSWER_TEXT=true.
        run: Answer plus compact execution trace from the support loop.
        latency_ms: End-to-end HTTP request latency in milliseconds.
    """

    # why: Add only the two reviewed text fields; serializing the run would expose tool values.
    text_fields = (
        {"question_text": query, "answer_text": run.answer.text}
        if configured_log_answer_text()
        else {}
    )
    logger.info(
        json.dumps(
            {
                "event": "request_completed",
                **text_fields,
                "query": _query_metadata(query),
                "model_calls": _model_call_metadata(run.trace),
                "retrieved_chunk_ids": run.trace.retrieved_chunk_ids,
                "tool_calls": [_tool_call_metadata(tool_call) for tool_call in run.trace.tool_calls],
                "act_observe_iterations": run.trace.act_observe_iterations,
                "iteration_causes": run.trace.iteration_causes,
                "validation_verdicts": run.trace.validation_verdicts,
                "review_verdicts": [review.verdict for review in run.trace.reviews],
                "review_skipped": run.trace.review_skipped,
                "review_failure_reason": run.trace.review_failure_reason,
                **_review_optional_metadata(run.trace),
                "deficiency_kind": (
                    run.trace.deficiency.kind if run.trace.deficiency is not None else None
                ),
                "final_decision": run.trace.final_decision,
                "escalation_reason": run.trace.escalation_reason,
                "escalated": run.answer.needs_escalation,
                "latency_ms": round(latency_ms, 2),
            },
            sort_keys=True,
            separators=(",", ":"),
        )
    )


def _query_metadata(query: str) -> dict[str, int | str]:
    normalized_query = " ".join(query.split())
    return {
        "length": len(normalized_query),
        "sha256_16": hashlib.sha256(normalized_query.encode("utf-8")).hexdigest()[:16],
    }


def _tool_call_metadata(tool_call: TraceToolCall) -> dict[str, object]:
    """Return safe log fields for one attempted read-only tool call.

    Args:
        tool_call: Trace entry whose argument values must remain out of logs.

    Returns:
        Tool name, argument keys, and the safe lookup outcome.
    """

    return {
        "name": tool_call.name,
        "arg_keys": sorted(tool_call.args),
        "outcome": tool_call.outcome,
    }


def _model_call_metadata(trace: AnswerTrace) -> dict[str, dict[str, int | None]] | None:
    """Serialize only call totals, preserving unknown counts in older traces."""

    if trace.model_calls is None:
        return None
    return {kind: totals.model_dump(mode="json") for kind, totals in trace.model_calls.items()}


def _review_optional_metadata(trace: AnswerTrace) -> dict[str, object]:
    """Read only the optional review fields that the trace itself would save."""

    # why: Dumping the whole trace into logs would copy tool arguments and model-written text.
    return trace.model_dump(include={"review_failure_message", "unreviewed_after_revision"})
