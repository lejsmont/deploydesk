"""Preview or record one question for the demo site using the Docker image's index."""

from __future__ import annotations

import argparse
import fcntl
import json
import logging
import os
import subprocess
import sys
from collections.abc import Mapping, Sequence
from contextlib import redirect_stdout
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from deploydesk.answer import answer_with_trace, terminates_at_gate
from deploydesk.config import (
    PROJECT_ROOT,
    configured_answerer_llm_settings,
    configured_live_eval_input_cost_per_mtok,
    configured_live_eval_output_cost_per_mtok,
    configured_reviewer_input_cost_per_mtok,
    configured_reviewer_llm_settings,
    configured_reviewer_output_cost_per_mtok,
    load_local_env,
)
from deploydesk.data_version import data_version, verified_data_version
from deploydesk.ingest import DEFAULT_CHROMA_DIR, read_index_load_record
from deploydesk.llm import LLMClient, build_llm_client
from deploydesk.offline import (
    ESTIMATED_INPUT_TOKENS,
    ESTIMATED_OUTPUT_TOKENS,
    FROZEN_QUESTIONS_PATH,
)
from deploydesk.offline.demo_recording import (
    DemoRecording,
    RecordingEvent,
    RecordingHeader,
    RecordingMachine,
    RecordingModel,
    RecordingQuestion,
    TokenPrices,
    recording_content_issue,
)
from deploydesk.offline.eval import (
    STAND_IN_ANSWER_MODEL_NAME,
    EvalCase,
    LabelBackedLLMClient,
    load_cases,
)
from deploydesk.prompting import prompt_version
from deploydesk.schema import (
    Answer,
    AnswerTrace,
    ArrowTakenEvent,
    StepEvent,
    StepFinishedEvent,
    StepStartedEvent,
)
from deploydesk.step_events import STORYBOARD
from deploydesk.tools import DEFAULT_FIXTURES_DIR, resolve_tool_evidence

logger = logging.getLogger(__name__)

RECORDINGS = Path("site/data/recordings")
_STAND_IN_RECORDINGS = Path("build/demo-recordings")
_RUN_LOG = Path("dev/demo-site/recording-runs.jsonl")
_PAGE_QUESTIONS = Path("dev/demo-site/page-only-questions.jsonl")
# why: Recheck the Makefile, docs/running.md and the tests before changing these exit codes.
_SAVED = 0  # why: The shell's success code also covers the preview and the image reply.
_FAILED = 1  # why: Make reports a started run that didn't save as Error 1.
_REFUSED = 2  # why: Make reports a refusal before answering as Error 2.
_GIT_TIMEOUT = 1  # why: Match the eval's wait. Recheck Git status time on larger worktrees if it expires.

# why: The 2026-09-20 comparison counted 230,614 input and 57,376 output tokens in 62 review
# calls, rounded up per call. See "Application calls and saved usage" in
# evals/reports/2026-09-20-t12-reviewer-comparison.md. Re-measure after model or prompt changes.
_ESTIMATED_REVIEW_INPUT_TOKENS = 3720
_ESTIMATED_REVIEW_OUTPUT_TOKENS = 926

# why: Each new setting needs review before Docker can read it. Names come from config.py's
# answer and answer-review settings, including the shared call limits and the retry reply cap.
_MODEL_ENV = (
    "DEPLOYDESK_LLM_MODEL",
    "LLM_PROVIDER",
    "LLM_API_KEY",
    "ANTHROPIC_API_KEY",
    "LLM_BASE_URL",
    "LLM_MAX_OUTPUT_TOKENS",
    "LLM_TRUNCATION_MAX_OUTPUT_TOKENS",
    "LLM_OUTPUT_TOKEN_PARAMETER",
    "LLM_JSON_SCHEMA",
    "LLM_EXTRA_PARAMS",
    "LLM_TIMEOUT_SECONDS",
    "LLM_CONNECT_TIMEOUT_SECONDS",
    "LLM_MAX_RETRIES",
    "REQUEST_DEADLINE_SECONDS",
    "REVIEWER_MODEL",
    "REVIEWER_PROVIDER",
    "REVIEWER_API_KEY",
    "REVIEWER_BASE_URL",
    "REVIEWER_MAX_OUTPUT_TOKENS",
    "REVIEWER_OUTPUT_TOKEN_PARAMETER",
    "REVIEWER_EXTRA_PARAMS",
    "REVIEWER_MAX_CRITIQUE_CHARS",
)
_REVIEW_STEP = STORYBOARD["nodes"]["review"]
_MODEL_STEPS = {_REVIEW_STEP, STORYBOARD["nodes"]["generate"], STORYBOARD["nodes"]["validate"]}

