"""Check that the demo site's files describe the data used in its recordings."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
import yaml
from src.demo_data import main

from deploydesk import config
from deploydesk.config import PROJECT_ROOT
from deploydesk.data_version import DEFAULT_DATA_DIR, data_version
from deploydesk.ingest import add_chunk_summaries, load_corpus_chunks, load_corpus_docs
from deploydesk.offline import demo_data
from deploydesk.offline.demo_data import (
    SITE_DATA_DIR,
    AnswerKeys,
    DemoDataError,
    DemoManifest,
    Fixtures,
    Policies,
    compare_demo_data,
    export_demo_data,
)
from deploydesk.offline.demo_recording import (
    DemoRecording,
    RecordingHeader,
    RecordingMachine,
    RecordingModel,
    RecordingQuestion,
    recording_content_issue,
)
from deploydesk.offline.eval import load_cases
from deploydesk.schema import (
    Answer,
    AnswerTrace,
    ArrowTakenEvent,
    CheckedReply,
    Citation,
    DraftContent,
    RetrievalStep,
    RetrievedChunk,
    SearchCandidateRank,
    StepFinishedEvent,
    StepResult,
)

LIVE_MODE_DIR = PROJECT_ROOT / "dev" / "live-mode"
_MISSING = object()


@pytest.fixture
def recording() -> DemoRecording:
    """Give the export checks a recording with a chunk in every part they inspect."""

    case = load_cases()[0]
    chunk = load_corpus_chunks()[0]
    citation = Citation(doc_id=chunk["doc_id"], chunk_id=chunk["chunk_id"])
    draft = DraftContent(text="Policy example.", citations=[citation], needs_handoff=False)
    rank = SearchCandidateRank(
        **citation.model_dump(), status=chunk["status"], replaced_by=chunk["replaced_by"],
        place_by_meaning=1, place_by_words=1, base_rank=1, rank=1,
    )
    hit = RetrievedChunk(**citation.model_dump(), rank=1, score=0.03, text=chunk["text"])
    return DemoRecording(
        header=RecordingHeader(
            commit="example-commit", prompt_version="example-prompts", data_version=data_version(),
            answer_model=RecordingModel(provider=None, name="stand-in answer model"), review_model=None,
            review_on=False, run_at=datetime(2026, 1, 1, tzinfo=UTC), answer_prices=None, review_prices=None,
            machine=RecordingMachine(image_id="sha256:example", os="linux", architecture="arm64"),
        ),
        question=RecordingQuestion(id=case.id, question=case.question),
        events=[
            StepFinishedEvent(question_id=case.id, sequence=1, at=1, step="search", step_pass=1,
                              tokens=[], result=StepResult(search_rankings=[rank])),
            StepFinishedEvent(question_id=case.id, sequence=2, at=2, step="draft", step_pass=1,
                              tokens=[], result=StepResult(draft=draft)),
            ArrowTakenEvent(question_id=case.id, sequence=3, at=3, arrow="draft-check", draft=draft),
            StepFinishedEvent(question_id=case.id, sequence=4, at=4, step="check", step_pass=1, tokens=[],
                              result=StepResult(checked_replies=[CheckedReply(reply=draft, verdict="passed")])),
        ],
        answer=Answer(text=draft.text, citations=[citation], needs_escalation=False),
        trace=AnswerTrace(
            retrieved_chunk_ids=[citation.chunk_id], retrieval_steps=[RetrievalStep(query=case.question, hits=[hit])],
            tool_calls=[], final_decision="answered",
        ),
        tool_evidence=[],
    )


def test_old_recording_with_loop_again_rule_loads(recording: DemoRecording) -> None:
    """Load older event fields from disk format and omit them when writing new events."""

    old = recording.model_dump(mode="json", by_alias=True)
    old["events"][2]["loop_again_rule"] = None
    check = old["events"][3]["result"]
    check["loop_again_rule"] = None
    check["checked_replies"][0]["loop_again_rule"] = None

    loaded = DemoRecording.model_validate_json(json.dumps(old))

    assert loaded == recording
    assert "loop_again_rule" not in loaded.model_dump_json()


@pytest.fixture
def recordings(tmp_path: Path, recording: DemoRecording) -> Path:
    """Write temporary examples for a question with an answer key and one without."""

    folder = tmp_path / "inputs" / "recordings"
    _write_recording(folder / f"{recording.question.id}.json", recording)
    page_question = RecordingQuestion(id="page-example", question="What does the demo show?")
    page = recording.model_copy(update={"question": page_question, "events": []})
    _write_recording(folder / "page-example.json", page)
    return folder


@pytest.fixture
def site_copy(recordings: Path) -> Path:
    """Export a complete site data folder that individual tests can change."""

    site = recordings.parent
    export_demo_data(site, recordings_dir=recordings)
    return site


@pytest.fixture
def data_copy(tmp_path: Path) -> Path:
    """Copy the inputs so a check can change them without editing the repository's data."""

    return shutil.copytree(DEFAULT_DATA_DIR, tmp_path / "data")


@pytest.fixture
def measured_runs_path(tmp_path: Path) -> Path:
    """Copy the measured runs so a test can change the input."""

    return Path(shutil.copyfile(LIVE_MODE_DIR / "measured-runs.json", tmp_path / "measured-runs.json"))


@pytest.fixture
def gateway_env_path(tmp_path: Path) -> Path:
    """Copy the deployed settings so a test can change the ceiling."""

    return Path(shutil.copyfile(LIVE_MODE_DIR / "gateway-env.yaml", tmp_path / "gateway-env.yaml"))


