"""Tests that pin the primary architecture guide and compare its graph with code."""

from __future__ import annotations

import re
from html import unescape
from pathlib import Path

from deploydesk.answer import _build_answer_graph

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ARCHITECTURE_DOC = PROJECT_ROOT / "docs" / "ARCHITECTURE.md"

# why: The doc draws LangGraph's `__end__` as a readable node; both sides are renamed before
# comparison so the picture can be legible without misreporting the compiled topology.
TERMINAL_NODE = "done"

_EDGE_PATTERN = re.compile(r"^\s*(\w+)\s*(-->|-\.->|-\..*?\.->)\s*(\w+);?\s*$")
_LIFELINE_PATTERN = re.compile(r"(?:actor|participant)\s+(\w+)")
_GRAPH_PATH_PATTERN = re.compile(r"\*\*Graph path(?: for the initial request)?:\*\* `([^`]+)`\.")


def _doc_text() -> str:
    return ARCHITECTURE_DOC.read_text(encoding="utf-8")


def _mermaid_blocks(text: str) -> list[str]:
    return re.findall(r"```mermaid\n(.*?)\n```", text, flags=re.DOTALL)


def _section(text: str, heading_fragment: str) -> str:
    """Return the single top-level section whose heading contains ``heading_fragment``.

    Sections are addressed by name rather than by index so that reordering the document
    cannot silently point an assertion at the wrong diagram.
    """

    parts = re.split(r"^(?=## )", text, flags=re.MULTILINE)
    matches = [
        part
        for part in parts
        if part.startswith("## ") and heading_fragment in part.splitlines()[0]
    ]
    assert len(matches) == 1, f"expected one section matching {heading_fragment!r}"
    return matches[0]


def _scenario_sections(text: str) -> list[str]:
    return re.findall(
        r"^### Worked .+?(?=^#{2,3} |\Z)",
        text,
        flags=re.MULTILINE | re.DOTALL,
    )


def _graph_edges(mermaid_text: str) -> set[str]:
    """Return routes with arrow types and visible router labels; ignore node styling and layout."""

    edges = set()
    for line in mermaid_text.splitlines():
        if "__start__" in line:
            continue
        match = _EDGE_PATTERN.match(line)
        if match is None:
            continue
        source, arrow, target = match.groups()
        # why: LangGraph pads labels with HTML spaces; compare their visible text.
        arrow = unescape(arrow)
        statement = f"{source} {' '.join(arrow.split())} {target}"
        edges.add(statement.replace("__end__", TERMINAL_NODE))
    return edges


def _lifelines(block: str, *, inside_box: bool) -> list[str]:
    """Return participant names declared inside (or outside) a ``box ... end`` group."""

    collected: list[str] = []
    in_box = False
    for line in block.splitlines():
        stripped = line.strip()
        if stripped.startswith("box "):
            in_box = True
            continue
        if in_box and stripped == "end":
            in_box = False
            continue
        if in_box != inside_box:
            continue
        match = _LIFELINE_PATTERN.match(stripped)
        if match is not None:
            collected.append(match.group(1))
    return collected


def test_user_facing_command_references_use_python3() -> None:
    """Assert architecture and command shims match the README's interpreter spelling."""

    architecture_text = _doc_text()

    assert "python -m src." not in architecture_text
    for module_name in (
        "cli",
        "eval",
        "governance",
        "ingest",
        "judge",
        "summarize_chunks",
        "validate",
    ):
        shim_text = (PROJECT_ROOT / "src" / f"{module_name}.py").read_text(encoding="utf-8")
        assert f"python3 -m src.{module_name}" in shim_text
        assert "python -m src." not in shim_text
    # why: the self-improvement loop moved to its own top-level package, so the doc must not
    # reference the deleted `src.` loop commands.
    for removed_shim in ("src.improve", "src.diagnose", "src.loop", "src.improvement_proposals"):
        assert removed_shim not in architecture_text


