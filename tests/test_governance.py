"""Tests for the standalone governance-schema migration command."""

from __future__ import annotations

import importlib.util
from io import StringIO
from pathlib import Path
from unittest.mock import Mock

import pytest

import deploydesk.governance as governance
from deploydesk.governance import main
from deploydesk.proposals import ProposalPersistenceError


def test_governance_command_loads_local_env_and_initializes_schema(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert operators get one explicit successful schema-initialization command."""

    load_local_env = Mock()
    initializer = Mock()
    output = StringIO()

    monkeypatch.setattr(governance, "load_local_env", load_local_env)
    exit_code = main(initializer=initializer, output=output, error=StringIO())

    assert exit_code == 0
    assert output.getvalue() == "Governance schema is ready.\n"
    load_local_env.assert_called_once_with()
    initializer.assert_called_once_with()


def test_governance_command_reports_schema_initialization_failure() -> None:
    """Assert expected PostgreSQL migration failures return a non-zero command result."""

    def unavailable_schema() -> None:
        """Reproduce the domain error returned by a failed schema migration."""

        raise ProposalPersistenceError("database offline")

    error = StringIO()

    exit_code = main(
        initializer=unavailable_schema,
        output=StringIO(),
        error=error,
    )

    assert exit_code == 1
    assert error.getvalue() == "Governance schema initialization failed: database offline\n"


def test_src_governance_shim_exposes_package_command() -> None:
    """Assert the documented module command resolves to the package implementation."""

    shim_path = Path(__file__).resolve().parents[1] / "src" / "governance.py"
    spec = importlib.util.spec_from_file_location("milestone_governance_shim", shim_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module.main is main
