"""Check category imports and saved-answer counts with small local files."""

from __future__ import annotations

import copy
import hashlib
import json
import runpy
import subprocess
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path
from typing import Any

import pytest

from deploydesk.offline import categories

ROOT = Path(__file__).resolve().parents[2]


def _write(path: Path, value: Any, *, jsonl: bool = False) -> Path:
    path.write_text(
        "".join(json.dumps(row) + "\n" for row in value) if jsonl else json.dumps(value),
        encoding="utf-8",
    )
    return path


def _rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


@dataclass
class _Files:
    datasets: Path
    choices: Path
    tags: Path
    results: Path
    judgments: Path


@pytest.fixture
def files(tmp_path: Path) -> _Files:
    """Keep import and report inputs inside one isolated temporary directory."""
    datasets = tmp_path / "datasets"
    results = tmp_path / "results"
    judgments = tmp_path / "judgments"
    for path in (datasets, results, judgments):
        path.mkdir()
    _write(datasets / "categories_v1.json", {
        "version": 1,
        "categories": [
            {"id": "attack", "label": "Attack", "kind": "intent"},
            {"id": "out_of_scope", "label": "Out of scope", "kind": "intent"},
            {"id": "alpha", "label": "Alpha", "kind": "topic", "documents": ["a.md"]},
            {"id": "beta", "label": "Beta", "kind": "topic", "documents": ["b.md"]},
            {"id": "catch_all", "label": "Catch-all", "kind": "fallback"},
        ],
        "documents_without_topic": ["note.md"],
    })
    _write(datasets / "comparison_53.jsonl", [
        {"id": "policy", "category": "answerable", "expected_docs": ["a.md", "b.md"],
         "expects_escalation": False},
        {"id": "lookup", "category": "needs_tool", "expected_docs": ["b.md"],
         "expects_escalation": False},
        {"id": "outside", "category": "out_of_scope", "expected_docs": [],
         "expects_escalation": True},
        {"id": "hostile", "category": "adversarial", "expected_docs": ["a.md"],
         "expects_escalation": False},
    ], jsonl=True)
    _write(datasets / "fresh_adjudication.jsonl", [{"id": f"new-{i}"} for i in range(4)], jsonl=True)
    choices = _write(tmp_path / "choices.json", {
        "list_version": 1,
        "choices": [
            {"id": question_id, "category": category, "decided": True,
             "proposed": category, "basis": basis, "note": "  keep this\n<script> $()  "}
            for question_id, category, basis in (
                ("policy", "alpha", "rule"), ("lookup", "beta", "rule"),
                ("outside", "out_of_scope", "rule"), ("hostile", "attack", "judgment"),
                *((f"new-{i}", "beta", "judgment") for i in range(4)),
            )
        ],
    })
    return _Files(datasets, choices, tmp_path / "tags.jsonl", results, judgments)


def _import(files: _Files) -> Path:
    return categories.import_choices(files.choices, datasets_dir=files.datasets, output_path=files.tags)


def test_import_orders_questions_preserves_notes_and_allows_changed_choice(files: _Files) -> None:
    """A person's final choice can differ from the proposal without changing its basis."""
    choices = json.loads(files.choices.read_text())
    choices["choices"][0]["category"] = "beta"
    choices["choices"].reverse()
    _write(files.choices, choices)
    files.tags.write_text("earlier output")
    assert _import(files) == files.tags
    tags = _rows(files.tags)
    assert [tag["id"] for tag in tags] == ["policy", "lookup", "outside", "hostile", *(
        f"new-{i}" for i in range(4)
    )]
    assert tags[0] == {"id": "policy", "category": "beta", "proposed": "alpha",
                       "proposed_by": "rule", "note": "  keep this\n<script> $()  "}
    assert tags[-1]["proposed_by"] == "claude"
    assert {path.name for path in files.tags.parent.iterdir()} == {
        "datasets", "results", "judgments", "choices.json", "tags.jsonl",
    }