def test_architecture_doc_follows_required_section_order() -> None:
    """Keep the introduction, three C4 levels, workflows, and lookup sections in order."""

    text = _doc_text()
    assert text.splitlines()[0] == "# DeployDesk — Architecture"
    assert "Draft status" not in text
    assert re.findall(r"^## .+$", text, flags=re.MULTILINE) == [
        "## Features at a glance",
        "## How to read this page",
        "## System context — C4 Level 1",
        "## Running programs — C4 Level 2",
        "## Why there are four run options",
        "## Inside the web service — C4 Level 3",
        "## Running live requests",
        "## Running evaluations and human review",
        "## Running the self-improvement loop",
        "## Preparing data and starting the service",
        "## Module reference",
        "## Decision records and further reading",
        "## Which version of the system this describes",
    ]


def test_architecture_doc_opens_with_system_context() -> None:
    """Keep people and outside systems in the first diagram, before program details."""

    text = _doc_text()
    block = _mermaid_blocks(_section(text, "System context"))[0]
    assert _mermaid_blocks(text)[0] == block
    for name in ("Support agent", "Billing operator", "Developer or reviewer", "DeployDesk",
                 "Model provider"):
        assert f"<b>{name}</b>" in block
    for internal in (".py", "Cloud Run", "PostgreSQL", "Chroma"):
        assert internal not in block


def test_architecture_doc_separates_running_programs() -> None:
    """Show the service, terminal, database, and separate developer commands at Level 2."""

    text = _doc_text()
    block = _mermaid_blocks(_section(text, "Running programs"))[0]
    assert _mermaid_blocks(text)[1] == block
    for name in ("Web service", "Terminal program", "Application database",
                 "Index and database preparation", "Evaluation and human review",
                 "Improvement loop"):
        assert f"<b>{name}</b>" in block
    assert 'subgraph offline ["Developer workstation or CI · separate command runs"]' in block
    assert "Python, FastAPI, Uvicorn" in block
    assert "PostgreSQL; optional pgvector" in block


def test_architecture_doc_components_share_one_service_process() -> None:
    """Keep six responsibilities inside the service and its two dependencies outside."""

    text = _doc_text()
    block = _mermaid_blocks(_section(text, "Inside the web service"))[0]
    assert _mermaid_blocks(text)[2] == block
    service = block.split('subgraph service ["Web service · one Python process"]')[1].split("\n  end")[0]
    assert set(re.findall(r"^    (\w+)\[", service, flags=re.MULTILINE)) == {
        "routes", "agent", "proposals", "search", "tools", "client",
    }
    assert "database[(" not in service
    assert "provider[[" not in service


def test_architecture_doc_pins_diagrams_per_workflow() -> None:
    """Keep one graph, three C4 views, and the ten selected worked sequences."""

    text = _doc_text()
    for heading, expected in (
        ("System context", 1), ("Running programs", 1), ("Inside the web service", 1),
        ("Running live requests", 6), ("Running evaluations and human review", 2),
        ("Running the self-improvement loop", 1),
        ("Preparing data and starting the service", 3),
    ):
        assert len(_mermaid_blocks(_section(text, heading))) == expected, heading
    assert len(_mermaid_blocks(text)) == 15


def test_architecture_doc_grading_answers_keeps_runner_and_report_edges() -> None:
    """Keep all runner choices and the saved-run sequence's calls and output order."""

    section = _section(_doc_text(), "Running evaluations and human review")
    for row in (
        "| `product_mock` | Same graph with a stand-in model |",
        "| `baseline_extract` | Extracts text directly from retrieved chunks |",
        "| `product_live` | Same graph with the configured paid model |",
    ):
        assert row in section
    assert "evaluation refreshes the selected index" in section
    block = next(block for block in _mermaid_blocks(section) if "sequenceDiagram" in block)
    messages = re.findall(r"^  (\w+[-]+>>.*)$", block, flags=re.MULTILINE)
    assert messages == [
        "Developer->>Eval: select product_live and use-loaded-index",
        "Eval->>Store: check embedding settings against the saved load",
        "Store-->>Eval: matching load details",
        "Eval->>Agent: run one dataset question",
        "Agent->>Store: retrieve policy evidence",
        "Agent->>Model: draft from gathered evidence",
        "Model-->>Agent: response and token counts",
        "Agent-->>Eval: AnswerRun with the trace",
        "Eval->>Files: write per-case JSONL",
        "Eval->>Files: write the Markdown summary",
    ]


