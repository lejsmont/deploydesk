"""Export and check the data files that accompany the demo site's recordings."""

from __future__ import annotations

import json
import logging
import re
import sys
from collections import defaultdict
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated

import yaml  # type: ignore[import-untyped]  # why: PyYAML is locked. The export validates its output.
from pydantic import (
    AfterValidator,
    BaseModel,
    Field,
    JsonValue,
    RootModel,
    StrictBool,
    StrictStr,
    TypeAdapter,
    ValidationError,
)

from deploydesk.chunk_summary_file import DEFAULT_CHUNK_SUMMARIES_PATH, ChunkSummaryFileError
from deploydesk.config import (
    DEFAULT_MAX_LOOK_UPS,
    DEFAULT_MAX_LOOK_UPS_CEILING,
    DEFAULT_MAX_REPAIRS,
    DEFAULT_MAX_REPAIRS_CEILING,
    DEFAULT_MAX_REVISIONS,
    DEFAULT_MAX_REVISIONS_CEILING,
    DEFAULT_REQUEST_DEADLINE_SECONDS,
    PROJECT_ROOT,
    LLMTimeoutSettings,
    _require_answer_limit,
)
from deploydesk.data_version import DEFAULT_DATA_DIR, data_version
from deploydesk.ingest import add_chunk_summaries, load_corpus_chunks, load_corpus_docs
from deploydesk.offline.demo_recording import DemoRecording, RecordingQuestion
from deploydesk.offline.eval import DEFAULT_DATASET_PATH, EvalCase, load_cases
from deploydesk.retrieval.store import DocumentStatus
from deploydesk.schema import ArrowTakenEvent, DraftContent, StepFinishedEvent

logger = logging.getLogger(__name__)

SITE_DATA_DIR = PROJECT_ROOT / "site" / "data"
_PREDEFINED_QUESTIONS_PATH = PROJECT_ROOT / "dev" / "live-mode" / "predefined-questions.json"
_MEASURED_RUNS_PATH = PROJECT_ROOT / "dev" / "live-mode" / "measured-runs.json"
_GATEWAY_ENV_PATH = PROJECT_ROOT / "dev" / "live-mode" / "gateway-env.yaml"
# why: Adding the public domain shows live mode to every visitor, so a host is added only in a
# reviewed diff with its test.
_LIVE_SWITCH_HOSTS = ("127.0.0.1", "localhost")
_RECORDINGS = "recordings"
# why: Markdown allows up to three spaces before a heading and one to six opening hashes.
_HEADING = re.compile(r"^ {0,3}#{1,6}[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$", re.MULTILINE)


class DemoDataError(ValueError):
    """Explain why the site's data could not be exported without showing a machine path."""


class PolicyChunk(BaseModel, extra="forbid"):
    """Keep a policy's own words apart from the line added for search."""

    id: str
    text: str
    summary: str


class Policy(BaseModel, extra="forbid"):
    """Describe one policy, its replacement links and its chunks in document order."""

    id: str
    title: str
    status: DocumentStatus
    replaced_by: str | None
    replaces: list[str]
    chunks: list[PolicyChunk]


class Policies(RootModel[list[Policy]]):
    """Read policies.json as a list ordered by policy id."""


class Fixtures(RootModel[dict[str, JsonValue]]):
    """Read fixtures.json as parsed JSON keyed by path inside data/fixtures/."""


class AnswerKey(RecordingQuestion):
    """Keep a recorded question's text and the evidence and look-ups its answer key names."""

    expected_docs: list[str]
    expected_chunk_ids: list[str]
    expects_escalation: bool
    expected_tool_names: list[str]


class AnswerKeys(RootModel[list[AnswerKey]]):
    """Read answer-keys.json as a list ordered by question id."""


class DemoManifest(BaseModel, extra="forbid"):
    """Hold the data version, policy and chunk counts, and the newest recording's commit and date.

    `recordings` lists every recording's id, sorted: its file's name without the .json ending.
    """

    data_version: str
    policy_documents: int
    chunks: int
    commit: str
    date: date
    recordings: list[str]


