"""Assert the agent never imports the offline self-improvement loop.

The loop is a separate top-level package (``improvement_loop``) that reuses the agent
but is never on the agent's own import path: running the agent, its quality gate, or its
container must touch no loop code. This test fails if any ``deploydesk`` module imports
``improvement_loop``, so the detachment cannot silently regress.
See docs/adr/0028-detach-self-improvement-loop.md.
"""

from __future__ import annotations

import ast
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PACKAGE_DIR = PROJECT_ROOT / "src" / "deploydesk"


def _imported_module_names(source: str) -> set[str]:
    """Return every module named by an ``import`` or ``from ... import`` statement."""

    names: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            names.add(node.module)
    return names


def test_no_agent_module_imports_the_improvement_loop() -> None:
    """Fail if any file under src/deploydesk imports the loop package."""

    offenders = []
    for path in sorted(PACKAGE_DIR.rglob("*.py")):
        modules = _imported_module_names(path.read_text(encoding="utf-8"))
        if any(
            name == "improvement_loop" or name.startswith("improvement_loop.") for name in modules
        ):
            offenders.append(str(path.relative_to(PROJECT_ROOT)))
    assert not offenders, f"agent modules must not import the loop: {offenders}"