_INDEX_UNVERIFIED = "The image's search index was not loaded from its current files."
_DATA_MISMATCH = "The image's data version differs from the checkout's data version."
_ALREADY_RAN = "This question already has a recording or run log entry. Set AGAIN to a reason to run it again."


class _Refusal(ValueError):
    """Stop before answering, with a reason safe to print."""


@dataclass(frozen=True)
class _Settings:
    """Keep the preview, billed prices, and run log tied to the selected models."""

    answer_model: RecordingModel
    review_model: str | None = None
    answer_prices: TokenPrices | None = None
    review_prices: TokenPrices | None = None

    @property
    def review_on(self) -> bool:
        """Say whether this run enables answer review."""

        return self.review_model is not None


@dataclass(frozen=True)
class _Plan:
    """Keep the question and the destination that the person confirms."""

    question: RecordingQuestion
    answer_key: EvalCase | None
    commit: str
    settings: _Settings
    path: Path
    again: str | None
    stand_in: bool


class _ImageRequest(BaseModel, extra="forbid"):
    """Send the image the question and the data version it must verify before answering."""

    question: RecordingQuestion
    expected_data_version: str = Field(min_length=1)
    stand_in: bool
    answer_key: EvalCase | None


class _ImageSuccess(BaseModel, extra="forbid"):
    """Carry the verified versions, models and completed run back to the host."""

    outcome: Literal["finished"] = "finished"
    data_version: str
    prompt_version: str = Field(min_length=1)
    answer_model: RecordingModel
    review_model: str | None
    review_on: bool
    events: list[RecordingEvent]
    answer: Answer
    trace: AnswerTrace
    tool_evidence: list[dict[str, Any]]


class _ImageFailure(BaseModel, extra="forbid"):
    """Carry only the error type and any events sent before the run stopped."""

    outcome: Literal["did_not_finish"] = "did_not_finish"
    error_type: str
    events: list[RecordingEvent]


class _ImageRefusal(BaseModel, extra="forbid"):
    """Name a failed data check that stopped the image before answering."""

    outcome: Literal["refused"] = "refused"
    reason: Literal["index_unverified", "data_mismatch"]


_ImageReply = Annotated[_ImageSuccess | _ImageFailure | _ImageRefusal, Field(discriminator="outcome")]
_IMAGE_REPLY: TypeAdapter[_ImageReply] = TypeAdapter(_ImageReply)


class _RunRow(BaseModel, extra="forbid"):
    """Keep one real run's outcome, cost, recording path and arrows, without its question or answer text."""

    question_id: str
    run_at: datetime
    commit: str
    image_id: str
    answer_model: RecordingModel
    review_on: bool
    outcome: Literal["saved", "did_not_finish", "refused_by_check"]
    error_type: str | None = None
    recording_path: str | None = None
    arrows: list[str]
    cost_usd: float | None
    again: str | None


