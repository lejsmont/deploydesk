"""Keep request code and offline commands on their own import paths."""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src" / "deploydesk"
ENTRY_MODULES = {"app", "cli", "ingest", "governance", "pgvector_migration"}


def _module_imports(source: str, module_name: str) -> set[str]:
    """Return DeployDesk names used by absolute or relative Python imports."""
    imports: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imports.update(
                alias.name.removeprefix("deploydesk.") for alias in node.names
                if alias.name.startswith("deploydesk.")
            )
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                # why: An import one level above a nested adapter can also reach offline code.
                parent = module_name.split(".")[:-1]
                prefix = parent[: max(0, len(parent) - node.level + 1)]
                name = ".".join([*prefix, *(node.module or "").split(".")]).strip(".")
            elif node.module == "deploydesk":
                name = ""
            elif node.module and node.module.startswith("deploydesk."):
                name = node.module.removeprefix("deploydesk.")
            else:
                continue
            if name:
                imports.add(name)
            imports.update(f"{name}.{alias.name}".strip(".") for alias in node.names)
    return imports


def _module_paths(package: Path) -> dict[str, Path]:
    """Map package modules to their source files, excluding package markers."""
    return {
        path.relative_to(package).with_suffix("").as_posix().replace("/", "."): path
        for path in package.rglob("*.py") if path.name != "__init__.py"
    }


def _import_errors(package: Path) -> tuple[list[str], list[str]]:
    """Find live modules that import offline code or have no command caller."""
    paths = _module_paths(package)
    modules = set(paths)
    edges = {
        name: _module_imports(path.read_text(encoding="utf-8"), name)
        for name, path in paths.items()
    }
    wrong_imports = sorted(
        name for name, imports in edges.items()
        if not name.startswith("offline.") and any(
            imported == "offline" or imported.startswith("offline.") for imported in imports
        )
    )
    reached = set(ENTRY_MODULES)
    pending = list(ENTRY_MODULES)
    while pending:
        for imported in edges.get(pending.pop(), set()) & modules:
            if imported not in reached:
                reached.add(imported)
                pending.append(imported)
    unused_live = sorted(
        name for name in modules - reached if not name.startswith("offline.")
    )
    return wrong_imports, unused_live


def test_live_modules_do_not_import_offline_code_and_have_a_command_caller() -> None:
    """Catch both directions of drift as soon as a source module is added."""
    assert (PACKAGE / "offline" / "__init__.py").is_file()
    assert ENTRY_MODULES <= _module_paths(PACKAGE).keys(), "every entry must name a source module"
    assert _import_errors(PACKAGE) == ([], [])


def test_new_live_import_of_offline_module_is_found(tmp_path: Path) -> None:
    """Show the guard reports a request module that imports an offline module."""
    package = tmp_path / "deploydesk"
    (package / "offline").mkdir(parents=True)
    (package / "offline" / "eval.py").write_text("", encoding="utf-8")
    (package / "app.py").write_text("from deploydesk.offline.eval import main\n", encoding="utf-8")
    assert _import_errors(package) == (["app"], [])


def test_relative_live_import_of_offline_module_is_found(tmp_path: Path) -> None:
    """Show a nested live module cannot bypass the guard with a relative import."""
    package = tmp_path / "deploydesk"
    (package / "offline").mkdir(parents=True)
    (package / "offline" / "eval.py").write_text("", encoding="utf-8")
    (package / "retrieval").mkdir()
    (package / "retrieval" / "store.py").write_text(
        "from ..offline import eval\n", encoding="utf-8",
    )
    assert _import_errors(package) == (["retrieval.store"], ["retrieval.store"])


def test_new_live_module_without_a_command_caller_is_found(tmp_path: Path) -> None:
    """Show a new unused live module fails the same import graph check."""
    package = tmp_path / "deploydesk"
    package.mkdir()
    (package / "stray.py").write_text("", encoding="utf-8")
    assert _import_errors(package) == ([], ["stray"])