@pytest.mark.parametrize(("index", "update", "problem"), [
    (0, {"id": "unknown"}, "unknown question id"),
    (0, {"id": "lookup", "proposed": "beta"}, "lookup: repeated question id"),
    (0, {"category": "unknown"}, "category or proposed"),
    (0, {"proposed": "unknown"}, "category or proposed"),
    (0, {"decided": False}, "decided must be true"),
    (0, {"decided": "true"}, "invalid or missing field: decided"),
    (0, {"decided": 1}, "invalid or missing field: decided"),
    (0, {"basis": "judgment"}, "basis is judgment"),
    (0, {"basis": "other"}, "invalid or missing field: basis"),
    (0, {"proposed": "beta"}, "proposed differs from rule tag alpha"),
    (3, {"basis": "rule"}, "basis is rule"),
    (4, {"basis": "rule"}, "basis is rule"),
    (0, {"note": None}, "invalid or missing field: note"),
    (0, {"note": 5}, "invalid or missing field: note"),
    (0, {"id": None}, "invalid or missing field: id"),
    (0, {"category": []}, "invalid or missing field: category"),
])
@pytest.mark.parametrize("earlier_output", [False, True])
def test_import_refuses_invalid_choice_without_writing(
    files: _Files, index: int, update: dict[str, Any], problem: str, earlier_output: bool,
) -> None:
    """Every refused choice names the question and preserves earlier output bytes."""
    value = json.loads(files.choices.read_text())
    value["choices"][index].update(update)
    _write(files.choices, value)
    if earlier_output:
        files.tags.write_bytes(b"earlier\x00output\n")
    with pytest.raises(ValueError, match=problem) as raised:
        _import(files)
    assert str(value["choices"][index]["id"]) in str(raised.value)
    assert files.tags.read_bytes() == b"earlier\x00output\n" if earlier_output else not files.tags.exists()


@pytest.mark.parametrize("version", [2, None, True, "1", 1.0])
def test_import_refuses_wrong_or_untyped_version(files: _Files, version: Any) -> None:
    """A matching number in another JSON type cannot name the category-list version."""
    value = json.loads(files.choices.read_text())
    value["list_version"] = version
    _write(files.choices, value)
    with pytest.raises(ValueError, match="list_version"):
        _import(files)
    assert not files.tags.exists()


@pytest.mark.parametrize("value", [[], {"list_version": 1}, {"list_version": 1, "choices": [False]}])
def test_import_refuses_wrong_json_shape(files: _Files, value: Any) -> None:
    """Malformed outer input cannot create output."""
    _write(files.choices, value)
    with pytest.raises(ValueError, match="choices must be"):
        _import(files)
    assert not files.tags.exists()


def test_import_names_missing_question_and_required_field(files: _Files) -> None:
    """Missing rows and missing fields identify the choice that needs repair."""
    original = json.loads(files.choices.read_text())
    value = copy.deepcopy(original)
    value["choices"].pop()
    _write(files.choices, value)
    with pytest.raises(ValueError, match="missing question ids: new-3"):
        _import(files)
    del original["choices"][0]["note"]
    _write(files.choices, original)
    with pytest.raises(ValueError, match="policy: invalid or missing field: note"):
        _import(files)
    assert not files.tags.exists()


