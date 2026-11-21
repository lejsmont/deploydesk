"""Tests for Docker packaging and runtime environment documentation."""

from __future__ import annotations

import ast
import importlib
import shlex
from pathlib import Path, PurePosixPath

from conftest import LOCAL_RUNTIME_ENVIRONMENT_VARIABLES

from tests.documentation_text import collapse_whitespace

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RUNNING = PROJECT_ROOT / "docs/running.md"


def _runtime_environment_names() -> set[str]:
    """Return literal environment names read by product and improvement Python modules.

    Returns:
        Names passed to ``os.environ.get`` or DeployDesk's configuration helpers.
    """

    names: set[str] = set()
    package_directories = (
        PROJECT_ROOT / "src" / "deploydesk",
        PROJECT_ROOT / "improvement_loop",
        PROJECT_ROOT / "prompt_loop",
    )
    for package_directory in package_directories:
        # why: Importing every module can run dependency setup; syntax parsing finds names without
        # executing application code.
        for source_file in package_directory.rglob("*.py"):
            if "tests" in source_file.relative_to(package_directory).parts:
                continue
            module = ast.parse(source_file.read_text(encoding="utf-8"))
            for node in ast.walk(module):
                if not isinstance(node, ast.Call) or not node.args:
                    continue
                name = node.args[0]
                if not isinstance(name, ast.Constant) or not isinstance(name.value, str):
                    continue
                function = node.func
                reads_environment = (
                    isinstance(function, ast.Name)
                    and function.id.startswith("_configured_")
                ) or (
                    isinstance(function, ast.Attribute)
                    and function.attr == "get"
                    and isinstance(function.value, ast.Attribute)
                    and function.value.attr == "environ"
                    and isinstance(function.value.value, ast.Name)
                    and function.value.value.id == "os"
                )
                if reads_environment:
                    names.add(name.value)
    return names


def test_dockerfile_uses_slim_python_and_env_port() -> None:
    """Assert the container starts the FastAPI app on the platform-provided port."""

    dockerfile = (PROJECT_ROOT / "Dockerfile").read_text(encoding="utf-8")

    assert "FROM python:3.12-slim" in dockerfile
    assert "PORT=8080" in dockerfile
    assert "from deploydesk.ingest import ingest_corpus; ingest_corpus()" in dockerfile
    assert "PYTHONPATH" not in dockerfile
    assert "uvicorn deploydesk.app:app --host 0.0.0.0 --port ${PORT:-8080}" in dockerfile
    assert ".env" not in dockerfile


def test_dockerfile_syncs_runtime_packages_from_current_lock() -> None:
    """Require the image to install runtime packages from a current lock into a root-owned path."""

    dockerfile = (PROJECT_ROOT / "Dockerfile").read_text(encoding="utf-8")
    sync_line = next(
        (line for line in dockerfile.splitlines()
         if line.lstrip().startswith("&& ") and " -m uv sync " in line),
        "",
    )

    assert sync_line, "The image must sync runtime packages with uv"
    command = shlex.split(sync_line.removesuffix("\\"))
    sync_args = command[command.index("sync") + 1:]
    assert {"--locked", "--no-editable"} <= set(sync_args)
    assert dockerfile.index("COPY pyproject.toml uv.lock ./") < dockerfile.index(sync_line)
    assert not {"--extra", "--all-extras"}.intersection(arg.partition("=")[0] for arg in sync_args), (
        "The image must omit optional extras, including the development tools"
    )
    environment = PurePosixPath(command[1].removeprefix("UV_PROJECT_ENVIRONMENT="))
    assert environment.is_absolute() and not environment.is_relative_to("/app"), (
        "The server user owns /app, so install packages outside it"
    )
    assert f'ENV PATH="{environment}/bin:$PATH"' in dockerfile, (
        "The image must run Python from the environment that uv synced"
    )