def _read_recording(path: Path) -> DemoRecording:
    return DemoRecording.model_validate_json(path.read_bytes())


def _write_recording(path: Path, recording: DemoRecording) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(recording.model_dump_json(by_alias=True), encoding="utf-8")


def _recording_for_data(tmp_path: Path, data_dir: Path, recording: DemoRecording) -> Path:
    """Give the export a recording that matches the copied data's version."""

    recording.header.data_version = data_version(data_dir)
    path = tmp_path / "recordings" / f"{recording.question.id}.json"
    _write_recording(path, recording)
    return path.parent


def test_demo_data_matches_fresh_export() -> None:
    """Rebuild the site files and require every byte to match the saved copies."""

    assert compare_demo_data(SITE_DATA_DIR) == [], "Run make demo-data to refresh site/data."


@pytest.mark.parametrize(("name", "before", "after"), [
    ("policies.json", b'"title"', b'"Title"'),
    ("limits.json", b'"value"', b'"Value"'),
    ("live.json", b'"switch_shown_on"', b'"switch_shown_oN"'),
    ("live-runs.json", b'"monthly_ceiling_usd"', b'"monthly_ceiling_usD"'),
])
def test_compare_demo_data_reports_one_changed_byte(
    site_copy: Path, name: str, before: bytes, after: bytes,
) -> None:
    """Name the exported file when a single character differs."""

    path = site_copy / name
    path.write_bytes(path.read_bytes().replace(before, after, 1))

    assert compare_demo_data(site_copy) == [name]


@pytest.mark.parametrize("name", ["live.json", "live-runs.json"])
def test_compare_demo_data_reports_missing_live_file(site_copy: Path, name: str) -> None:
    """The site data comparison requires both live mode files."""

    (site_copy / name).unlink()

    assert compare_demo_data(site_copy) == [name]


def test_compare_demo_data_refuses_a_one_character_policy_change(
    site_copy: Path, data_copy: Path,
) -> None:
    """A change in the source policy makes the saved recording stale."""

    policy = next((data_copy / "corpus").glob("*.md"))
    policy.write_bytes(policy.read_bytes().replace(b"# ", b"#\t", 1))

    with pytest.raises(DemoDataError, match=f"Today's data version is {data_version(data_copy)}"):
        compare_demo_data(site_copy, data_dir=data_copy)


def test_compare_demo_data_reports_extra_and_missing_files_outside_recordings(site_copy: Path) -> None:
    """Skip the recordings during byte comparison and name files added or removed elsewhere."""

    (site_copy / "manifest.json").unlink()
    extra = site_copy / "extra" / "nested.json"
    extra.parent.mkdir()
    extra.write_text("{}", encoding="utf-8")
    (site_copy / "recordings" / "note.txt").touch()

    assert compare_demo_data(site_copy) == ["extra/nested.json", "manifest.json"]


def test_compare_demo_data_with_added_recording_reports_stale_manifest(
    site_copy: Path, recording: DemoRecording,
) -> None:
    """An older recording with an existing answer key changes only the manifest's list."""

    recordings = site_copy / "recordings"
    recording.header.run_at -= timedelta(days=1)
    _write_recording(recordings / "earlier-recording.json", recording)

    assert compare_demo_data(site_copy) == ["manifest.json"]

    export_demo_data(site_copy, recordings_dir=recordings)

    assert compare_demo_data(site_copy) == []


def test_export_demo_data_is_identical_across_runs(tmp_path: Path, recordings: Path) -> None:
    """Rebuilding into the same folder preserves every byte."""

    output = tmp_path / "output"
    export_demo_data(output, recordings_dir=recordings)
    first = {path.name: path.read_bytes() for path in output.iterdir()}
    export_demo_data(output, recordings_dir=recordings)
    assert {path.name: path.read_bytes() for path in output.iterdir()} == first
    assert set(first) == {
        "policies.json", "fixtures.json", "answer-keys.json", "manifest.json", "limits.json", "live.json",
        "live-runs.json",
    }
    assert all(payload.endswith(b"\n") for payload in first.values())


def test_export_accepts_a_recording_with_review_failure_errors(
    tmp_path: Path, recordings: Path, recording: DemoRecording,
) -> None:
    """The recording check and site data export accept a saved error's kind and field."""

    path = recordings / f"{recording.question.id}.json"
    raw = json.loads(path.read_text())
    raw["trace"].update(
        review_skipped=True,
        review_failure_reason="invalid_reply",
        review_failure_errors=[{"kind": "missing", "field": "cited_chunk_ids"}],
    )
    text = json.dumps(raw)
    assert recording_content_issue(text) is None
    path.write_text(text)

    manifest, count, _ = export_demo_data(tmp_path / "output", recordings_dir=recordings)
    assert count == 2
    assert path.stem in manifest.recordings
    assert json.loads(_read_recording(path).model_dump_json())["trace"]["review_failure_errors"] == (
        raw["trace"]["review_failure_errors"]
    )


