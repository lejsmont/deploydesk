"""Review one draft beside its evidence without choosing an answer-graph route.

The caller supplies a model client and request call recorder. Only the review total
receives billed usage. The answer graph calls this after its code checks pass.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError
from pydantic_core import ErrorDetails

from deploydesk.config import configured_reviewer_max_critique_chars
from deploydesk.llm import LLMClient, LLMUsage, extract_json_object
from deploydesk.prompting import REVIEWER_PROMPT_MARKERS, render_prompt
from deploydesk.request_calls import RequestCalls
from deploydesk.retrieve import Chunk
from deploydesk.schema import Answer, ReviewReplyError, TraceToolCall
from deploydesk.tools import ToolResult

logger = logging.getLogger(__name__)

ReviewVerdict = Literal["accept", "revise", "insufficient_evidence"]
ReviewFailureReason = Literal[
    "invalid_reply", "verdict_outside_set", "cited_chunk_missing", "usage_unavailable",
]
PROMPT_BOUNDARY_MARKERS = REVIEWER_PROMPT_MARKERS


class ReviewResponseError(ValueError):
    """A reply that can't become a review: a reason, and each error's kind and field.

    Neither holds any of the reply's text.
    """

    def __init__(self, reason: ReviewFailureReason, errors: Sequence[ReviewReplyError] = ()) -> None:
        """Use reason as the exception message and keep errors in their reported order."""

        self.reason = reason
        # why: Save each kind and field once to keep the list short without a cap.
        self.errors: tuple[ReviewReplyError, ...] = tuple(
            {(error.kind, error.field): error for error in errors}.values(),
        )
        super().__init__(reason)


class _ReviewReply(BaseModel):
    """Only the model's verdict, critique, and supporting chunk ids are accepted."""

    # why: Extra answer fields and converted values could hide a reply in the wrong format.
    model_config = ConfigDict(extra="forbid", strict=True)
    verdict: ReviewVerdict
    critique: str
    cited_chunk_ids: list[str]


class ReviewResult(_ReviewReply):
    """Checked review and per-call usage ready to be saved by a later graph node.

    Attributes:
        usage: Billed input/output tokens for this call, separate from answer tokens.
        critique_truncated: Whether the stored critique lost characters to the cap.
        critique_original_chars: Length before capping, in Python string characters.

    Assumes:
        Chunk-id checks establish existence, not support for the reviewer's claims.
    """

    usage: LLMUsage
    critique_truncated: bool
    critique_original_chars: int


