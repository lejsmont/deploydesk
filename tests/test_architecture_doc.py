"""Tests that pin the Ring 3 architecture document contract."""

from __future__ import annotations

import re
from pathlib import Path

from deploydesk.answer import _build_answer_graph

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ARCHITECTURE_DOC = PROJECT_ROOT / "docs" / "ARCHITECTURE.md"

# why: The doc draws LangGraph's `__end__` as a readable node; both sides are renamed before
# comparison so the picture can be legible without misreporting the compiled topology.
TERMINAL_NODE = "done"

_EDGE_PATTERN = re.compile(r"^\s*(\w+)\s*(-->|-\.->|-\..*?\.->)\s*(\w+);?\s*$")
_LIFELINE_PATTERN = re.compile(r"(?:actor|participant)\s+(\w+)")
_GRAPH_PATH_PATTERN = re.compile(r"\*\*Graph path:\*\* `([^`]+)`\.")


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
        r"^### S\d(?: \((?:developer|runtime)\))? - .+?(?=^### S\d|\n## )",
        text,
        flags=re.MULTILINE | re.DOTALL,
    )


def _graph_edges(mermaid_text: str) -> set[str]:
    """Return `source arrow target` statements, ignoring node styling and layout."""

    edges = set()
    for line in mermaid_text.splitlines():
        if "__start__" in line:
            continue
        match = _EDGE_PATTERN.match(line)
        if match is None:
            continue
        source, arrow, target = match.groups()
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
        "diagnose",
        "improve",
        "improvement_proposals",
        "loop",
        "summarize_chunks",
        "validate",
    ):
        shim_text = (PROJECT_ROOT / "src" / f"{module_name}.py").read_text(encoding="utf-8")
        assert f"python3 -m src.{module_name}" in shim_text
        assert "python -m src." not in shim_text


def test_architecture_doc_follows_required_section_order() -> None:
    """Assert the architecture doc keeps the skill-defined section order."""

    headings = re.findall(r"^## .+$", _doc_text(), flags=re.MULTILINE)

    assert headings == [
        "## What it does",
        "## The whole system on one page",
        "## What happens while a user waits (the live request map)",
        "## What happens when nobody is waiting (the offline maps)",
        "## Inside the graph - what each step decides, and why",
        "## Write actions - nothing runs without human approval",
        "## Eight paths through the system, end to end",
        "## Module responsibilities - one line each",
        "## Which version of the system this describes",
    ]


def test_architecture_doc_opens_with_a_whole_system_overview() -> None:
    """Assert the first picture spans the whole system, not just the request path."""

    text = _doc_text()
    overview = _mermaid_blocks(_section(text, "The whole system on one page"))[0]

    assert _mermaid_blocks(text)[0] == overview, "the overview must be the first diagram"
    # why: At this altitude the grouping is what makes it readable; an ungrouped graph of
    # every component is the one-big-graph the skill exists to prevent.
    assert overview.count("subgraph ") >= 2
    # why: The overview earns its place only by showing what the zoomed-in maps cannot -
    # both humans, and the offline work, next to the request path.
    for span in (
        "support agent",
        "billing operator",
        "ingest.py",
        "eval.py",
        "judge.py",
        "diagnose.py",
        "improve.py",
        "improvement_proposals.py",
        "improvement_artifacts.py",
        "loop.py",
        "validation.py",
        "proposals.py",
    ):
        assert span in overview


def test_architecture_doc_live_map_stays_small_and_free_of_plumbing() -> None:
    """Assert the request map keeps to the modules a request actually flows through."""

    live_map = _mermaid_blocks(_section(_doc_text(), "while a user waits"))[0]

    assert live_map.startswith("flowchart LR\n")
    assert len(set(re.findall(r"\b([A-Za-z][A-Za-z0-9]*)\[", live_map))) == 8
    assert "config.py" not in live_map
    assert "embeddings.py" not in live_map
    assert "answer.py compiled LangGraph" in live_map
    assert "gate →" not in live_map