def _expected_limits() -> dict[str, dict[str, object]]:
    timeouts = config.LLMTimeoutSettings()
    return {
        "request_deadline_seconds": {
            "value": config.DEFAULT_REQUEST_DEADLINE_SECONDS, "setting": "REQUEST_DEADLINE_SECONDS",
        },
        "llm_timeout_seconds": {"value": timeouts.timeout_seconds, "setting": "LLM_TIMEOUT_SECONDS"},
        "llm_max_retries": {"value": timeouts.max_retries, "setting": "LLM_MAX_RETRIES"},
        "max_look_ups": {
            "value": config.DEFAULT_MAX_LOOK_UPS, "setting": "MAX_LOOK_UPS",
            "ceiling": {
                "value": config.DEFAULT_MAX_LOOK_UPS_CEILING, "setting": "MAX_LOOK_UPS_CEILING",
                "error": "MAX_LOOK_UPS is 11, above MAX_LOOK_UPS_CEILING (10)",
            },
        },
        "max_repairs": {
            "value": config.DEFAULT_MAX_REPAIRS, "setting": "MAX_REPAIRS",
            "ceiling": {
                "value": config.DEFAULT_MAX_REPAIRS_CEILING, "setting": "MAX_REPAIRS_CEILING",
                "error": "MAX_REPAIRS is 4, above MAX_REPAIRS_CEILING (3)",
            },
        },
        "max_revisions": {
            "value": config.DEFAULT_MAX_REVISIONS, "setting": "MAX_REVISIONS",
            "ceiling": {
                "value": config.DEFAULT_MAX_REVISIONS_CEILING, "setting": "MAX_REVISIONS_CEILING",
                "error": "MAX_REVISIONS is 3, above MAX_REVISIONS_CEILING (2)",
            },
        },
    }


@pytest.fixture
def configured_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    """Set each limit that the person running DeployDesk can change."""

    monkeypatch.setenv("REQUEST_DEADLINE_SECONDS", "90")
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "12")
    monkeypatch.setenv("LLM_MAX_RETRIES", "3")
    for setting in ("MAX_LOOK_UPS", "MAX_REPAIRS", "MAX_REVISIONS"):
        monkeypatch.setenv(setting, "4")
        monkeypatch.setenv(f"{setting}_CEILING", "12")


def test_export_names_both_settings_when_live_check_accepts_excess(tmp_path: Path, recordings: Path, monkeypatch) -> None:
    """The site must only promise a ceiling that DeployDesk enforces."""
    monkeypatch.setattr(demo_data, "_require_answer_limit", lambda *args: None)
    with pytest.raises(DemoDataError, match=r"\bMAX_LOOK_UPS\b.*\bMAX_LOOK_UPS_CEILING\b"):
        export_demo_data(tmp_path, recordings_dir=recordings)


def test_export_writes_the_codes_limits(tmp_path: Path, recordings: Path) -> None:
    """Keep the limits' order, number types and exact ceiling errors in the export."""

    export_demo_data(tmp_path, recordings_dir=recordings)

    assert (tmp_path / "limits.json").read_text(encoding="utf-8") == json.dumps(_expected_limits(), indent=2) + "\n"


def test_export_writes_reviewed_hosts_and_predefined_questions(tmp_path: Path, recordings: Path) -> None:
    """Keep the switch on local hosts and use the question list's order and the question set's text."""

    source = PROJECT_ROOT / "dev" / "live-mode" / "predefined-questions.json"
    entries = json.loads(source.read_bytes())["questions"]
    question_text = {case.id: case.question for case in load_cases()}

    export_demo_data(tmp_path, recordings_dir=recordings)

    assert json.loads((tmp_path / "live.json").read_bytes()) == {
        "switch_shown_on": ["127.0.0.1", "localhost"],
        "questions": [{"id": entry["id"], "question": question_text[entry["id"]]} for entry in entries],
    }


def test_export_writes_measured_live_runs(tmp_path: Path, recordings: Path) -> None:
    """Keep every measured field and the order, resolving question ids against the question set."""

    measured = json.loads((LIVE_MODE_DIR / "measured-runs.json").read_bytes())
    settings = yaml.safe_load((LIVE_MODE_DIR / "gateway-env.yaml").read_bytes())
    question_text = {case.id: case.question for case in load_cases()}
    runs = [
        run | {"question": question_text[run["question_id"]]}
        if run["question_id"] is not None else run
        for run in measured["runs"]
    ]

    export_demo_data(tmp_path, recordings_dir=recordings)

    assert json.loads((tmp_path / "live-runs.json").read_bytes()) == {
        "monthly_ceiling_usd": settings["GATEWAY_MONTHLY_CEILING_USD"],
        "allowance_usd": measured["allowance_usd"],
        "runs": runs,
    }


