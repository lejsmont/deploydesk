"""Tests for the repository quality-gate wiring."""

from __future__ import annotations

import os
import re
import subprocess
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
    assert "deploydesk[mcp]" in dev_dependencies
    assert not any(dependency.startswith("mcp==") for dependency in dev_dependencies)
    assert "uv==0.9.21" in dev_dependencies
    assert pyproject["project"]["optional-dependencies"]["mcp"] == ["mcp==2.2.0"]

    assert pyproject["tool"]["ruff"]["target-version"] == "py312"
    assert pyproject["tool"]["mypy"]["files"] == ["src", "improvement_loop"]
    assert pyproject["tool"]["pytest"]["ini_options"]["testpaths"] == ["tests"]
    assert pyproject["tool"]["pytest"]["ini_options"]["addopts"] == "-q"


def test_makefile_exposes_definition_of_done_targets() -> None:
    """Assert the named reviewer commands stay present in the Makefile."""

    makefile = (PROJECT_ROOT / "Makefile").read_text(encoding="utf-8")

    phony_line = next(line for line in makefile.splitlines() if line.startswith(".PHONY:"))
    for target in (
        "test",
        "migrate-governance",
        "eval-live",
        "lock",
        "lock-check",
        "lint",
        "typecheck",
        "diagrams",
        "check",
        "improvement-test",
        "improvement-check",
    ):
        assert target in phony_line.split()
    # why: the loop's closed-case regression left the agentic gate; it now has its own target.
    assert "test:\n\t$(PYTHON) -m pytest -q\n" in makefile
    assert "src.improve regression" not in makefile
    assert (
        "improvement-test:\n\t$(PYTHON) -m pytest -q improvement_loop/tests\n"
        "\t$(PYTHON) -m improvement_loop.improve regression"
    ) in makefile
    assert "migrate-governance:\n\t$(PYTHON) -m src.governance" in makefile
    assert (
        "eval-live:\n\tEMBEDDINGS=local VECTOR_STORE=chroma $(PYTHON) -m src.eval "
        '--runner product_live --report --dataset "$(EVAL_DATASET)"'
    ) in makefile
    assert "lint:\n\t$(PYTHON) -m ruff check ." in makefile
    assert "lock:\n\t$(PYTHON) -m uv lock" in makefile
    assert "lock-check:\n\t$(PYTHON) -m uv lock --check" in makefile
    assert "typecheck:\n\t$(PYTHON) -m mypy src" in makefile
    assert "diagrams:\n\t@test -d" in makefile
    assert "\t@node dev/skills/mermaid-c4/tools/verify.mjs $(DIAGRAM_SOURCES)" in makefile
    check_line = next(line for line in makefile.splitlines() if line.startswith("check:"))
    check_dependencies = check_line.split(":", maxsplit=1)[1].split()
    assert check_dependencies == ["lock-check", "lint", "typecheck", "test", "diagrams"]
    assert "eval-live" not in check_dependencies


def test_improvement_check_runs_loop_tests_once_with_a_coverage_floor() -> None:
    """The loop gate checks 99% source coverage before the closed-case regression."""

    makefile = (PROJECT_ROOT / "Makefile").read_text(encoding="utf-8")
    recipe = makefile.split("improvement-check:\n", 1)[1].split("\n\n", 1)[0]

    assert "mktemp -d" in recipe
    assert 'COVERAGE_FILE="$$coverage_dir/.coverage"' in recipe
    assert "trap 'rm -rf \"$$coverage_dir\"' EXIT" in recipe
    assert recipe.count("-m pytest -q improvement_loop/tests") == 1
    coverage_run = (
        "-m coverage run --source=improvement_loop -m pytest -q improvement_loop/tests"
    )
    coverage_report = (
        "-m coverage report --include='improvement_loop/*' "
        "--omit='improvement_loop/tests/*' --fail-under=99 --precision=2"
    )
    regression = "-m improvement_loop.improve regression"
    assert coverage_run in recipe
    assert coverage_report in recipe
    assert regression in recipe
    assert recipe.index(coverage_run) < recipe.index(coverage_report) < recipe.index(regression)
    assert "$(MAKE) improvement-test" not in recipe


