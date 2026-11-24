"""Check that the demo site's files describe the data used in its recordings."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from datetime import timedelta
from pathlib import Path

import pytest
from src.demo_data import main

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
from deploydesk.offline.demo_recording import DemoRecording
from deploydesk.offline.eval import load_cases
from deploydesk.schema import ArrowTakenEvent, Citation, DraftContent, StepFinishedEvent

RECORDINGS = SITE_DATA_DIR / "recordings"


@pytest.fixture
def site_copy(tmp_path: Path) -> Path:
    """Copy the files so a check can exercise a stale site without editing the checkout."""

    return shutil.copytree(SITE_DATA_DIR, tmp_path / "site")


@pytest.fixture
def data_copy(tmp_path: Path) -> Path:
    """Copy the inputs so a check can change them without editing the repository's data."""

    return shutil.copytree(DEFAULT_DATA_DIR, tmp_path / "data")


def _read_recording(path: Path) -> DemoRecording:
    return DemoRecording.model_validate_json(path.read_bytes())


def _write_recording(path: Path, recording: DemoRecording) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(recording.model_dump_json(by_alias=True), encoding="utf-8")


def _recording_for_data(tmp_path: Path, data_dir: Path) -> Path:
    """Give the export a recording that matches the copied data's version."""

    source = next(RECORDINGS.glob("*.json"))
    recording = _read_recording(source)
    recording.header.data_version = data_version(data_dir)
    path = tmp_path / "recordings" / source.name
    _write_recording(path, recording)
    return path.parent


def test_demo_data_matches_fresh_export() -> None:
    """Rebuild the site files and require every byte to match the saved copies."""

    assert compare_demo_data(SITE_DATA_DIR) == [], "Run make demo-data to refresh site/data."


def test_compare_demo_data_reports_one_changed_byte(site_copy: Path) -> None:
    """Name the policies file when a single character differs."""

    path = site_copy / "policies.json"
    path.write_bytes(path.read_bytes().replace(b'"title"', b'"Title"', 1))

    assert compare_demo_data(site_copy) == ["policies.json"]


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


def test_export_demo_data_is_identical_across_runs(tmp_path: Path) -> None:
    """Rebuilding into the same folder preserves every byte."""

    export_demo_data(tmp_path)
    first = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    export_demo_data(tmp_path)
    assert {path.name: path.read_bytes() for path in tmp_path.iterdir()} == first
    assert set(first) == {"policies.json", "fixtures.json", "answer-keys.json", "manifest.json"}
    assert all(payload.endswith(b"\n") for payload in first.values())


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


@pytest.mark.parametrize("location", ["ranking", "draft", "draft on arrow", "checked reply", "answer"])
def test_export_demo_data_checks_chunk_ids_everywhere(
    tmp_path: Path, location: str,
) -> None:
    """Each place that names a chunk can stop the export on its own."""

    source = RECORDINGS / "t0_current_refund_over_archived.json"
    recording = _read_recording(source)
    finished = [event for event in recording.events if isinstance(event, StepFinishedEvent)]
    unknown = "missing-policy.md::chunk-0"
    if location == "ranking":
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
    path = tmp_path / "recordings" / source.name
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
    tmp_path: Path, data_copy: Path,
) -> None:
    """An updated recording cannot make a stale summary line match its chunk."""

    chunk = load_corpus_chunks(data_copy / "corpus")[0]
    policy = data_copy / "corpus" / chunk["doc_id"]
    policy.write_bytes(policy.read_bytes().replace(b"# ", b"# Changed ", 1))
    recordings = _recording_for_data(tmp_path, data_copy)
    output = tmp_path / "output"

    with pytest.raises(DemoDataError, match="Could not match the summary lines"):
        export_demo_data(output, data_dir=data_copy, recordings_dir=recordings)

    assert not output.exists()


def test_export_demo_data_refuses_a_corpus_it_cannot_load(tmp_path: Path, data_copy: Path) -> None:
    """A data version alone cannot make an empty corpus usable."""

    shutil.rmtree(data_copy / "corpus")
    recordings = _recording_for_data(tmp_path, data_copy)

    with pytest.raises(DemoDataError, match="Could not load the policy documents or their replacement links"):
        export_demo_data(tmp_path / "output", data_dir=data_copy, recordings_dir=recordings)