def test_export_and_compare_use_the_given_question_files(
    tmp_path: Path, recordings: Path, measured_runs_path: Path, gateway_env_path: Path,
) -> None:
    """Take the chosen question and its text from the two files passed by the caller."""

    site = recordings.parent
    recorded_ids = {path.stem for path in recordings.glob("*.json")}
    case = next(case for case in load_cases() if case.id not in recorded_ids)
    case.question = "What will my next bill show?"
    questions_path = tmp_path / "questions.jsonl"
    questions_path.write_text(case.model_dump_json() + "\n", encoding="utf-8")
    predefined_path = tmp_path / "predefined.json"
    predefined_path.write_text(json.dumps({"questions": [{"id": case.id}]}), encoding="utf-8")
    measured = json.loads(measured_runs_path.read_bytes())
    measured["runs"] = [measured["runs"][0] | {"question_id": case.id}, measured["runs"][-1]]
    measured_runs_path.write_text(json.dumps(measured), encoding="utf-8")
    settings = yaml.safe_load(gateway_env_path.read_bytes())
    settings["GATEWAY_MONTHLY_CEILING_USD"] = "12.000001"
    gateway_env_path.write_text(yaml.safe_dump(settings), encoding="utf-8")

    inputs = {
        "questions_path": questions_path, "predefined_questions_path": predefined_path,
        "measured_runs_path": measured_runs_path, "gateway_env_path": gateway_env_path,
    }

    export_demo_data(site, recordings_dir=recordings, **inputs)

    assert json.loads((site / "live.json").read_bytes())["questions"] == [
        {"id": case.id, "question": case.question},
    ]
    assert json.loads((site / "live-runs.json").read_bytes()) == {
        "monthly_ceiling_usd": "12.000001",
        "allowance_usd": measured["allowance_usd"],
        "runs": [measured["runs"][0] | {"question": case.question}, measured["runs"][1]],
    }
    assert compare_demo_data(site, **inputs) == []
    settings["GATEWAY_MONTHLY_CEILING_USD"] = "12.00"
    gateway_env_path.write_text(yaml.safe_dump(settings), encoding="utf-8")
    assert compare_demo_data(site, **inputs) == ["live-runs.json"]


@pytest.mark.parametrize(("location", "value"), [
    pytest.param(("unexpected",), "value", id="unknown-top-level-field"),
    pytest.param(("source",), _MISSING, id="missing-source"),
    pytest.param(("runs",), _MISSING, id="missing-runs"),
    pytest.param(("allowance_usd",), _MISSING, id="missing-allowance"),
    pytest.param(("allowance_usd",), 1.00, id="numeric-allowance"),
    pytest.param(("runs", 1, "unexpected"), "value", id="unknown-run-field"),
    pytest.param(("runs", 1, "question_id"), _MISSING, id="missing-run-field"),
    pytest.param(("runs", 1, "answer_model_prices", "unexpected"), "value", id="unknown-price-field"),
    pytest.param(("runs", 1, "answer_review_model_prices", "input_usd_per_million"), _MISSING, id="missing-price-field"),
    pytest.param(("runs", 1, "question"), "Another question?", id="both-question-fields"),
    pytest.param(("runs", 1, "question_id"), None, id="neither-question-field"),
    pytest.param(("runs", 1, "question_id"), "/private/missing-question", id="unknown-question-id"),
    pytest.param(("runs", 4, "question"), "", id="empty-own-question"),
    pytest.param(("runs", 4, "question"), " \t", id="blank-own-question"),
    pytest.param(("runs", 1, "cost_usd"), 0.039098, id="numeric-cost"),
    pytest.param(("runs", 1, "cost_usd"), "0.1", id="too-few-decimal-places"),
    pytest.param(("runs", 1, "reservation_usd"), "0.1234567", id="too-many-decimal-places"),
    pytest.param(("runs", 1, "reservation_usd"), "1e-2", id="exponent-amount"),
    pytest.param(("runs", 1, "answer_model_prices", "input_usd_per_million"), "2", id="invalid-answer-price"),
    pytest.param(("runs", 1, "answer_review_model_prices", "output_usd_per_million"), 20.00, id="numeric-review-price"),
    pytest.param(("runs", 1, "run_date"), "20261219", id="compact-date"),
    pytest.param(("runs", 1, "prices_date"), "2026-02-30", id="invalid-calendar-date"),
    pytest.param(("runs", 1, "answer_review"), "true", id="non-boolean-answer-review"),
    pytest.param(("runs", 1, "answer_review_model"), None, id="review-on-without-model"),
    pytest.param(("runs", 1, "answer_review_model_prices"), None, id="review-on-without-prices"),
    pytest.param(("runs", 0, "answer_review_model"), "example", id="review-off-with-model"),
    pytest.param(("runs", 0, "answer_review_model_prices"), {
        "input_usd_per_million": "4.00", "output_usd_per_million": "20.00",
    }, id="review-off-with-prices"),
])
def test_export_refuses_invalid_measured_runs_before_writing(
    tmp_path: Path, recordings: Path, measured_runs_path: Path, location: tuple, value: object,
) -> None:
    """Name the source and the affected run, and leave the existing output untouched."""

    measured = json.loads(measured_runs_path.read_bytes())
    parent = measured
    for key in location[:-1]:
        parent = parent[key]
    if value is _MISSING:
        del parent[location[-1]]
    else:
        parent[location[-1]] = value
    measured_runs_path.write_text(json.dumps(measured), encoding="utf-8")
    output = tmp_path / "output"
    output.mkdir()
    (output / "policies.json").write_bytes(b"existing")

    with pytest.raises(DemoDataError, match=r"measured-runs\.json") as exc:
        export_demo_data(output, recordings_dir=recordings, measured_runs_path=measured_runs_path)

    if location[0] == "runs" and len(location) > 1:
        assert f"run {location[1] + 1}" in str(exc.value)
    assert str(tmp_path) not in str(exc.value)
    assert "/private/missing-question" not in str(exc.value)
    assert {path.name: path.read_bytes() for path in output.iterdir()} == {"policies.json": b"existing"}


def test_export_refuses_blank_measured_question_from_question_set(
    tmp_path: Path, recordings: Path, measured_runs_path: Path,
) -> None:
    """A measured question with no text in the question set stops the whole export."""

    measured = json.loads(measured_runs_path.read_bytes())
    cases = load_cases()
    next(case for case in cases if case.id == measured["runs"][0]["question_id"]).question = " "
    question_path = tmp_path / "questions.jsonl"
    question_path.write_text("\n".join(case.model_dump_json() for case in cases), encoding="utf-8")
    output = tmp_path / "output"

    with pytest.raises(DemoDataError, match=r"measured-runs\.json.*run 1"):
        export_demo_data(output, recordings_dir=recordings, questions_path=question_path)

    assert not output.exists()


