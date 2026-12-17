"""Price the fields that DeployDesk writes in its stream."""

import json
from fractions import Fraction
from math import ceil
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field

from deploydesk_gateway.settings import Prices, Settings

# why: Recount draft and repair calls when DeployDesk changes its repair limit.
ANSWER_CALLS = 3
# why: Recount draft, revision and repair calls when DeployDesk changes either limit.
ANSWER_CALLS_WITH_REVIEW = 6
# why: Recount answer-review calls when DeployDesk changes how many drafts answer review reads.
REVIEW_CALLS = 2
# why: Measure the largest answer model reply again if DeployDesk changes its output limits.
ANSWER_OUTPUT_TOKENS = 1_400
# why: Measure the largest answer-review model reply again if DeployDesk changes its output limit.
REVIEW_OUTPUT_TOKENS = 2_000
# why: DeployDesk's stream names the answer-review step after its storyboard node. This package
# can't import that name, so tests/gateway/test_cost.py checks that the two agree.
REVIEW_STEP = "review"


class Usage(BaseModel):
    """Read the reported counts for one model call, where null means the count is unknown."""

    input_tokens: Annotated[int, Field(strict=True, ge=0)] | None
    output_tokens: Annotated[int, Field(strict=True, ge=0)] | None


class StepFinished(BaseModel):
    """Read the step name and token counts from a finished step and ignore its other fields."""

    event: Literal["step_finished"]
    step: str
    tokens: list[Usage]


class Event(BaseModel):
    """Read the name of a stream event so the gateway can find steps and the last line."""

    event: str


def parse_json(raw: bytes | bytearray) -> Any:
    """Read an incoming JSON value, raising on invalid JSON including nonfinite numbers."""

    def reject_constant(_: str) -> None:
        raise ValueError("Invalid JSON number")

    return json.loads(raw, parse_constant=reject_constant)


def _call_cost(input_tokens: int, output_tokens: int, prices: Prices) -> Fraction:
    return input_tokens * prices.input + output_tokens * prices.output


def reservation_cost(settings: Settings, review: bool) -> int:
    """Return what one run reserves, in whole millionths of a dollar, rounded up once.

    It counts every model call that the limits on one run allow. Each call counts
    `reserved_input_tokens_per_call` input tokens, and the longest reply its model may write. A
    call with longer input costs more, so a run can cost more than this.

    `review` says whether the run asked for answer review, which adds its own calls and prices.
    """

    inputs = settings.reserved_input_tokens_per_call
    answer_call = _call_cost(inputs, ANSWER_OUTPUT_TOKENS, settings.answer_prices)
    if not review:
        return ceil(ANSWER_CALLS * answer_call)
    review_call = _call_cost(inputs, REVIEW_OUTPUT_TOKENS, settings.review_prices)
    return ceil(ANSWER_CALLS_WITH_REVIEW * answer_call + REVIEW_CALLS * review_call)


class StreamCost:
    """Add the stream's reported usage and keep the reason if complete pricing is impossible."""

    def __init__(self, settings: Settings) -> None:
        """Start with no calls counted and wait for a terminal event."""

        self._settings = settings
        self._total = Fraction()
        self._finished = False
        self.reason: str | None = None
        self.error_type: str | None = None

    def read(self, raw: bytes) -> None:
        """Price one whole line. An unreadable event or unknown count makes the run unmeasurable."""

        if self.reason is not None:
            return
        if self._finished:
            self.reason = "invalid_stream"
            return
        try:
            value = parse_json(raw)
            event = Event.model_validate(value).event
            if event == "run_finished":
                self._finished = True
            elif event == "run_failed":
                self.reason = "run_failed"
            elif event == "step_finished":
                step = StepFinished.model_validate(value)
                prices = self._settings.review_prices if step.step == REVIEW_STEP else self._settings.answer_prices
                for call in step.tokens:
                    if call.input_tokens is None or call.output_tokens is None:
                        self.reason = "unknown_tokens"
                        return
                    self._total += _call_cost(call.input_tokens, call.output_tokens, prices)
        except (ValueError, RecursionError) as exc:
            self.reason = "invalid_stream"
            self.error_type = type(exc).__name__

    def measured(self) -> int | None:
        """Return rounded millionths if the stream ended with every call priced, or None."""

        return ceil(self._total) if self._finished and self.reason is None else None