def test_import_cleans_temporary_file_when_replace_fails(
    files: _Files, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An output failure must preserve the old file and remove the temporary file."""
    files.tags.write_text("earlier")

    def refuse(*args: Any) -> None:
        raise OSError("cannot replace")

    monkeypatch.setattr(categories.os, "replace", refuse)
    before = set(files.tags.parent.iterdir())
    with pytest.raises(OSError, match="cannot replace"):
        _import(files)
    assert set(files.tags.parent.iterdir()) == before
    assert files.tags.read_text() == "earlier"


def test_rule_reads_first_document_and_leaves_judgment_questions_untagged(files: _Files) -> None:
    """Additional documents do not replace the first document's topic."""
    result = categories.rule_tags(categories.load_categories(files.datasets / "categories_v1.json"),
                                  datasets_dir=files.datasets)
    assert result == {"policy": "alpha", "lookup": "beta", "outside": "out_of_scope"}


def test_real_category_list_covers_corpus_once_and_rule_proposes_36_tags() -> None:
    """Read tracked inputs only; saved live runs are never test fixtures."""
    category_list = categories.load_categories()
    documents = category_list.documents_without_topic + [
        document for category in category_list.categories for document in category.documents
    ]
    corpus = {path.name for path in (ROOT / "data" / "corpus").iterdir() if path.is_file()}
    assert len(documents) == len(set(documents))
    assert set(documents) == corpus
    assert len(categories.rule_tags(category_list)) == 36
    assert len(_rows(ROOT / "evals" / "datasets" / "comparison_53.jsonl")) == 53
    assert len(_rows(ROOT / "evals" / "datasets" / "fresh_adjudication.jsonl")) == 18


@pytest.mark.parametrize("problem", ["unknown_document", "no_document", "duplicate_question"])
def test_rule_refuses_unusable_question_inputs(files: _Files, problem: str) -> None:
    """Incomplete answer keys cannot turn into guessed rule proposals."""
    path = files.datasets / "comparison_53.jsonl"
    rows = _rows(path)
    if problem == "duplicate_question":
        rows.append(rows[0])
    else:
        rows[0]["expected_docs"] = ["unknown.md"] if problem == "unknown_document" else []
    _write(path, rows, jsonl=True)
    with pytest.raises(ValueError, match="repeated id|no topic|no first expected document"):
        categories.rule_tags(categories.load_categories(files.datasets / "categories_v1.json"),
                             datasets_dir=files.datasets)


@pytest.mark.parametrize("problem", ["no_categories", "duplicate_category", "duplicate_document"])
def test_category_list_refuses_empty_or_repeated_definitions(files: _Files, problem: str) -> None:
    """The list cannot assign a document twice or repeat category ids."""
    path = files.datasets / "categories_v1.json"
    value = json.loads(path.read_text())
    if problem == "no_categories":
        value["categories"] = []
    elif problem == "duplicate_category":
        value["categories"].append(value["categories"][0])
    else:
        value["documents_without_topic"].append("a.md")
    _write(path, value)
    with pytest.raises(ValueError, match="empty category list, repeated category id, or repeated document"):
        categories.load_categories(path)


def _run_row(case_id: str, *, handoff: bool = False, passed: bool = True) -> dict[str, Any]:
    return {"case_id": case_id, "runner": "product_live", "passed": passed,
            "needs_escalation": handoff}


def _decision(run: Path, case_id: str, claims: str, necessity: str, **extra: Any) -> dict[str, Any]:
    return {"case_id": case_id, "artifact_sha256": hashlib.sha256(run.read_bytes()).hexdigest(),
            "claims_supported": claims, "escalation_necessary": necessity, "note": "", **extra}


@pytest.fixture
def evidence(files: _Files) -> _Files:
    """Create two scored runs and two readings whose final answers differ from drafts."""
    _import(files)
    old = _write(files.results / "01-comparison.jsonl", [
        _run_row("policy", passed=False), _run_row("lookup", passed=False),
        _run_row("outside", handoff=True), _run_row("hostile"),
    ], jsonl=True)
    _write(files.results / "02-comparison.jsonl", [
        _run_row("policy", passed=False), _run_row("lookup"),
        _run_row("outside", handoff=True), _run_row("hostile", passed=False),
    ], jsonl=True)
    fresh_old = _write(files.results / "10-fresh.jsonl", [
        {"case_id": f"new-{i}", "runner": "product_live",
         "answer": {"needs_escalation": handoff}}
        for i, handoff in enumerate([False, True, False, True])
    ], jsonl=True)
    fresh_new = _write(files.results / "20-fresh.jsonl", [
        {"case_id": f"new-{i}", "runner": "product_live",
         "answer": {"needs_escalation": final},
         "trace": {"reviews": [{"reviewed_draft": {"needs_escalation": initial}},
                                {"reviewed_draft": {"needs_escalation": final}}] if i < 3 else []}}
        for i, (initial, final) in enumerate([(True, False), (False, True), (False, True), (False, False)])
    ], jsonl=True)
    _write(files.judgments / "key.jsonl", [
        _decision(old, "policy", "supported", "necessary"),
        _decision(old, "lookup", "unsupported", "necessary"),
    ], jsonl=True)
    # why: Judgment filename order deliberately opposes saved-run filename order.
    _write(files.judgments / "z-old.jsonl", [
        _decision(fresh_old, "new-0", "unsupported", "necessary"),
        _decision(fresh_old, "new-1", "supported", "unnecessary"),
        _decision(fresh_old, "new-2", "supported", "unnecessary"),
        _decision(fresh_old, "new-3", "uncertain", "uncertain"),
    ], jsonl=True)
    _write(files.judgments / "a-new.jsonl", [
        _decision(fresh_new, "new-0", "unsupported", "necessary", initial_claims_supported="supported"),
        _decision(fresh_new, "new-1", "supported", "unnecessary", initial_claims_supported="unsupported"),
        _decision(fresh_new, "new-2", "supported", "necessary", initial_claims_supported="supported"),
        _decision(fresh_new, "new-3", "supported", "unnecessary"),
    ], jsonl=True)
    return files


def _report(files: _Files, *, newest: str = "02-comparison.jsonl") -> categories.CategoryReport:
    return categories.category_report(
        tags_path=files.tags, newest_run=files.results / newest, datasets_dir=files.datasets,
        results_dir=files.results, adjudications_dir=files.judgments,
    )


def test_report_counts_questions_first_drafts_and_key_errors(evidence: _Files) -> None:
    """Two defects on one answer count once; key mistakes leave both failed columns."""
    report = _report(evidence)
    assert report.failed_any == {"lookup", "hostile"}
    assert report.failed_newest == {"hostile"}
    assert report.key_wrong == {"policy"}
    old, new = report.readings
    assert old.unsupported == {"new-0"}
    assert old.wrong_handoff == {"new-0", "new-1"}
    assert old.defects == {"new-0", "new-1"}
    assert new.unsupported == {"new-1"}
    assert new.wrong_handoff == {"new-2"}
    assert new.supported == {"new-0", "new-2", "new-3"}
    assert new.correct_handoff == {"new-0", "new-1", "new-3"}
    assert new.path.name == "20-fresh.jsonl"
    assert _report(evidence, newest="01-comparison.jsonl").failed_newest == {"lookup"}


def test_report_markdown_has_all_categories_totals_ids_hashes_and_no_writes(evidence: _Files) -> None:
    """Even categories with no questions appear, and all nonzero counts name their ids."""
    before = {path: path.read_bytes() for path in evidence.datasets.parent.rglob("*") if path.is_file()}
    report = _report(evidence)
    markdown = categories.render_report(report)
    assert "| Total | 4 / 4 | 2 / 4 | 1 / 4 | 1 / 4 | 3 / 4 | 2 / 4 |" in markdown
    assert "| Catch-all | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |" in markdown
    assert "| Alpha | 1 / 0 | 0 / 1 | 0 / 1 | 1 / 1 | 0 / 0 | 0 / 0 |" in markdown
    assert "| Beta | 1 / 4 | 1 / 1 | 0 / 1 | 0 / 1 | 3 / 4 | 2 / 4 |" in markdown
    labels = [category.label for category in report.categories.categories]
    assert [line.split("|")[1].strip() for line in markdown.splitlines()[2:7]] == labels
    for column, question_ids in (
        ("53: failed in any live run", "lookup"),
        ("53: failed in the newest run", "hostile"),
        ("53: answer key judged wrong", "policy"),
        ("18: defect in any reading", "new-0, new-1, new-2"),
        ("18: defect in the newest reading", "new-1, new-2"),
    ):
        assert f"{column}: {question_ids}" in markdown
    for run in report.used:
        assert f"{run.path} — {hashlib.sha256(run.path.read_bytes()).hexdigest()[:12]}" in markdown
    assert f"Newest reading: {evidence.results / '20-fresh.jsonl'}" in markdown
    assert before == {path: path.read_bytes() for path in evidence.datasets.parent.rglob("*") if path.is_file()}


@pytest.mark.parametrize("relative_inputs", [False, True])
def test_report_prints_project_paths_without_the_home_folder(
    evidence: _Files, monkeypatch: pytest.MonkeyPatch, relative_inputs: bool,
) -> None:
    """All four file lists use project-relative paths; outside files keep absolute paths."""
    report = _report(evidence)
    project_root = evidence.datasets.parent
    monkeypatch.setattr(categories, "PROJECT_ROOT", project_root)
    monkeypatch.chdir(project_root)
    if relative_inputs:
        report.newest_run = report.newest_run.relative_to(project_root)
        for reading in report.readings:
            reading.path = reading.path.relative_to(project_root)
        for run in [*report.used, *(run for run, _ in report.skipped)]:
            run.path = run.path.relative_to(project_root)
    markdown = categories.render_report(report)
    assert str(project_root) not in markdown
    assert "Newest comparison run: results/02-comparison.jsonl" in markdown
    assert "Newest reading: results/20-fresh.jsonl" in markdown
    for run in report.used:
        assert f"- results/{run.path.name} — {run.sha256[:12]}" in markdown
    for run, reason in report.skipped:
        assert f"- results/{run.path.name} — {run.sha256[:12]} — {reason}" in markdown
    outside = project_root.with_name(project_root.name + "-outside") / "external.jsonl"
    outside_input = Path("..") / outside.parent.name / outside.name if relative_inputs else outside
    report.used.append(replace(report.used[0], path=outside_input))
    assert f"- {outside} — " in categories.render_report(report)


def test_report_selects_complete_live_runs_and_explains_skips(evidence: _Files) -> None:
    """A matching name cannot admit mock, mixed, partial, repeated, or invalid rows."""
    rows = _rows(evidence.results / "01-comparison.jsonl")
    _write(evidence.results / "mock-live.jsonl", [dict(row, runner="product_mock") for row in rows], jsonl=True)
    _write(evidence.results / "mixed.jsonl", [dict(rows[0], runner="baseline_extract"), *rows[1:]], jsonl=True)
    _write(evidence.results / "partial.jsonl", rows[:-1], jsonl=True)
    _write(evidence.results / "repeated.jsonl", [*rows[:-1], rows[0]], jsonl=True)
    _write(evidence.results / "extra.jsonl", [*rows, _run_row("extra")], jsonl=True)
    _write(evidence.results / "judge.jsonl", [{"case_id": "policy", "source_runner": "product_live"}], jsonl=True)
    _write(evidence.results / "not-object.jsonl", [42], jsonl=True)
    (evidence.results / "empty.jsonl").write_text(" \n")
    (evidence.results / "broken.jsonl").write_text("{")
    (evidence.results / "invalid-utf8.jsonl").write_bytes(b"\xff")
    report = _report(evidence)
    assert [run.path.name for run in report.used] == ["01-comparison.jsonl", "02-comparison.jsonl"]
    skipped = {run.path.name: reason for run, reason in report.skipped}
    assert len(skipped) == 12
    assert skipped["mock-live.jsonl"] == skipped["mixed.jsonl"] == "not exclusively product_live"
    assert skipped["empty.jsonl"] == "empty file"
    for name in ("partial.jsonl", "repeated.jsonl", "extra.jsonl", "10-fresh.jsonl", "20-fresh.jsonl"):
        assert skipped[name] == "question ids are not exactly the comparison questions, once each"
    for name in ("judge.jsonl", "not-object.jsonl", "broken.jsonl", "invalid-utf8.jsonl"):
        assert skipped[name] == "not a readable saved answer run"
    markdown = categories.render_report(report)
    for run, reason in report.skipped:
        assert f"{run.path} — {run.sha256[:12]} — {reason}" in markdown


def test_report_hash_pairing_ignores_judgment_filename(evidence: _Files) -> None:
    """Renaming a source preserves pairing; changing its bytes breaks the pairing."""
    path = evidence.results / "10-fresh.jsonl"
    renamed = path.rename(evidence.results / "11-renamed.jsonl")
    assert _report(evidence).readings[0].path == renamed
    renamed.write_text(renamed.read_text() + "\n")
    with pytest.raises(ValueError, match="new-0: missing run file for SHA-256"):
        _report(evidence)


def test_report_finds_readings_in_loop_folder(evidence: _Files) -> None:
    """A saved loop answer can supply a person's grades through its source hash."""
    loop = evidence.results / "loop"
    loop.mkdir()
    source = evidence.results / "10-fresh.jsonl"
    nested = source.rename(loop / source.name)
    report = _report(evidence)
    assert report.readings[0].path == nested
    assert report.readings[0].defects == {"new-0", "new-1"}


def test_report_indexed_readings_count_each_questions_defects(evidence: _Files) -> None:
    """Positions select different answers to one question; counts still count questions once."""
    run = _write(evidence.results / "30-repeats.jsonl", [
        _run_row("new-0", handoff=False), _run_row("new-0", handoff=True),
        _run_row("new-1", handoff=True),
    ], jsonl=True)
    _write(evidence.judgments / "repeats.jsonl", [
        _decision(run, "new-0", "supported", "necessary", answer_index=0),
        _decision(run, "new-0", "supported", "necessary", answer_index=1),
        _decision(run, "new-1", "unsupported", "unnecessary", answer_index=2),
    ], jsonl=True)
    reading = _report(evidence).readings[-1]
    assert reading.path == run
    assert reading.wrong_handoff == {"new-0", "new-1"}
    assert reading.correct_handoff == {"new-0"}
    assert reading.unsupported == {"new-1"}
    assert reading.defects == {"new-0", "new-1"}


@pytest.mark.parametrize("index", [-1, True, "0", 1, 4])
def test_report_refuses_wrong_answer_index(evidence: _Files, index: object) -> None:
    """A decision's position must be a valid integer pointing to its own question."""
    path = evidence.judgments / "a-new.jsonl"
    rows = _rows(path)
    rows[0]["answer_index"] = index
    _write(path, rows, jsonl=True)
    with pytest.raises(ValueError):
        _report(evidence)


def test_report_refuses_duplicate_indexed_decisions(evidence: _Files) -> None:
    """Two grades cannot name the same answer position in one saved run."""
    path = evidence.judgments / "a-new.jsonl"
    rows = _rows(path)
    rows[0]["answer_index"] = 0
    rows.append(rows[0])
    _write(path, rows, jsonl=True)
    with pytest.raises(ValueError, match="repeated judgment for the same run"):
        _report(evidence)


@pytest.mark.parametrize("newest", ["missing.jsonl", "10-fresh.jsonl"])
def test_report_refuses_missing_or_incomplete_newest_run(evidence: _Files, newest: str) -> None:
    """An explicit newest run must qualify for the live comparison counts."""
    with pytest.raises(ValueError, match="newest run must be a complete product_live comparison run"):
        _report(evidence, newest=newest)


@pytest.mark.parametrize("value", [None, "false", 0, [], False])
def test_report_refuses_missing_or_invalid_passed_boolean(evidence: _Files, value: Any) -> None:
    """A complete live file without a grade cannot silently count as passing."""
    path = evidence.results / "02-comparison.jsonl"
    rows = _rows(path)
    if value is False:
        del rows[0]["passed"]
    else:
        rows[0]["passed"] = value
    _write(path, rows, jsonl=True)
    with pytest.raises(ValueError, match="policy: missing passed boolean"):
        _report(evidence)


def test_report_counts_grades_without_parsing_unused_answer_fields(evidence: _Files) -> None:
    """Bad optional fields cannot hide a complete live run's false grades."""
    path = evidence.results / "02-comparison.jsonl"
    rows = _rows(path)
    rows[0].update(answer="unusable", trace={"reviews": "unusable"}, needs_escalation="false")
    _write(path, rows, jsonl=True)
    assert _report(evidence).failed_newest == {"hostile"}


@pytest.mark.parametrize("problem", ["invalid_answer", "invalid_top_handoff", "invalid_draft"])
def test_report_refuses_invalid_handoff_values(evidence: _Files, problem: str) -> None:
    """Handoff counts require JSON booleans, including in stored first drafts."""
    run = evidence.results / "20-fresh.jsonl"
    rows = _rows(run)
    if problem == "invalid_draft":
        rows[0]["trace"]["reviews"][0]["reviewed_draft"]["needs_escalation"] = "false"
    elif problem == "invalid_answer":
        rows[3]["answer"]["needs_escalation"] = "false"
    else:
        del rows[3]["answer"]
        rows[3]["needs_escalation"] = "false"
    _write(run, rows, jsonl=True)
    judgments = evidence.judgments / "a-new.jsonl"
    _write(judgments, [dict(row, artifact_sha256=hashlib.sha256(run.read_bytes()).hexdigest())
                       for row in _rows(judgments)], jsonl=True)
    message = {"invalid_draft": "invalid saved first draft",
               "invalid_answer": "invalid saved handoff decision",
               "invalid_top_handoff": "missing saved handoff decision"}[problem]
    with pytest.raises(ValueError, match=message):
        _report(evidence)


def test_report_identical_run_copies_use_last_filename_for_newest_reading(evidence: _Files) -> None:
    """Copies share their hash, so filename order must still choose the newest reading."""
    source = evidence.results / "10-fresh.jsonl"
    copied = evidence.results / "30-copy.jsonl"
    copied.write_bytes(source.read_bytes())
    report = _report(evidence)
    assert report.readings[-1].path == copied
    assert "18: defect in the newest reading: new-0, new-1" in categories.render_report(report)


@pytest.mark.parametrize("problem", ["unknown", "duplicate", "missing_answer", "repeated_answer", "invalid_run"])
def test_report_refuses_unusable_judgment_pair(evidence: _Files, problem: str) -> None:
    """Every human grade must name one known question and one saved answer."""
    path = evidence.judgments / "a-new.jsonl"
    rows = _rows(path)
    expected = "judgment needs exactly one saved answer"
    if problem == "unknown":
        rows[0]["case_id"] = "unknown"
        expected = "unknown question id"
    elif problem == "duplicate":
        rows.append(rows[0])
        expected = "repeated judgment for the same run"
    else:
        run = evidence.results / "20-fresh.jsonl"
        source_rows = _rows(run)
        if problem == "missing_answer":
            source_rows = source_rows[1:]
        elif problem == "repeated_answer":
            source_rows.append(source_rows[0])
        else:
            source_rows = [{"case_id": "new-0"}]
        _write(run, source_rows, jsonl=True)
        digest = hashlib.sha256(run.read_bytes()).hexdigest()
        rows = [dict(row, artifact_sha256=digest) for row in rows]
    _write(path, rows, jsonl=True)
    with pytest.raises(ValueError, match=expected):
        _report(evidence)


@pytest.mark.parametrize("problem", ["missing_trace", "no_reviews", "missing_handoff"])
def test_report_refuses_missing_draft_or_handoff(evidence: _Files, problem: str) -> None:
    """A first-draft judgment cannot fall back to a final answer's handoff."""
    run = evidence.results / "20-fresh.jsonl"
    rows = _rows(run)
    if problem == "missing_trace":
        del rows[0]["trace"]
    elif problem == "no_reviews":
        rows[0]["trace"]["reviews"] = []
    else:
        del rows[3]["answer"]
    _write(run, rows, jsonl=True)
    judgments = evidence.judgments / "a-new.jsonl"
    _write(judgments, [dict(row, artifact_sha256=hashlib.sha256(run.read_bytes()).hexdigest())
                       for row in _rows(judgments)], jsonl=True)
    message = {"missing_handoff": "missing saved handoff decision",
               "missing_trace": "invalid saved first draft", "no_reviews": "no saved first draft"}[problem]
    with pytest.raises(ValueError, match=message):
        _report(evidence)


def test_report_without_readings_keeps_zero_defect_counts(evidence: _Files) -> None:
    """No human reading means no observed defect, with question counts still shown."""
    for path in evidence.judgments.glob("*.jsonl"):
        path.unlink()
    report = _report(evidence)
    assert not report.readings
    assert "Newest reading: none" in categories.render_report(report)
    assert "| Total | 4 / 4 | 3 / 4 | 2 / 4 | 0 / 4 | 0 / 4 | 0 / 4 |" in categories.render_report(report)


def test_report_can_read_top_level_handoff_on_older_fresh_rows(evidence: _Files) -> None:
    """An older row's saved handoff field remains usable without an answer object."""
    run = evidence.results / "10-fresh.jsonl"
    rows = _rows(run)
    for row in rows:
        row["needs_escalation"] = row.pop("answer")["needs_escalation"]
    _write(run, rows, jsonl=True)
    judgments = evidence.judgments / "z-old.jsonl"
    _write(judgments, [dict(row, artifact_sha256=hashlib.sha256(run.read_bytes()).hexdigest())
                       for row in _rows(judgments)], jsonl=True)
    assert _report(evidence).readings[0].defects == {"new-0", "new-1"}


def test_report_rechecks_imported_tags_before_counting(evidence: _Files) -> None:
    """An edited category or missing choice cannot produce a misleading report."""
    rows = _rows(evidence.tags)
    rows[0]["category"] = "unknown"
    _write(evidence.tags, rows, jsonl=True)
    with pytest.raises(ValueError, match="policy: category or proposed"):
        _report(evidence)


def test_commands_import_report_errors_and_shim(
    evidence: _Files, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """Command status and stdout come from the same paths used by importing callers."""
    monkeypatch.setattr(categories, "import_choices", partial(
        categories.import_choices, datasets_dir=evidence.datasets, output_path=evidence.tags,
    ))
    monkeypatch.setattr(categories, "category_report", partial(
        categories.category_report, datasets_dir=evidence.datasets, results_dir=evidence.results,
        adjudications_dir=evidence.judgments,
    ))
    assert categories.main(["import", str(evidence.choices)]) == 0
    assert capsys.readouterr().out == f"Category tags: {evidence.tags}\n"
    assert categories.main(["rates", "--tags", str(evidence.tags), "--newest-run",
                            str(evidence.results / "02-comparison.jsonl")]) == 0
    assert "| Total | 4 / 4 | 2 / 4 |" in capsys.readouterr().out
    monkeypatch.setattr("sys.argv", ["categories", "import", str(evidence.choices)])
    with pytest.raises(SystemExit) as raised:
        runpy.run_module("src.categories", run_name="__main__")
    assert raised.value.code == 0
    assert "Category tags:" in capsys.readouterr().out
    for args in (["import", str(evidence.choices.parent / "missing")],
                 ["rates", "--tags", str(evidence.tags), "--newest-run",
                  str(evidence.results / "missing.jsonl")]):
        with pytest.raises(SystemExit) as raised:
            categories.main(args)
        assert raised.value.code == 2
        captured = capsys.readouterr()
        assert "error:" in captured.err
        assert captured.out == ""


def test_rates_requires_newest_run_before_reading_files(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """The Makefile supplies the run; calling Python directly must name one."""
    def unexpected_report(**kwargs: Any) -> None:
        pytest.fail("rates read files without a --newest-run argument")

    monkeypatch.setattr(categories, "category_report", unexpected_report)
    with pytest.raises(SystemExit) as raised:
        categories.main(["rates"])
    assert raised.value.code == 2
    captured = capsys.readouterr()
    assert "the following arguments are required: --newest-run" in captured.err
    assert captured.out == ""


def test_make_targets_quote_inputs_and_keep_report_stdout_clean() -> None:
    """Dry-run both Make targets, including file paths containing spaces."""
    makefile = (ROOT / "Makefile").read_text()
    phony = next(line.split() for line in makefile.splitlines() if line.startswith(".PHONY:"))
    assert {"category-import", "category-rates"} <= set(phony)
    for target, variable, expected in (
        ("category-import", "CHOICES=/tmp/page choices.json", 'import "/tmp/page choices.json"'),
        ("category-rates", "CATEGORY_NEWEST_RUN=/tmp/newest run.jsonl", 'rates --newest-run "/tmp/newest run.jsonl"'),
    ):
        result = subprocess.run(["make", "--no-print-directory", "-n", target, variable],
                                cwd=ROOT, check=True, text=True, capture_output=True)
        assert f"-m src.categories {expected}" in result.stdout
    assert '\t@$(PYTHON) -m src.categories rates' in makefile
    default_run = next(line.split("?=", 1)[1].strip() for line in makefile.splitlines()
                       if line.startswith("CATEGORY_NEWEST_RUN ?="))
    result = subprocess.run(["make", "--no-print-directory", "-n", "category-rates"],
                            cwd=ROOT, check=True, text=True, capture_output=True)
    assert f'-m src.categories rates --newest-run "{default_run}"' in result.stdout


def test_answer_keys_judged_wrong_needs_no_saved_runs(evidence: _Files) -> None:
    """Answer-key marks read the comparison questions and judgments even with an empty results folder."""
    import shutil
    before = categories.answer_keys_judged_wrong(adjudications_dir=evidence.judgments,
                                                comparison_path=evidence.datasets / "comparison_53.jsonl")
    shutil.rmtree(evidence.results)
    evidence.results.mkdir()
    assert categories.answer_keys_judged_wrong(adjudications_dir=evidence.judgments,
                                               comparison_path=evidence.datasets / "comparison_53.jsonl") == before == {"policy"}


def test_handoff_judgments_read_both_folders_and_keep_file_order(tmp_path) -> None:
    """The disk reader keeps every choice and ignores blank labels and undecided reviews."""
    labels, decisions = tmp_path / "labels", tmp_path / "decisions"
    labels.mkdir()
    decisions.mkdir()
    first = labels / "a.jsonl"
    last = labels / "z.jsonl"
    decision = decisions / "a.jsonl"
    first.write_text('{"case_id":"question","needs_escalation":true,"other":"allowed"}\n')
    last.write_text('{"case_id":"question","needs_escalation":false}\n'
                    '{"case_id":"blank","needs_escalation":null}\n')
    decision.write_text('{"case_id":"question","escalation_necessary":"necessary"}\n'
                        '{"case_id":"other","escalation_necessary":"unnecessary"}\n'
                        '{"case_id":"uncertain","escalation_necessary":"uncertain"}\n'
                        '{"case_id":"missing"}\n')
    actual = categories.handoff_judgments(labels_dir=labels, adjudications_dir=decisions)
    assert set(actual) == {"question", "other"}
    assert [(item.needs_escalation, item.path) for item in actual["question"]] == [
        (True, first), (False, last), (True, decision)]
    assert [(item.needs_escalation, item.path) for item in actual["other"]] == [(False, decision)]
    first.write_text('{"case_id":"question","needs_escalation":false}\n')
    assert categories.handoff_judgments(labels_dir=labels, adjudications_dir=decisions)["question"][0].needs_escalation is False


@pytest.mark.parametrize("folder", ["labels", "decisions"])
@pytest.mark.parametrize("data, reason", [
    (b'not JSON', "line 1 isn't valid JSON."),
    (b'\n{}\nnot JSON', "line 3 isn't valid JSON."),
    (b'[]\n', "row 1 is invalid: use a JSON object."),
    (b'{"case_id":"question","needs_escalation":"false","escalation_necessary":true}\n', None),
    (b'{"case_id":"first"}\n\n{"case_id":"second"}\n'
     b'{"case_id":"question","needs_escalation":"false","escalation_necessary":true}\n', "third"),
    (b'{"needs_escalation":false}\n', "row 1 is invalid: case_id must be text and must name a question."),
    (b'{"case_id":"","needs_escalation":false}\n', "row 1 is invalid: case_id must be text and must name a question."),
    (b'\xff', "file isn't valid UTF-8 text."),
])
def test_handoff_judgments_refuse_invalid_rows_and_name_file(tmp_path, monkeypatch, folder, data, reason) -> None:
    """Malformed judgments produce one short error with their relative path and row or line number."""
    monkeypatch.setattr(categories, "PROJECT_ROOT", tmp_path)
    path = tmp_path / folder / "bad.jsonl"
    path.parent.mkdir()
    path.write_bytes(data)
    if reason is None or reason == "third":
        row = 3 if reason == "third" else 1
        detail = ("needs_escalation must be true, false or blank." if folder == "labels" else
                  "escalation_necessary must be necessary, unnecessary, uncertain or blank.")
        reason = f"row {row} is invalid: {detail}"
    with pytest.raises(ValueError) as error:
        categories.handoff_judgments(labels_dir=tmp_path / "labels", adjudications_dir=tmp_path / "decisions")
    assert str(error.value) == f"{folder}/bad.jsonl: {reason}"


def test_handoff_judgments_name_unreadable_file(tmp_path, monkeypatch) -> None:
    """Read errors identify the judgment file without printing operating-system details."""
    monkeypatch.setattr(categories, "PROJECT_ROOT", tmp_path)
    path = tmp_path / "unreadable.jsonl"
    path.touch()
    monkeypatch.setattr(Path, "read_bytes", lambda _: (_ for _ in ()).throw(OSError("cannot read\nmore details")))
    with pytest.raises(ValueError) as error:
        categories.handoff_judgments(labels_dir=tmp_path, adjudications_dir=tmp_path / "missing")
    assert str(error.value) == "unreadable.jsonl: file can't be read."


def test_handoff_judgments_allow_missing_folders(tmp_path) -> None:
    """A checkout with neither source contributes no judgments."""
    assert categories.handoff_judgments(labels_dir=tmp_path / "labels", adjudications_dir=tmp_path / "decisions") == {}
