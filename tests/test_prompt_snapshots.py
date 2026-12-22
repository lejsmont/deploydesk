"""Pin model-call ownership and exact prompt text before templates are introduced."""

from __future__ import annotations

import ast
import json
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

import pytest

from deploydesk import answer, prompting
from deploydesk.offline import chunk_summaries, judge
from tests import prompt_snapshot_cases
from tests.prompt_safety_helpers import PROMPT_BUILDERS
from tests.prompt_snapshot_cases import serialized_prompt_cases

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOTS = Path(__file__).with_name("prompt_snapshots.jsonl")

BUILDER_SOURCES = {
    "answer.draft": ("src/deploydesk/answer.py", "_build_prompt"),
    "answer.revision": ("src/deploydesk/answer.py", "_build_revise_prompt"),
    "answer.repair": ("src/deploydesk/answer.py", "_retry_prompt"),
    "reviewer": ("src/deploydesk/reviewer.py", "_build_prompt"),
    "judge": ("src/deploydesk/offline/judge.py", "_build_prompt"),
    "judge.repair": ("src/deploydesk/offline/judge.py", "_retry_prompt"),
    "summary": ("src/deploydesk/offline/chunk_summaries.py", "_summary_prompt"),
    "loop.meaning": ("improvement_loop/judge.py", "_meaning_prompt"),
    "proposer": ("prompt_loop/propose.py", "_build_prompt"),
    "proposer.repair": ("prompt_loop/propose.py", "_retry_prompt"),
}
ALL_BUILDERS = frozenset(BUILDER_SOURCES)
AGENT_BUILDERS = ALL_BUILDERS - {"loop.meaning"}

# why: The call scan includes the recorder and both provider adapters that forward
# already-built prompts; each transport call still belongs to the caller's builder.
CALL_SITES: dict[tuple[str, str, str], tuple[int, frozenset[str]]] = {
    ("improvement_loop/judge.py", "_answer_meets_requirement", "client.generate"):
        (1, frozenset({"loop.meaning"})),
    ("src/deploydesk/answer.py", "_generate_node", "state['calls'].generate"):
        (1, frozenset({"answer.draft", "answer.revision"})),
    ("src/deploydesk/answer.py", "_validate_generated_answer", "calls.generate"):
        (2, frozenset({"answer.draft", "answer.revision", "answer.repair"})),
    ("src/deploydesk/offline/chunk_summaries.py", "write_model_chunk_summaries", "client.generate"):
        (2, frozenset({"summary"})),
    ("prompt_loop/propose.py", "_generate_reply", "client.generate"):
        (1, frozenset({"proposer", "proposer.repair"})),
    ("src/deploydesk/offline/judge.py", "_generate_verdict", "client.generate"):
        (2, frozenset({"judge", "judge.repair"})),
    ("src/deploydesk/llm.py", "generate", "self._client.messages.create"):
        (1, ALL_BUILDERS),
    ("src/deploydesk/llm.py", "generate", "self._client.chat.completions.create"):
        (1, ALL_BUILDERS),
    ("src/deploydesk/request_calls.py", "generate", "client.generate"):
        (1, frozenset({"answer.draft", "answer.revision", "answer.repair", "reviewer"})),
    ("src/deploydesk/reviewer.py", "review_answer", "calls.generate"):
        (1, frozenset({"reviewer"})),
}


# why: Retests reuse these paid paths. A new caller must name the prompts it can send too.
LOOP_CALL_SITES = {
    ("prompt_loop/answer.py", "main", "write_answers"): frozenset({"answer.draft", "answer.repair"}),
    ("prompt_loop/answer.py", "write_answers", "run_adjudication"): frozenset({"answer.draft", "answer.repair"}),
    ("prompt_loop/judge.py", "main", "write_judgments"): frozenset({"judge", "judge.repair"}),
    ("prompt_loop/judge.py", "write_judgments", "judge_saved_answer"): frozenset({"judge", "judge.repair"}),
    ("prompt_loop/retest.py", "_graded", "answer.write_answers"): frozenset({"answer.draft", "answer.repair"}),
    ("prompt_loop/retest.py", "_graded", "judge.write_judgments"): frozenset({"judge", "judge.repair"}),
    ("prompt_loop/retest.py", "_scored", "evaluation.run_evaluations"): frozenset({"answer.draft", "answer.repair"}),
}


