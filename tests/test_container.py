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


def test_env_example_documents_runtime_env_without_real_secrets() -> None:
    """Assert the sample env file is the complete safe runtime contract."""

    env_example = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")

    for variable in [
        "DEPLOYDESK_LLM_MODEL=",
        "LLM_API_KEY=",
        "ANTHROPIC_API_KEY=",
        "DATABASE_URL=",
        "VECTOR_STORE=",
        "RETRIEVE_K=",
        "PORT=",
    ]:
        assert variable in env_example
    assert "replace-with" in env_example
    assert "sk-" not in env_example
    assert "sk-ant-" not in env_example


def test_readme_documents_pgvector_container_ingest_step() -> None:
    """Assert pgvector container users are told to populate the served store."""

    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")

    assert "VECTOR_STORE=pgvector DATABASE_URL=... python -m src.eval --runner product_mock" in readme
