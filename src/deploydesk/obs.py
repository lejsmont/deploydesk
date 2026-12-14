"""Set up the web service's logging, and write one JSON line for each question answered over HTTP.

This module owns the fields of that line. The question and answer text, the chunks and the
look-up records appear only when LOG_ANSWER_TEXT is on. Answer review's drafts and reasons never
appear.
"""

from __future__ import annotations

import hashlib
import json
import logging

from deploydesk.config import configured_log_answer_text
from deploydesk.schema import AnswerRun, AnswerTrace, TraceToolCall
from deploydesk.tools import DEFAULT_FIXTURES_DIR, resolve_tool_evidence

logger = logging.getLogger(__name__)

# why: Formatting adds `message` and `asctime` to a record, so neither is a field the caller passed.
_STANDARD_LOG_FIELDS = frozenset(vars(logging.makeLogRecord({}))) | {"message", "asctime"}


class _ServiceLogFormatter(logging.Formatter):
    """Print a record's message as it is, or as one JSON object when the call passed fields.

    The JSON object holds the message as ``event``, beside each field passed with ``extra=``. A
    traceback still follows on the lines after it.
    """

    def format(self, record: logging.LogRecord) -> str:
        """Return the printed line, followed by any traceback, as the standard formatter would."""

        try:
            plain = super().format(record)
        except Exception:
            # why: A broken message or traceback must leave a printable line.
            return record.msg if isinstance(record.msg, str) else "Log message could not be formatted"
        try:
            fields = {key: value for key, value in vars(record).items() if key not in _STANDARD_LOG_FIELDS}
            if fields:
                line = json.dumps(
                    {**fields, "event": record.message},
                    sort_keys=True, separators=(",", ":"), default=str, allow_nan=False,
                )
                # why: The standard formatter puts the traceback after the message.
                return line + plain[len(record.message):]
        except Exception:
            # why: Bad fields, such as a list that contains itself, must leave the message visible.
            return plain
        return plain


def configure_service_logging() -> None:
    """Set up the web service's logging at startup.

    Add a handler that writes to standard error, only when the root logger has none. Turn on INFO
    for the request line alone. Other lines print at WARNING or above, as JSON when they carry
    fields.
    """

    handler = logging.StreamHandler()
    handler.setFormatter(_ServiceLogFormatter())
    logging.basicConfig(handlers=[handler])
    # why: Of the INFO lines, only the request line prints. Cloud Run's request log already records
    # each 401 and 429, and a flood would otherwise print a line for each.
    logger.setLevel(logging.INFO)


def log_request_trace(
    *, query: str, run: AnswerRun, latency_ms: float, request_id: str,
    prompt_version: str, answer_provider: str, answer_model: str, data_version: str = "",
) -> None:
    """Emit one JSON log line for a completed support request.

    With LOG_ANSWER_TEXT on, the line adds the question and answer text, the final chunks, each
    look-up's arguments and record, and the answer's citations. If the look-up
    join fails, the line names only the error's type, and the caller's response doesn't change.

    Args:
        query: Customer or agent support question. Raw text is logged only with LOG_ANSWER_TEXT=true.
        run: Answer plus compact execution trace from the support loop.
        latency_ms: End-to-end HTTP request latency in milliseconds.
        request_id: Random hex id made before the request started answering. The response
            returns the same id in its X-Request-Id header.
        prompt_version: ``prompting.prompt_version()``, read when the request started.
        answer_provider: Provider from the settings that built this request's model client;
            ``""`` when the request built none.
        data_version: Verified match between local files and the index load, or ``""``.
        answer_model: Model from those same settings; ``""`` when the request built none.
    """

    # why: Select approved fields; dumping the run would copy review reasons and drafts.
    text_fields: dict[str, object] = {}
    if configured_log_answer_text():
        text_fields.update(
            question_text=query,
            answer_text=run.answer.text,
            passages=_final_passages(run.trace),
            citations=[citation.model_dump(mode="json") for citation in run.answer.citations],
        )
        try:
            text_fields["tool_evidence"] = resolve_tool_evidence(
                run.trace.tool_calls, fixtures_dir=DEFAULT_FIXTURES_DIR,
            )
        except ValueError as exc:
            # why: The answer is already made, so a failed join must not become a 503 response.
            # Keep only the type, as the log does for other errors.
            text_fields["tool_evidence_error"] = type(exc).__name__
    logger.info(
        json.dumps(
            {
                "event": "request_completed",
                "request_id": request_id,
                "prompt_version": prompt_version,
                "data_version": data_version,
                "answer_provider": answer_provider,
                "answer_model": answer_model,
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


def _final_passages(trace: AnswerTrace) -> list[dict[str, object]]:
    """Return the record of each chunk the answer model was given, in the order it saw them."""

    # why: A later search can return the same id with a new rank or text; the model saw the later one.
    latest = {hit.chunk_id: hit for step in trace.retrieval_steps for hit in step.hits}
    return [latest[chunk_id].model_dump(mode="json") for chunk_id in trace.retrieved_chunk_ids]


def _query_metadata(query: str) -> dict[str, int | str]:
    normalized_query = " ".join(query.split())
    return {
        "length": len(normalized_query),
        "sha256_16": hashlib.sha256(normalized_query.encode("utf-8")).hexdigest()[:16],
    }


def _tool_call_metadata(tool_call: TraceToolCall) -> dict[str, object]:
    """Return safe log fields for one attempted read-only tool call.

    This field keeps argument names only, with LOG_ANSWER_TEXT on or off. With it on, the values
    reach the line through ``tool_evidence`` instead.

    Args:
        tool_call: Trace entry whose name, argument names and outcome this copies.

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
    return trace.model_dump(include={
        "review_failure_errors", "review_failure_message", "unreviewed_after_revision",
    })