def test_architecture_doc_splits_offline_work_into_small_labelled_maps() -> None:
    """Assert the offline section uses eight readable maps for distinct jobs."""

    offline_maps = _mermaid_blocks(_section(_doc_text(), "when nobody is waiting"))

    assert len(offline_maps) == 8
    for offline_map in offline_maps:
        assert offline_map.startswith("flowchart LR\n")
        # why: A map only stays readable while every arrow can carry a label; that ceiling
        # is what keeps the offline view split instead of growing back into one big graph.
        assert len(set(re.findall(r"\b([A-Za-z][A-Za-z0-9]*)[\[(]", offline_map))) <= 8


def test_architecture_doc_grading_answers_keeps_runner_and_report_edges() -> None:
    """Assert the eval map keeps every runner route and its saved output visible."""

    offline_maps = _mermaid_blocks(_section(_doc_text(), "when nobody is waiting"))
    grading_maps = [block for block in offline_maps if "Cases[(evals/datasets/*.jsonl)]" in block]

    assert len(grading_maps) == 1
    # why: Three consecutive review rounds each accidentally removed one of these edges while
    # restoring another.
    for edge in (
        "Eval -- reload the selected store --> Ingest",
        "Eval -- the same graph a live question uses --> Graph",
        "Eval -- no model at all --> Baseline",
        "Graph -- one prompt per case --> LLM",
        "Graph -- returns --> Schema",
        "Eval -- write scores and per-case evidence --> Reports",
    ):
        assert edge in grading_maps[0]


def test_architecture_doc_records_summary_restart_and_exact_review_text() -> None:
    """Assert the changed paid-run and review flows are visible in the system map."""

    text = _doc_text()

    assert "reads the `.partial` file, checks the full-corpus hash" in text
    assert "skips completed chunks" in text
    assert "Chroma and PostgreSQL loads with local embeddings" in text
    assert "compares the embedding mode and model" in text
    assert "completed load record from either store" in text
    assert "Eval[eval.py] -- read a local-index load record --> Ingest[ingest.py]" in text
    assert "Eval -- read a PostgreSQL load record --> Pgvector[retrieval/pgvector_store.py]" in text
    assert "Pgvector -- return --> LoadRecord" in text
    assert re.search(r"exact\s+retrieved text the answerer saw", text)
    assert "reads the prior paired JSONL file" in text
    assert re.search(r"improved,\s+stayed\s+level, or got worse", text)


def test_architecture_doc_has_one_sequence_diagram_per_scenario() -> None:
    """Assert every scenario diagram is a single readable linear path."""

    text = _doc_text()
    scenario_blocks = _mermaid_blocks(_section(text, "Eight paths"))

    assert len(_mermaid_blocks(text)) == 21
    assert len(scenario_blocks) == 8
    for block in scenario_blocks:
        assert block.startswith("sequenceDiagram\n")
        assert "alt " not in block
        assert "opt " not in block
        # why: mermaid treats a bare `;` as end-of-statement, so one inside a message text
        # silently breaks the whole diagram. This gate is the fix for that class of bug.
        assert ";" not in block, "encode a literal semicolon as #59; instead"
        assert len(_lifelines(block, inside_box=False)) <= 6


def test_architecture_doc_agent_graph_matches_compiled_topology() -> None:
    """Assert the drawn graph has exactly the compiled graph's edges - no more, no fewer."""

    block = _mermaid_blocks(_section(_doc_text(), "Inside the graph"))[0]
    generated = _build_answer_graph().get_graph().draw_mermaid()

    # why: Styling belongs to the document and topology belongs to the code, so only the
    # edge set is compared. Equality in both directions means the doc can neither omit a
    # real edge nor invent one.
    assert _graph_edges(block) == _graph_edges(generated)
    assert "__start__" not in block
    assert "__end__" not in block
    assert TERMINAL_NODE in block
    # why: The generator emits a fill with no text colour, which is unreadable on a dark
    # theme; pinning both properties is what keeps the picture legible either way.
    assert "classDef default fill:" in block
    assert "color:#111827" in block