def test_dockerfile_runs_runtime_as_non_root_app_user() -> None:
    """Assert build-time ingest and runtime server do not run as uid 0."""

    dockerfile = (PROJECT_ROOT / "Dockerfile").read_text(encoding="utf-8")

    assert "useradd --system --gid app --home-dir /app --shell /usr/sbin/nologin app" in dockerfile
    assert "chown -R app:app /app" in dockerfile
    assert "USER app" in dockerfile
    assert dockerfile.index("chown -R app:app /app") < dockerfile.index("USER app")
    assert dockerfile.index("USER app") < dockerfile.index("from deploydesk.ingest import ingest_corpus")
    assert dockerfile.index("USER app") < dockerfile.index("uvicorn deploydesk.app:app")


def test_dockerfile_fetches_local_embedding_model_before_ingesting_corpus() -> None:
    """Assert the image owns one cache used by build-time ingest and runtime queries."""

    dockerfile = (PROJECT_ROOT / "Dockerfile").read_text(encoding="utf-8")
    fetch_command = (
        'from deploydesk.embeddings import configured_embedder; '
        'configured_embedder(allow_model_download=True)'
    )
    ingest_command = "from deploydesk.ingest import ingest_corpus; ingest_corpus()"

    assert "EMBEDDINGS=local" in dockerfile
    assert "EMBEDDING_MODEL_CACHE=/app/.fastembed" in dockerfile
    assert dockerfile.index("COPY data ./data") < dockerfile.index("USER app")
    assert dockerfile.index("USER app") < dockerfile.index(fetch_command)
    assert dockerfile.index(fetch_command) < dockerfile.index(ingest_command)


def test_dockerfile_model_fetch_is_a_required_build_step() -> None:
    """Assert a model-download failure stops the image build before corpus ingestion."""

    dockerfile = (PROJECT_ROOT / "Dockerfile").read_text(encoding="utf-8")
    fetch_line = next(
        line
        for line in dockerfile.splitlines()
        if "configured_embedder(allow_model_download=True)" in line
    )

    assert fetch_line.startswith("RUN python -c ")
    assert "||" not in fetch_line


def test_container_asgi_target_imports_installed_package_module() -> None:
    """Assert the Docker command points at an importable package ASGI app."""

    module_name, attribute = "deploydesk.app:app".split(":")
    module = importlib.import_module(module_name)

    assert getattr(module, attribute).title == "DeployDesk"


def test_dockerignore_excludes_local_state_and_secrets() -> None:
    """Assert local caches, vector stores, and dotenv files stay out of build context."""

    dockerignore = (PROJECT_ROOT / ".dockerignore").read_text(encoding="utf-8")

    for pattern in [
        ".venv/",
        ".chroma/",
        ".fastembed/",
        ".env",
        ".env.*",
        ".git/",
        "build/",
        "tests/",
        "evals/reports/",
    ]:
        assert pattern in dockerignore
    assert "! .env.example" not in dockerignore
    assert "!.env.example" in dockerignore


