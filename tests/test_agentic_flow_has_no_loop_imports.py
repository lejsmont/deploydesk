"""Assert the agent and its main test suite never import the improvement loop.

The loop is a separate top-level package (``improvement_loop``) that reuses the agent
but is never on the agent's own import path: running the agent, its quality gate, or its
container must touch no loop code. This test reads source files under ``src/deploydesk``
and ``tests`` so neither the app nor ``make check`` loads the loop package.
See docs/adr/0028-detach-self-improvement-loop.md.
"""

from __future__ import annotations

import ast
from collections.abc import Iterable
from pathlib import Path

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


def _loop_import_offenders(paths: Iterable[Path], *, root: Path) -> list[str]:
    """Name source files that import the loop package, relative to the scan root."""

    offenders = []
    for path in sorted(paths):
        modules = _imported_module_names(path.read_text(encoding="utf-8"))
        if any(
            name == "improvement_loop" or name.startswith("improvement_loop.") for name in modules
        ):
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

    offenders = _loop_import_offenders(_checked_paths(PROJECT_ROOT), root=PROJECT_ROOT)
    assert not offenders, f"agent and main-suite tests must not import the loop: {offenders}"


def test_new_main_suite_import_is_found(tmp_path: Path) -> None:
    """Show that one new test importing the loop appears in the guard's result."""

    path = tmp_path / "tests" / "helpers" / "test_new_prompt.py"
    path.parent.mkdir(parents=True)
    path.write_text("from improvement_loop import judge\n", encoding="utf-8")

    assert _loop_import_offenders(_checked_paths(tmp_path), root=tmp_path) == [
        "tests/helpers/test_new_prompt.py",
    ]