def test_architecture_doc_records_summary_restart_and_exact_review_text() -> None:
    """Keep restart checks, both stores, exact evidence, and paired-run comparisons visible."""

    text = " ".join(_doc_text().split())
    for claim in (
        "Restart checks the model and full-corpus hash before reusing completed work",
        "local-embedding loads use the adopted lines unless disabled",
        "Hash-mode loads stay plain unless a summary file is explicitly selected",
        "Chroma index or in the PostgreSQL one-row load table",
        "check embedding settings against the saved load",
        "exact retrieved text",
        "a later report uses the earlier paired results to count rank movement and changed cases",
    ):
        assert claim in text


def test_architecture_doc_has_one_sequence_diagram_per_scenario() -> None:
    """Assert every scenario diagram is a single readable linear path."""

    text = _doc_text()
    scenario_blocks = [_mermaid_blocks(section)[0] for section in _scenario_sections(text)]

    assert len(_mermaid_blocks(text)) == 15
    assert len(scenario_blocks) == 10
    for block in scenario_blocks:
        assert "\nsequenceDiagram\n" in block
        assert "alt " not in block
        assert "opt " not in block
        # why: mermaid treats a bare `;` as end-of-statement, so one inside a message text
        # silently breaks the whole diagram. This gate is the fix for that class of bug.
        assert ";" not in block.replace("#59;", ""), "encode a literal semicolon as #59;"
        assert len(_lifelines(block, inside_box=False)) <= 6


def test_architecture_doc_agent_graph_matches_compiled_topology() -> None:
    """Assert the drawn graph has exactly the compiled graph's edges - no more, no fewer."""

    live_blocks = _mermaid_blocks(_section(_doc_text(), "Running live requests"))
    graphs = [block for block in live_blocks if "\nflowchart LR\n" in block]
    assert len(graphs) == 1
    block = graphs[0]
    generated = _build_answer_graph().get_graph().draw_mermaid()

    # why: Node styling belongs to the document. Equality with generated routes keeps
    # every connection, arrow type, and router label while rejecting invented ones.
    assert _graph_edges(block) == _graph_edges(generated)
    assert "__start__" not in block
    assert "__end__" not in block
    assert TERMINAL_NODE in block
    assert "done([answer returned])" in block
    drawn_nodes = set(re.findall(r"^  (\w+)\(", block, flags=re.MULTILINE))
    expected_nodes = set(_build_answer_graph().get_graph().nodes) - {"__start__", "__end__"}
    assert drawn_nodes == expected_nodes | {TERMINAL_NODE}
    assert len(_graph_edges(block)) == 21
    # why: Every graph class needs explicit light text over its dark fill in both themes.
    classes = re.findall(r"^  classDef .+$", block, flags=re.MULTILINE)
    assert len(classes) == 4
    assert all("fill:" in style and "color:#ffffff" in style for style in classes)


def test_architecture_doc_glosses_every_router_destination() -> None:
    """Every graph box must explain all its compiled outgoing destinations in its table row."""

    section = _section(_doc_text(), "Running live requests")
    table = section.split("### What each step decides\n", 1)[1].split("\n### ", 1)[0]
    rows = dict(re.findall(r"^\| `([^`]+)` \| (.+) \|$", table, flags=re.MULTILINE))
    graph = _build_answer_graph().get_graph()
    assert set(rows) == (set(graph.nodes) - {"__start__", "__end__"}) | {"answer returned"}
    for edge in graph.edges:
        if edge.source == "__start__":
            continue
        destination = "answer returned" if edge.target == "__end__" else edge.target
        assert f"`{destination}`" in rows[edge.source].split(" | ")[-1]
    assert "A retrieval\n  exception propagates to the caller" in section


def test_architecture_doc_explains_how_each_node_decides() -> None:
    """Distinguish Python planning and citation checks from model drafting and review."""

    section = " ".join(_section(_doc_text(), "Running live requests").split())
    for claim in (
        "**The runtime planner is Python:**", "does not call a planning model",
        "cited document/chunk pairs must have been retrieved",
        "these checks do not prove that a cited sentence supports the answer",
        "`max_parse_attempts`",
    ):
        assert claim in section


