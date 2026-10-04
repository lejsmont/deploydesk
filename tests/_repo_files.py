"""Which files these tests own.

Two rules decide it. Anything git ignores is not ours - that keeps an installed
tool's own documents out of a gate written for our writing. Anything listed in
VENDORED is code kept in this tree whose source is its own repository. It
follows that repository's house style, not ours.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Kept in the tree, maintained elsewhere. Add a line, say why, keep it short.
VENDORED = (
    "dev/skills/mermaid-c4",  # diagram checker; its source is github.com/lejsmont/mermaid-c4
)


def is_vendored(path: Path) -> bool:
    """True when the path sits inside something we did not write."""
    relative = path.resolve().relative_to(PROJECT_ROOT).as_posix()
    return any(relative == tree or relative.startswith(f"{tree}/") for tree in VENDORED)


def repo_text_files(*, include_vendored: bool = False) -> list[Path]:
    """Return existing UTF-8 files Git tracks or would add, excluding vendored files by default.

    Include dotfiles and files without extensions. Skip directories, deleted files, and
    bytes that do not decode as UTF-8. Set include_vendored to check links in third-party
    Markdown too. Raise if Git cannot supply the repository inventory.
    """

    def listed_files(*options: str) -> set[str]:
        return set(subprocess.run(
            ["git", "ls-files", "-z", "--exclude-standard", *options],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.split("\0")) - {""}

    # why: --exclude-standard filters new files; tracked files can also match ignore rules.
    names = listed_files("--cached", "--others") - listed_files("--cached", "--ignored")
    paths = []
    for name in sorted(names):
        path = PROJECT_ROOT / name
        if not path.is_file() or (is_vendored(path) and not include_vendored):
            continue
        try:
            path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        paths.append(path)
    return paths


def repo_markdown(*, include_vendored: bool = False) -> list[Path]:
    """Return Markdown files from the shared Git inventory, including vendored files if asked."""
    return [path for path in repo_text_files(include_vendored=include_vendored)
            if path.suffix == ".md"]