def test_architecture_doc_glosses_every_router_key() -> None:
    """Assert each conditional edge keeps its one-line plain-language gloss."""

    text = _doc_text()

    for gloss in (
        "`gate`: a read-only question goes to `plan`. A request to change something saves a "
        "pending proposal first. A request that names an unknown tool or hides a write request "
        "in Base64 stops without creating a proposal. Both paths go to `validate`. A blank "
        "question also goes straight to `validate`.",
        "`plan`: picks `retrieve`, `tool`, or `generate` — or goes to `validate` when the "
        "three-action limit is used up.",
        "`act_retrieve` / `act_tool`: an action that works goes to `observe`; a look-up that "
        "raises is caught and goes straight to `validate`.",
        "`validate`: sends a retry back to `plan`, a dead end to `abstain`, or a finished "
        "answer to the end.",
    ):
        assert gloss in text


def test_architecture_doc_explains_how_each_node_decides() -> None:
    """Assert the graph section says what the planner and the answer check actually do."""

    graph_section = _section(_doc_text(), "Inside the graph")

    for node_heading in (
        "### `gate`",
        "### `plan`",
        "### `act_retrieve` and `act_tool`",
        "### `observe`",
        "### `generate`",
        "### `validate`",
        "### `abstain`",
    ):
        assert node_heading in graph_section
    # why: Both steps read as model calls unless the doc says otherwise, and that
    # misreading is what the whole section exists to prevent.
    assert "There is no planner prompt anywhere in this repository" in graph_section
    assert "**Why code and not a model.**" in graph_section
    assert "**Why not a model as the judge.**" in graph_section
    assert "`max_parse_attempts`" in graph_section


def test_architecture_doc_scenarios_have_aligned_examples() -> None:
    """Assert each scenario has exactly one worked example directly below it."""

    scenario_sections = _scenario_sections(_doc_text())

    assert len(scenario_sections) == 8
    for section in scenario_sections:
        assert section.count("```mermaid") == 1
        assert section.count("**Example:**") == 1
        assert section.index("```mermaid") < section.index("**Example:**")


def test_architecture_doc_walks_s1_through_s4_examples_through_agent_nodes() -> None:
    """Assert the worked examples name their concrete compiled-graph routes."""

    text = _doc_text()

    for graph_path in (
        "gate → plan → act_retrieve → observe → plan → generate → validate → END",
        "gate → validate → END",
        "gate → plan → act_tool → observe → plan → act_retrieve → observe → plan → "
        "generate → validate → END",
        "gate → plan → act_tool → validate → END",
        "gate → plan → act_retrieve → observe → plan → generate → validate → plan → "
        "act_retrieve → observe → plan → generate → validate → abstain → END",
    ):
        assert f"**Graph path:** `{graph_path}`." in text


def test_architecture_doc_scenario_lifelines_match_their_graph_paths() -> None:
    """Assert each scenario's drawn graph nodes are the real nodes its route visits."""

    graph_nodes = set(_build_answer_graph().get_graph().nodes)

    for section in _scenario_sections(_doc_text()):
        block = _mermaid_blocks(section)[0]
        drawn = set(_lifelines(block, inside_box=True))
        stated_paths = _GRAPH_PATH_PATTERN.findall(section)

        if not stated_paths:
            # why: A scenario that never enters the graph must not imply it does.
            assert not drawn, "a scenario without a graph path must draw no graph nodes"
            continue

        for path in stated_paths:
            walked_path = {node for node in path.split(" → ") if node != "END"}
            assert walked_path <= graph_nodes, "every stated graph node must be a real node"
        walked = {node for node in stated_paths[0].split(" → ") if node != "END"}
        assert drawn <= graph_nodes, "every drawn lifeline must be a real compiled-graph node"
        assert drawn == walked, "drawn lifelines and the stated graph path must agree"