class LimitCeiling(BaseModel, extra="forbid"):
    """A limit's default ceiling, its setting, and the error for one above that ceiling."""

    value: int
    setting: str
    error: str


class Limit(BaseModel, extra="forbid"):
    """One limit's default, its setting if it has one, and its ceiling if it has one."""

    value: int | float
    setting: str | None
    ceiling: LimitCeiling | None = Field(default=None, exclude_if=lambda ceiling: ceiling is None)


class Limits(RootModel[dict[str, Limit]]):
    """The limits that limits.json holds, keyed by the names the code gives them."""


class LiveData(BaseModel, extra="forbid"):
    """What live.json holds: where the home page shows its mode switch, and the predefined questions.

    The questions keep the order of the predefined-question list.
    """

    switch_shown_on: tuple[str, ...]
    questions: list[RecordingQuestion]


# why: The gateway prints at least two decimal places for cents and at most six for its stored
# millionths of a dollar. Review its money format before changing the pattern.
_MoneyText = Annotated[str, Field(strict=True, pattern=r"^[0-9]+\.[0-9]{2,6}$")]


def _iso_date(value: str) -> str:
    if date.fromisoformat(value).isoformat() != value:
        raise ValueError("Expected a date in YYYY-MM-DD format.")
    return value


_DateText = Annotated[StrictStr, AfterValidator(_iso_date)]


class LiveModelPrices(BaseModel, extra="forbid"):
    """One model's prices for the runs, in dollars for a million tokens, from the gateway's settings."""

    input_usd_per_million: _MoneyText
    output_usd_per_million: _MoneyText


class LiveRun(BaseModel, extra="forbid"):
    """Hold one run's question, cost, reservation, dates, models and prices.

    The export fills in question text for each question id. All dollar amounts stay strings.
    """

    question_id: str | None
    question: str | None
    answer_review: StrictBool
    cost_usd: _MoneyText
    reservation_usd: _MoneyText
    run_date: _DateText
    prices_date: _DateText
    answer_model: str = Field(min_length=1)
    answer_model_prices: LiveModelPrices
    answer_review_model: str | None = Field(min_length=1)
    answer_review_model_prices: LiveModelPrices | None


class _MeasuredRuns(BaseModel, extra="forbid"):
    """What measured-runs.json holds: its record, the access code's allowance, and the runs.

    The runs keep the order in which they were measured.
    """

    source: str
    allowance_usd: _MoneyText
    runs: list[LiveRun]


class LiveRunsData(BaseModel, extra="forbid"):
    """What live-runs.json holds: the deployed monthly ceiling, the code's allowance, and the runs.

    The runs keep the order in which they were measured.
    """

    monthly_ceiling_usd: _MoneyText
    allowance_usd: _MoneyText
    runs: list[LiveRun]


class _PredefinedQuestion(BaseModel):
    # why: The list also holds evidence for each choice. The export only needs each id.
    id: str = Field(pattern=r"^[A-Za-z0-9_-]+$")


class _PredefinedQuestions(BaseModel):
    questions: list[_PredefinedQuestion]


def _limit_ceiling(setting: str, ceiling_setting: str, ceiling: int) -> LimitCeiling:
    """Capture the error that the live limit check raises above the default ceiling."""

    try:
        _require_answer_limit(setting, ceiling + 1, ceiling_setting, ceiling)
    except ValueError as exc:
        return LimitCeiling(value=ceiling, setting=ceiling_setting, error=str(exc))
    raise DemoDataError(f"{setting} did not reject a value above {ceiling_setting}.")