def _production_sources(root: Path) -> Iterator[tuple[Path, ast.Module]]:
    """Read production Python syntax from the agent and offline loop packages."""

    for package in (root / "src", root / "improvement_loop", root / "prompt_loop"):
        if not package.exists():
            continue
        for path in package.rglob("*.py"):
            if "tests" in path.relative_to(package).parts:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            yield path.relative_to(root), tree


def _model_call_sites(root: Path = ROOT) -> Counter[tuple[str, str, str]]:
    """Find client generate and provider create or stream calls, including module-level calls."""

    sites: Counter[tuple[str, str, str]] = Counter()
    for path, tree in _production_sources(root):
        # why: The gateway's .stream() calls read HTTP and Firestore, not a model.
        # test_provider_sdks_are_imported_only_by_the_model_adapter checks that it imports none.
        if path.is_relative_to(Path("src/deploydesk_gateway")):
            continue
        parents = {
            child: parent
            for parent in ast.walk(tree)
            for child in ast.iter_child_nodes(parent)
        }
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
                continue
            if node.func.attr not in {"generate", "create", "stream"}:
                continue
            parent = parents[node]
            while parent is not tree and not isinstance(parent, ast.FunctionDef | ast.AsyncFunctionDef):
                parent = parents[parent]
            function_name = parent.name if isinstance(parent, ast.FunctionDef | ast.AsyncFunctionDef) else "<module>"
            sites[(str(path), function_name, ast.unparse(node.func))] += 1
    return sites


def _provider_importers(root: Path = ROOT) -> set[str]:
    """Find production files that import either configured provider SDK."""

    importers: set[str] = set()
    for path, tree in _production_sources(root):
        for node in ast.walk(tree):
            if isinstance(node, ast.Import) and any(
                alias.name.split(".")[0] in {"anthropic", "openai"} for alias in node.names
            ):
                importers.add(str(path))
            elif isinstance(node, ast.ImportFrom) and node.module is not None and (
                node.module.split(".")[0] in {"anthropic", "openai"}
            ):
                importers.add(str(path))
    return importers


def test_every_model_call_has_a_recorded_prompt_builder() -> None:
    """Fail when a new model call appears without reviewing its builder and snapshots."""

    assert _model_call_sites() == Counter({site: count for site, (count, _) in CALL_SITES.items()})
    assert set(BUILDER_SOURCES.values()) == PROMPT_BUILDERS
    assert set(BUILDER_SOURCES) == {
        builder for _, builders in CALL_SITES.values() for builder in builders
    }


@pytest.mark.parametrize("package", ["src", "prompt_loop"])
def test_new_model_call_is_found_by_inventory_scan(tmp_path: Path, package: str) -> None:
    """Show that an added caller appears even when its prompt builder has another name."""

    module = tmp_path / package / "example.py"
    module.parent.mkdir()
    module.write_text(
        "client.generate('at import')\n"
        "def send_new_request(client, text):\n"
        "    client.generate(text)\n"
        "    client.responses.create(input=text)\n"
        "    return client.messages.stream(text)\n",
        encoding="utf-8",
    )

    assert _model_call_sites(tmp_path) == Counter({
        (f"{package}/example.py", "<module>", "client.generate"): 1,
        (f"{package}/example.py", "send_new_request", "client.generate"): 1,
        (f"{package}/example.py", "send_new_request", "client.responses.create"): 1,
        (f"{package}/example.py", "send_new_request", "client.messages.stream"): 1,
    })


@pytest.mark.parametrize("module_path", ["src/example.py", "src/deploydesk_gateway/example.py"])
def test_provider_sdks_are_imported_only_by_the_model_adapter(tmp_path: Path, module_path: str) -> None:
    """Keep new SDK call paths in the one module covered by the call inventory."""

    assert _provider_importers() == {"src/deploydesk/llm.py"}
    module = tmp_path / module_path
    module.parent.mkdir(parents=True)
    module.write_text("from openai import OpenAI\n", encoding="utf-8")
    assert _provider_importers(tmp_path) == {module_path}


def _assert_saved_prompts_match(actual: str) -> None:
    """Compare whole UTF-8 fixture files, including every prompt character and newline."""

    assert actual == SNAPSHOTS.read_text(encoding="utf-8")


