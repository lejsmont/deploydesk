"""Check which packages may import which, by reading source files without running them.

No ``deploydesk`` module or main-suite test imports ``improvement_loop`` (ADR-0028). No
``deploydesk`` module imports ``prompt_loop``, and ``prompt_loop`` never imports
``improvement_loop`` (ADR-0043). So a break in the parked loop can't stop DeployDesk or the
prompt loop.
"""

from __future__ import annotations

import ast
from collections.abc import Iterable
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
def _imported_module_names(source: str) -> set[str]:
    """Return every module named by an ``import`` or ``from ... import`` statement."""

    names: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            names.add(node.module)
    return names


def _loop_import_offenders(
    paths: Iterable[Path], *, root: Path, package: str,
) -> list[str]:
    """Name files importing the prohibited package or its modules, relative to ``root``."""

    offenders = []
    for path in sorted(paths):
        modules = _imported_module_names(path.read_text(encoding="utf-8"))
        if any(name == package or name.startswith(f"{package}.") for name in modules):
            offenders.append(str(path.relative_to(root)))
    return offenders


def _checked_paths(root: Path) -> tuple[Path, ...]:
    """Include nested agent modules and main-suite helpers in the import check."""

    return (
        *(root / "src" / "deploydesk").rglob("*.py"),
        *(root / "tests").rglob("*.py"),
    )


def test_no_agent_module_imports_the_improvement_loop() -> None:
    """Fail if an agent module or main-suite test imports the loop package."""

    offenders = _loop_import_offenders(
        _checked_paths(PROJECT_ROOT), root=PROJECT_ROOT, package="improvement_loop",
    )
    assert not offenders, f"agent and main-suite tests must not import the loop: {offenders}"


def test_new_main_suite_import_is_found(tmp_path: Path) -> None:
    """Show that one new test importing the loop appears in the guard's result."""

    path = tmp_path / "tests" / "helpers" / "test_new_prompt.py"
    path.parent.mkdir(parents=True)
    path.write_text("from improvement_loop import judge\n", encoding="utf-8")

    assert _loop_import_offenders(
        _checked_paths(tmp_path), root=tmp_path, package="improvement_loop",
    ) == [
        "tests/helpers/test_new_prompt.py",
    ]


def test_no_agent_module_imports_prompt_loop() -> None:
    """Keep the request package usable without prompt-improvement code."""

    offenders = _loop_import_offenders(
        (PROJECT_ROOT / "src" / "deploydesk").rglob("*.py"),
        root=PROJECT_ROOT,
        package="prompt_loop",
    )
    assert not offenders, f"deploydesk must not import prompt_loop: {offenders}"


@pytest.mark.parametrize("source", [
    "import prompt_loop\n",
    "import prompt_loop.history\n",
    "from prompt_loop import history\n",
    "from prompt_loop.history import replay\n",
])
def test_new_agent_prompt_loop_import_is_found(tmp_path: Path, source: str) -> None:
    """Show that package and module imports cannot bypass the request-package check."""

    path = tmp_path / "src" / "deploydesk" / "nested" / "helper.py"
    path.parent.mkdir(parents=True)
    path.write_text(source, encoding="utf-8")

    assert _loop_import_offenders(
        (tmp_path / "src" / "deploydesk").rglob("*.py"), root=tmp_path, package="prompt_loop",
    ) == ["src/deploydesk/nested/helper.py"]


def test_no_prompt_loop_module_imports_improvement_loop() -> None:
    """Keep parked code from becoming a dependency of prompt improvements."""

    offenders = _loop_import_offenders(
        (PROJECT_ROOT / "prompt_loop").rglob("*.py"), root=PROJECT_ROOT, package="improvement_loop",
    )
    assert not offenders, f"prompt_loop must not import improvement_loop: {offenders}"


@pytest.mark.parametrize("source", [
    "import improvement_loop\n",
    "import improvement_loop.judge\n",
    "from improvement_loop import judge\n",
    "from improvement_loop.judge import judge_case\n",
])
def test_new_prompt_loop_improvement_import_is_found(tmp_path: Path, source: str) -> None:
    """Show that nested prompt-loop modules cannot import the parked package."""

    path = tmp_path / "prompt_loop" / "nested" / "helper.py"
    path.parent.mkdir(parents=True)
    path.write_text(source, encoding="utf-8")

    assert _loop_import_offenders(
        (tmp_path / "prompt_loop").rglob("*.py"), root=tmp_path, package="improvement_loop",
    ) == ["prompt_loop/nested/helper.py"]


@pytest.mark.parametrize(("source", "other"), [
    ("deploydesk", "deploydesk_gateway"),
    ("deploydesk_gateway", "deploydesk"),
])
def test_gateway_and_deploydesk_do_not_import_each_other(source: str, other: str) -> None:
    """Keep each server's image free of the other server's libraries."""

    offenders = _loop_import_offenders(
        (PROJECT_ROOT / "src" / source).rglob("*.py"), root=PROJECT_ROOT, package=other,
    )
    assert not offenders, f"{source} imports {other}: {offenders}"
