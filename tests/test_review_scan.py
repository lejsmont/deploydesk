"""Check review tool orchestration and the reviewed Vulture exemptions."""

from __future__ import annotations

import ast
import subprocess
from pathlib import Path
from types import SimpleNamespace

from dev.review_tools import scan as review_scan

ROOT = Path(__file__).resolve().parents[1]


def test_vulture_allowlist_has_one_reason_directly_above_each_name() -> None:
    """Require one written reason beside each name that Vulture ignores."""

    source = (ROOT / "dev" / "review_tools" / "vulture_allowlist.py").read_text(
        encoding="utf-8"
    )
    lines = source.splitlines()
    names = [node for node in ast.parse(source).body
             if isinstance(node, ast.Expr) and isinstance(node.value, ast.Name)]
    why_lines = [index for index, line in enumerate(lines) if line.startswith("# why: ")]
    assert len({node.value.id for node in names}) == len(names)
    assert why_lines == [node.lineno - 2 for node in names]
    assert all(lines[index].removeprefix("# why: ").strip() for index in why_lines)


def test_review_scan_keeps_findings_advisory_and_runs_required_checks(monkeypatch) -> None:
    """Vulture and similarity findings must not stop the later checks."""

    commands = []
    coverage_files = []

    def fake_run(command: list[str], **kwargs):
        commands.append(command)
        if "coverage" in command:
            coverage_files.append(kwargs["env"]["COVERAGE_FILE"])
        return SimpleNamespace(returncode={1: 3, 2: 8}.get(len(commands), 0))

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert review_scan.main() == 0
    assert len(commands) == 6
    assert "vulture" in commands[0]
    assert "dev/review_tools/vulture_allowlist.py" in commands[0]
    assert commands[0][commands[0].index("--exclude") + 1] == "improvement_loop/tests"
    assert commands[0][commands[0].index("--ignore-decorators") + 1] == (
        "@model_validator,@field_validator,@pytest.fixture,@app.*,@server.tool"
    )
    assert "--min-similarity-lines=8" in commands[1]
    assert [command[2] for command in commands[2:]] == ["coverage"] * 4
    assert commands[2][3:] == ["run", "--source=src", "-m", "pytest", "-q"]
    assert "--include=src/deploydesk/*" in commands[3]
    assert commands[4][3:] == [
        "run", "--source=improvement_loop", "-m", "pytest", "-q",
        "improvement_loop/tests",
    ]
    assert "--include=improvement_loop/*" in commands[5]
    assert "--omit=improvement_loop/tests/*" in commands[5]
    assert len(coverage_files) == 4
    assert len(set(coverage_files)) == 1
    assert not Path(coverage_files[0]).is_relative_to(ROOT)


def test_review_scan_fails_on_tool_error(monkeypatch) -> None:
    """Do not confuse an advisory finding with a broken tool invocation."""

    calls = []

    def failed_run(command: list[str], **kwargs):
        calls.append(command)
        return SimpleNamespace(returncode=2)

    monkeypatch.setattr(subprocess, "run", failed_run)
    assert review_scan.main() == 1
    assert len(calls) == 1


def test_review_scan_names_install_command_when_tool_is_missing(monkeypatch, capsys) -> None:
    """A fresh checkout reports the exact project install command for review tools."""

    monkeypatch.setattr(review_scan.importlib.util, "find_spec", lambda name: None)
    assert review_scan.main() == 2
    assert f'{review_scan.sys.executable} -m pip install -e ".[dev]"' in capsys.readouterr().err