@pytest.mark.parametrize("value", [
    pytest.param(_MISSING, id="missing-ceiling"),
    pytest.param(8.00, id="numeric-ceiling"),
    pytest.param("8.0", id="invalid-ceiling"),
])
def test_export_refuses_invalid_gateway_settings_before_writing(
    tmp_path: Path, recordings: Path, gateway_env_path: Path, value: object,
) -> None:
    """Refuse a malformed setting before replacing any existing site data."""

    settings = yaml.safe_load(gateway_env_path.read_bytes())
    if value is _MISSING:
        del settings["GATEWAY_MONTHLY_CEILING_USD"]
    else:
        settings["GATEWAY_MONTHLY_CEILING_USD"] = value
    gateway_env_path.write_text(yaml.safe_dump(settings), encoding="utf-8")
    output = tmp_path / "output"
    output.mkdir()
    (output / "policies.json").write_bytes(b"existing")

    with pytest.raises(DemoDataError, match=r"gateway-env\.yaml") as exc:
        export_demo_data(output, recordings_dir=recordings, gateway_env_path=gateway_env_path)

    assert str(tmp_path) not in str(exc.value)
    assert {path.name: path.read_bytes() for path in output.iterdir()} == {"policies.json": b"existing"}


def test_export_reads_only_the_gateway_ceiling(
    tmp_path: Path, recordings: Path, gateway_env_path: Path,
) -> None:
    """The export accepts new gateway settings and needs only the monthly ceiling."""

    gateway_env_path.write_text(yaml.safe_dump({
        "GATEWAY_MONTHLY_CEILING_USD": "12.000001",
        "FUTURE_SETTING": "value",
    }), encoding="utf-8")
    output = tmp_path / "output"

    export_demo_data(output, recordings_dir=recordings, gateway_env_path=gateway_env_path)

    assert json.loads((output / "live-runs.json").read_bytes())["monthly_ceiling_usd"] == "12.000001"


@pytest.mark.parametrize("settings", [[], "plain string"])
def test_export_refuses_non_mapping_gateway_settings_before_writing(
    tmp_path: Path, recordings: Path, gateway_env_path: Path, settings: object,
) -> None:
    """The file must hold a mapping from setting names to values."""

    gateway_env_path.write_text(yaml.safe_dump(settings), encoding="utf-8")
    output = tmp_path / "output"

    with pytest.raises(DemoDataError, match=r"gateway-env\.yaml") as exc:
        export_demo_data(output, recordings_dir=recordings, gateway_env_path=gateway_env_path)

    assert str(tmp_path) not in str(exc.value)
    assert not output.exists()


@pytest.mark.parametrize(("argument", "name", "malformed"), [
    ("measured_runs_path", "measured-runs.json", None),
    ("gateway_env_path", "gateway-env.yaml", None),
    ("measured_runs_path", "measured-runs.json", b"{"),
    ("gateway_env_path", "gateway-env.yaml", b"["),
    ("gateway_env_path", "gateway-env.yaml", b"\xff"),
    ("gateway_env_path", "gateway-env.yaml", b"GATEWAY_MONTHLY_CEILING_USD: !!bool invalid"),
    ("gateway_env_path", "gateway-env.yaml", b"GATEWAY_MONTHLY_CEILING_USD: !!timestamp invalid"),
])
def test_export_refuses_unreadable_live_run_inputs_before_writing(
    tmp_path: Path, recordings: Path, argument: str, name: str, malformed: bytes | None,
) -> None:
    """A missing or unreadable input file leaves no export folder."""

    path = tmp_path / name
    if malformed is not None:
        path.write_bytes(malformed)
    output = tmp_path / "output"

    with pytest.raises(DemoDataError, match=name) as exc:
        export_demo_data(output, recordings_dir=recordings, **{argument: path})

    assert str(tmp_path) not in str(exc.value)
    assert not output.exists()


@pytest.mark.parametrize(("problem", "reason"), [
    ("unknown", "missing-question is missing from the question set"),
    ("repeat", "appears more than once"),
    ("recorded", "already has a recording"),
    ("malformed", r"Could not read the predefined questions in predefined\.json"),
    ("blank text", "has no text in the question set"),
])
def test_export_refuses_invalid_predefined_questions_before_writing(
    tmp_path: Path, recording: DemoRecording, problem: str, reason: str,
) -> None:
    """An invalid question list leaves the output folder's bytes as they were."""

    recordings = tmp_path / "recordings"
    _write_recording(recordings / "existing-recording.json", recording)
    cases = load_cases()
    measured = json.loads((LIVE_MODE_DIR / "measured-runs.json").read_bytes())
    measured_ids = {run["question_id"] for run in measured["runs"]}
    other = next(case for case in cases if case.id != recording.question.id and case.id not in measured_ids)
    if problem == "blank text":
        other.question = ""
    questions_path = tmp_path / "questions.jsonl"
    questions_path.write_text("\n".join(case.model_dump_json() for case in cases) + "\n", encoding="utf-8")
    ids = {
        "unknown": ["missing-question"], "repeat": [other.id, other.id],
        "recorded": [recording.question.id], "blank text": [other.id],
    }
    predefined = tmp_path / "predefined.json"
    payload = "[]" if problem == "malformed" else json.dumps({"questions": [{"id": id_} for id_ in ids[problem]]})
    predefined.write_text(payload, encoding="utf-8")
    output = tmp_path / "output"
    output.mkdir()
    (output / "policies.json").write_bytes(b"existing")

    with pytest.raises(DemoDataError, match=reason):
        export_demo_data(
            output, recordings_dir=recordings, questions_path=questions_path, predefined_questions_path=predefined,
        )

    assert {path.name: path.read_bytes() for path in output.iterdir()} == {"policies.json": b"existing"}


