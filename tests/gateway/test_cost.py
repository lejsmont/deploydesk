"""Check the gateway's reservation and stream pricing against DeployDesk's schema."""

import json
from typing import get_args

import pytest
from pydantic import BaseModel

from deploydesk import config
from deploydesk.query_stream import RunFailed, RunFinished
from deploydesk.schema import Answer, AnswerTrace, ModelCallTokens, StepFinishedEvent, StepResult
from deploydesk.step_events import STORYBOARD
from deploydesk_gateway.cost import (
    ANSWER_CALLS,
    ANSWER_CALLS_WITH_REVIEW,
    ANSWER_OUTPUT_TOKENS,
    REVIEW_CALLS,
    REVIEW_OUTPUT_TOKENS,
    REVIEW_STEP,
    Event,
    StepFinished,
    StreamCost,
    Usage,
    reservation_cost,
)
from deploydesk_gateway.settings import Settings
from tests.gateway.support import FINISHED


def test_review_price_step_matches_deploydesk_storyboard():
    """Use the step name that DeployDesk writes for calls to the answer-review model."""

    assert REVIEW_STEP == STORYBOARD["nodes"]["review"]


def test_reservation_matches_deploydesk_limits_and_sample_prices(gateway_env):
    """Use the most expensive permitted model calls to reserve money before they start."""

    settings = Settings.from_env(gateway_env)
    assert ANSWER_CALLS == 1 + config.DEFAULT_MAX_REPAIRS
    assert ANSWER_CALLS_WITH_REVIEW == ANSWER_CALLS * (1 + config.DEFAULT_MAX_REVISIONS)
    assert REVIEW_CALLS == 1 + config.DEFAULT_MAX_REVISIONS
    assert ANSWER_OUTPUT_TOKENS == config.DEFAULT_LLM_TRUNCATION_MAX_OUTPUT_TOKENS
    assert ANSWER_OUTPUT_TOKENS >= config.DEFAULT_LLM_MAX_OUTPUT_TOKENS
    assert REVIEW_OUTPUT_TOKENS == config.DEFAULT_REVIEWER_MAX_OUTPUT_TOKENS
    assert reservation_cost(settings, False) == 102_000
    assert reservation_cost(settings, True) == 364_000


@pytest.mark.parametrize(("inputs", "off", "on"), [
    ("8000", 90_000, 324_000), ("12000", 114_000, 404_000),
])
def test_changing_reserved_input_tokens_changes_both_reservations(gateway_env, inputs, off, on):
    """Changing GATEWAY_RESERVED_INPUT_TOKENS_PER_CALL changes the reservation, with answer review off and on."""

    settings = Settings.from_env(gateway_env | {"GATEWAY_RESERVED_INPUT_TOKENS_PER_CALL": inputs})
    assert reservation_cost(settings, False) == off
    assert reservation_cost(settings, True) == on


def _line(event: BaseModel) -> bytes:
    return event.model_dump_json(by_alias=True).encode() + b"\n"


def test_gateway_reads_real_deploydesk_event_models(gateway_env):
    """Price real finished step events and recognize both terminal events from DeployDesk."""

    call = ModelCallTokens(input_tokens=2, output_tokens=3)
    step = StepFinishedEvent(question_id="sample", sequence=2, at=10, step="draft", step_pass=1,
                             tokens=[call], result=StepResult())
    finish = RunFinished(
        request_id="sample", prompt_version="sample", data_version="sample", answer_provider="sample",
        answer_model="sample", answer=Answer(text="Hand this question off.", citations=[], needs_escalation=True),
        trace=AnswerTrace(retrieved_chunk_ids=[], tool_calls=[], final_decision="escalated"), tool_evidence=[],
    )
    failed = RunFailed(request_id="sample", reason="unexpected_error", error_type="ValueError")
    assert set(StepFinished.model_fields) <= set(StepFinishedEvent.model_fields)
    assert set(Usage.model_fields) <= set(ModelCallTokens.model_fields)
    for value, upstream in (("step_finished", StepFinishedEvent), ("run_finished", RunFinished), ("run_failed", RunFailed)):
        assert set(Event.model_fields) <= set(upstream.model_fields)
        assert value in get_args(upstream.model_fields["event"].annotation)
    assert StepFinished.model_validate_json(_line(step)).tokens[0].model_dump() == call.model_dump()
    model = StreamCost(Settings.from_env(gateway_env))
    model.read(_line(step))
    model.read(_line(step.model_copy(update={"step": "review"})))
    assert model.measured() is None
    model.read(_line(finish))
    assert model.measured() == 102
    other = StreamCost(Settings.from_env(gateway_env))
    other.read(_line(step))
    other.read(_line(failed))
    assert other.measured() is None and other.reason == "run_failed"


@pytest.mark.parametrize(("key", "changed", "total"), [
    ("GATEWAY_ANSWER_MODEL_INPUT_PRICE_USD", "3.25", 96),
    ("GATEWAY_ANSWER_MODEL_OUTPUT_PRICE_USD", "11.25", 97),
    ("GATEWAY_ANSWER_REVIEW_MODEL_INPUT_PRICE_USD", "5.25", 98),
    ("GATEWAY_ANSWER_REVIEW_MODEL_OUTPUT_PRICE_USD", "21.25", 98),
])
def test_each_price_changes_the_measured_cost(gateway_env, key, changed, total):
    """Choose prices by step and round the sum up only after all steps and calls."""

    def cost(env):
        model = StreamCost(Settings.from_env(env))
        for step, tokens in (("draft", [(1, 2)]), ("review", [(1, 2), (2, 1)])):
            model.read(json.dumps({"event": "step_finished", "step": step, "tokens": [
                {"input_tokens": i, "output_tokens": o} for i, o in tokens
            ]}).encode())
        model.read(FINISHED)
        return model.measured()

    assert cost(gateway_env) == 94
    assert cost(gateway_env | {key: changed}) == total


def test_fractional_cost_rounds_up_once(gateway_env):
    """Two small calls add up before the price rounds to a whole millionth."""

    settings = Settings.from_env(gateway_env | {"GATEWAY_ANSWER_MODEL_INPUT_PRICE_USD": "0.01"})
    model = StreamCost(settings)
    line = b'{"event":"step_finished","step":"draft","tokens":[{"input_tokens":1,"output_tokens":0}]}\n'
    model.read(line)
    model.read(line)
    model.read(FINISHED)
    assert model.measured() == 1
    assert reservation_cost(settings, False) == 42_300
