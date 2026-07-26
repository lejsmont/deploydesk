"""Tests that pin the Ring 3 architecture document contract."""

from __future__ import annotations

import re
from pathlib import Path

from deploydesk.answer import _build_answer_graph

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ARCHITECTURE_DOC = PROJECT_ROOT / "docs" / "ARCHITECTURE.md"


def test_user_facing_command_references_use_python3() -> None:
    """Assert architecture and command shims match the README's interpreter spelling."""

    architecture_text = ARCHITECTURE_DOC.read_text(encoding="utf-8")

    assert "python -m src." not in architecture_text
    for module_name in ("cli", "eval", "ingest", "governance"):
        shim_text = (PROJECT_ROOT / "src" / f"{module_name}.py").read_text(encoding="utf-8")
        assert f"python3 -m src.{module_name}" in shim_text
        assert "python -m src." not in shim_text


def test_architecture_doc_follows_required_section_order() -> None:
    """Assert the architecture doc keeps the skill-defined section order."""

    text = ARCHITECTURE_DOC.read_text(encoding="utf-8")
    headings = re.findall(r"^## .+$", text, flags=re.MULTILINE)

    assert headings == [
        "## What it does",
        "## Runtime map  (only what a request flows through - collapse plumbing)",
        "## Agent graph",
        "## Build / eval map  (offline, developer-facing)",
        "## Module responsibilities",
        "## Write actions: nothing runs without approval",
        "## Scenarios",
        "## Reflects: m4-ring3 end state — LangGraph answer loop, retrying answer checks, "
        "human-approved writes, rate limits, injection tests, and live-model evidence (2026-07-25)",
    ]


def test_architecture_doc_has_maps_and_one_sequence_per_scenario() -> None:
    """Assert maps and scenario diagrams are present in renderable fenced blocks."""

    text = ARCHITECTURE_DOC.read_text(encoding="utf-8")
    mermaid_blocks = re.findall(r"```mermaid\n(.*?)\n```", text, flags=re.DOTALL)

    assert len(mermaid_blocks) == 11
    assert mermaid_blocks[0].startswith("flowchart LR\n")
    assert len(set(re.findall(r"\b([A-Za-z][A-Za-z0-9]*)\[", mermaid_blocks[0]))) == 8
    assert "config.py" not in mermaid_blocks[0]
    assert "embeddings.py" not in mermaid_blocks[0]
    assert "answer.py compiled LangGraph" in mermaid_blocks[0]
    assert "gate →" not in mermaid_blocks[0]
    assert mermaid_blocks[2].startswith("flowchart LR\n")
    assert mermaid_blocks[3].startswith("stateDiagram-v2\n")
    assert all(block.startswith("sequenceDiagram\n") for block in mermaid_blocks[4:])
    assert "alt " not in "\n".join(mermaid_blocks[4:])
    assert "opt " not in "\n".join(mermaid_blocks[4:])
    for block in mermaid_blocks[4:]:
        participants = re.findall(r"^\s*(?:actor|participant)\s+", block, flags=re.MULTILINE)
        assert len(participants) <= 6


def test_architecture_doc_agent_graph_matches_compiled_topology_and_router_glosses() -> None:
    """Assert the agent map includes every generated non-boundary graph edge."""

    text = ARCHITECTURE_DOC.read_text(encoding="utf-8")
    agent_graph_match = re.search(
        r"^## Agent graph\n\n```mermaid\n(.*?)\n```",
        text,
        flags=re.MULTILINE | re.DOTALL,
    )

    assert agent_graph_match is not None
    generated_lines = _build_answer_graph().get_graph().draw_mermaid().splitlines()
    trimmed_lines = [
        line
        for line in generated_lines
        if "__start__" not in line
        and "__end__" not in line
        and "classDef first" not in line
        and "classDef last" not in line
    ]
    assert agent_graph_match.group(1) == "\n".join(trimmed_lines)

    for gloss in (
        "`gate`: a read-only question goes to `plan`. A request to change something saves a "
        "pending proposal first, then goes to `validate`. A blank question goes straight to "
        "`validate`.",
        "`plan`: picks `retrieve`, `tool`, or `generate` — or goes to `validate` when the "
        "three-action limit is used up.",
        "`act_retrieve` / `act_tool`: an action that works goes to `observe`; a look-up that "
        "raises is caught and goes straight to `validate`.",
        "`validate`: sends a retry back to `plan`, a dead end to `abstain`, or a finished "
        "answer to the end.",
    ):
        assert gloss in text


def test_architecture_doc_scenarios_have_aligned_examples() -> None:
    """Assert each scenario has exactly one worked example directly below it."""

    text = ARCHITECTURE_DOC.read_text(encoding="utf-8")
    scenario_sections = re.findall(
        r"^### S\d(?: \((?:developer|runtime)\))? - .+?(?=^### S\d|\n## Reflects:)",
        text,
        flags=re.MULTILINE | re.DOTALL,
    )

    assert len(scenario_sections) == 7
    for section in scenario_sections:
        assert section.count("```mermaid") == 1
        assert section.count("**Example:**") == 1
        assert section.index("```mermaid") < section.index("**Example:**")