@pytest.mark.usefixtures("configured_limits")
def test_limits_ignore_the_environment(tmp_path: Path, recordings: Path) -> None:
    """The exported limits stay at their defaults even with settings for a live run."""

    export_demo_data(tmp_path, recordings_dir=recordings)

    assert json.loads((tmp_path / "limits.json").read_bytes()) == _expected_limits()


@pytest.mark.usefixtures("configured_limits")
def test_each_limits_setting_changes_what_the_code_reads() -> None:
    """Each setting named in the export changes the value used for a request."""

    assert config.configured_request_deadline_seconds() == 90.0
    timeouts = config.configured_llm_timeouts()
    assert timeouts.timeout_seconds == 12.0
    assert timeouts.max_retries == 3


def test_export_demo_data_reports_both_data_versions_and_keeps_existing_files(
    site_copy: Path, tmp_path: Path,
) -> None:
    """A mismatched recording stops the export before it replaces any file."""

    recordings = site_copy / "recordings"
    recording = _read_recording(next(recordings.glob("*.json")))
    current = recording.header.data_version
    recording.header.data_version = current[::-1]
    path = recordings / "wrong-version.json"
    _write_recording(path, recording)
    output = tmp_path / "output"
    output.mkdir()
    (output / "policies.json").write_bytes(b"existing")

    with pytest.raises(DemoDataError) as stopped:
        export_demo_data(output, recordings_dir=recordings)

    assert str(stopped.value) == (
        f"{path.name} used data version {recording.header.data_version}. Today's data version is {current}."
    )
    assert {path.name: path.read_bytes() for path in output.iterdir()} == {"policies.json": b"existing"}


@pytest.mark.parametrize(
    "location", ["trace id", "search hit", "ranking", "draft", "draft on arrow", "checked reply", "answer"],
)
def test_export_demo_data_checks_chunk_ids_everywhere(
    tmp_path: Path, recording: DemoRecording, location: str,
) -> None:
    """Each place that names a chunk can stop the export on its own."""

    # why: Each changed id must appear in exactly one part of the recording.
    recording = DemoRecording.model_validate_json(recording.model_dump_json(by_alias=True))
    finished = [event for event in recording.events if isinstance(event, StepFinishedEvent)]
    unknown = "missing-policy.md::chunk-0"
    if location == "trace id":
        recording.trace.retrieved_chunk_ids.append(unknown)
    elif location == "search hit":
        recording.trace.retrieval_steps[0].hits[0].chunk_id = unknown
    elif location == "ranking":
        ranks = next(event.result.search_rankings for event in finished if event.result.search_rankings)
        ranks[0].chunk_id = unknown
    else:
        if location == "draft":
            draft = next(event.result.draft for event in finished if isinstance(event.result.draft, DraftContent))
        elif location == "draft on arrow":
            draft = next(
                event.draft for event in recording.events
                if isinstance(event, ArrowTakenEvent) and isinstance(event.draft, DraftContent)
            )
        elif location == "checked reply":
            draft = next(
                checked.reply for event in finished for checked in event.result.checked_replies or ()
                if isinstance(checked.reply, DraftContent)
            )
        else:
            draft = recording.answer
        draft.citations.append(Citation(doc_id="missing-policy.md", chunk_id=unknown))
    path = tmp_path / "recordings" / f"{recording.question.id}.json"
    _write_recording(path, recording)
    output = tmp_path / "output"

    with pytest.raises(DemoDataError, match=f"{path.name} names a chunk id missing from policies.json"):
        export_demo_data(output, recordings_dir=path.parent)

    assert not output.exists()


def test_export_demo_data_refuses_empty_recordings(tmp_path: Path) -> None:
    """An empty recordings folder cannot produce a manifest."""

    recordings = tmp_path / "recordings"
    recordings.mkdir()
    output = tmp_path / "output"

    with pytest.raises(DemoDataError, match="No recordings found"):
        export_demo_data(output, recordings_dir=recordings)

    assert not output.exists()


def test_export_demo_data_checks_summary_text_even_with_matching_data_version(
    tmp_path: Path, data_copy: Path, recording: DemoRecording,
) -> None:
    """An updated recording cannot make a stale summary line match its chunk."""

    chunk = load_corpus_chunks(data_copy / "corpus")[0]
    policy = data_copy / "corpus" / chunk["doc_id"]
    policy.write_bytes(policy.read_bytes().replace(b"# ", b"# Changed ", 1))
    recordings = _recording_for_data(tmp_path, data_copy, recording)
    output = tmp_path / "output"

    with pytest.raises(DemoDataError, match="Could not match the summary lines"):
        export_demo_data(output, data_dir=data_copy, recordings_dir=recordings)

    assert not output.exists()


