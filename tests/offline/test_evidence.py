"""Tests for joining saved tool calls to synthetic fixture evidence."""

import json
from pathlib import Path

import pytest

from deploydesk.offline.evidence import resolve_tool_evidence
from deploydesk.schema import TraceToolCall


def test_tool_evidence_unknown_successful_tool_refuses(tmp_path: Path) -> None:
    """Require a known fixture mapping for a successful saved call."""

    call = TraceToolCall(name="unknown", args={})
    with pytest.raises(ValueError) as raised:
        resolve_tool_evidence([call], fixtures_dir=tmp_path)
    assert str(raised.value) == "no fixture mapping for successful tool 'unknown'"


@pytest.mark.parametrize("count", [0, 2])
def test_tool_evidence_join_requires_exactly_one_record(tmp_path: Path, count: int) -> None:
    """Reject both absent and duplicate fixture records for a saved identifier."""

    path = tmp_path / "invoices.json"
    path.write_text(json.dumps([{"invoice_id": "invoice-test"}] * count))
    with pytest.raises(ValueError) as raised:
        resolve_tool_evidence([TraceToolCall(name="get_invoice", args={"invoice_id": "invoice-test"})], fixtures_dir=tmp_path)
    assert str(raised.value) == f"fixture join for 'get_invoice' with invoice_id='invoice-test' returned {count} records"


@pytest.mark.parametrize("content", [None, "not JSON"])
def test_tool_evidence_unreadable_fixture_refuses(tmp_path: Path, content: str | None) -> None:
    """Name the fixture path when its file is absent or malformed."""

    path = tmp_path / "invoices.json"
    if content is not None:
        path.write_text(content)
    with pytest.raises(ValueError) as raised:
        resolve_tool_evidence([TraceToolCall(name="get_invoice", args={"invoice_id": "test"})], fixtures_dir=tmp_path)
    assert str(raised.value) == f"cannot read tool fixture: {path}"
    assert raised.value.__cause__ is not None


@pytest.mark.parametrize("content", ["{}", "[3]"])
def test_tool_evidence_nonrecord_fixture_refuses(tmp_path: Path, content: str) -> None:
    """Reject JSON that is not a list of fixture records."""

    path = tmp_path / "invoices.json"
    path.write_text(content)
    with pytest.raises(ValueError) as raised:
        resolve_tool_evidence([TraceToolCall(name="get_invoice", args={"invoice_id": "test"})], fixtures_dir=tmp_path)
    assert str(raised.value) == f"tool fixture is not a list of records: {path}"
