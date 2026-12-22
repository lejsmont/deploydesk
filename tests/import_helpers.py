"""Read the module names that a Python file imports, for the tests of import rules."""

from __future__ import annotations

import ast


def _imported_module_names(source: str) -> set[str]:
    """Return every module named by an ``import`` or ``from ... import`` statement."""

    names: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            module = "." * node.level + (node.module or "")
            if module:
                names.add(module)
            # why: A from import can name a module as an imported member of its package.
            names.update(module + ("." if node.module else "") + alias.name for alias in node.names)
    return names
