"""Guard source files against facts copied from repository data."""

from __future__ import annotations

import json
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CORPUS_DIR = PROJECT_ROOT / "data" / "corpus"
CASES = PROJECT_ROOT / "evals" / "datasets" / "ring1_cases.jsonl"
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
    """Return corpus filenames, eval case ids, and fixture ids in sorted order."""

    literals = {corpus_file.name for corpus_file in CORPUS_DIR.iterdir() if corpus_file.is_file()}
    literals.update(
        json.loads(line)["id"]
        for line in CASES.read_text(encoding="utf-8").splitlines()
        if line.strip()
    )
    for fixture_file in FIXTURES_DIR.glob("*.json"):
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
    """Return each source line that copies a name or id from a data file."""

    findings: list[str] = []
    literals = _data_literals()
    for source_file in sorted(SOURCE_DIR.rglob("*.py")):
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


def test_source_reads_names_and_ids_from_data_files() -> None:
    """Assert source code copies no corpus filename, eval case id, or fixture id."""

    findings = _source_data_literal_findings()
    assert not findings, "src/ copies names or ids from data files:\n" + "\n".join(findings)
