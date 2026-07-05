"""Tests that pin the Ring 1 architecture document contract."""

from __future__ import annotations

import re
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ARCHITECTURE_DOC = PROJECT_ROOT / "docs" / "ARCHITECTURE.md"


def test_architecture_doc_follows_required_section_order() -> None:
    """Assert the bootstrap architecture doc keeps the skill-defined section order."""

    text = ARCHITECTURE_DOC.read_text(encoding="utf-8")
    headings = re.findall(r"^## .+$", text, flags=re.MULTILINE)

    assert headings == [
        "## What it does",
        "## System map",
        "## Module responsibilities",
        "## Request lifecycle",
        "## Worked example",
        "## Reflects: m2-ring1 (in progress)",
    ]


def test_architecture_doc_has_two_mermaid_blocks_with_expected_diagrams() -> None:
    """Assert both required Mermaid diagrams are present in renderable fenced blocks."""

    text = ARCHITECTURE_DOC.read_text(encoding="utf-8")
    mermaid_blocks = re.findall(r"```mermaid\n(.*?)\n```", text, flags=re.DOTALL)

    assert len(mermaid_blocks) == 2
    assert mermaid_blocks[0].startswith("flowchart LR\n")
    assert "answer_with_trace" in mermaid_blocks[0]
    assert mermaid_blocks[1].startswith("sequenceDiagram\n")
    assert "alt request asks for a write/refund action" in mermaid_blocks[1]
    assert "else context missing, model error, or invalid citations" in mermaid_blocks[1]


def test_architecture_doc_links_contracts_instead_of_repeating_them() -> None:
    """Assert module sections link to source docstrings without copying contract blocks."""

    text = ARCHITECTURE_DOC.read_text(encoding="utf-8")

    for module_path in (
        "../src/deploydesk/answer.py",
        "../src/deploydesk/config.py",
        "../src/deploydesk/eval.py",
        "../src/deploydesk/retrieve.py",
        "../src/deploydesk/tools.py",
        "../src/deploydesk/schema.py",
    ):
        assert module_path in text

    assert "Args:" not in text
    assert "Returns:" not in text
    assert "Raises:" not in text
    assert 'Input: *"Can I get a refund after 40 days on a renewal?"*' in text
