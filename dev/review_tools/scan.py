"""Run advisory code checks and list long sentences and likely passive verbs.

The command prints each tool's findings for a person to sort. A missing tool,
tool error, or failed test makes the command fail.
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from dev.review_tools.markdown import likely_passives, long_sentences

ROOT = Path(__file__).resolve().parents[2]
REQUIRED_TOOLS = ("vulture", "pylint", "coverage", "pytest")


def prose_files(root: Path) -> list[Path]:
    """Return the files that both prose lists read.

    These are README.md, docs/*.md, the ADR index and template, and any other ADR that Git
    shows as new, staged or changed. The list leaves out a file that doesn't exist, such as a
    deleted ADR. Raises CalledProcessError when the Git command fails.
    """

    adr = root / "docs" / "adr"
    paths = {root / "README.md", *root.joinpath("docs").glob("*.md"),
             adr / "README.md", adr / "0000-adr-template.md"}
    # why: Nobody may rewrite a committed ADR, so its findings could never lead to a fix.
    result = subprocess.run(
        ["git", "status", "--porcelain=v1", "-z", "--untracked-files=all", "--", "docs/adr/"],
        cwd=root, capture_output=True, text=True, check=True,
    )
    records = iter(result.stdout.split("\0"))
    for record in records:
        if not record:
            continue
        status, name = record[:2], record[3:]
        path = root / name
        if path.parent == adr and path.suffix == ".md":
            paths.add(path)
        # why: With -z, a rename or copy's next record holds its old path, not another status.
        if "R" in status or "C" in status:
            next(records, None)
    return sorted(path for path in paths if path.is_file())


def main() -> int:
    """Run the review checks from the repository root and return a failure status."""

    missing = [name for name in REQUIRED_TOOLS if importlib.util.find_spec(name) is None]
    if missing:
        print(f"Missing review tools: {', '.join(missing)}", file=sys.stderr)
        print(f'Install them with: {sys.executable} -m pip install -e ".[dev]"',
              file=sys.stderr)
        return 2

    try:
        documents = [(path, path.read_text(encoding="utf-8")) for path in prose_files(ROOT)]
    except (subprocess.CalledProcessError, OSError) as exc:
        print(f"Cannot read prose files: {exc}", file=sys.stderr)
        return 1

    print("\nProse sentences over 25 words (review each finding)", flush=True)
    for path, text in documents:
        for line, count, sentence in long_sentences(text):
            print(f"{path.relative_to(ROOT)}:{line}: {count} words — {sentence}", flush=True)

    print("\nLikely passive voice (keep one that describes a state; rewrite one that hides who acts)", flush=True)
    for path, text in documents:
        for line, words, sentence in likely_passives(text):
            print(f"{path.relative_to(ROOT)}:{line}: {words} — {sentence}", flush=True)

    advisory_commands = (
        (
            "Dead code (review each finding)",
            # why: Pydantic calls validators registered by their decorators, not by Python name.
            # why: Pytest calls fixtures registered by decorators when a scanned file has one.
            # why: FastAPI calls route functions through their decorators.
            # why: The MCP server calls tool functions registered by its decorator.
            [sys.executable, "-m", "vulture", "src", "improvement_loop",
             "dev/review_tools/vulture_allowlist.py", "--exclude", "improvement_loop/tests",
             "--ignore-decorators",
             "@model_validator,@field_validator,@pytest.fixture,@app.*,@server.tool"],
            3,
        ),
        (
            "Similar code (eight or more lines; review each finding)",
            [sys.executable, "-m", "pylint", "--disable=all", "--enable=duplicate-code",
             "--min-similarity-lines=8", "--persistent=n", "src", "improvement_loop", "tests"],
            8,
        ),
    )
    for title, command, finding_code in advisory_commands:
        print(f"\n{title}", flush=True)
        # why: Both tools use nonzero exits for findings that need a person's judgment.
        result = subprocess.run(command, cwd=ROOT, check=False)
        if result.returncode not in (0, finding_code):
            return 1

    required_commands = (
        (
            "Unexecuted source lines",
            [sys.executable, "-m", "coverage", "run", "--source=src", "-m", "pytest", "-q"],
        ),
        (
            "Source coverage report",
            # why: Top-level src files only launch commands; package modules own the behavior.
            [sys.executable, "-m", "coverage", "report", "-m", "--include=src/deploydesk/*"],
        ),
        (
            "Unexecuted improvement loop lines",
            [
                sys.executable, "-m", "coverage", "run", "--source=improvement_loop",
                "-m", "pytest", "-q", "improvement_loop/tests",
            ],
        ),
        (
            "Improvement loop coverage report",
            # why: Loop tests are not source modules, so their unrun lines are not review findings.
            [
                sys.executable, "-m", "coverage", "report", "-m",
                "--include=improvement_loop/*", "--omit=improvement_loop/tests/*",
            ],
        ),
    )
    with tempfile.TemporaryDirectory(prefix="deploydesk-review-") as directory:
        environment = os.environ.copy()
        # why: Coverage data is raw review output and should not enter the working tree.
        environment["COVERAGE_FILE"] = str(Path(directory) / ".coverage")
        for title, command in required_commands:
            print(f"\n{title}", flush=True)
            if subprocess.run(command, cwd=ROOT, env=environment, check=False).returncode:
                return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