def _limits() -> Limits:
    # why: Use code defaults so the export matches even when the machine sets limits for a run.
    timeouts = LLMTimeoutSettings()
    return Limits({
        "request_deadline_seconds": Limit(
            value=DEFAULT_REQUEST_DEADLINE_SECONDS, setting="REQUEST_DEADLINE_SECONDS",
        ),
        "llm_timeout_seconds": Limit(value=timeouts.timeout_seconds, setting="LLM_TIMEOUT_SECONDS"),
        "llm_max_retries": Limit(value=timeouts.max_retries, setting="LLM_MAX_RETRIES"),
        "max_look_ups": Limit(
            value=DEFAULT_MAX_LOOK_UPS, setting="MAX_LOOK_UPS",
            ceiling=_limit_ceiling("MAX_LOOK_UPS", "MAX_LOOK_UPS_CEILING", DEFAULT_MAX_LOOK_UPS_CEILING),
        ),
        "max_repairs": Limit(
            value=DEFAULT_MAX_REPAIRS, setting="MAX_REPAIRS",
            ceiling=_limit_ceiling("MAX_REPAIRS", "MAX_REPAIRS_CEILING", DEFAULT_MAX_REPAIRS_CEILING),
        ),
        "max_revisions": Limit(
            value=DEFAULT_MAX_REVISIONS, setting="MAX_REVISIONS",
            ceiling=_limit_ceiling("MAX_REVISIONS", "MAX_REVISIONS_CEILING", DEFAULT_MAX_REVISIONS_CEILING),
        ),
    })


def export_demo_data(
    output_dir: Path, *,
    recordings_dir: Path = SITE_DATA_DIR / _RECORDINGS,
    data_dir: Path = DEFAULT_DATA_DIR,
    questions_path: Path = DEFAULT_DATASET_PATH,
    predefined_questions_path: Path = _PREDEFINED_QUESTIONS_PATH,
    measured_runs_path: Path = _MEASURED_RUNS_PATH,
    gateway_env_path: Path = _GATEWAY_ENV_PATH,
) -> tuple[DemoManifest, int, tuple[str, ...]]:
    """Write seven site data files to output_dir from local data, recordings and settings.

    Read question text and answer keys from questions_path, and live mode's question ids from
    predefined_questions_path. Read the measured runs from measured_runs_path and the deployed
    monthly ceiling from gateway_env_path. The other limits come from code defaults.
    Return the manifest, the number of recordings checked and the file names in write order.
    The manifest lists the checked recordings' sorted ids without the .json ending.
    Raise DemoDataError for invalid inputs or OSError for a file error. Check every input
    before writing any output.
    """

    version = data_version(data_dir)
    recordings = _load_recordings(recordings_dir, version)
    policies = _load_policies(data_dir)
    chunk_ids = {chunk.id for policy in policies.root for chunk in policy.chunks}
    for name, recording in recordings.items():
        if any(chunk_id not in chunk_ids for chunk_id in _recorded_chunk_ids(recording)):
            raise DemoDataError(f"{name} names a chunk id missing from policies.json.")

    # why: The newest run supplies the commit and date so re-exporting writes the same bytes.
    newest = max((recording.header for recording in recordings.values()), key=lambda header: header.run_at)
    manifest = DemoManifest(
        data_version=version,
        policy_documents=len(policies.root),
        chunks=len(chunk_ids),
        commit=newest.commit,
        date=newest.run_at.date(),
        recordings=sorted(name.removesuffix(".json") for name in recordings),
    )
    fixtures = _load_fixtures(data_dir / "fixtures")
    recorded_ids = {recording.question.id for recording in recordings.values()}
    try:
        cases = load_cases(questions_path)
        answer_keys = _load_answer_keys(recorded_ids, cases)
    except (OSError, ValueError) as exc:
        raise DemoDataError(f"Could not read the questions in {questions_path.name}.") from exc

    live_runs = _load_live_runs(measured_runs_path, gateway_env_path, cases)
    files: dict[str, BaseModel] = {
        "policies.json": policies,
        "fixtures.json": fixtures,
        "answer-keys.json": answer_keys,
        "manifest.json": manifest,
        "limits.json": _limits(),
        "live.json": _load_live_data(predefined_questions_path, cases, recorded_ids),
        "live-runs.json": live_runs,
    }
    try:
        # why: The byte check uses two-space indentation. Rebuild the site files if it changes.
        payloads = {
            name: json.dumps(model.model_dump(mode="json"), ensure_ascii=False, indent=2, allow_nan=False) + "\n"
            for name, model in files.items()
        }
    except ValueError as exc:
        raise DemoDataError("Could not write the site data as JSON.") from exc
    output_dir.mkdir(parents=True, exist_ok=True)
    for name in files:
        if (output_dir / name).is_dir():
            raise DemoDataError(f"{name} is a folder. Expected a file.")
    # why: Finish every write before replacing any published file.
    with TemporaryDirectory(dir=output_dir) as staging:
        staged = Path(staging)
        for name, payload in payloads.items():
            (staged / name).write_bytes(payload.encode("utf-8"))
        for name in files:
            (staged / name).replace(output_dir / name)
    return manifest, len(recordings), tuple(files)


