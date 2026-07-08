"""Tests for the repository quality-gate wiring."""

from __future__ import annotations

import tomllib
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_pyproject_configures_dev_quality_tools() -> None:
    """Assert pyproject names the tools that make the Definition of Done enforceable."""

    pyproject = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"))

    dev_dependencies = pyproject["project"]["optional-dependencies"]["dev"]
    assert any(dependency.startswith("ruff==") for dependency in dev_dependencies)
    assert any(dependency.startswith("mypy==") for dependency in dev_dependencies)
    assert any(dependency.startswith("pytest==") for dependency in dev_dependencies)

    assert pyproject["tool"]["ruff"]["target-version"] == "py312"
    assert pyproject["tool"]["mypy"]["files"] == ["src"]
    assert pyproject["tool"]["pytest"]["ini_options"]["testpaths"] == ["tests"]
    assert pyproject["tool"]["pytest"]["ini_options"]["addopts"] == "-q"


def test_makefile_exposes_definition_of_done_targets() -> None:
    """Assert the named reviewer commands stay present in the Makefile."""

    makefile = (PROJECT_ROOT / "Makefile").read_text(encoding="utf-8")

    assert ".PHONY: test lint typecheck check" in makefile
    assert "test:\n\t$(PYTHON) -m pytest -q" in makefile
    assert "lint:\n\t$(PYTHON) -m ruff check ." in makefile
    assert "typecheck:\n\t$(PYTHON) -m mypy src" in makefile
    assert "check: lint typecheck test" in makefile


def test_readme_documents_quality_gate_commands() -> None:
    """Assert test and check commands are no longer tribal knowledge."""

    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")

    assert "## Running Tests & Checks" in readme
    assert 'python3 -m pip install -e ".[dev]"' in readme
    assert "make check" in readme
    assert "make lint" in readme
    assert "make typecheck" in readme
    assert "make test" in readme