def test_architecture_doc_walks_s1_through_s4_examples_through_agent_nodes() -> None:
    """Assert the worked examples name their concrete compiled-graph routes."""

    text = ARCHITECTURE_DOC.read_text(encoding="utf-8")

    for graph_path in (
        "gate → plan → act_retrieve → observe → plan → generate → validate → END",
        "gate → validate → END",
        "gate → plan → act_tool → observe → plan → act_retrieve → observe → plan → "
        "generate → validate → END",
        "gate → plan → act_retrieve → observe → plan → generate → validate → plan → "
        "act_retrieve → observe → plan → generate → validate → abstain → END",
    ):
        assert f"**Graph path:** `{graph_path}`." in text


def test_architecture_doc_links_contracts_instead_of_repeating_them() -> None:
    """Assert module sections link to source docstrings without copying contract blocks."""

    text = ARCHITECTURE_DOC.read_text(encoding="utf-8")

    for module_path in (
        "../src/deploydesk/__init__.py",
        "../src/deploydesk/answer.py",
        "../src/deploydesk/audit.py",
        "../src/deploydesk/auth.py",
        "../src/deploydesk/app.py",
        "../src/deploydesk/config.py",
        "../src/deploydesk/eval.py",
        "../src/deploydesk/embeddings.py",
        "../src/deploydesk/governance.py",
        "../src/deploydesk/ingest.py",
        "../src/deploydesk/llm.py",
        "../src/deploydesk/obs.py",
        "../src/deploydesk/proposals.py",
        "../src/deploydesk/retrieve.py",
        "../src/deploydesk/retrieval/__init__.py",
        "../src/deploydesk/retrieval/chroma_store.py",
        "../src/deploydesk/retrieval/pgvector_store.py",
        "../src/deploydesk/retrieval/store.py",
        "../src/deploydesk/tools.py",
        "../src/deploydesk/schema.py",
        "../src/app.py",
        "../src/governance.py",
        "../src/ingest.py",
    ):
        assert module_path in text

    assert "Args:" not in text
    assert "Returns:" not in text
    assert "Raises:" not in text
    assert '**Example:** *"Can I get a refund after 40 days on a renewal?"*' in text
    # why: Compared against rewrapped text so improving the prose cannot fail the test;
    # what is pinned is that obs.py is described, not lumped in with the command shims.
    unwrapped = " ".join(text.split())
    assert "`obs.py` is the structured HTTP request-logging" in unwrapped
    assert "`obs.py`, `src/app.py`" not in unwrapped


def test_architecture_doc_links_current_cloud_sql_connection_adr() -> None:
    """Assert the architecture map points readers to the active deployment decision."""

    text = ARCHITECTURE_DOC.read_text(encoding="utf-8")

    assert "ADR-0007" in text
    assert "adr/0007-cloud-run-cloud-sql-socket-private-access.md" in text


def test_architecture_doc_links_embedding_mode_decision() -> None:
    """Assert the system map points to the local embedding tradeoff record."""

    text = ARCHITECTURE_DOC.read_text(encoding="utf-8")

    assert "ADR-0008" in text
    assert "adr/0008-local-embedding-model.md" in text


def test_architecture_doc_links_langgraph_orchestration_decision() -> None:
    """Assert the system map links to the graph-adoption tradeoff record."""

    text = ARCHITECTURE_DOC.read_text(encoding="utf-8")

    assert "ADR-0009" in text
    assert "adr/0009-langgraph-orchestrator.md" in text


def test_architecture_doc_links_runtime_validator_decision() -> None:
    """Assert the system map links the validator retry/abstain tradeoff record."""

    text = ARCHITECTURE_DOC.read_text(encoding="utf-8")

    assert "ADR-0011" in text
    assert "adr/0011-runtime-validator.md" in text


def test_architecture_doc_links_write_path_governance_decision() -> None:
    """Assert the system map links the human approval and execute-once decision."""

    text = ARCHITECTURE_DOC.read_text(encoding="utf-8")

    assert "ADR-0010" in text
    assert "adr/0010-write-path-governance.md" in text


def test_architecture_doc_links_governance_schema_migration_decision() -> None:
    """Assert the system map links the request-DDL boundary decision."""

    text = ARCHITECTURE_DOC.read_text(encoding="utf-8")

    assert "ADR-0012" in text
    assert "adr/0012-governance-schema-migration.md" in text


def test_architecture_doc_mentions_every_deploydesk_module_in_maps_or_scenarios() -> None:
    """Assert each package module appears in at least one diagram."""

    text = ARCHITECTURE_DOC.read_text(encoding="utf-8")
    mermaid_text = "\n".join(re.findall(r"```mermaid\n(.*?)\n```", text, flags=re.DOTALL))

    for module_name in (
        "__init__.py",
        "answer.py",
        "audit.py",
        "auth.py",
        "app.py",
        "cli.py",
        "config.py",
        "embeddings.py",
        "eval.py",
        "governance.py",
        "ingest.py",
        "llm.py",
        "obs.py",
        "proposals.py",
        "retrieve.py",
        "retrieval/__init__.py",
        "retrieval/chroma_store.py",
        "retrieval/pgvector_store.py",
        "retrieval/store.py",
        "schema.py",
        "tools.py",
    ):
        assert module_name in mermaid_text