def compare_demo_data(
    site_data_dir: Path, *,
    data_dir: Path = DEFAULT_DATA_DIR,
    questions_path: Path = DEFAULT_DATASET_PATH,
    predefined_questions_path: Path = _PREDEFINED_QUESTIONS_PATH,
    measured_runs_path: Path = _MEASURED_RUNS_PATH,
    gateway_env_path: Path = _GATEWAY_ENV_PATH,
) -> list[str]:
    """Return sorted relative names of missing, changed or extra files in site_data_dir.

    Use the folder's recordings to build the fresh copy. Compare bytes outside recordings/.
    Pass the given paths to the export, including its measured runs and deployed settings.
    Raise DemoDataError or OSError if the export or comparison cannot finish.
    """

    with TemporaryDirectory() as folder:
        fresh = Path(folder)
        _, _, names = export_demo_data(
            fresh, recordings_dir=site_data_dir / _RECORDINGS,
            data_dir=data_dir, questions_path=questions_path, predefined_questions_path=predefined_questions_path,
            measured_runs_path=measured_runs_path, gateway_env_path=gateway_env_path,
        )
        present = {
            relative.as_posix()
            for path in site_data_dir.rglob("*")
            if (relative := path.relative_to(site_data_dir)).parts[0] != _RECORDINGS and path.is_file()
        }
        return sorted(
            (present ^ set(names)) | {
                name for name in present.intersection(names)
                if (fresh / name).read_bytes() != (site_data_dir / name).read_bytes()
            }
        )


def main() -> int:
    """Write site/data, print the counts and file names, and return 0 or 2 on refusal."""

    try:
        manifest, recordings, names = export_demo_data(SITE_DATA_DIR, recordings_dir=SITE_DATA_DIR / _RECORDINGS)
    except (DemoDataError, OSError) as exc:
        reason = str(exc) if isinstance(exc, DemoDataError) else "Could not read or write the site data files."
        logger.info("demo_data_refused", extra={"reason": reason})
        print(f"Demo data export stopped. {reason}", file=sys.stderr)
        return 2  # why: The command reserves exit 2 for refusal. Check callers before changing it.

    logger.info("demo_data_written", extra={
        "policy_documents": manifest.policy_documents, "chunks": manifest.chunks, "recordings": recordings,
    })
    print(f"Policy documents: {manifest.policy_documents}.")
    print(f"Chunks: {manifest.chunks}.")
    print(f"Recordings checked: {recordings}.")
    for name in names:
        print(f"Written: site/data/{name}.")
    return 0  # why: Make treats exit 0 as success. Check callers before changing it.