def test_architecture_doc_links_contracts_instead_of_repeating_them() -> None:
    """Assert module sections link to source docstrings without copying contract blocks."""

    text = _doc_text()

    for module_path in (
        "../src/deploydesk/__init__.py",
        "../src/deploydesk/answer.py",
        "../src/deploydesk/audit.py",
        "../src/deploydesk/auth.py",
        "../src/deploydesk/app.py",
        "../src/deploydesk/cited_chunks.py",
        "../src/deploydesk/chunk_summaries.py",
        "../src/deploydesk/chunk_summary_file.py",
        "../src/deploydesk/config.py",
        "../src/deploydesk/eval.py",
        "../src/deploydesk/evidence.py",
        "../src/deploydesk/embeddings.py",
        "../src/deploydesk/governance.py",
        "../src/deploydesk/ingest.py",
        "../src/deploydesk/judge.py",
        "../src/deploydesk/diagnose.py",
        "../src/deploydesk/improve.py",
        "../src/deploydesk/improvement_artifacts.py",
        "../src/deploydesk/improvement_proposals.py",
        "../src/deploydesk/loop.py",
        "../src/deploydesk/validation.py",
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
        "../src/diagnose.py",
        "../src/improve.py",
        "../src/improvement_proposals.py",
        "../src/loop.py",
        "../src/validate.py",
    ):
        assert module_path in text

    assert "Args:" not in text
    assert "Returns:" not in text
    assert "Raises:" not in text
    assert '**Example:** *"Can I get a refund after 40 days on a renewal?"*' in text
    # why: Compared against rewrapped text so improving the prose cannot fail the test;
    # what is pinned is that obs.py owns log fields for both log lines, not command shims.
    unwrapped = " ".join(text.split())
    assert (
        "`obs.py` owns the approved log fields for the HTTP request line and the "
        "answer-graph trace line." in unwrapped
    )
    assert "`obs.py`, `src/app.py`" not in unwrapped


def test_architecture_doc_states_which_commit_it_describes() -> None:
    """Assert the closing section names a git ref a reader can diff against."""

    version_section = _section(_doc_text(), "Which version of the system this describes")

    assert "m4-ring3" in version_section
    assert "git log m4-ring3..HEAD" in version_section
    assert "dev/skills/update-architecture.md" in version_section


def test_architecture_doc_links_current_cloud_sql_connection_adr() -> None:
    """Assert the architecture map points readers to the active deployment decision."""

    text = _doc_text()

    assert "ADR-0007" in text
    assert "adr/0007-cloud-run-cloud-sql-socket-private-access.md" in text


def test_architecture_doc_links_embedding_mode_decision() -> None:
    """Assert the system map points to the local embedding tradeoff record."""

    text = _doc_text()

    assert "ADR-0008" in text
    assert "adr/0008-local-embedding-model.md" in text


def test_architecture_doc_links_langgraph_orchestration_decision() -> None:
    """Assert the system map links to the graph-adoption tradeoff record."""

    text = _doc_text()

    assert "ADR-0009" in text
    assert "adr/0009-langgraph-orchestrator.md" in text


def test_architecture_doc_links_runtime_validator_decision() -> None:
    """Assert the system map links the validator retry/abstain tradeoff record."""

    text = _doc_text()

    assert "ADR-0011" in text
    assert "adr/0011-runtime-validator.md" in text


def test_architecture_doc_links_write_path_governance_decision() -> None:
    """Assert the system map links the human approval and execute-once decision."""

    text = _doc_text()

    assert "ADR-0010" in text
    assert "adr/0010-write-path-governance.md" in text


def test_architecture_doc_links_governance_schema_migration_decision() -> None:
    """Assert the system map links the decision about running DDL during a request."""

    text = _doc_text()

    assert "ADR-0012" in text
    assert "adr/0012-governance-schema-migration.md" in text


def test_architecture_doc_links_stale_account_data_decision() -> None:
    """Assert the system map links the fixture-date comparison decision."""

    text = _doc_text()

    assert "ADR-0014" in text
    assert "adr/0014-stale-account-data.md" in text


def test_architecture_doc_links_offline_judge_decision() -> None:
    """Assert the system map links the offline judge decision record."""

    text = _doc_text()

    assert "ADR-0015" in text
    assert "adr/0015-offline-llm-judge.md" in text
    assert "ADR-0016" in text
    assert "adr/0016-retrieved-set-judge.md" in text


