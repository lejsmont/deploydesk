"""Validate the JSON the demo site will replay and check the text it may show."""

from __future__ import annotations

import json
import os
from collections.abc import Iterator
from importlib.resources import files
from pathlib import Path
from typing import Annotated, Any

from pydantic import AwareDatetime, BaseModel, Field

from deploydesk.config import PROJECT_ROOT
from deploydesk.prompting import ANSWER_PROMPT_FILES, PLACEHOLDER
from deploydesk.schema import Answer, AnswerTrace, StepEvent

# why: Seven words catches the shortest role instruction and skips short template labels.
# Check the prompt files and ordinary recorded answers again before changing this count.
_MIN_PROMPT_WORDS = 7
_KEY_NAMES = ("LLM_API_KEY", "ANTHROPIC_API_KEY", "REVIEWER_API_KEY", "API_KEY")

# why: Started and finished events share fields. Use the event name to keep results and tokens.
RecordingEvent = Annotated[StepEvent, Field(discriminator="event")]


class RecordingQuestion(BaseModel, extra="forbid"):
    """Carry a question id safe for a file name and the text that DeployDesk reads."""

    id: str = Field(pattern=r"^[A-Za-z0-9_-]+$")
    question: str = Field(min_length=1)


class RecordingModel(BaseModel, extra="forbid"):
    """Name the answer model. The stand-in answer model has no provider."""

    provider: str | None
    name: str


class TokenPrices(BaseModel, extra="forbid", allow_inf_nan=False):
    """Hold the prices supplied for one model, in USD per million tokens."""

    input: float = Field(gt=0)
    output: float = Field(gt=0)

    def cost(self, input_tokens: int, output_tokens: int) -> float:
        """Return the USD cost of the two reported token counts."""

        # why: Both prices are per million tokens. Recheck the price units before changing this.
        return (input_tokens * self.input + output_tokens * self.output) / 1_000_000


class RecordingMachine(BaseModel, extra="forbid"):
    """Identify the exact image and the platform on which its search index was loaded."""

    image_id: str = Field(min_length=1)
    os: str = Field(min_length=1)
    architecture: str = Field(min_length=1)


class RecordingHeader(BaseModel, extra="forbid"):
    """Name the code, files, models, prices and image used for one run."""

    commit: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    data_version: str = Field(min_length=1)
    answer_model: RecordingModel
    review_model: str | None
    review_on: bool
    run_at: AwareDatetime
    answer_prices: TokenPrices | None
    review_prices: TokenPrices | None
    machine: RecordingMachine


class DemoRecording(BaseModel, extra="forbid"):
    """Carry one run's ordered events, answer, trace, and look-up evidence for replay."""

    header: RecordingHeader
    question: RecordingQuestion
    events: list[RecordingEvent]
    answer: Answer
    trace: AnswerTrace
    tool_evidence: list[dict[str, Any]]


def recording_content_issue(text: str) -> str | None:
    """Return a fixed reason if JSON text contains a key, a machine path, or a prompt line.

    Read the host's current key values and DeployDesk's prompt files. Raise ValueError for
    invalid JSON or OSError when a prompt file can't be read. Reasons never include found text.
    """

    strings = list(_strings(json.loads(text)))
    # why: A bare sk- also occurs in deploydesk-. Decode JSON before comparing escaped values.
    keys = {"sk-ant-", *(os.environ.get(name, "").strip() for name in _KEY_NAMES)} - {""}
    if any(key in value for key in keys for value in strings):
        return "The recording contains an API key."
    paths = (str(Path.home()), str(PROJECT_ROOT.resolve()), "/Users/", "/home/", "/app/")
    if any(path in value for path in paths for value in strings):
        return "The recording contains a path from a machine."

    values = [" ".join(value.split()) for value in strings]
    directory = files("deploydesk.prompts")
    for file_name in ANSWER_PROMPT_FILES:
        for line in directory.joinpath(file_name).read_text(encoding="utf-8").splitlines():
            words = PLACEHOLDER.sub("", line).split()
            if len(words) >= _MIN_PROMPT_WORDS and any(" ".join(words) in value for value in values):
                return "The recording contains text from DeployDesk's prompt files."
    return None


def _strings(value: object) -> Iterator[str]:
    """Read decoded strings wherever they appear in the recording JSON."""

    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)
    elif isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from _strings(item)
