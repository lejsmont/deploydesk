"""Tests for Docker packaging and runtime environment documentation."""

from __future__ import annotations

import importlib
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_dockerfile_uses_slim_python_and_env_port() -> None:
    """Assert the container starts the FastAPI app on the platform-provided port."""

    dockerfile = (PROJECT_ROOT / "Dockerfile").read_text(encoding="utf-8")

    assert "FROM python:3.12-slim" in dockerfile
    assert "PORT=8080" in dockerfile
    assert "from deploydesk.ingest import ingest_corpus; ingest_corpus()" in dockerfile
    assert "PYTHONPATH" not in dockerfile
    assert "uvicorn deploydesk.app:app --host 0.0.0.0 --port ${PORT:-8080}" in dockerfile
    assert ".env" not in dockerfile


def test_dockerfile_runs_runtime_as_non_root_app_user() -> None:
    """Assert build-time ingest and runtime server do not run as uid 0."""

    dockerfile = (PROJECT_ROOT / "Dockerfile").read_text(encoding="utf-8")

    assert "useradd --system --gid app --home-dir /app --shell /usr/sbin/nologin app" in dockerfile
    assert "chown -R app:app /app" in dockerfile
    assert "USER app" in dockerfile
    assert dockerfile.index("chown -R app:app /app") < dockerfile.index("USER app")
    assert dockerfile.index("USER app") < dockerfile.index("from deploydesk.ingest import ingest_corpus")
    assert dockerfile.index("USER app") < dockerfile.index("uvicorn deploydesk.app:app")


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

    for variable in [
        "DEPLOYDESK_LLM_MODEL=",
        "LLM_API_KEY=",
        "LLM_PROVIDER=",
        "LLM_BASE_URL=",
        "LLM_MAX_OUTPUT_TOKENS=",
        "LLM_OUTPUT_TOKEN_PARAMETER=",
        "LLM_EXTRA_PARAMS=",
        "ANTHROPIC_API_KEY=",
        "JUDGE_MODEL=",
        "JUDGE_PROVIDER=",
        "JUDGE_API_KEY=",
        "JUDGE_BASE_URL=",
        "JUDGE_MAX_OUTPUT_TOKENS=",
        "JUDGE_OUTPUT_TOKEN_PARAMETER=",
        "JUDGE_EXTRA_PARAMS=",
        "JUDGE_INPUT_USD_PER_MTOK=",
        "JUDGE_OUTPUT_USD_PER_MTOK=",
        "API_KEY=",
        "DATABASE_URL=",
        "VECTOR_STORE=",
        "EMBEDDINGS=",
        "EMBEDDING_MODEL_CACHE=",
        "IMPROVEMENT_LOOP_DIR=",
        "RETRIEVE_K=",
        "RATE_LIMIT_REQUESTS=",
        "RATE_LIMIT_WINDOW_SECONDS=",
        "PORT=",
    ]:
        assert variable in env_example
    assert "replace-with" in env_example
    assert "sk-" not in env_example
    assert "sk-ant-" not in env_example


def test_readme_documents_pgvector_container_ingest_step() -> None:
    """Assert pgvector container users are told to populate the served store."""

    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")

    assert "VECTOR_STORE=pgvector DATABASE_URL=<your-postgres-url> python3 -m src.ingest" in readme


def test_readme_prepares_private_cloud_run_deploy_with_primary_secret() -> None:
    """Assert the prepared deploy uses the socket connector, primary key, and private access."""

    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    cloud_run_section = readme.split("## Option 4 — Run it on Google Cloud Run", maxsplit=1)[1]
    command = cloud_run_section.split("```bash", maxsplit=1)[1].split("```", maxsplit=1)[0]

    for flag in [
        "gcloud run deploy deploydesk --source .",
        "--project deploydesk",
        "--region europe-central2",
        "--max-instances 1",
        "--add-cloudsql-instances deploydesk:europe-central2:deploydesk-pg",
        "--set-env-vars LOG_ANSWER_TEXT=true,VECTOR_STORE=pgvector,RETRIEVE_K=8,RATE_LIMIT_REQUESTS=30,RATE_LIMIT_WINDOW_SECONDS=60,DEPLOYDESK_LLM_MODEL=claude-sonnet-5",
        "--set-secrets DATABASE_URL=deploydesk-db-url:latest,LLM_API_KEY=deploydesk-llm-key:latest,API_KEY=deploydesk-api-key:latest",
        "--no-allow-unauthenticated",
    ]:
        assert flag in command
    assert "--allow-unauthenticated" not in command
    assert "keeps the service private" in cloud_run_section
    assert "check and the rate limit are a second layer on top of that." in cloud_run_section
    assert "gcloud auth print-identity-token" in cloud_run_section
    assert "curl --fail --header \"$AUTHORIZATION\" \"$SERVICE_URL/health\"" in cloud_run_section