def test_architecture_doc_scenarios_have_aligned_examples() -> None:
    """Each named workflow keeps one sequence beside its inputs and outcome."""

    sections = _scenario_sections(_doc_text())
    assert [section.splitlines()[0] for section in sections] == [
        "### Worked request 1: a policy answer over HTTP",
        "### Worked request 2: a saved action and later approval",
        "### Worked request 3: account facts followed by policy search",
        "### Worked request 4: a retry still finds no evidence",
        "### Worked request 5: a rejecting reviewer stops the answer",
        "### Worked evaluation: score the already loaded index",
        "### Worked improvement: correct a renewal-refund answer",
        "### Worked preparation: write, load, then measure summaries",
        "### Worked startup: build once, then start the server",
        "### Worked readiness check",
    ]
    details = [
        ("Question", "Evidence", "Result"),
        ("Question", "First response", "Later request", "What actually changes"),
        ("Question", "First look-up", "Second look-up", "Result"),
        ("Question", "First attempt", "Second attempt", "Why the test matters"),
        ("Question", "Evidence", "Result"),
        ("Starting point", "Chosen path", "One case shown", "Next reader"),
        ("Saved failure", "First decision", "Second decision", "Measurement", "Meaning check"),
        ("First", "Then", "Finally"),
        ("What is reused", "What changes at startup", "What has to exist first"),
        ("Caller", "Work", "Outcome", "Limits"),
    ]
    for section, labels in zip(sections, details, strict=True):
        assert len(_mermaid_blocks(section)) == 1
        explanation = section.split("```\n", 1)[1]
        for label in labels:
            assert len(re.findall(r"^- \*\*" + label + r":\*\* .+", explanation, re.MULTILINE)) == 1
    assert '**Question:** “Can I get a refund after 40 days on a renewal?”' in sections[0]


def test_architecture_doc_worked_requests_pin_five_distinct_paths() -> None:
    """Keep policy, approval, account, retry, and rejected-review examples."""

    text = _doc_text()
    assert re.findall(r"Its path is `([^`]+)`", text) == [
        "gate → plan → act_tool → validate → END",
    ]
    paths = _GRAPH_PATH_PATTERN.findall(text)
    assert paths == [
        "gate → plan → act_retrieve → observe → plan → generate → validate → review → END",
        "gate → validate → END",
        "gate → plan → act_tool → observe → plan → act_retrieve → observe → plan → "
        "generate → validate → review → END",
        "gate → plan → act_retrieve → observe → plan → generate → validate → plan → "
        "act_retrieve → observe → plan → generate → validate → abstain → END",
        "gate → plan → act_retrieve → observe → plan → generate → validate → review → "
        "generate → validate → review → abstain → END",
    ]


def test_architecture_doc_scenario_lifelines_match_their_graph_paths() -> None:
    """Assert each scenario's drawn graph nodes are the real nodes its route visits."""

    graph = _build_answer_graph().get_graph()
    graph_nodes = set(graph.nodes)
    routes = {(edge.source, edge.target) for edge in graph.edges}

    for section in _scenario_sections(_doc_text()):
        block = _mermaid_blocks(section)[0]
        drawn = set(_lifelines(block, inside_box=True))
        stated_paths = _GRAPH_PATH_PATTERN.findall(section)

        if not stated_paths:
            # why: A scenario that never enters the graph must not imply it does.
            assert not drawn, "a scenario without a graph path must draw no graph nodes"
            continue

        assert len(stated_paths) == 1
        variants = re.findall(r"Its path is `([^`]+)`", section)
        for path in stated_paths + variants:
            nodes = path.replace("END", "__end__").split(" → ")
            assert ("__start__", nodes[0]) in routes
            assert nodes[-1] == "__end__"
            assert all(pair in routes for pair in zip(nodes, nodes[1:], strict=False))
            walked_path = {node for node in path.split(" → ") if node != "END"}
            assert walked_path <= graph_nodes, "every stated graph node must be a real node"
        walked = {node for node in stated_paths[0].split(" → ") if node != "END"}
        assert drawn <= graph_nodes, "every drawn lifeline must be a real compiled-graph node"
        assert drawn == walked, "drawn lifelines and the stated graph path must agree"


def test_architecture_module_map_names_reviewer_settings_and_routes() -> None:
    """Keep the optional reviewer visible in the two modules that connect its route."""

    section = _section(_doc_text(), "Module reference")
    config_line = next(line for line in section.splitlines() if "deploydesk/config.py" in line)
    answer_line = next(line for line in section.splitlines() if "deploydesk/answer.py" in line)

    assert "answerer, reviewer, and judge" in config_line
    for phrase in ("review node", "revision", "more evidence", "handoff"):
        assert phrase in answer_line