def test_export_demo_data_refuses_a_corpus_it_cannot_load(
    tmp_path: Path, data_copy: Path, recording: DemoRecording,
) -> None:
    """A data version alone cannot make an empty corpus usable."""

    shutil.rmtree(data_copy / "corpus")
    recordings = _recording_for_data(tmp_path, data_copy, recording)

    with pytest.raises(DemoDataError, match="Could not load the policy documents or their replacement links"):
        export_demo_data(tmp_path / "output", data_dir=data_copy, recordings_dir=recordings)


def test_export_demo_data_requires_a_heading_for_each_title(
    tmp_path: Path, recordings: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Refuse a policy whose loaded text supplies no title."""

    documents = load_corpus_docs()
    untitled = next(iter(documents))
    documents[untitled] = "This policy has no heading."
    monkeypatch.setattr(demo_data, "load_corpus_docs", lambda _corpus: documents)

    with pytest.raises(DemoDataError, match=f"{untitled} has no heading for its title"):
        export_demo_data(tmp_path, recordings_dir=recordings)


@pytest.mark.parametrize(
    ("text", "reason"),
    [("bad json", "Could not read fixture nested/invalid.json as JSON"), ("NaN", "Could not write the site data as JSON")],
)
def test_export_demo_data_refuses_fixture_content_that_cannot_be_exported_as_json(
    tmp_path: Path, data_copy: Path, recording: DemoRecording, text: str, reason: str,
) -> None:
    """Refuse a malformed fixture before writing the site's files."""

    path = data_copy / "fixtures" / "nested" / "invalid.json"
    path.parent.mkdir()
    path.write_text(text, encoding="utf-8")
    output = tmp_path / "output"

    with pytest.raises(DemoDataError, match=reason):
        export_demo_data(output, data_dir=data_copy, recordings_dir=_recording_for_data(tmp_path, data_copy, recording))

    assert not output.exists()


@pytest.mark.parametrize("empty_text", [False, True])
def test_export_demo_data_refuses_invalid_frozen_questions(
    tmp_path: Path, recordings: Path, recording: DemoRecording, empty_text: bool,
) -> None:
    """Report an invalid answer-key source by file name."""

    questions = tmp_path / "questions.jsonl"
    case = next(case for case in load_cases() if case.id == recording.question.id)
    raw_case = case.model_dump()
    if empty_text:
        raw_case["question"] = ""
    else:
        del raw_case["question"]
    questions.write_text(json.dumps(raw_case) + "\n", encoding="utf-8")
    output = tmp_path / "output"

    with pytest.raises(DemoDataError, match=r"^Could not read the questions in questions\.jsonl\.$"):
        export_demo_data(output, recordings_dir=recordings, questions_path=questions)

    assert not output.exists()


def test_export_demo_data_refuses_a_folder_in_place_of_a_file(site_copy: Path) -> None:
    """Check every destination before replacing any file."""

    policies = site_copy / "policies.json"
    policies.write_bytes(b"keep this copy")
    (site_copy / "manifest.json").unlink()
    (site_copy / "manifest.json").mkdir()

    with pytest.raises(DemoDataError, match="manifest.json is a folder"):
        export_demo_data(site_copy, recordings_dir=site_copy / "recordings")

    assert policies.read_bytes() == b"keep this copy"


def test_demo_data_policies_match_index_chunks_and_replacements(tmp_path: Path, recordings: Path) -> None:
    """Keep titles and replacement links beside the exact policy text and summary lines."""

    export_demo_data(tmp_path, recordings_dir=recordings)
    policies = Policies.model_validate_json((tmp_path / "policies.json").read_bytes()).root
    by_id = {policy.id: policy for policy in policies}
    documents = load_corpus_docs()
    assert list(by_id) == sorted(documents)
    for policy in policies:
        assert policy.title == next(line[2:] for line in documents[policy.id].splitlines() if line.startswith("# "))
        if policy.status == "replaced":
            assert policy.replaced_by in by_id
            assert policy.id in by_id[policy.replaced_by].replaces
        else:
            assert policy.replaced_by is None
        assert policy.replaces == sorted(archived.id for archived in policies if archived.replaced_by == policy.id)
    exported_chunks = [
        (chunk.id, chunk.text, f"{chunk.summary}\n\n{chunk.text}")
        for policy in policies for chunk in policy.chunks
    ]
    plain = load_corpus_chunks()
    indexed = add_chunk_summaries(plain, DEFAULT_DATA_DIR / "chunk-summaries.jsonl")
    assert exported_chunks == [
        (chunk["chunk_id"], chunk["text"], with_summary["text"])
        for chunk, with_summary in zip(plain, indexed, strict=True)
    ]


def test_demo_data_fixtures_match_all_source_files(tmp_path: Path, recordings: Path) -> None:
    """Keep nested fixture paths and parsed values, excluding .gitkeep."""

    export_demo_data(tmp_path, recordings_dir=recordings)
    folder = DEFAULT_DATA_DIR / "fixtures"
    expected = {
        path.relative_to(folder).as_posix(): json.loads(path.read_bytes())
        for path in folder.rglob("*") if path.is_file() and path.name != ".gitkeep"
    }
    fixtures = Fixtures.model_validate_json((tmp_path / "fixtures.json").read_bytes())
    assert fixtures.root == expected
    assert list(fixtures.root) == sorted(expected)


def test_demo_data_answer_keys_match_only_recorded_questions(tmp_path: Path, recordings: Path) -> None:
    """Copy each recorded question's answer key from the frozen 53 eval questions."""

    export_demo_data(tmp_path, recordings_dir=recordings)
    recorded = {_read_recording(path).question.id for path in recordings.glob("*.json")}
    expected = sorted((case for case in load_cases() if case.id in recorded), key=lambda case: case.id)
    keys = AnswerKeys.model_validate_json((tmp_path / "answer-keys.json").read_bytes())
    assert [key.model_dump() for key in keys.root] == [
        case.model_dump(exclude={"category"}) for case in expected
    ]


def test_export_demo_data_with_recordings_lists_sorted_file_ids(tmp_path: Path, recording: DemoRecording) -> None:
    """List ids taken from file names, even when the question ids agree."""

    recordings = tmp_path / "recordings"
    # why: The hyphen sorts before the dot, so the file names sort differently from the ids.
    _write_recording(recordings / "sample-extra.json", recording)
    _write_recording(recordings / "sample.json", recording)

    export_demo_data(tmp_path, recordings_dir=recordings)

    manifest = json.loads((tmp_path / "manifest.json").read_bytes())
    assert manifest.get("recordings") == ["sample", "sample-extra"]


def test_demo_data_manifest_uses_loader_counts_and_newest_recording(site_copy: Path) -> None:
    """Take the commit and date by run time, even if the latest file sorts first."""

    recordings = site_copy / "recordings"
    newest = max((_read_recording(path) for path in recordings.glob("*.json")), key=lambda rec: rec.header.run_at)
    newest.header.run_at += timedelta(days=1)
    newest.header.commit = "newest-test-commit"
    _write_recording(recordings / "000-newest.json", newest)

    export_demo_data(site_copy, recordings_dir=recordings)
    manifest = DemoManifest.model_validate_json((site_copy / "manifest.json").read_bytes())

    assert manifest.data_version == data_version()
    assert manifest.policy_documents == len(load_corpus_docs())
    assert manifest.chunks == len(load_corpus_chunks())
    assert manifest.commit == newest.header.commit
    assert manifest.date == newest.header.run_at.date()
    assert manifest.recordings == sorted(path.stem for path in recordings.glob("*.json"))
    assert _read_recording(recordings / "000-newest.json") == newest


def test_demo_data_main_prints_counts_and_file_names(
    site_copy: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """Print labelled counts and each written file on a successful export."""

    monkeypatch.setattr(demo_data, "SITE_DATA_DIR", site_copy)
    assert main() == 0
    output = capsys.readouterr()
    assert output.err == ""
    recording_count = len(list((site_copy / "recordings").glob("*.json")))
    assert output.out.splitlines() == [
        f"Policy documents: {len(load_corpus_docs())}.",
        f"Chunks: {len(load_corpus_chunks())}.",
        f"Recordings checked: {recording_count}.",
        "Written: site/data/policies.json.",
        "Written: site/data/fixtures.json.",
        "Written: site/data/answer-keys.json.",
        "Written: site/data/manifest.json.",
        "Written: site/data/limits.json.",
        "Written: site/data/live.json.",
        "Written: site/data/live-runs.json.",
    ]


def test_demo_data_main_refuses_an_invalid_recording_without_a_machine_path(
    site_copy: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """Validate the entire recording and print a short reason without its input."""

    broken = site_copy / "recordings" / "invalid.json"
    broken.write_text(json.dumps({"header": {"commit": str(site_copy)}}), encoding="utf-8")
    monkeypatch.setattr(demo_data, "SITE_DATA_DIR", site_copy)

    assert main() == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err == "Demo data export stopped. Could not read invalid.json as a recording.\n"


def test_demo_data_main_hides_a_machine_path_in_a_data_version(
    site_copy: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """A damaged header must never echo a machine path as a data version."""

    path = next((site_copy / "recordings").glob("*.json"))
    recording = _read_recording(path)
    recording.header.data_version = str(site_copy)
    _write_recording(path, recording)
    monkeypatch.setattr(demo_data, "SITE_DATA_DIR", site_copy)

    assert main() == 2
    assert capsys.readouterr().err == (
        f"Demo data export stopped. {path.name} used data version (invalid). "
        f"Today's data version is {data_version()}.\n"
    )


def test_demo_data_main_hides_machine_paths_on_a_file_error(
    site_copy: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """Report a file error without printing the operating system's absolute path."""

    monkeypatch.setattr(demo_data, "SITE_DATA_DIR", site_copy)

    def blocked_export(*_args: object, **_kwargs: object) -> None:
        raise PermissionError(f"Cannot write {site_copy}")

    monkeypatch.setattr(demo_data, "export_demo_data", blocked_export)

    assert main() == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err == "Demo data export stopped. Could not read or write the site data files.\n"


def test_demo_data_does_not_start_the_search_runtime(tmp_path: Path, recordings: Path) -> None:
    """Export in a fresh process where importing Chroma or the search model would fail."""

    command = """
import sys
from pathlib import Path

sys.modules["chromadb"] = None
sys.modules["fastembed"] = None
from deploydesk.offline.demo_data import export_demo_data

export_demo_data(Path(sys.argv[1]), recordings_dir=Path(sys.argv[2]))
"""
    result = subprocess.run(
        [sys.executable, "-c", command, str(tmp_path), str(recordings)],
        cwd=PROJECT_ROOT, capture_output=True, text=True, check=False,
    )

    assert result.returncode == 0, result.stderr
    assert (tmp_path / "manifest.json").is_file()
