"""Tests that today's data stays pinned as new data is added, and that look-up files stay usable.

A usable look-up file has no repeated id, and no record dated too late or too early.
"""

import json
import shutil
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest

from deploydesk.tools import MAX_FIXTURE_AGE_DAYS
from tests.existing_data import (
    LOOKUP_ID_FIELDS,
    assert_data_matches_pins,
    read_lookup_records,
    read_pins,
)

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
# why: dev/corpus-growth/plan.md § 10 dates every new record 2026-07-31, like today's records. A
# look-up measures a record's age from the newest record in its file. So a record dated later would
# count every record beside it as older.
LATEST_AS_OF = date(2026, 7, 31)


@pytest.fixture
def copied_data(tmp_path: Path) -> Path:
    """Copy the real data into a folder that a test can change."""

    return shutil.copytree(DATA_DIR, tmp_path / "data")


def _lookup_files(data_dir: Path) -> Iterator[tuple[Path, str]]:
    for path in sorted((data_dir / "fixtures").rglob("*.json")):
        if path.name in LOOKUP_ID_FIELDS:
            yield path, LOOKUP_ID_FIELDS[path.name]


def _assert_unique_lookup_ids(data_dir: Path) -> None:
    ambiguous_dir = data_dir / "fixtures" / "tool-failures" / "ambiguous"
    for path, id_field in _lookup_files(data_dir):
        if path.is_relative_to(ambiguous_dir):
            continue
        seen: set[str] = set()
        for record in read_lookup_records(path):
            # why: Two ids with different letter case match the same look-up.
            lookup_id = record[id_field].lower()
            assert lookup_id not in seen, f"{path}: Repeated {id_field}: {lookup_id}"
            seen.add(lookup_id)


def _assert_lookup_record_dates(data_dir: Path) -> None:
    stale_dir = data_dir / "fixtures" / "tool-failures" / "stale"
    for path, id_field in _lookup_files(data_dir):
        records = read_lookup_records(path)
        dates = [date.fromisoformat(record["as_of"]) for record in records]
        newest = max(dates)
        assert newest <= LATEST_AS_OF, f"{path}: as_of {newest} is after {LATEST_AS_OF}"
        if path.is_relative_to(stale_dir):
            continue
        for record, as_of in zip(records, dates, strict=True):
            assert (newest - as_of).days <= MAX_FIXTURE_AGE_DAYS, (
                f"{path}: {record[id_field]} is more than {MAX_FIXTURE_AGE_DAYS} days "
                f"older than the newest record ({newest})"
            )


def _write_records(path: Path, records: list[dict[str, Any]]) -> None:
    path.write_text(json.dumps(records), encoding="utf-8")


def test_existing_data_matches_pins() -> None:
    """The pin list holds today's 12 documents, 20 records and 32 summary lines, all unchanged."""

    pins = read_pins()
    assert len(pins["documents"]) == 12
    assert sum(map(len, pins["records"].values())) == 20
    assert len(pins["summary_lines"]) == 32
    assert_data_matches_pins(DATA_DIR)


def test_pins_reject_one_changed_document_character(copied_data: Path) -> None:
    """Changing one character breaks the pin for that document."""

    name = next(iter(read_pins()["documents"]))
    path = copied_data / "corpus" / name
    original = path.read_bytes()
    path.write_bytes(b"!" + original[1:])
    with pytest.raises(AssertionError, match="Pinned document changed") as error:
        assert_data_matches_pins(copied_data)
    assert name in str(error.value)

    path.write_bytes(original)
    assert_data_matches_pins(copied_data)


def test_pins_reject_one_changed_field_in_a_record_with_a_repeated_id(copied_data: Path) -> None:
    """Changing one record breaks its pin even when another record has the same id."""

    name = "fixtures/tool-failures/ambiguous/subscriptions.json"
    path = copied_data / name
    original = path.read_bytes()
    records = read_lookup_records(path)
    records[0]["workspace_name"] += " West"
    _write_records(path, records)
    with pytest.raises(AssertionError, match="Pinned records missing or changed") as error:
        assert_data_matches_pins(copied_data)
    assert name in str(error.value)
    assert records[0]["customer_id"] in str(error.value)

    path.write_bytes(original)
    assert_data_matches_pins(copied_data)


