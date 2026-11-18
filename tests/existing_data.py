"""Pin today's documents, records and summary lines by SHA-256, so new data can't change them.

The answer keys of the frozen 53 eval questions name chunks of these documents, and their look-ups
read these records. The pin list names the commit its hashes were taken from.
"""

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

PIN_LIST = Path(__file__).with_name("existing_data_sha256.json")
LOOKUP_ID_FIELDS = {"invoices.json": "invoice_id", "subscriptions.json": "customer_id"}


def read_pins() -> dict[str, Any]:
    """Return the source commit and its document, record, and summary hashes."""

    return json.loads(PIN_LIST.read_bytes())


def read_lookup_records(path: Path) -> list[dict[str, Any]]:
    """Read the JSON array of look-up records at the given path."""

    return json.loads(path.read_bytes())


def _record_sha256(record: dict[str, Any]) -> str:
    # why: Key order and whitespace in the file can change without changing a record's values.
    encoded = json.dumps(record, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def assert_data_matches_pins(data_dir: Path) -> None:
    """Assert that every pinned item is still under data_dir, unchanged.

    Args:
        data_dir: A folder laid out like `data/`.

    Raises:
        AssertionError: Naming the first pinned item that is missing or changed. New documents,
            records and summary lines beside the pinned ones pass.
    """

    pins = read_pins()
    for name, expected in pins["documents"].items():
        path = data_dir / "corpus" / name
        assert path.is_file(), f"Pinned document missing: {name}"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == expected, (
            f"Pinned document changed: {name}"
        )

    for name, entries in pins["records"].items():
        path = data_dir / name
        assert path.is_file(), f"Pinned record file missing: {name}"
        id_field = LOOKUP_ID_FIELDS[path.name]
        # why: Two records can share an id in a file that tests a repeated look-up id.
        actual = Counter(
            (record[id_field], _record_sha256(record)) for record in read_lookup_records(path)
        )
        expected_records = Counter((entry["id"], entry["sha256"]) for entry in entries)
        missing = expected_records - actual
        assert not missing, f"{name}: Pinned records missing or changed: {list(missing.elements())}"

    summaries = {}
    path = data_dir / "chunk-summaries.jsonl"
    # why: Each hash includes the line ending, so a pinned line must stay the same byte for byte.
    # The source record is skipped, because it changes as the corpus grows.
    for line in path.read_bytes().splitlines(keepends=True):
        if not line.strip():
            continue
        row = json.loads(line)
        if row["record_type"] == "chunk_summary":
            summaries[row["chunk_id"]] = hashlib.sha256(line).hexdigest()
    for chunk_id, expected in pins["summary_lines"].items():
        assert summaries.get(chunk_id) == expected, f"Pinned summary missing or changed: {chunk_id}"