def test_architecture_doc_links_contracts_instead_of_repeating_them() -> None:
    """Assert module sections link to source docstrings without copying contract blocks."""

    text = _section(_doc_text(), "Module reference")
    linked = set(re.findall(r"\[[^]]+\]\(([^)]+)\)", text))

    for module_path in (
        "../src/deploydesk/__init__.py",
        "../src/deploydesk/answer.py",
        "../src/deploydesk/audit.py",
        "../src/deploydesk/auth.py",
        "../src/deploydesk/app.py",
        "../src/deploydesk/offline/cited_chunks.py",
        "../src/deploydesk/offline/chunk_summaries.py",
        "../src/deploydesk/chunk_summary_file.py",
        "../src/deploydesk/config.py",
        "../src/deploydesk/offline/eval.py",
        "../src/deploydesk/offline/evidence.py",
        "../src/deploydesk/embeddings.py",
        "../src/deploydesk/governance.py",
        "../src/deploydesk/ingest.py",
        "../src/deploydesk/offline/judge.py",
        "../src/deploydesk/offline/validation.py",
        "../improvement_loop/diagnose.py",
        "../improvement_loop/artifacts.py",
        "../improvement_loop/proposals.py",
        "../improvement_loop/ledger.py",
        "../improvement_loop/improve.py",
        "../improvement_loop/schema.py",
        "../improvement_loop/config.py",
        "../improvement_loop/judge.py",
        "../src/deploydesk/llm.py",
        "../src/deploydesk/obs.py",
        "../src/deploydesk/prompting.py",
        "../src/deploydesk/proposals.py",
        "../src/deploydesk/retrieve.py",
        "../src/deploydesk/retrieval/__init__.py",
        "../src/deploydesk/retrieval/chroma_store.py",
        "../src/deploydesk/retrieval/pgvector_store.py",
        "../src/deploydesk/retrieval/store.py",
        "../src/deploydesk/pgvector_migration.py",
        "../src/deploydesk/tools.py",
        "../src/deploydesk/schema.py",
        "../src/app.py",
        "../src/governance.py",
        "../src/ingest.py",
        "../src/summarize_chunks.py",
        "../src/migrate_pgvector.py",
        "../src/judge.py",
        "../src/validate.py",
    ):
        assert module_path in linked
        assert (ARCHITECTURE_DOC.parent / module_path).is_file()

    assert "Args:" not in text
    assert "Returns:" not in text
    assert "Raises:" not in text
    # why: Compared against rewrapped text so improving the prose cannot fail the test;
    # what is pinned is that obs.py owns log fields for both log lines, not command shims.
    unwrapped = " ".join(text.split())
    assert (
        "writes the HTTP request line and owns the approved fields for it and the "
        "answer-graph trace line" in unwrapped
    )
    assert "`obs.py`, `src/app.py`" not in unwrapped


def test_architecture_doc_links_every_decision_record() -> None:
    """Every numbered decision, excluding the template, has a working Markdown link."""

    section = _section(_doc_text(), "Decision records and further reading")
    linked = set(re.findall(r"\[[^]]+\]\((adr/[^)]+)\)", section))
    expected = {
        f"adr/{path.name}" for path in (PROJECT_ROOT / "docs/adr").glob("[0-9]*.md")
        if path.name != "0000-adr-template.md"
    }
    assert expected
    assert linked == expected


def test_architecture_doc_keeps_the_editable_worksheet_and_legacy_ledger_visible() -> None:
    """Distinguish current worksheet events and plans from the older ledger file."""

    section = " ".join(_section(_doc_text(), "Running the self-improvement loop").split())
    for claim in (
        "Only the decision fields are accepted back",
        "`improvement_loop/data/loop/events.jsonl`",
        "`improvement_loop/data/proposals/`",
        "`ledger.py` handles the earlier `ledger.jsonl` flow",
        "current worksheet flow does not add its events to that older file",
    ):
        assert claim in section