def _load_recordings(folder: Path, version: str) -> dict[str, DemoRecording]:
    paths = sorted(folder.glob("*.json"))
    if not paths:
        raise DemoDataError("No recordings found in site/data/recordings/.")
    recordings: dict[str, DemoRecording] = {}
    for path in paths:
        try:
            recording = DemoRecording.model_validate_json(path.read_bytes())
        except (OSError, ValueError) as exc:
            raise DemoDataError(f"Could not read {path.name} as a recording.") from exc
        recorded_version = recording.header.data_version
        if recorded_version != version:
            # why: A damaged header could contain a machine path in place of a version.
            shown_version = recorded_version if re.fullmatch(r"[A-Za-z0-9_-]+", recorded_version) else "(invalid)"
            raise DemoDataError(
                f"{path.name} used data version {shown_version}. Today's data version is {version or '(missing)'}."
            )
        recordings[path.name] = recording
    return recordings


def _recorded_chunk_ids(recording: DemoRecording) -> Iterator[str]:
    yield from recording.trace.retrieved_chunk_ids
    for search in recording.trace.retrieval_steps:
        for hit in search.hits:
            yield hit.chunk_id
    for citation in recording.answer.citations:
        yield citation.chunk_id
    for event in recording.events:
        if isinstance(event, ArrowTakenEvent):
            drafts = [event.draft]
        elif isinstance(event, StepFinishedEvent):
            for candidate in event.result.search_rankings or ():
                yield candidate.chunk_id
            drafts = [event.result.draft, *(checked.reply for checked in event.result.checked_replies or ())]
        else:
            continue
        for draft in drafts:
            if isinstance(draft, DraftContent):
                for citation in draft.citations:
                    yield citation.chunk_id


def _load_policies(data_dir: Path) -> Policies:
    corpus = data_dir / "corpus"
    try:
        documents = load_corpus_docs(corpus)
        plain = load_corpus_chunks(corpus)
    except (OSError, ValueError) as exc:
        raise DemoDataError("Could not load the policy documents or their replacement links.") from exc
    summary_path = data_dir / DEFAULT_CHUNK_SUMMARIES_PATH.name
    try:
        indexed = add_chunk_summaries(plain, summary_path)
    except ChunkSummaryFileError as exc:
        raise DemoDataError(f"Could not match the summary lines in {summary_path.name} to the policy chunks.") from exc

    labels = {chunk["doc_id"]: chunk for chunk in plain}
    replaces: dict[str, list[str]] = defaultdict(list)
    for doc_id in sorted(labels):
        if replacement := labels[doc_id]["replaced_by"]:
            replaces[replacement].append(doc_id)
    chunks: dict[str, list[PolicyChunk]] = defaultdict(list)
    for chunk, with_summary in zip(plain, indexed, strict=True):
        # why: The index joins a checked one-line summary and the policy text with a blank line.
        summary, _, _ = with_summary["text"].partition("\n\n")
        chunks[chunk["doc_id"]].append(PolicyChunk(id=chunk["chunk_id"], text=chunk["text"], summary=summary))

    policies: list[Policy] = []
    for doc_id, text in sorted(documents.items()):
        heading = _HEADING.search(text)
        if heading is None:
            raise DemoDataError(f"{doc_id} has no heading for its title.")
        policies.append(Policy(
            id=doc_id, title=heading[1], status=labels[doc_id]["status"],
            replaced_by=labels[doc_id]["replaced_by"], replaces=replaces[doc_id], chunks=chunks[doc_id],
        ))
    return Policies(policies)


def _load_fixtures(folder: Path) -> Fixtures:
    records: dict[str, JsonValue] = {}
    for path in sorted(folder.rglob("*")):
        if path.name == ".gitkeep" or not path.is_file():
            continue
        name = path.relative_to(folder).as_posix()
        try:
            records[name] = json.loads(path.read_bytes())
        except (OSError, ValueError) as exc:
            raise DemoDataError(f"Could not read fixture {name} as JSON.") from exc
    return Fixtures(records)


