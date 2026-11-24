"""Guard source files against facts copied from repository data."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from deploydesk.ingest import load_corpus_chunks

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CORPUS_DIR = PROJECT_ROOT / "data" / "corpus"
DATASETS_DIR = PROJECT_ROOT / "evals" / "datasets"
CASES = DATASETS_DIR / "golden_53.jsonl"
PAGE_QUESTIONS = PROJECT_ROOT / "dev" / "demo-site" / "page-only-questions.jsonl"
FIXTURES_DIR = PROJECT_ROOT / "data" / "fixtures"
SOURCE_DIR = PROJECT_ROOT / "src"
MIN_DATA_LITERAL_LENGTH = 4


def _ids_from_json(value: object) -> set[str]:
    """Return every string value stored under a field ending in ``_id``."""

    if isinstance(value, list):
        return set().union(*(_ids_from_json(item) for item in value))
    if not isinstance(value, dict):
        return set()

    ids = {
        field_value
        for field_name, field_value in value.items()
        if isinstance(field_name, str)
        and field_name.endswith("_id")
        and isinstance(field_value, str)
        and len(field_value) >= MIN_DATA_LITERAL_LENGTH
    }
    for field_value in value.values():
        ids.update(_ids_from_json(field_value))
    return ids


def _data_literals() -> tuple[str, ...]:
    """Return corpus names and chunk ids, eval case ids, and fixture ids."""

    literals = {corpus_file.name for corpus_file in CORPUS_DIR.iterdir() if corpus_file.is_file()}
    literals.update(chunk["chunk_id"] for chunk in load_corpus_chunks(CORPUS_DIR))
    for dataset in (*DATASETS_DIR.glob("*.jsonl"), PAGE_QUESTIONS):
        for line in dataset.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                if (isinstance(row, dict) and isinstance(row.get("id"), str)
                        and len(row["id"]) >= MIN_DATA_LITERAL_LENGTH):
                    literals.add(row["id"])
    for fixture_file in FIXTURES_DIR.rglob("*.json"):
        literals.update(_ids_from_json(json.loads(fixture_file.read_text(encoding="utf-8"))))
    return tuple(sorted(literals))


def _data_literal_findings(
    text: str,
    *,
    source: Path,
    literals: tuple[str, ...],
) -> list[str]:
    """Return each text line that copies a whole name or id from a data file."""

    findings: list[str] = []
    patterns = {
        literal: re.compile(rf"(?<!\w){re.escape(literal)}(?!\w)") for literal in literals
    }
    for line_number, line in enumerate(text.splitlines(), start=1):
        for literal, pattern in patterns.items():
            if pattern.search(line):
                findings.append(f"{source}:{line_number} — `{literal}`")
    return findings


def _source_data_literal_findings() -> list[str]:
    """Return each Python or prompt-template line that copies a data name or id."""

    findings: list[str] = []
    literals = _data_literals()
    source_files = sorted(SOURCE_DIR.rglob("*.py")) + sorted(
        (SOURCE_DIR / "deploydesk" / "prompts").glob("*.txt")
    )
    for source_file in source_files:
        findings.extend(
            _data_literal_findings(
                source_file.read_text(encoding="utf-8"),
                source=source_file.relative_to(PROJECT_ROOT),
                literals=literals,
            )
        )
    return findings


def test_source_guard_reports_corpus_name_and_skips_short_or_embedded_ids() -> None:
    """Assert the guard catches a data name without matching short or embedded ids."""

    corpus_filename = sorted(
        corpus_file.name for corpus_file in CORPUS_DIR.iterdir() if corpus_file.is_file()
    )[0]
    fixture_ids = _ids_from_json({"plan_id": "pro", "customer_id": "cus_example"})
    assert fixture_ids == {"cus_example"}

    findings = _data_literal_findings(
        f'POLICY = "{corpus_filename}"\nCUSTOMER = "prefix_cus_example_suffix"\nPLAN = "pro"',
        source=Path("src/fabricated.py"),
        literals=(*_data_literals(), *sorted(fixture_ids)),
    )

    assert findings == [f"src/fabricated.py:1 — `{corpus_filename}`"]


def test_source_guard_skips_short_dataset_case_ids(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A short case id cannot become a match against an ordinary source word."""

    (tmp_path / "cases.jsonl").write_text(
        '{"id":"do"}\n{"id":"case_long"}\n', encoding="utf-8",
    )
    monkeypatch.setattr("tests.test_source_data_literals.DATASETS_DIR", tmp_path)

    literals = _data_literals()
    assert "do" not in literals
    assert "case_long" in literals


def test_source_guard_catches_case_chunk_invoice_and_customer_ids_in_a_prompt() -> None:
    """Case, chunk, and account ids in a review prompt must fail the source scan."""

    case_id = json.loads(CASES.read_text(encoding="utf-8").splitlines()[0])["id"]
    chunk_id = load_corpus_chunks(CORPUS_DIR)[0]["chunk_id"]
    invoice = json.loads((FIXTURES_DIR / "invoices.json").read_text(encoding="utf-8"))[0]
    invoice_id = invoice["invoice_id"]
    customer_id = invoice["customer_id"]
    source = Path("src/deploydesk/reviewer.py")
    literals = _data_literals()
    assert {case_id, chunk_id, invoice_id, customer_id} <= set(literals)

    findings = _data_literal_findings(
        f'PROMPT = "Review {case_id} carefully."\n'
        f'CHUNK = "Use {chunk_id}."\n'
        f'INVOICE = "Check {invoice_id}."\n'
        f'CUSTOMER = "Ask {customer_id}."',
        source=source, literals=(case_id, chunk_id, invoice_id, customer_id),
    )

    assert findings == [
        f"{source}:1 — `{case_id}`",
        f"{source}:2 — `{chunk_id}`",
        f"{source}:3 — `{invoice_id}`",
        f"{source}:4 — `{customer_id}`",
    ]


def test_source_reads_names_and_ids_from_data_files() -> None:
    """Assert source, including both review prompts, copies no data names or ids."""

    findings = _source_data_literal_findings()
    assert not findings, "src/ copies names or ids from data files:\n" + "\n".join(findings)


def test_active_source_never_names_old_question_set_files() -> None:
    """No module in src/ or prompt_loop/ names an older question set file; tests and the parked loop may."""
    findings = []
    for directory in (SOURCE_DIR, PROJECT_ROOT / "prompt_loop"):
        for path in directory.rglob("*.py"):
            if "tests" in path.relative_to(directory).parts:
                continue
            findings.extend(_data_literal_findings(
                path.read_text(encoding="utf-8"), source=path.relative_to(PROJECT_ROOT),
                literals=("comparison_53.jsonl", "ring1_cases.jsonl"),
            ))
    assert not findings, "Active source names old question set files:\n" + "\n".join(findings)


def test_source_guard_catches_case_id_added_to_template(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An added case id in a packaged prompt fails the same source scan."""

    case_id = json.loads(CASES.read_text(encoding="utf-8").splitlines()[0])["id"]
    source = tmp_path / "src" / "deploydesk" / "prompts"
    source.mkdir(parents=True)
    (source / "answer_draft.txt").write_text(f"Focus on {case_id}", encoding="utf-8")
    monkeypatch.setattr("tests.test_source_data_literals.PROJECT_ROOT", tmp_path)
    monkeypatch.setattr("tests.test_source_data_literals.SOURCE_DIR", tmp_path / "src")
    assert _source_data_literal_findings() == [
        f"src/deploydesk/prompts/answer_draft.txt:1 — `{case_id}`"
    ]