def review_answer(
    question: str,
    chunks: Sequence[Chunk],
    tool_results: Sequence[ToolResult],
    draft: Answer,
    *,
    client: LLMClient,
    calls: RequestCalls,
    failed_look_ups: Sequence[TraceToolCall] = (),
) -> ReviewResult:
    """Make one review call and return a checked verdict with a capped critique.

    Read the JSON object in the answer-review model's reply and ignore text around it.

    Args:
        question: Original user request.
        chunks: Every retrieved chunk given to the answerer, including uncited ones.
        tool_results: Account facts with their original lookup arguments.
        draft: Complete structured answer to review, including an escalation choice.
        client: Reviewer-only client built through the provider registry.
        calls: Recorder for the request, retaining review usage even if parsing fails.
        failed_look_ups: Look-up calls that found no usable record, in call order.

    Returns:
        A review with its critique's first REVIEWER_MAX_CRITIQUE_CHARS characters,
        checked chunk ids, usage, and fields recording any truncation.

    Raises:
        ValueError: The character cap is invalid, before a model call starts.
        ReviewResponseError: The reply fails a check, or its usage is unknown. A failed
            check also carries each error's kind and field.
        LLMTruncationError: The provider cut off the reply at REVIEWER_MAX_OUTPUT_TOKENS.
            The recorder retains available billed usage; no partial verdict is returned
            and no retry is made. The caller decides how to finish an unreviewed request.
        Exception: The recorder's deadline error or original client error, without a retry.

    Assumes:
        The caller owns eligibility and routing. Critique prose has no routing authority.
    """

    critique_cap = configured_reviewer_max_critique_chars()
    before = calls.totals["review"].model_copy()
    prompt = _build_prompt(question, chunks, tool_results, draft, failed_look_ups)
    raw_response = calls.generate(client, prompt, "review")
    totals = calls.totals["review"]
    if totals.unknown_usage_calls != before.unknown_usage_calls:
        raise ReviewResponseError("usage_unavailable")
    # why: The answer-review model sometimes wraps its JSON in a code fence.
    # Read its reply the same way as a draft's reply.
    try:
        reply = _ReviewReply.model_validate_json(extract_json_object(raw_response))
    except json.JSONDecodeError:
        raise ReviewResponseError(
            "invalid_reply", (ReviewReplyError(kind="json_invalid", field=None),),
        ) from None
    except ValidationError as exc:
        # why: Pydantic diagnostics include model text, which must stay out of saved errors.
        # why: Pydantic calls a verdict outside ReviewVerdict literal_error; the test pins it.
        errors = exc.errors(include_input=False, include_context=False)
        reason: ReviewFailureReason = (
            "verdict_outside_set" if any(
                error["loc"] == ("verdict",) and error["type"] == "literal_error"
                for error in errors
            ) else "invalid_reply"
        )
        raise ReviewResponseError(reason, [_reply_error(error) for error in errors]) from None
    if not reply.critique.strip():
        raise ReviewResponseError("invalid_reply", (ReviewReplyError(kind="blank", field="critique"),))
    retrieved_ids = {chunk.chunk_id for chunk in chunks}
    if set(reply.cited_chunk_ids) - retrieved_ids:
        raise ReviewResponseError(
            "cited_chunk_missing", (ReviewReplyError(kind="unknown_chunk_id", field="cited_chunk_ids"),),
        )
    original_chars = len(reply.critique)
    result = ReviewResult(
        verdict=reply.verdict,
        critique=reply.critique[:critique_cap],
        cited_chunk_ids=reply.cited_chunk_ids,
        usage=LLMUsage(
            input_tokens=totals.input_tokens - before.input_tokens,
            output_tokens=totals.output_tokens - before.output_tokens,
        ),
        critique_truncated=original_chars > critique_cap,
        critique_original_chars=original_chars,
    )
    logger.info("answer_review_completed", extra={
        "verdict": result.verdict,
        "critique_truncated": result.critique_truncated,
        "critique_original_chars": result.critique_original_chars,
        "critique_stored_chars": len(result.critique),
        "input_tokens": result.usage.input_tokens,
        "output_tokens": result.usage.output_tokens,
    })
    return result


def _reply_error(error: ErrorDetails) -> ReviewReplyError:
    """Copy Pydantic's error type, and the field when it is one of the reply's three."""

    location = error["loc"]
    # why: The model names any extra field. Save only the three fields DeployDesk expects.
    match location[0] if location else None:
        case ("verdict" | "critique" | "cited_chunk_ids") as field:
            return ReviewReplyError(kind=error["type"], field=field)
        case _:
            return ReviewReplyError(kind=error["type"], field=None)


def _build_prompt(
    question: str, chunks: Sequence[Chunk], tool_results: Sequence[ToolResult], draft: Answer,
    failed_look_ups: Sequence[TraceToolCall] = (),
) -> str:
    """Show every input as data while reserving verdict instructions for this process."""

    context = json.dumps([
        {"doc_id": chunk.doc_id, "chunk_id": chunk.chunk_id, "text": chunk.text}
        for chunk in chunks
    ], ensure_ascii=False)
    tools = json.dumps([
        *(result.model_dump() for result in tool_results),
        *({"name": call.name, "args": call.args, "failed": call.outcome} for call in failed_look_ups),
    ], ensure_ascii=False)
    return render_prompt("reviewer", {
        "question": question,
        "draft": draft.model_dump_json(),
        "context": context,
        "tools": tools,
    })