def test_ci_runs_the_canonical_quality_gate_on_push_and_pull_request() -> None:
    """Assert CI installs the project and invokes the same local Definition of Done gate."""

    workflow = (PROJECT_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")

    assert "push:" in workflow
    assert "pull_request:" in workflow
    assert 'python-version: "3.12"' in workflow
    assert 'python -m pip install -e ".[dev]"' in workflow
    assert 'node-version: "22"' in workflow
    assert "cache: npm" in workflow
    assert "cache-dependency-path: dev/skills/mermaid-c4/package-lock.json" in workflow
    assert "path: ~/.cache/puppeteer" in workflow
    assert "npm ci --prefix dev/skills/mermaid-c4" in workflow
    assert 'sudo env "PATH=$PATH" PUPPETEER_CACHE_DIR="$HOME/.cache/puppeteer" npx --prefix dev/skills/mermaid-c4 puppeteer browsers install chrome --install-deps' in workflow
    assert workflow.index("npm ci") < workflow.index("run: make check")
    assert [line.strip() for line in workflow.splitlines() if line.strip().startswith("run:")] == [
        'run: python -m pip install -e ".[dev]"',
        "run: |",
        "run: make check",
        "run: make improvement-check",
    ]
    install_commands = workflow.split("        run: |\n", 1)[1].split("\n      - ", 1)[0]
    assert [line.strip() for line in install_commands.splitlines()] == [
        "npm ci --prefix dev/skills/mermaid-c4",
        'sudo env "PATH=$PATH" PUPPETEER_CACHE_DIR="$HOME/.cache/puppeteer" npx --prefix dev/skills/mermaid-c4 puppeteer browsers install chrome --install-deps',
    ]
    # why: CI must contain only the reviewed setup and local gates; a new paid command or
    # credential reference needs a reviewed diff before it can run on push.
    assert re.search(r"\bsecrets\b", workflow, flags=re.IGNORECASE) is None


def test_makefile_exposes_compose_backed_pgvector_tests() -> None:
    """Assert the real-server pgvector regression has a canonical local command."""

    makefile = (PROJECT_ROOT / "Makefile").read_text(encoding="utf-8")

    phony_line = next(line for line in makefile.splitlines() if line.startswith(".PHONY:"))
    assert "test-pgvector" in phony_line.split()
    assert "stop-pgvector" in phony_line.split()
    assert "PGVECTOR_REPORT_DIR ?= /tmp/deploydesk-pgvector-reports" in makefile
    assert "docker compose --project-name $(PGVECTOR_COMPOSE_PROJECT) up --detach --wait db" in makefile
    assert (
        "stop-pgvector:\n\tdocker compose --project-name $(PGVECTOR_COMPOSE_PROJECT) down"
        in makefile
    )
    assert "DATABASE_URL=$(PGVECTOR_DATABASE_URL) $(PYTHON) -m src.governance" in makefile
    assert "DATABASE_URL=$(PGVECTOR_DATABASE_URL) $(PYTHON) -m pytest -q -m requires_database_url" in makefile
    assert (
        "EMBEDDINGS=local VECTOR_STORE=pgvector DATABASE_URL=$(PGVECTOR_DATABASE_URL) "
        "$(PYTHON) -m src.ingest"
    ) in makefile
    assert (
        "EMBEDDINGS=local VECTOR_STORE=pgvector DATABASE_URL=$(PGVECTOR_DATABASE_URL) "
        "$(PYTHON) -m src.eval --runner product_mock --report "
        "--report-dir $(PGVECTOR_REPORT_DIR)"
    ) in makefile


def test_readme_documents_quality_gate_commands() -> None:
    """Assert test and check commands are no longer tribal knowledge."""

    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")

    assert "## Test option 1 — The standard check" in readme
    assert 'python3 -m pip install -e ".[dev]"' in readme
    assert "make check" in readme
    assert "make lint" in readme
    assert "make typecheck" in readme
    assert "make test" in readme
    assert "make diagrams" in readme


def test_agent_skill_list_names_existing_files() -> None:
    """Keep the review skill and the other named procedures reachable."""

    agents = (PROJECT_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    skill_list = agents.split("## Skills (load on demand)", maxsplit=1)[1]
    paths = re.findall(r"`(dev/skills/[^`]+\.md)`", skill_list)
    assert "dev/skills/pre-publication-review.md" in paths
    assert all((PROJECT_ROOT / path).is_file() for path in paths)


def test_eval_live_selects_default_or_requested_dataset() -> None:
    """Verify Make selects the agent default or the requested comparison file.

    Dry-run expansion checks the paid command without making a model call.
    """
    environment = {key: value for key, value in os.environ.items() if key != "EVAL_DATASET"}
    for dataset in (None, "evals/datasets/comparison_53.jsonl"):
        selected_environment = dict(environment)
        if dataset is not None:
            selected_environment["EVAL_DATASET"] = dataset
        command = subprocess.run(
            ["make", "-n", "eval-live"],
            cwd=PROJECT_ROOT,
            env=selected_environment,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        expected = dataset or "evals/datasets/ring1_cases.jsonl"
        assert f'--dataset "{expected}"' in command