def test_architecture_doc_links_retrieval_ordering_decisions() -> None:
    """Assert the map links the three accepted retrieval decisions."""

    text = _doc_text()

    assert "ADR-0017" in text
    assert "adr/0017-retrieval-supersession.md" in text
    assert "ADR-0018" in text
    assert "adr/0018-retrieval-rank-fusion.md" in text
    assert "ADR-0019" in text
    assert "adr/0019-chunk-summary-retrieval.md" in text
    assert "ADR-0020" in text
    assert "adr/0020-postgresql-summary-load-record.md" in text
    assert "chroma and postgresql loads with local embeddings" in text.lower()
    assert "hash-mode loads stay plain" in text.lower()


def test_architecture_doc_links_saved_improvement_loop_decisions() -> None:
    """Assert the offline diagnosis and proposal map links every improvement decision record."""

    text = _doc_text()

    assert "ADR-0021" in text
    assert "adr/0021-self-improvement-loop.md" in text
    assert "ADR-0023" in text
    assert "adr/0023-proposal-intent-and-case-views.md" in text
    assert "ADR-0024" in text
    assert "adr/0024-planner-prompt-and-plan-review.md" in text


def test_architecture_doc_keeps_the_editable_worksheet_and_legacy_ledger_visible() -> None:
    """Assert the improvement map names both files a reader must distinguish."""

    offline_maps = _mermaid_blocks(_section(_doc_text(), "when nobody is waiting"))
    improvement_maps = [map_text for map_text in offline_maps if "review-*.yaml" in map_text]

    assert len(improvement_maps) == 1
    improvement_map = improvement_maps[0]
    assert "Review[(dev/loop/review-*.yaml<br/>+ dev/proposals/*)]" in improvement_map
    assert "LegacyLedger[(dev/loop/ledger.jsonl<br/>loop.py)]" in improvement_map


def test_architecture_doc_shows_the_implementer_branch_and_return_check() -> None:
    """Assert the offline map describes the approved-plan hand-off without hiding its check."""

    text = _doc_text()

    assert "fix/&lt;case-id&gt; branch" in text
    assert "returned patch and check" in text
    assert "improve ingest" in text
    assert "ADR-0025" in text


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
    """Assert each module that does work appears in at least one diagram."""

    mermaid_text = "\n".join(_mermaid_blocks(_doc_text()))

    # why: The two package markers are omitted deliberately - they carry no flow, and the
    # orphan node that used to satisfy this list existed only for the test. Both stay
    # pinned by test_architecture_doc_links_contracts_instead_of_repeating_them.
    for module_name in (
        "answer.py",
        "audit.py",
        "auth.py",
        "app.py",
        "cited_chunks.py",
        "chunk_summaries.py",
        "chunk_summary_file.py",
        "cli.py",
        "config.py",
        "embeddings.py",
        "eval.py",
        "evidence.py",
        "governance.py",
        "ingest.py",
        "judge.py",
        "diagnose.py",
        "improve.py",
        "improvement_artifacts.py",
        "improvement_proposals.py",
        "loop.py",
        "validation.py",
        "llm.py",
        "obs.py",
        "proposals.py",
        "retrieve.py",
        "retrieval/chroma_store.py",
        "retrieval/pgvector_store.py",
        "retrieval/store.py",
        "pgvector_migration.py",
        "migrate_pgvector.py",
        "schema.py",
        "tools.py",
    ):
        assert module_name in mermaid_text


def test_architecture_doc_names_the_patch_path_rule_callers() -> None:
    """Assert the artifact helper map names its patch-path rules and direct callers."""

    text = _doc_text()
    module_line = next(
        line for line in text.splitlines() if "src/deploydesk/improvement_artifacts.py" in line
    )

    assert "Git patch-file names" in module_line
    assert "frozen eval-data edits" in module_line
    for caller_name in (
        "eval.py",
        "diagnose.py",
        "improvement_proposals.py",
        "loop.py",
        "schema.py",
    ):
        assert caller_name in module_line