def test_export_demo_data_requires_a_heading_for_each_title(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Refuse a policy whose loaded text supplies no title."""

    documents = load_corpus_docs()
    untitled = next(iter(documents))
    documents[untitled] = "This policy has no heading."
    monkeypatch.setattr(demo_data, "load_corpus_docs", lambda _corpus: documents)

    with pytest.raises(DemoDataError, match=f"{untitled} has no heading for its title"):
        export_demo_data(tmp_path)


@pytest.mark.parametrize(
    ("text", "reason"),
    [("bad json", "Could not read fixture nested/invalid.json as JSON"), ("NaN", "Could not write the site data as JSON")],
)
def test_export_demo_data_refuses_fixture_content_that_cannot_be_exported_as_json(
    tmp_path: Path, data_copy: Path, text: str, reason: str,
) -> None:
    """Refuse a malformed fixture before writing the site's files."""

    path = data_copy / "fixtures" / "nested" / "invalid.json"
    path.parent.mkdir()
    path.write_text(text, encoding="utf-8")
    output = tmp_path / "output"

    with pytest.raises(DemoDataError, match=reason):
        export_demo_data(output, data_dir=data_copy, recordings_dir=_recording_for_data(tmp_path, data_copy))

    assert not output.exists()


@pytest.mark.parametrize("empty_text", [False, True])
def test_export_demo_data_refuses_invalid_frozen_questions(tmp_path: Path, empty_text: bool) -> None:
    """Report an invalid answer-key source by file name."""

    questions = tmp_path / "questions.jsonl"
    recorded_ids = {_read_recording(path).question.id for path in RECORDINGS.glob("*.json")}
    case = next(case for case in load_cases() if case.id in recorded_ids)
    raw_case = case.model_dump()
    if empty_text:
        raw_case["question"] = ""
    else:
        del raw_case["question"]
    questions.write_text(json.dumps(raw_case) + "\n", encoding="utf-8")
    output = tmp_path / "output"

    with pytest.raises(DemoDataError, match=r"^Could not read the questions in questions\.jsonl\.$"):
        export_demo_data(output, questions_path=questions)

    assert not output.exists()


def test_export_demo_data_refuses_a_folder_in_place_of_a_file(site_copy: Path) -> None:
    """Check all four destinations before replacing any file."""

    policies = site_copy / "policies.json"
    policies.write_bytes(b"keep this copy")
    (site_copy / "manifest.json").unlink()
    (site_copy / "manifest.json").mkdir()

    with pytest.raises(DemoDataError, match="manifest.json is a folder"):
        export_demo_data(site_copy, recordings_dir=site_copy / "recordings")

    assert policies.read_bytes() == b"keep this copy"


def test_demo_data_policies_match_index_chunks_and_replacements(tmp_path: Path) -> None:
    """Keep titles and replacement links beside the exact policy text and summary lines."""

    export_demo_data(tmp_path)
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


def test_demo_data_fixtures_match_all_source_files(tmp_path: Path) -> None:
    """Keep nested fixture paths and parsed values, excluding .gitkeep."""

    export_demo_data(tmp_path)
    folder = DEFAULT_DATA_DIR / "fixtures"
    expected = {
        path.relative_to(folder).as_posix(): json.loads(path.read_bytes())
        for path in folder.rglob("*") if path.is_file() and path.name != ".gitkeep"
    }
    fixtures = Fixtures.model_validate_json((tmp_path / "fixtures.json").read_bytes())
    assert fixtures.root == expected
    assert list(fixtures.root) == sorted(expected)


def test_demo_data_answer_keys_match_only_recorded_questions(tmp_path: Path) -> None:
    """Copy each recorded question's answer key from the frozen 53 eval questions."""

    export_demo_data(tmp_path)
    recorded = {_read_recording(path).question.id for path in RECORDINGS.glob("*.json")}
    expected = sorted((case for case in load_cases() if case.id in recorded), key=lambda case: case.id)
    keys = AnswerKeys.model_validate_json((tmp_path / "answer-keys.json").read_bytes())
    assert [key.model_dump() for key in keys.root] == [
        case.model_dump(exclude={"category"}) for case in expected
    ]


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
    assert _read_recording(recordings / "000-newest.json") == newest


def test_demo_data_main_prints_counts_and_file_names(
    site_copy: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """Print labelled counts and each written file on a successful export."""

    monkeypatch.setattr(demo_data, "SITE_DATA_DIR", site_copy)
    assert main() == 0
    output = capsys.readouterr()
    assert output.err == ""
    assert output.out.splitlines() == [
        f"Policy documents: {len(load_corpus_docs())}.",
        f"Chunks: {len(load_corpus_chunks())}.",
        f"Recordings checked: {len(list(RECORDINGS.glob('*.json')))}.",
        "Written: site/data/policies.json.",
        "Written: site/data/fixtures.json.",
        "Written: site/data/answer-keys.json.",
        "Written: site/data/manifest.json.",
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


def test_demo_data_does_not_start_the_search_runtime(tmp_path: Path) -> None:
    """Export in a fresh process where importing Chroma or the search model would fail."""

    command = """
import sys
from pathlib import Path

sys.modules["chromadb"] = None
sys.modules["fastembed"] = None
from deploydesk.offline.demo_data import export_demo_data

export_demo_data(Path(sys.argv[1]))
"""
    result = subprocess.run(
        [sys.executable, "-c", command, str(tmp_path)],
        cwd=PROJECT_ROOT, capture_output=True, text=True, check=False,
    )

    assert result.returncode == 0, result.stderr
    assert (tmp_path / "manifest.json").is_file()
