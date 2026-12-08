"""Prove Make selects real diagram sources and propagates checker failures."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BAD_FIXTURES = {
    "dev/skills/mermaid-c4/tests/fixtures/bad-colours.mmd",
    "dev/skills/mermaid-c4/tests/fixtures/bad-cvd.mmd",
    "dev/skills/mermaid-c4/tests/fixtures/bad-native-c4.mmd",
    "dev/skills/mermaid-c4/tests/fixtures/bad-syntax.mmd",
}


@pytest.mark.parametrize("missing_source", [False, True])
@pytest.mark.parametrize("checker_status", [0, 1])
def test_check_selects_only_named_exemptions_and_propagates_diagram_status(
    tmp_path: Path, checker_status: int, missing_source: bool
) -> None:
    """Check which files Make selects before git add and how it reports checker failures."""
    shutil.copyfile(PROJECT_ROOT / "Makefile", tmp_path / "Makefile")
    exemptions = re.findall(
        r"^DIAGRAM_EXEMPTIONS \+= (.+)$",
        (tmp_path / "Makefile").read_text(encoding="utf-8"),
        re.MULTILINE,
    )
    assert set(exemptions) == BAD_FIXTURES
    expected = {
        "README.md",
        "docs/ARCHITECTURE.md",
        "docs/nested/design.md",
        "docs/adr/0049-process.md",
        "dev/skills/mermaid-c4/tests/fixtures/bad-new.mmd",
        "dev/skills/mermaid-c4/examples/good.mmd",
    }
    for name in expected | BAD_FIXTURES:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("diagram\n", encoding="utf-8")
    ignored_source = "docs/ignored-diagram.md"
    (tmp_path / ".gitignore").write_text(f"/{ignored_source}\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    new_source = "docs/adr/0061-new.md"
    (tmp_path / new_source).write_text("diagram\n", encoding="utf-8")
    (tmp_path / ignored_source).write_text("diagram\n", encoding="utf-8")
    if missing_source:
        (tmp_path / "docs/nested/design.md").unlink()
    for package in ("puppeteer", "mermaid"):
        (tmp_path / "dev/skills/mermaid-c4/node_modules" / package).mkdir(parents=True)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    node = bin_dir / "node"
    # why: A stand-in isolates Make's file selection and exit handling from browser rendering.
    node.write_text(
        f"#!{sys.executable}\n"
        "import sys\n"
        "from pathlib import Path\n"
        "print('\\n'.join(sys.argv[1:]))\n"
        "missing = [name for name in sys.argv[2:] if not Path(name).exists()]\n"
        "if missing: print('no such file: ' + missing[0], file=sys.stderr)\n"
        f"sys.exit(2 if missing else {checker_status})\n",
        encoding="utf-8",
    )
    node.chmod(0o755)
    result = subprocess.run(
        # why: Skip the other gates in this temporary repository to test only diagrams.
        ["make", "--no-print-directory", "-o", "lock-check", "-o", "lint",
         "-o", "typecheck", "-o", "test", "-o", "demo-site-check", "check"],
        cwd=tmp_path,
        env={**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert set(result.stdout.splitlines()) == expected | {
        new_source, "dev/skills/mermaid-c4/tools/verify.mjs",
    }
    assert (result.returncode != 0) == (missing_source or checker_status != 0), result.stderr
    if missing_source:
        assert "no such file: docs/nested/design.md" in result.stderr


@pytest.mark.parametrize("installed", [None, "puppeteer", "mermaid"])
def test_diagrams_without_tools_prints_install_command(tmp_path: Path, installed: str | None) -> None:
    """A missing diagram dependency stops Make with the documented setup command."""
    shutil.copyfile(PROJECT_ROOT / "Makefile", tmp_path / "Makefile")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    if installed:
        (tmp_path / "dev/skills/mermaid-c4/node_modules" / installed).mkdir(parents=True)
    result = subprocess.run(
        ["make", "--no-print-directory", "diagrams"], cwd=tmp_path,
        capture_output=True, text=True, check=False,
    )
    assert result.returncode != 0
    assert result.stdout.strip() == "run: npm ci --prefix dev/skills/mermaid-c4"
    assert "ERR_MODULE_NOT_FOUND" not in result.stderr