def test_all_rendered_prompts_match_recorded_bytes() -> None:
    """Pin ordinary, marker, and absent-section prompts for every builder."""

    _assert_saved_prompts_match(serialized_prompt_cases())


def test_snapshots_cover_each_builder_marker_and_optional_section() -> None:
    """Require the recorded cases promised by the milestone before any re-recording."""

    prompts = {
        row["case"]: row["prompt"]
        for line in SNAPSHOTS.read_text(encoding="utf-8").splitlines()
        for row in (json.loads(line),)
    }
    names = set(prompts)
    markers = set(
        answer.REVISION_BOUNDARY_MARKERS
        + judge.PROMPT_BOUNDARY_MARKERS
        + chunk_summaries.SUMMARY_PROMPT_MARKERS
        + prompting.PROMPT_MARKERS["proposer_repair"]
    )
    for builder in AGENT_BUILDERS:
        assert f"{builder}/ordinary" in names
        for marker in markers:
            assert f"{builder}/marker_{marker}" in names
    for builder in ("answer.draft", "answer.revision", "answer.repair", "reviewer"):
        for section in ("no_chunks", "no_tools", "no_chunks_or_tools"):
            assert f"{builder}/{section}" in names
    for builder in ("judge", "judge.repair"):
        for section in ("no_chunks", "no_tool_calls", "no_tool_evidence", "no_evidence"):
            assert f"{builder}/{section}" in names
    assert "answer.repair/revision" in names
    assert "judge.repair/cut_off" in names
    for builder, section in (
        ("answer.revision", "proposal"),
        ("answer.repair", "revision_proposal"),
        ("reviewer", "proposal"),
    ):
        assert f"{builder}/{section}" in names
    for builder in ("answer.draft", "answer.revision", "answer.repair", "reviewer", "judge", "judge.repair"):
        assert f"{builder}/two_items" in names
        assert "second policy text" in prompts[f"{builder}/two_items"]
        assert "second account fact" in prompts[f"{builder}/two_items"]
    assert "answer.repair/revision_two_items" in names
    assert "cited_by_agent: yes" in prompts["judge/two_items"]
    assert "cited_by_agent: no" in prompts["judge/two_items"]
    assert "answer needs escalation: true" in prompts["judge/needs_escalation"]
    assert "judge.repair/needs_escalation" in names


def test_duplicate_snapshot_case_name_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    """Reject a repeated name before writing a file that silently drops a prompt."""

    monkeypatch.setattr(prompt_snapshot_cases, "rendered_prompt_cases", lambda: iter((
        ("repeated", "first prompt"), ("repeated", "second prompt"),
    )))
    with pytest.raises(ValueError, match="unique"):
        serialized_prompt_cases()


def test_one_changed_prompt_character_fails_snapshot_check(monkeypatch: pytest.MonkeyPatch) -> None:
    """Show that a one-character builder change fails the same comparison as the gate."""

    original = answer._build_prompt

    def changed_prompt(*args: object, **kwargs: object) -> str:
        """Change one instruction character in the ordinary draft prompt."""

        return original(*args, **kwargs).replace("You are the DeployDesk", "you are the DeployDesk", 1)

    monkeypatch.setattr(answer, "_build_prompt", changed_prompt)
    with pytest.raises(AssertionError):
        _assert_saved_prompts_match(serialized_prompt_cases())


def test_loop_model_call_paths_have_recorded_builders() -> None:
    """Include the retest's reused paid entry points in the prompt inventory."""
    names = {"write_answers", "run_adjudication", "write_judgments", "judge_saved_answer", "run_evaluations"}
    found = set()
    for path, tree in _production_sources(ROOT):
        if path.parts[0] != "prompt_loop":
            continue
        for function in ast.walk(tree):
            if not isinstance(function, ast.FunctionDef):
                continue
            for call in ast.walk(function):
                if isinstance(call, ast.Call) and ast.unparse(call.func).split(".")[-1] in names:
                    found.add((str(path), function.name, ast.unparse(call.func)))
    assert found == set(LOOP_CALL_SITES)
    assert all(builders <= ALL_BUILDERS for builders in LOOP_CALL_SITES.values())