def _load_answer_keys(recorded_ids: set[str], cases: list[EvalCase]) -> AnswerKeys:
    return AnswerKeys([
        AnswerKey(
            id=case.id, question=case.question, expected_docs=case.expected_docs,
            expected_chunk_ids=case.expected_chunk_ids, expects_escalation=case.expects_escalation,
            expected_tool_names=case.expected_tool_names,
        )
        for case in sorted(cases, key=lambda case: case.id) if case.id in recorded_ids
    ])


def _load_live_data(path: Path, cases: list[EvalCase], recorded_ids: set[str]) -> LiveData:
    try:
        predefined = _PredefinedQuestions.model_validate_json(path.read_bytes())
    except (OSError, ValueError) as exc:
        raise DemoDataError(f"Could not read the predefined questions in {path.name}.") from exc

    question_text = {case.id: case.question for case in cases}
    questions: dict[str, RecordingQuestion] = {}
    for entry in predefined.questions:
        question_id = entry.id
        if question_id not in question_text:
            raise DemoDataError(f"Predefined question {question_id} is missing from the question set.")
        if question_id in questions:
            raise DemoDataError(f"Predefined question {question_id} appears more than once.")
        if question_id in recorded_ids:
            raise DemoDataError(f"Predefined question {question_id} already has a recording.")
        question = question_text[question_id]
        if not question:
            raise DemoDataError(f"Predefined question {question_id} has no text in the question set.")
        questions[question_id] = RecordingQuestion(id=question_id, question=question)
    return LiveData(switch_shown_on=_LIVE_SWITCH_HOSTS, questions=list(questions.values()))


def _load_measured_runs(path: Path) -> _MeasuredRuns:
    try:
        return _MeasuredRuns.model_validate_json(path.read_bytes())
    except ValidationError as exc:
        # why: Pydantic's full error includes the input. Show only the run's place in the file.
        location = exc.errors(include_input=False)[0]["loc"]
        where = path.name
        if location[0:1] == ("runs",) and len(location) > 1 and isinstance(location[1], int):
            where += f", run {location[1] + 1}"  # why: The record of the runs numbers them from one.
        raise DemoDataError(f"{where} has an invalid, missing or unknown field.") from None
    except OSError:
        raise DemoDataError(f"Could not read {path.name}.") from None


def _load_live_runs(path: Path, gateway_path: Path, cases: list[EvalCase]) -> LiveRunsData:
    measured = _load_measured_runs(path)
    try:
        settings = yaml.safe_load(gateway_path.read_bytes())
        if not isinstance(settings, dict):
            raise ValueError
        # why: The gateway's own tests check its other settings, so a new setting needs no change here.
        monthly_ceiling = TypeAdapter(_MoneyText).validate_python(settings["GATEWAY_MONTHLY_CEILING_USD"])
    # why: PyYAML's scalar readers can also raise ordinary Python errors for malformed tags.
    except (OSError, ValueError, yaml.YAMLError, LookupError, AttributeError, TypeError, OverflowError):
        raise DemoDataError(f"Could not read the settings in {gateway_path.name}.") from None

    question_text = {case.id: case.question for case in cases}
    runs: list[LiveRun] = []
    # why: The record of the runs numbers them from one, so the messages do too.
    for position, run in enumerate(measured.runs, start=1):
        where = f"{path.name}, run {position}"
        if (run.question_id is None) == (run.question is None):
            raise DemoDataError(f"{where} must have either a question id or question text.")
        question = run.question if run.question_id is None else question_text.get(run.question_id)
        if question is None:
            raise DemoDataError(f"{where} names a question missing from the question set.")
        if not question.strip():
            raise DemoDataError(f"{where} has no question text.")
        if (
            (run.answer_review_model is not None) != run.answer_review
            or (run.answer_review_model_prices is not None) != run.answer_review
        ):
            raise DemoDataError(f"{where} must have both answer-review model fields only when answer review is on.")
        runs.append(run.model_copy(update={"question": question}))
    return LiveRunsData(
        monthly_ceiling_usd=monthly_ceiling,
        allowance_usd=measured.allowance_usd,
        runs=runs,
    )