def test_pins_allow_additional_records_and_reformatted_fixture_json(copied_data: Path) -> None:
    """Record pins survive added records, changed key order, and new whitespace."""

    path = copied_data / "fixtures" / "subscriptions.json"
    records = read_lookup_records(path)
    records.insert(0, {**records[0], "customer_id": "cus_added"})
    _write_records(path, [dict(reversed(list(record.items()))) for record in records])

    assert_data_matches_pins(copied_data)


def test_pins_check_summary_line_bytes_and_allow_a_new_source_and_summary(copied_data: Path) -> None:
    """A changed source and new summary pass, while a changed pinned line fails."""

    path = copied_data / "chunk-summaries.jsonl"
    source, first_summary, *rest = path.read_bytes().splitlines(keepends=True)
    new_source = json.loads(source)
    new_source["corpus_sha256"] = "0" * 64
    new_summary = {**json.loads(first_summary), "chunk_id": "added.md::chunk-0"}
    header = json.dumps(new_source).encode("utf-8") + b"\n"
    tail = b"".join(rest) + json.dumps(new_summary).encode("utf-8") + b"\n"

    path.write_bytes(header + first_summary + tail)
    assert_data_matches_pins(copied_data)

    path.write_bytes(header + b" " + first_summary + tail)
    with pytest.raises(AssertionError, match="Pinned summary missing or changed") as error:
        assert_data_matches_pins(copied_data)
    assert json.loads(first_summary)["chunk_id"] in str(error.value)

    path.write_bytes(header + first_summary + tail)
    assert_data_matches_pins(copied_data)


def test_lookup_fixture_ids_are_unique_outside_ambiguous_files() -> None:
    """Verify each file meant to return one record can match only one record per id."""

    _assert_unique_lookup_ids(DATA_DIR)


@pytest.mark.parametrize("filename", LOOKUP_ID_FIELDS)
@pytest.mark.parametrize("case_only", [False, True], ids=["same-id", "case-only"])
def test_lookup_ids_reject_repeats_outside_ambiguous_files(
    copied_data: Path, filename: str, case_only: bool,
) -> None:
    """The rule refuses a repeated id in either look-up file, even one in other letter case."""

    path = copied_data / "fixtures" / filename
    original = path.read_bytes()
    id_field = LOOKUP_ID_FIELDS[filename]
    records = read_lookup_records(path)
    lookup_id = records[0][id_field]
    records[1][id_field] = lookup_id.upper() if case_only else lookup_id
    _write_records(path, records)
    with pytest.raises(AssertionError, match=f"Repeated {id_field}: {lookup_id.lower()}"):
        _assert_unique_lookup_ids(copied_data)

    path.write_bytes(original)
    _assert_unique_lookup_ids(copied_data)


def test_lookup_fixture_dates_match_the_snapshot_and_age_limit() -> None:
    """No record is dated after 2026-07-31. Only the stale files hold records past the age limit."""

    _assert_lookup_record_dates(DATA_DIR)


def test_lookup_dates_reject_a_record_after_july_even_in_a_stale_file(copied_data: Path) -> None:
    """The stale files may hold old records, but none dated after 2026-07-31."""

    path = copied_data / "fixtures" / "tool-failures" / "stale" / "invoices.json"
    original = path.read_bytes()
    records = read_lookup_records(path)
    records[0]["as_of"] = "2026-08-01"
    _write_records(path, records)
    with pytest.raises(AssertionError, match="as_of 2026-08-01 is after 2026-07-31"):
        _assert_lookup_record_dates(copied_data)

    path.write_bytes(original)
    _assert_lookup_record_dates(copied_data)


def test_lookup_dates_apply_the_age_limit_against_the_newest_record_in_each_file(
    copied_data: Path,
) -> None:
    """A record exactly at the age limit passes, and one day older fails."""

    path = copied_data / "fixtures" / "subscriptions.json"
    records = read_lookup_records(path)
    newest = date(2026, 7, 1)
    for record in records:
        record["as_of"] = newest.isoformat()
    oldest_allowed = newest - timedelta(days=MAX_FIXTURE_AGE_DAYS)
    records[0]["as_of"] = oldest_allowed.isoformat()
    _write_records(path, records)
    _assert_lookup_record_dates(copied_data)

    records[0]["as_of"] = (oldest_allowed - timedelta(days=1)).isoformat()
    _write_records(path, records)
    with pytest.raises(AssertionError, match=f"more than {MAX_FIXTURE_AGE_DAYS} days older"):
        _assert_lookup_record_dates(copied_data)

    records[0]["as_of"] = oldest_allowed.isoformat()
    _write_records(path, records)
    _assert_lookup_record_dates(copied_data)
