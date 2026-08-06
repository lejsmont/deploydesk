"""Rebuild offline tool evidence from saved calls and local fixture snapshots.

The answer graph records tool names, arguments, and outcomes but deliberately
does not retain customer-shaped payloads in every eval record. Offline readers
can join successful calls to the synthetic fixture snapshots without executing
the tool or touching the request path.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from deploydesk.schema import TraceToolCall

FIXTURE_SPECS: dict[str, tuple[str, str]] = {
    "get_subscription": ("subscriptions.json", "customer_id"),
    "get_invoice": ("invoices.json", "invoice_id"),
}


def resolve_tool_evidence(
    tool_calls: Sequence[TraceToolCall],
    *,
    fixtures_dir: Path,
) -> list[dict[str, Any]]:
    """Resolve successful saved calls to exactly one fixture record.

    Args:
        tool_calls: Saved read-only calls from an answer trace.
        fixtures_dir: Directory containing subscription and invoice snapshots.

    Returns:
        JSON-safe call records. Successful calls include their matched fixture data;
        failed calls retain their recorded outcome without inventing a result.

    Raises:
        ValueError: If a successful call has no fixture mapping or does not match
            exactly one fixture record.
    """

    records_by_file: dict[str, list[dict[str, Any]]] = {}
    evidence: list[dict[str, Any]] = []
    for call in tool_calls:
        record: dict[str, Any] = {
            "name": call.name,
            "args": call.args,
            "outcome": call.outcome,
        }
        if call.outcome == "ok":
            spec = FIXTURE_SPECS.get(call.name)
            if spec is None:
                raise ValueError(f"no fixture mapping for successful tool {call.name!r}")
            filename, identifier_field = spec
            if filename not in records_by_file:
                records_by_file[filename] = _load_fixture_records(fixtures_dir / filename)
            identifier = call.args.get(identifier_field)
            matches = [
                candidate
                for candidate in records_by_file[filename]
                if candidate.get(identifier_field) == identifier
            ]
            if len(matches) != 1:
                raise ValueError(
                    f"fixture join for {call.name!r} with {identifier_field}={identifier!r} "
                    f"returned {len(matches)} records"
                )
            record["data"] = matches[0]
        evidence.append(record)
    return evidence


def _load_fixture_records(path: Path) -> list[dict[str, Any]]:
    """Load one JSON fixture list for an offline tool-evidence join."""

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read tool fixture: {path}") from exc
    if not isinstance(payload, list) or not all(isinstance(item, dict) for item in payload):
        raise ValueError(f"tool fixture is not a list of records: {path}")
    return payload
