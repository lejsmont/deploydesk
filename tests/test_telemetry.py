"""Check when DeployDesk and pytest set the ONNX Runtime telemetry switch."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("startup", [
    pytest.param("import deploydesk", id="deploydesk"),
    pytest.param(
        f"import runpy\nrunpy.run_path({str(PROJECT_ROOT / 'tests/conftest.py')!r})",
        id="pytest-collection",
    ),
])
@pytest.mark.parametrize(("configured", "expected"), [
    pytest.param(None, "1", id="unset"),
    pytest.param("0", "0", id="already-set"),
])
def test_onnxruntime_telemetry_default_at_startup(
    startup: str, configured: str | None, expected: str, tmp_path: Path,
) -> None:
    """Each startup file fills in a missing value and keeps a value already set."""

    environment = {**os.environ, "PYTHONPATH": str(PROJECT_ROOT / "src")}
    if configured is None:
        environment.pop("ORT_DISABLE_TELEMETRY", None)
    else:
        environment["ORT_DISABLE_TELEMETRY"] = configured

    command = f"import os\n{startup}\nprint(os.environ.get('ORT_DISABLE_TELEMETRY'))"
    result = subprocess.run(
        [sys.executable, "-c", command], cwd=tmp_path, env=environment,
        capture_output=True, text=True, check=False,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == expected