def test_architecture_doc_shows_the_implementer_branch_and_return_check() -> None:
    """Keep the approved brief, protected-file check, and uncommitted result visible."""

    section = " ".join(_section(_doc_text(), "Running the self-improvement loop").split())
    for claim in (
        "Create a clean fix branch and approved brief",
        "Uncommitted patch on the fix branch",
        "Reject protected-file edits and invalid branch state",
        "record the patch and `make check` result",
        "The commands do not commit or merge",
    ):
        assert claim in section


def test_architecture_doc_names_the_shared_model_provider_registry() -> None:
    """Assert the module map keeps the one client-building route visible."""

    text = _doc_text()

    assert "ADR-0022" in text
    assert "adr/0022-runtime-model-provider-registry.md" in text
    module_line = next(line for line in text.splitlines() if "src/deploydesk/llm.py" in line)
    assert "provider registry" in module_line
    for caller_name in ("cli.py", "app.py", "eval.py", "judge.py", "chunk_summaries.py"):
        assert caller_name in module_line


def test_architecture_doc_mentions_every_deploydesk_module_in_maps_or_scenarios() -> None:
    """Draw the review module with the other modules used by live workflows."""

    # why: Only rendered labels count; comments and accessibility text cannot hide missing files.
    visible = "\n".join(
        line for block in _mermaid_blocks(_doc_text()) for line in block.splitlines()
        if not line.strip().startswith(("%%", "accDescr:", "title:"))
    )
    tokens = set(re.findall(r"[\w/]+\.py", visible))
    # why: The guide defines bare file names relative to the live package; the offline
    # package must be explicit so its judge or schema cannot stand in for the live one.
    mentioned = {
        token if token.startswith(("src/", "improvement_loop/"))
        else f"src/{token}" if token.startswith("deploydesk/")
        else f"src/deploydesk/{token}"
        for token in tokens
    }
    modules = list((PROJECT_ROOT / "src/deploydesk").rglob("*.py"))
    modules += list((PROJECT_ROOT / "improvement_loop").glob("*.py"))
    # why: Package markers carry no workflow. Command shims are covered by source links,
    # except the migration entry point retained from the original diagram check.
    expected = {
        path.relative_to(PROJECT_ROOT).as_posix() for path in modules
        if path.name != "__init__.py"
    } | {"src/migrate_pgvector.py"}
    reference = _section(_doc_text(), "Module reference")
    assert "../src/deploydesk/reviewer.py" in reference
    assert "answer.py` calls it" in reference
    assert expected - mentioned == set(), f"modules missing from diagrams: {expected - mentioned}"


def test_architecture_doc_names_the_patch_path_rule_callers() -> None:
    """Assert the artifact helper map names its patch-path rules and direct callers."""

    text = _section(_doc_text(), "Module reference")
    module_line = next(
        line for line in text.splitlines() if "improvement_loop/artifacts.py" in line
    )

    assert "Git patch-file names" in module_line
    assert "frozen eval-data edits" in module_line
    for caller_name in (
        "diagnose.py",
        "improve.py",
        "proposals.py",
        "ledger.py",
        "schema.py",
    ):
        assert caller_name in module_line


def test_architecture_close_stamp_distinguishes_implementation_from_measurement() -> None:
    """Name the completed release and measured reviewer decision for new readers."""
    section = _section(_doc_text(), "Which version of the system this describes")
    unwrapped = " ".join(section.split())
    assert (
        "This guide describes the current checkout. Its measurements were recorded at the "
        "`m6-ring5` tag; moving the prompt text preserved the recorded model requests."
        in unwrapped
    )
    assert "The tagged commit is `a334c80`." in unwrapped
    assert "2026-09-20-t12-reviewer-comparison.md" in section
    assert "review stays off by default" in section
    assert "2026-09-19-deployed.md" in section
    assert "No improvement case has closed end to end" in section
    assert "milestone-07-close-the-loop.md" in section


def test_architecture_saved_review_map_keeps_human_before_proposal() -> None:
    """Keep the saved-input connections and human review before a proposal visible."""
    section = _section(_doc_text(), "Running evaluations and human review")
    block = next(block for block in _mermaid_blocks(section) if "flowchart LR" in block)
    assert set(re.findall(r"(\w+)(?:\[.*?\])? --> (\w+)", block)) == {
        ("Results", "Judge"), ("Results", "Diagnose"), ("Judge", "Diagnose"), ("Diagnose", "Person"),
        ("Person", "Planner"), ("Planner", "Proposal"),
    }