def test_gitignore_excludes_local_model_artifacts() -> None:
    """Assert downloaded local embedding models cannot enter source control."""

    gitignore = (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8")

    assert ".fastembed/" in gitignore


def test_env_example_documents_runtime_env_without_real_secrets() -> None:
    """Assert the sample env file is the complete safe runtime contract."""

    env_example = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")

    assert _runtime_environment_names() <= LOCAL_RUNTIME_ENVIRONMENT_VARIABLES
    # why: Docker's shell expands PORT, so Python source scanning cannot find this setting.
    assert "PORT" in LOCAL_RUNTIME_ENVIRONMENT_VARIABLES
    assert "replace-with" in env_example
    assert "sk-" not in env_example
    assert "sk-ant-" not in env_example
    assert "checked model-written answers and model-chosen handoffs use review" in env_example
    assert "Code-decided handoffs return without a reviewer call" in env_example
    assert "Nothing in the request path calls it yet" not in env_example


def test_running_documents_pgvector_container_ingest_step() -> None:
    """Assert pgvector container users are told to populate the served store."""

    running = RUNNING.read_text(encoding="utf-8")
    docker_section = running.split("## Option 3 — Run it in Docker", maxsplit=1)[1]
    docker_section = docker_section.split("## Option 4 — Run it on Google Cloud Run", maxsplit=1)[0]

    assert (
        "EMBEDDINGS=local VECTOR_STORE=pgvector DATABASE_URL=<your-postgres-url> "
        "python3 -m src.ingest"
    ) in docker_section.splitlines()


def test_running_prepares_private_cloud_run_deploy_with_primary_secret() -> None:
    """Assert the prepared deploy uses the socket connector, primary key, and private access."""

    running = RUNNING.read_text(encoding="utf-8")
    cloud_run_section = running.split("## Option 4 — Run it on Google Cloud Run", maxsplit=1)[1]
    # why: Free image checks can precede the deploy command in this option.
    commands = (
        block.split("```", maxsplit=1)[0]
        for block in cloud_run_section.split("```bash")[1:]
    )
    command = next(
        block for block in commands
        if any(line.startswith("gcloud run deploy ") for line in block.splitlines())
    )

    for flag in [
        "gcloud run deploy deploydesk --source .",
        "--project deploydesk",
        "--region europe-central2",
        "--max-instances 1",
        "--memory 2Gi",
        "--cpu 2",
        "--timeout 120s",
        "--add-cloudsql-instances deploydesk:europe-central2:deploydesk-pg",
        "--set-env-vars LOG_ANSWER_TEXT=true,EMBEDDINGS=local,VECTOR_STORE=pgvector,RETRIEVE_K=8,RATE_LIMIT_REQUESTS=30,RATE_LIMIT_WINDOW_SECONDS=60,DEPLOYDESK_LLM_MODEL=claude-sonnet-5-5,LLM_TIMEOUT_SECONDS=30,LLM_CONNECT_TIMEOUT_SECONDS=5,LLM_MAX_RETRIES=1,REQUEST_DEADLINE_SECONDS=120",
        "--set-secrets DATABASE_URL=deploydesk-db-url:latest,LLM_API_KEY=deploydesk-llm-key:latest,API_KEY=deploydesk-api-key:latest",
        "--no-allow-unauthenticated",
    ]:
        assert flag in command
    assert "--allow-unauthenticated" not in command
    assert "keeps the service private" in cloud_run_section
    assert "read -rs DB_PASSWORD" in cloud_run_section
    assert (
        "EMBEDDINGS=local VECTOR_STORE=pgvector "
        'DATABASE_URL="postgresql://postgres:${DB_PASSWORD}@127.0.0.1:5432/deploydesk" '
        "python3 -m src.ingest"
    ) in cloud_run_section
    assert "<password>" not in cloud_run_section.split("\n## ", maxsplit=1)[0]
    assert "check and the rate limit are a second layer on top" in collapse_whitespace(
        cloud_run_section
    )
    assert "gcloud auth print-identity-token" in cloud_run_section
    assert "curl --fail --header \"$AUTHORIZATION\" \"$SERVICE_URL/health\"" in cloud_run_section


def test_running_docker_run_uses_the_model_baked_into_the_image() -> None:
    """Assert the Docker option keeps runtime embedding settings aligned with its index."""

    running = RUNNING.read_text(encoding="utf-8")
    docker_section = running.split("## Option 3 — Run it in Docker", maxsplit=1)[1]
    docker_section = docker_section.split("## Option 4 — Run it on Google Cloud Run", maxsplit=1)[0]

    step_one = docker_section.split("**Step 1.**", maxsplit=1)[1].split(
        "**Step 2.**", maxsplit=1
    )[0]
    assert "set `EMBEDDINGS=local`" in collapse_whitespace(step_one)
    assert "downloads the bge-small search model" in docker_section