def main(argv: Sequence[str] | None = None) -> int:
    """Preview one recording or write it after confirmation.

    Args:
        argv: Command arguments, or the shell arguments when omitted. The image flag reads
            a request from standard input and prints one JSON reply.

    Returns:
        0 after a preview, a saved recording, or a JSON reply from the image. 1 if a
        started run didn't save. 2 if a prerequisite stopped the command before answering.
    """

    parser = argparse.ArgumentParser(description="Record one DeployDesk question for the demo site.")
    parser.add_argument("--image-run", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.image_run:
        _write_image_reply()
        return _SAVED
    try:
        # why: A .env file supplies model settings. Only the caller's environment confirms a run.
        return _record(os.environ.copy())
    except _Refusal as exc:
        logger.info("demo_record_refused", extra={"reason": str(exc)})
        print(f"Recording stopped. {exc}", file=sys.stderr)
        return _REFUSED


def _record(options: Mapping[str, str]) -> int:
    question, answer_key = _find_question(options.get("QUESTION", ""))
    commit = _clean_commit()
    # why: A second recording process must see the first one's run log before it can spend money.
    # Lock the existing input file so a preview or refusal creates no lock file.
    with (PROJECT_ROOT / FROZEN_QUESTIONS_PATH).open("rb") as questions:
        try:
            fcntl.flock(questions.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise _Refusal("Another recording command is running in this checkout.") from exc
        stand_in = options.get("STAND_IN") == "1"
        confirmed = options.get("CONFIRM") == "1"
        again = options.get("AGAIN", "").strip() or None
        folder = _STAND_IN_RECORDINGS if stand_in else RECORDINGS
        path = folder / f"{question.id}.json"
        if not stand_in and again is None and _already_ran(question.id, path):
            raise _Refusal(_ALREADY_RAN)
        try:
            load_local_env()
        except (OSError, UnicodeError) as exc:
            raise _Refusal("Could not read the local environment file.") from exc
        settings = _read_settings(stand_in)
        if again and not stand_in:
            try:
                issue = recording_content_issue(json.dumps(again))
            except OSError as exc:
                raise _Refusal("Could not read DeployDesk's prompt files.") from exc
            if issue:
                raise _Refusal("AGAIN must contain a reason safe to put in the run log.")
        plan = _Plan(question, answer_key, commit, settings, path, again, stand_in)
        _print_plan(plan)
        if not confirmed:
            print("Set CONFIRM=1 to run this recording.")
            return _SAVED
        return _confirmed_run(plan)


def _find_question(question_id: str) -> tuple[RecordingQuestion, EvalCase | None]:
    try:
        frozen = [case for case in load_cases(PROJECT_ROOT / FROZEN_QUESTIONS_PATH) if case.id == question_id]
        page_only = [
            RecordingQuestion.model_validate_json(line)
            for line in (PROJECT_ROOT / _PAGE_QUESTIONS).read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        pages = [question for question in page_only if question.id == question_id]
        # why: Validate the file name even when the frozen question loader accepts a wider id.
        questions = [RecordingQuestion(id=case.id, question=case.question) for case in frozen] + pages
    except (OSError, ValueError) as exc:
        raise _Refusal("Could not read the question files.") from exc
    if not questions:
        raise _Refusal("QUESTION does not match a question in either question file.")
    if len(questions) != 1:
        raise _Refusal("QUESTION matches more than one question in the question files.")
    return questions[0], frozen[0] if frozen else None


def _clean_commit() -> str:
    changes = _setup_output(
        ["git", "status", "--porcelain", "-z", "--untracked-files=all"],
        "Could not check the checkout for changes.", timeout=_GIT_TIMEOUT,
    )
    entries = iter(changes.split("\0"))
    for entry in entries:
        if not entry:
            continue
        # why: Porcelain v1 puts two status letters and a space before the path, and -z
        # prints the second path of a rename or copy in its own record. Recheck if the format changes.
        status, path = entry[:2], entry[3:]
        paths = (path, next(entries)) if "R" in status or "C" in status else (path,)
        # why: The image never reads these output files. Counting them would require a commit
        # after every recording, even though nothing that answers a question changed.
        if any(name != _RUN_LOG.as_posix() and not name.startswith(f"{RECORDINGS.as_posix()}/")
               for name in paths):
            raise _Refusal("Commit the checkout's changes before recording.")
    reason = "Could not read a commit for this checkout."
    commit = _setup_output(["git", "rev-parse", "HEAD"], reason, timeout=_GIT_TIMEOUT).strip()
    if not commit:
        raise _Refusal(reason)
    return commit


def _already_ran(question_id: str, path: Path) -> bool:
    if (PROJECT_ROOT / path).exists():
        return True
    log_path = PROJECT_ROOT / _RUN_LOG
    if not log_path.exists():
        return False
    try:
        with log_path.open(encoding="utf-8") as stream:
            return any(_RunRow.model_validate_json(line).question_id == question_id for line in stream if line.strip())
    except (OSError, ValueError) as exc:
        raise _Refusal("Could not read the recording run log.") from exc


def _read_settings(stand_in: bool) -> _Settings:
    if stand_in:
        return _Settings(answer_model=RecordingModel(provider=None, name=STAND_IN_ANSWER_MODEL_NAME))
    try:
        answer = configured_answerer_llm_settings()
        review = configured_reviewer_llm_settings()
        return _Settings(
            answer_model=RecordingModel(provider=answer.provider, name=answer.model),
            review_model=review.model if review else None,
            answer_prices=TokenPrices(
                input=configured_live_eval_input_cost_per_mtok(),
                output=configured_live_eval_output_cost_per_mtok(),
            ),
            review_prices=TokenPrices(
                input=configured_reviewer_input_cost_per_mtok(),
                output=configured_reviewer_output_cost_per_mtok(),
            ) if review else None,
        )
    except ValueError as exc:
        # why: These readers name invalid settings without including their values.
        raise _Refusal(f"{exc}.") from exc


def _print_plan(plan: _Plan) -> None:
    settings = plan.settings
    model = settings.answer_model
    answer_name = model.name if plan.stand_in else f"{model.provider}/{model.name}"
    print(f"Question id: {plan.question.id}")
    print(f"Question: {plan.question.question}")
    print(f"Answer model: {answer_name}")
    print(f"Answer review: {f'on ({settings.review_model})' if settings.review_on else 'off'}")
    print(f"Commit: {plan.commit}")
    print(f"Recording file: {plan.path}")
    estimate = 0.0
    if settings.answer_prices is not None:
        estimate = settings.answer_prices.cost(ESTIMATED_INPUT_TOKENS, ESTIMATED_OUTPUT_TOKENS)
        print(_price_line("Answer model", settings.answer_prices))
    if settings.review_prices is not None:
        estimate += settings.review_prices.cost(_ESTIMATED_REVIEW_INPUT_TOKENS, _ESTIMATED_REVIEW_OUTPUT_TOKENS)
        print(_price_line("Answer-review model", settings.review_prices))
    if plan.stand_in:
        print("The stand-in answer model uses no prices.")
    print(f"Estimated cost (average, not a limit): ${estimate:.4f}.", flush=True)


def _price_line(model: str, prices: TokenPrices) -> str:
    return f"{model} prices (USD per million tokens): input ${prices.input:g}, output ${prices.output:g}."


def _confirmed_run(plan: _Plan) -> int:
    reason = "Could not read the checkout's data version."
    try:
        version = data_version()
    except OSError as exc:
        raise _Refusal(reason) from exc
    if not version:
        raise _Refusal(reason)
    request = _ImageRequest(
        question=plan.question, expected_data_version=version, stand_in=plan.stand_in,
        answer_key=plan.answer_key if plan.stand_in else None,
    )
    machine, network, env = _prepare_image()
    run_at = datetime.now(UTC)
    try:
        result = _run_image(request, machine, network, env)
    except (OSError, subprocess.SubprocessError, ValidationError) as exc:
        return _finish(plan, machine, run_at, outcome="did_not_finish",
                       error_type=type(exc).__name__, cost=None)
    if isinstance(result, _ImageRefusal):
        raise _Refusal(_INDEX_UNVERIFIED if result.reason == "index_unverified" else _DATA_MISMATCH)
    if isinstance(result, _ImageSuccess) and result.data_version != version:
        raise _Refusal(_DATA_MISMATCH)

    cost = _event_cost(result.events, plan.settings)
    arrows = [event.arrow for event in result.events if isinstance(event, ArrowTakenEvent)]
    if isinstance(result, _ImageFailure):
        return _finish(plan, machine, run_at, outcome="did_not_finish",
                       error_type=result.error_type, cost=cost, arrows=arrows)
    if (result.answer_model, result.review_model, result.review_on) != (
        plan.settings.answer_model, plan.settings.review_model, plan.settings.review_on,
    ):
        return _finish(plan, machine, run_at, outcome="did_not_finish",
                       error_type="ImageModelMismatch", cost=None, arrows=arrows)
    recording = DemoRecording(
        header=RecordingHeader(
            commit=plan.commit, prompt_version=result.prompt_version, data_version=result.data_version,
            answer_model=result.answer_model, review_model=result.review_model, review_on=result.review_on,
            run_at=run_at, answer_prices=plan.settings.answer_prices, review_prices=plan.settings.review_prices,
            machine=machine,
        ),
        question=plan.question, events=result.events, answer=result.answer,
        trace=result.trace, tool_evidence=result.tool_evidence,
    )
    # why: The player and storyboard spell step_pass as pass. JSON mode preserves the other fields.
    text = recording.model_dump_json(by_alias=True, indent=2) + "\n"
    try:
        issue = recording_content_issue(text)
        if issue:
            print(f"Recording refused. {issue}", file=sys.stderr)
            return _finish(plan, machine, run_at, outcome="refused_by_check", cost=cost, arrows=arrows)
        _write_recording(
            PROJECT_ROOT / plan.path, text, replace=plan.stand_in or plan.again is not None,
        )
    except (OSError, UnicodeError) as exc:
        return _finish(plan, machine, run_at, outcome="did_not_finish",
                       error_type=type(exc).__name__, cost=cost, arrows=arrows)
    return _finish(plan, machine, run_at, outcome="saved", cost=cost, arrows=arrows)


def _prepare_image() -> tuple[RecordingMachine, str, dict[str, str]]:
    names = ("PGVECTOR_COMPOSE_PROJECT", "PGVECTOR_DATABASE_URL", "PGVECTOR_CONTAINER_DATABASE_URL")
    for name in names:
        if not os.environ.get(name, "").strip():
            raise _Refusal(f"{name} is required. Run make demo-record to use its defaults.")
    project, host_url, container_url = (os.environ[name] for name in names)
    _setup_output(
        ["docker", "build", "-t", "deploydesk", "."], "Could not build the Docker image.",
        show_stderr=True,
    )
    _setup_output(
        ["docker", "compose", "--project-name", project, "up", "--detach", "--wait", "db"],
        "Could not start PostgreSQL.", show_stderr=True,
    )
    _setup_output(
        [sys.executable, "-m", "src.governance"], "Could not create the ticket request tables.",
        env=dict(os.environ, DATABASE_URL=host_url),
    )
    reason = "Could not read the Docker image id and platform."
    details = _setup_output(
        ["docker", "image", "inspect", "--format", "{{.Id}} {{.Os}} {{.Architecture}}", "deploydesk"],
        reason,
    ).split()
    try:
        image_id, os_name, architecture = details
    except ValueError as exc:
        raise _Refusal(reason) from exc
    machine = RecordingMachine(image_id=image_id, os=os_name, architecture=architecture)
    env = dict(os.environ, DATABASE_URL=container_url, VECTOR_STORE="chroma", EMBEDDINGS="local")
    return machine, f"{project}_default", env


def _run_image(
    request: _ImageRequest, machine: RecordingMachine, network: str, env: dict[str, str],
) -> _ImageReply:
    names: tuple[str, ...] = ("DATABASE_URL", "VECTOR_STORE", "EMBEDDINGS")
    if not request.stand_in:
        names += _MODEL_ENV
    # why: Docker copies the selected values from its process environment, so keys and URLs
    # never appear in command arguments. The inspected id keeps a tag change from swapping images.
    options = [argument for name in names for argument in ("-e", name)]
    output = _command_output(
        ["docker", "run", "--rm", "-i", "--network", network, *options,
         machine.image_id, "python", "-m", "src.demo_record", "--image-run"],
        env=env, stdin=request.model_dump_json(),
    )
    return _IMAGE_REPLY.validate_json(output)


def _setup_output(
    command: list[str], refusal: str, *, env: dict[str, str] | None = None,
    timeout: int | None = None, show_stderr: bool = False,
) -> str:
    try:
        return _command_output(command, env=env, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as exc:
        # why: A person needs Docker's build and Compose errors to see why Docker stopped, and
        # neither prints a key. Governance's error can print the database URL with its password,
        # so it stays hidden, as the other setup commands' errors do.
        if show_stderr and isinstance(exc, subprocess.CalledProcessError) and exc.stderr:
            print(exc.stderr, end="" if exc.stderr.endswith("\n") else "\n", file=sys.stderr)
        raise _Refusal(refusal) from exc


def _command_output(
    command: list[str], *, env: dict[str, str] | None = None,
    stdin: str | None = None, timeout: int | None = None,
) -> str:
    return subprocess.run(
        command, cwd=PROJECT_ROOT, input=stdin, env=env, check=True,
        capture_output=True, encoding="utf-8", errors="surrogateescape", timeout=timeout,
    ).stdout


def _write_image_reply() -> None:
    # why: Library output must stay out of the single JSON reply.
    with redirect_stdout(sys.stderr):
        events: list[StepEvent] = []
        try:
            request = _ImageRequest.model_validate_json(sys.stdin.read())
            reply = _answer_in_image(request, events)
        except Exception as exc:
            reply = _ImageFailure(error_type=type(exc).__name__, events=events)
    print(reply.model_dump_json(by_alias=True))


def _answer_in_image(request: _ImageRequest, events: list[StepEvent]) -> _ImageReply:
    version = verified_data_version(read_index_load_record(DEFAULT_CHROMA_DIR))
    if not version:
        return _ImageRefusal(reason="index_unverified")
    # why: The host needs the version before answering, so a stale image cannot spend money.
    if version != request.expected_data_version:
        return _ImageRefusal(reason="data_mismatch")
    client: LLMClient | None
    if request.stand_in:
        # why: The stand-in answer model has no answer review, even when the image's settings
        # name an answer-review model.
        os.environ.pop("REVIEWER_MODEL", None)
        # why: With an empty answer key, the stand-in answer model raises if a page-only question
        # reaches it.
        client = LabelBackedLLMClient([request.answer_key] if request.answer_key else [])
        model = RecordingModel(provider=None, name=STAND_IN_ANSWER_MODEL_NAME)
        review = None
    else:
        settings = configured_answerer_llm_settings()
        model = RecordingModel(provider=settings.provider, name=settings.model)
        review_settings = configured_reviewer_llm_settings()
        review = review_settings.model if review_settings else None
        client = None if terminates_at_gate(request.question.question) else build_llm_client(settings)
    prompts = prompt_version()
    run = answer_with_trace(
        request.question.question, client=client, listener=(request.question.id, events.append),
    )
    # why: Use the image's checked fixture files so the evidence comes from the files the run read.
    tool_evidence = resolve_tool_evidence(run.trace.tool_calls, fixtures_dir=DEFAULT_FIXTURES_DIR)
    return _ImageSuccess(
        data_version=version, prompt_version=prompts, answer_model=model, review_model=review,
        review_on=review is not None, events=events, answer=run.answer,
        trace=run.trace, tool_evidence=tool_evidence,
    )


def _event_cost(events: Sequence[StepEvent], settings: _Settings) -> float | None:
    # why: An interrupted step may have made a model call whose tokens never reached the listener.
    last_step = next((event for event in reversed(events) if not isinstance(event, ArrowTakenEvent)), None)
    if isinstance(last_step, StepStartedEvent) and last_step.step in _MODEL_STEPS:
        return None
    cost = 0.0
    for event in events:
        if not isinstance(event, StepFinishedEvent):
            continue
        prices = settings.review_prices if event.step == _REVIEW_STEP else settings.answer_prices
        for tokens in event.tokens:
            if tokens.input_tokens is None or tokens.output_tokens is None:
                return None
            if prices is not None:
                cost += prices.cost(tokens.input_tokens, tokens.output_tokens)
    return cost


def _write_recording(path: Path, text: str, *, replace: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if replace and path.exists():
        # why: If rewriting fails, the first recording must remain available for the site.
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as pending:
            temporary = Path(pending.name)
            try:
                pending.write(text)
                pending.close()
                temporary.replace(path)
            finally:
                temporary.unlink(missing_ok=True)
        return
    stream = path.open("x", encoding="utf-8")
    try:
        with stream:
            stream.write(text)
    except OSError:
        path.unlink()
        raise


def _finish(
    plan: _Plan, machine: RecordingMachine, run_at: datetime, *,
    outcome: Literal["saved", "did_not_finish", "refused_by_check"],
    cost: float | None, error_type: str | None = None, arrows: Sequence[str] = (),
) -> int:
    path = plan.path.as_posix() if outcome == "saved" else None
    row = _RunRow(
        question_id=plan.question.id, run_at=run_at, commit=plan.commit, image_id=machine.image_id,
        answer_model=plan.settings.answer_model, review_on=plan.settings.review_on,
        outcome=outcome, error_type=error_type, recording_path=path, arrows=list(arrows),
        cost_usd=cost, again=plan.again,
    )
    logged = True
    if not plan.stand_in:
        try:
            with (PROJECT_ROOT / _RUN_LOG).open("a", encoding="utf-8") as stream:
                stream.write(row.model_dump_json() + "\n")
        except OSError as exc:
            logged = False
            logger.error("demo_record_log_failed", extra={"error_type": type(exc).__name__})
            print("Could not add a row to the recording run log.", file=sys.stderr)
    logger.info("demo_record_finished", extra={"outcome": outcome, "error_type": error_type})
    if error_type:
        print(f"Recording did not finish ({error_type}).", file=sys.stderr)
    print(f"Recording saved: {path or '(none)'}")
    print(f"Cost (USD): {'unknown' if cost is None else f'${cost:.8g}'}")
    print(f"Arrows taken: {', '.join(arrows) or '(none)'}")
    return _SAVED if outcome == "saved" and logged else _FAILED
