"""Check that the gateway image has its own locked packages and runs without an access log."""

import ast
import importlib
import re
import shlex
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_gateway_container_copies_only_its_source_and_runs_unprivileged():
    """Require the image to install locked gateway packages, start the right app and omit access logs."""

    dockerfile = (ROOT / "gateway.Dockerfile").read_text()
    commands = dockerfile.splitlines()
    assert commands[0] == "FROM python:3.12-slim"
    assert [line for line in commands if line.startswith("COPY ")] == [
        "COPY pyproject.toml uv.lock ./", "COPY src/deploydesk_gateway ./src/deploydesk_gateway",
    ]
    assert 'pip install --no-cache-dir --no-deps "uv==$uv_version"' in dockerfile
    sync_line = next(line for line in commands if " -m uv sync " in line)
    assert {"--locked", "--only-group", "gateway", "--no-install-project"} <= set(shlex.split(sync_line.removesuffix("\\")))
    assert "UV_PROJECT_ENVIRONMENT=/opt/venv" in sync_line
    assert 'ENV PATH="/opt/venv/bin:$PATH"' in dockerfile
    assert "PYTHONPATH=/app/src" in dockerfile
    assert commands.index("USER app") > commands.index(sync_line)
    assert "useradd --system --gid app --home-dir /app --shell /usr/sbin/nologin app" in dockerfile
    assert "uvicorn deploydesk_gateway.app:app --host 0.0.0.0 --port ${PORT:-8080} --no-access-log" in dockerfile
    assert ".env" not in dockerfile
    assert importlib.import_module("deploydesk_gateway.app").app.title == "DeployDesk gateway"


def test_gateway_imports_only_its_group_and_standard_library():
    """Find every Python import and require a direct gateway dependency for its external libraries."""

    project = tomllib.loads((ROOT / "pyproject.toml").read_text())
    group = {re.split(r"[<=>!\[]", entry, maxsplit=1)[0] for entry in project["dependency-groups"]["gateway"]}
    packages = project["tool"]["setuptools"]["packages"]["find"]
    assert {"deploydesk_gateway", "deploydesk_gateway.*"} <= set(packages["exclude"])
    import_to_package = {
        "google.auth": "google-auth", "google.oauth2": "google-auth",
        "google.cloud.firestore_v1": "google-cloud-firestore",
    }
    used = {"uvicorn"}
    for path in (ROOT / "src" / "deploydesk_gateway").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            names = []
            if isinstance(node, ast.Import):
                names = [name.name for name in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names = [node.module]
            for name in names:
                root = name.split(".")[0]
                if root in sys.stdlib_module_names or root == "deploydesk_gateway":
                    continue
                distribution = next((package for prefix, package in import_to_package.items()
                                     if name == prefix or name.startswith(prefix + ".")), root)
                assert distribution in group, f"{path.name} imports {name} outside the gateway group"
                used.add(distribution)
    assert used == group
