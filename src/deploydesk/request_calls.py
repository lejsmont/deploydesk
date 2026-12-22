"""Count application model calls and their provider usage within one answer request.

This module does not retain prompts or provider exception bodies. Clients shared across
requests must serialize calls if their usage counters are shared too.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from time import monotonic
from typing import TypedDict

from deploydesk.config import (
    LLMTimeoutSettings,
    configured_llm_timeouts,
    configured_llm_truncation_max_output_tokens,
    configured_request_deadline_seconds,
)
from deploydesk.llm import LLMClient, LLMUsage
from deploydesk.schema import ModelCallClass, ModelCallTotals


class RequestDeadlineExceeded(RuntimeError):
    """No model call can start with its configured allowance before the request deadline."""


class _GenerateOptions(TypedDict, total=False):
    """Name the adapter keywords to forward when the caller supplied them."""

    max_output_tokens: int
    reply_schema: Mapping[str, object]


class RequestCalls:
    """Own one request's call counters and optionally share each call's counts with `on_usage`.

    The receiver gets input and output tokens in that order, with two nulls for unknown usage.
    """

    def __init__(self, *, client: LLMClient | None = None) -> None:
        """Start counters after validating that the configured deadline can admit a call.

        Args:
            client: Optional answer adapter whose ordinary reply cap is checked before work starts.

        Raises:
            ValueError: Timing settings are invalid or the attempt allowance exceeds
                the full request deadline, or retry room does not exceed the adapter's ordinary cap.
        """

        deadline_seconds = configured_request_deadline_seconds()
        self.on_usage: Callable[[int | None, int | None], None] | None = None
        self.deadline = monotonic() + deadline_seconds
        self.timeouts = configured_llm_timeouts()
        ordinary_limit = getattr(client, "max_output_tokens", None)
        self.truncation_max_output_tokens = configured_llm_truncation_max_output_tokens(
            ordinary_limit=ordinary_limit if isinstance(ordinary_limit, int) else None,
        )
        self.expanded_reply_used = False
        # why: A configuration that cannot admit even one call is an operator error, not an abstention.
        if _call_allowance_seconds(self.timeouts) > deadline_seconds:
            raise ValueError(
                "LLM_TIMEOUT_SECONDS * (LLM_MAX_RETRIES + 1) must not exceed "
                "REQUEST_DEADLINE_SECONDS"
            )
        kinds: tuple[ModelCallClass, ...] = ("draft", "repair", "review")
        self.totals: dict[ModelCallClass, ModelCallTotals] = {
            kind: ModelCallTotals(expanded_reply_calls=0) for kind in kinds
        }

    def generate(
        self, client: LLMClient, prompt: str, kind: ModelCallClass,
        *, max_output_tokens: int | None = None, reply_schema: Mapping[str, object] | None = None,
    ) -> str:
        """Call a model and record count and usage even when parsing or transport fails.

        Args:
            client: Text client with optional provider counters.
            prompt: Complete caller-owned prompt, never retained here.
            kind: Draft, repair, or review purpose.
            max_output_tokens: Optional larger reply limit, counted when the call starts.
            reply_schema: Optional JSON schema for this reply.

        Returns:
            Raw model response text.

        Raises:
            RequestDeadlineExceeded: The next call would cross the admission deadline.
            LLMTruncationError: A cut-off reply, after recording its call and available usage.
            Exception: The original client failure after recording available counts.
        """

        # why: The deadline is checked only before a call; no thread or socket is cancelled during a reply.
        client_timeouts = getattr(client, "timeouts", None)
        timeouts = client_timeouts if isinstance(client_timeouts, LLMTimeoutSettings) else self.timeouts
        call_allowance_seconds = _call_allowance_seconds(timeouts)
        if monotonic() + call_allowance_seconds > self.deadline:
            raise RequestDeadlineExceeded("request_deadline_exhausted")
        totals = self.totals[kind]
        before_usage = _usage(client)
        before_attempts = _attempts(client)
        totals.application_calls += 1
        if max_output_tokens is not None:
            totals.expanded_reply_calls = (totals.expanded_reply_calls or 0) + 1
            # why: Review calls share accounting but cannot spend the answer's larger retry.
            if kind == "repair":
                self.expanded_reply_used = True
        failed = True
        try:
            # why: Answer review can still use a text-only client when neither option is needed.
            options: _GenerateOptions = {}
            if max_output_tokens is not None:
                options["max_output_tokens"] = max_output_tokens
            if reply_schema is not None:
                options["reply_schema"] = reply_schema
            response = client.generate(prompt, **options)
            failed = False
            return response
        finally:
            after_usage = _usage(client)
            after_attempts = _attempts(client)
            input_tokens = output_tokens = None
            # why: The provider can bill a retried attempt, but the final reply reports only its own
            # tokens. So a call with more than one attempt has unknown usage.
            retried = (before_attempts is not None and after_attempts is not None
                       and after_attempts - before_attempts > 1)
            # why: A failed transport can still be billed even when no new usage reached the client.
            if retried or before_usage is None or after_usage is None or (failed and after_usage == before_usage) or (
                after_usage.input_tokens < before_usage.input_tokens
                or after_usage.output_tokens < before_usage.output_tokens
            ):
                totals.unknown_usage_calls += 1
            else:
                input_tokens = after_usage.input_tokens - before_usage.input_tokens
                output_tokens = after_usage.output_tokens - before_usage.output_tokens
                totals.input_tokens += input_tokens
                totals.output_tokens += output_tokens
            if before_attempts is None or after_attempts is None or after_attempts < before_attempts:
                totals.transport_attempts = None
            elif totals.transport_attempts is not None:
                totals.transport_attempts += after_attempts - before_attempts
            if self.on_usage is not None:
                self.on_usage(input_tokens, output_tokens)


def _call_allowance_seconds(timeouts: LLMTimeoutSettings) -> float:
    """Share the attempt allowance between configuration validation and call admission."""

    # why: One application call can use every SDK retry; reserve each attempt before starting.
    return timeouts.timeout_seconds * (timeouts.max_retries + 1)


def _usage(client: LLMClient) -> LLMUsage | None:
    """Read counters without letting unavailable usage replace a response or error."""

    try:
        usage = client.usage
    except Exception:
        return None
    if not isinstance(usage, LLMUsage):
        return None
    if any(isinstance(value, bool) or not isinstance(value, int) or value < 0
           for value in (usage.input_tokens, usage.output_tokens)):
        return None
    return usage


def _attempts(client: LLMClient) -> int | None:
    """Read optional HTTP-send counts; a text-only double reports no transport data."""

    value = getattr(client, "transport_attempts", None)
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None
