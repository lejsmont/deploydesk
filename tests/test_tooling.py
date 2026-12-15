"""Tests for the repository quality-gate wiring."""

from __future__ import annotations

import ast
import os
import re
import subprocess
import tomllib
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RUNNING = PROJECT_ROOT / "docs/running.md"


def test_make_subprocess_commands_disable_directory_messages() -> None:
    """Require ``--no-print-directory`` in every make command that a test runs.

    When one make runs inside another, the newer make on CI prints directory lines around the
    output. GNU Make 3.81 on a Mac doesn't, so an exact output check passed locally and failed on CI.
    """

    missing = []
    for directory in (PROJECT_ROOT / "tests", PROJECT_ROOT / "prompt_loop" / "tests"):
        for path in sorted(directory.rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            # why: Inspect argument lists even when a test saves one before passing it to subprocess.
            for node in ast.walk(tree):
                if not isinstance(node, ast.List | ast.Tuple) or not node.elts:
                    continue
                first = node.elts[0]
                if not isinstance(first, ast.Constant) or first.value != "make":
                    continue
                if not any(isinstance(arg, ast.Constant) and arg.value == "--no-print-directory"
                           for arg in node.elts):
                    missing.append(f"{path.relative_to(PROJECT_ROOT)}:{node.lineno}")
    assert not missing, "Make commands need --no-print-directory:\n" + "\n".join(missing)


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
    assert pyproject["tool"]["mypy"]["files"] == ["src", "improvement_loop", "prompt_loop"]
    assert pyproject["tool"]["pytest"]["ini_options"]["testpaths"] == ["tests", "prompt_loop/tests"]
    assert pyproject["tool"]["pytest"]["ini_options"]["addopts"] == "-q"


def test_makefile_exposes_definition_of_done_targets() -> None:
    """Assert the named reviewer commands stay present in the Makefile."""

    makefile = (PROJECT_ROOT / "Makefile").read_text(encoding="utf-8")

    phony_line = next(line for line in makefile.splitlines() if line.startswith(".PHONY:"))
    for target in (
        "install",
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
    assert "TEST_COMMAND = $(PYTHON) -m pytest -q\n" in makefile
    assert "test:\n\t$(TEST_COMMAND)\n" in makefile
    recorder = makefile.split("record-prompts:\n", 1)[1].split("\n\n", 1)[0]
    assert recorder == "\t$(PYTHON) -m tests.record_prompt_snapshots"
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
    assert "lint:\n\t$(PYTHON) -m ruff check --no-cache ." in makefile
    assert "lock:\n\t$(PYTHON) -m uv lock" in makefile
    assert "lock-check:\n\t$(PYTHON) -m uv lock --check" in makefile
    assert "typecheck:\n\t$(PYTHON) -m mypy src" in makefile
    assert "\t$(PYTHON) -m mypy prompt_loop --exclude 'prompt_loop/tests/'" in makefile
    assert "diagrams:\n\t@test -d" in makefile
    assert "\t@node dev/skills/mermaid-c4/tools/verify.mjs $(DIAGRAM_SOURCES)" in makefile
    check_line = next(line for line in makefile.splitlines() if line.startswith("check: lock-check"))
    check_dependencies = check_line.split(":", maxsplit=1)[1].split()
    assert check_dependencies == ["lock-check", "lint", "typecheck", "test", "diagrams", "demo-site-check"]
    assert "eval-live" not in check_dependencies


def test_make_install_syncs_development_tools_from_current_lock() -> None:
    """Require an exact sync from a current lock into the selected environment."""

    makefile = (PROJECT_ROOT / "Makefile").read_text(encoding="utf-8")
    recipe = makefile.split("\ninstall:\n", maxsplit=1)[1].split("\n\n", maxsplit=1)[0]

    assert (
        '\tUV_PROJECT_ENVIRONMENT="$$venv" "$(PYTHON)" -m uv sync --locked --extra dev '
        in recipe
    ), "make install must sync the development tools from a current uv.lock"
    assert "--inexact" not in recipe.split(), "make install must use uv's exact sync"


def test_check_runs_application_tests_once_with_a_coverage_floor() -> None:
    """Require 98.50% statement coverage across DeployDesk, the gateway and the prompt loop."""

    makefile = (PROJECT_ROOT / "Makefile").read_text(encoding="utf-8")
    command = makefile.split("check: TEST_COMMAND = ", 1)[1].split("\n\n", 1)[0]

    assert "set -eu" in command
    assert "mktemp -d" in command
    assert 'COVERAGE_FILE="$$coverage_dir/.coverage"; export COVERAGE_FILE' in command
    assert "trap 'rm -rf \"$$coverage_dir\"' EXIT" in command
    assert command.count("-m pytest -q") == 1
    coverage_run = "-m coverage run --source=src,prompt_loop -m pytest -q"
    coverage_report = (
        "-m coverage report --include='src/deploydesk/*,src/deploydesk_gateway/*,prompt_loop/*' "
        "--omit='prompt_loop/tests/*' --fail-under=98.50 --precision=2"
    )
    assert coverage_run in command
    assert coverage_report in command
    assert command.index(coverage_run) < command.index(coverage_report)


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
    assert 'node-version: "22"' in workflow
    assert "cache: npm" in workflow
    assert "cache-dependency-path: |\n            dev/skills/mermaid-c4/package-lock.json\n" in workflow
    assert "            dev/demo-site/checks/package-lock.json\n" in workflow
    assert "            dev/demo-design/hosting/package-lock.json\n" in workflow
    assert "path: ~/.cache/puppeteer" in workflow
    assert "npm ci --prefix dev/skills/mermaid-c4" in workflow
    assert 'sudo env "PATH=$PATH" PUPPETEER_CACHE_DIR="$HOME/.cache/puppeteer" npx --prefix dev/skills/mermaid-c4 puppeteer browsers install chrome --install-deps' in workflow
    assert workflow.index("npm ci") < workflow.index("run: make check")
    check_job, secrets_job = workflow.split("\n  secrets:\n", maxsplit=1)
    assert [line.strip() for line in check_job.splitlines() if line.strip().startswith("run:")] == [
        "run: python -m venv .venv && make install",
        "run: |",
        "run: make check",
    ], "CI must use make install before running the quality gate"
    install_commands = workflow.split("        run: |\n", 1)[1].split("\n      - ", 1)[0]
    assert [line.strip() for line in install_commands.splitlines()] == [
        "npm ci --prefix dev/skills/mermaid-c4",
        "npm ci --prefix dev/demo-site/checks",
        "npm ci --prefix dev/demo-design/hosting",
        'sudo env "PATH=$PATH" PUPPETEER_CACHE_DIR="$HOME/.cache/puppeteer" npx --prefix dev/skills/mermaid-c4 puppeteer browsers install chrome --install-deps',
    ]
    # why: A stored credential in CI needs a reviewed diff before a job can read it.
    assert re.search(r"\$\{\{[^}]*\bsecrets\b", workflow, flags=re.IGNORECASE) is None
    assert "secrets: inherit" not in workflow
    # why: The secret job must fetch old commits and run the same redacted command a person runs.
    assert "fetch-depth: 0" in secrets_job
    assert [line.strip() for line in secrets_job.splitlines() if line.strip().startswith("run:")] == [
        "run: |",
        "run: make secrets-scan",
    ]
    secrets_install = secrets_job.split("        run: |\n", 1)[1].split("\n      - ", 1)[0]
    assert [
        line.strip()
        for line in secrets_install.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ] == [
        'archive="$RUNNER_TEMP/gitleaks_8.30.1_linux_x64.tar.gz"',
        "curl --fail --location --silent --show-error \\",
        '--output "$archive" \\',
        "https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz",
        "printf '%s  %s\\n' \\",
        "'551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb' \\",
        '"$archive" | sha256sum --check --status',
        'tar -xzf "$archive" -C "$RUNNER_TEMP" gitleaks',
        'echo "$RUNNER_TEMP" >> "$GITHUB_PATH"',
    ]
    makefile = (PROJECT_ROOT / "Makefile").read_text(encoding="utf-8")
    assert 'gitleaks git --redact --no-banner --verbose --log-opts="--all" .' in makefile


def test_gitleaks_allowlist_matches_only_the_http_key_placeholder() -> None:
    """Require default rules and one exact sample value; reject broader allowlists."""

    config = tomllib.loads((PROJECT_ROOT / ".gitleaks.toml").read_text(encoding="utf-8"))

    assert set(config) == {"extend", "allowlists"}
    assert config["extend"] == {"useDefault": True}
    assert len(config["allowlists"]) == 1
    allowlist = config["allowlists"][0]
    assert set(allowlist) == {"description", "regexTarget", "regexes"}
    assert "README.md" in allowlist["description"]
    assert ".env.example" in allowlist["description"]
    assert allowlist["regexTarget"] == "secret"
    assert allowlist["regexes"] == ["^replace-with-your-http-api-key$"]


def test_makefile_exposes_compose_backed_pgvector_tests() -> None:
    """Assert the real-server pgvector regression has a canonical local command."""

    makefile = (PROJECT_ROOT / "Makefile").read_text(encoding="utf-8")

    phony_line = next(line for line in makefile.splitlines() if line.startswith(".PHONY:"))
    assert "test-pgvector" in phony_line.split()
    assert "index-parity" in phony_line.split()
    assert "stop-pgvector" in phony_line.split()
    assert "PGVECTOR_REPORT_DIR ?= /tmp/deploydesk-pgvector-reports" in makefile
    assert "test-pgvector: export DATABASE_URL := $(PGVECTOR_DATABASE_URL)" in makefile
    assert "index-parity: export DATABASE_URL := $(PGVECTOR_CONTAINER_DATABASE_URL)" in makefile
    parity_recipe = makefile.split("\nindex-parity:\n", 1)[1].split("\n\n", 1)[0]
    assert "$(start_pgvector)" in parity_recipe
    assert (
        '$(PYTHON) -m src.index_parity --pgvector-network="$${PGVECTOR_COMPOSE_PROJECT}_default"'
        in parity_recipe
    )
    assert 'docker compose --project-name "$$PGVECTOR_COMPOSE_PROJECT" up --detach --wait db' in makefile
    assert (
        'stop-pgvector:\n\tdocker compose --project-name "$$PGVECTOR_COMPOSE_PROJECT" down'
        in makefile
    )
    assert "$(PYTHON) -m src.governance" in makefile
    assert "$(PYTHON) -m pytest -q -m requires_database_url" in makefile
    assert (
        "EMBEDDINGS=local VECTOR_STORE=pgvector "
        "$(PYTHON) -m src.ingest"
    ) in makefile
    assert (
        "EMBEDDINGS=local VECTOR_STORE=pgvector "
        "$(PYTHON) -m src.eval --runner product_mock --report "
        "--report-dir $(PGVECTOR_REPORT_DIR)"
    ) in makefile


def test_makefile_exports_recording_settings_without_shell_expansion() -> None:
    """Require the Make target to pass the question and retry reason as environment values."""

    makefile = (PROJECT_ROOT / "Makefile").read_text(encoding="utf-8")
    assert ".PHONY: demo-record" in makefile
    for name in (
        "QUESTION", "CONFIRM", "AGAIN", "STAND_IN", "PGVECTOR_DATABASE_URL",
        "PGVECTOR_CONTAINER_DATABASE_URL", "PGVECTOR_COMPOSE_PROJECT",
    ):
        assert f"demo-record: export {name} := $({name})" in makefile
    recipe = makefile.split("\ndemo-record:\n", 1)[1].split("\n\n", 1)[0]
    assert recipe == "\t@$(PYTHON) -m src.demo_record"


def test_makefile_demo_data_runs_the_offline_command() -> None:
    """Require make demo-data to call the command shim."""

    makefile = (PROJECT_ROOT / "Makefile").read_text(encoding="utf-8")
    assert any("demo-data" in line.split()[1:] for line in makefile.splitlines() if line.startswith(".PHONY:"))
    recipe = makefile.split("\ndemo-data:\n", 1)[1].split("\n\n", 1)[0]
    assert recipe == "\t@$(PYTHON) -m src.demo_data"


def test_running_documents_quality_gate_commands() -> None:
    """Assert test and check commands are no longer tribal knowledge."""

    running = RUNNING.read_text(encoding="utf-8")

    assert "## Test option 1 — The standard check" in running
    assert "\nmake install\n" in running
    assert 'pip install -e ".[dev]"' not in running, "The running guide must use the locked install"
    assert "make check" in running
    assert "make lint" in running
    assert "make typecheck" in running
    assert "make test" in running
    assert "make diagrams" in running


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
    for dataset in (None, "evals/datasets/fresh_adjudication.jsonl"):
        selected_environment = dict(environment)
        if dataset is not None:
            selected_environment["EVAL_DATASET"] = dataset
        command = subprocess.run(
            ["make", "--no-print-directory", "-n", "eval-live"],
            cwd=PROJECT_ROOT,
            env=selected_environment,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        expected = dataset or "evals/datasets/golden_53.jsonl"
        assert f'--dataset "{expected}"' in command
