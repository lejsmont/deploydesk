"""Share rendering and path rules for offline improvement artifacts.

`diagnose.py`, `improve.py`, `proposals.py`, and `schema.py` use these
helpers for saved text and artifact paths without carrying another copy of each rule.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path
from shlex import split as split_shell_words

from deploydesk.config import PROJECT_ROOT

SAVED_RESULTS_DIR = PROJECT_ROOT / "evals" / "results"
PROPOSALS_DIR = PROJECT_ROOT / "improvement_loop" / "data" / "proposals"
# why: CommonMark permits three backticks; a longer fence contains every backtick run in the value.
_MINIMUM_MARKDOWN_FENCE_LENGTH = 3


def fenced_markdown_text(value: str) -> str:
    """Return text in a Markdown fence longer than any backtick run it contains.

    Args:
        value: Saved plan or evidence text that can contain Markdown punctuation.

    Returns:
        One ``text`` Markdown block whose closing marker cannot appear inside ``value``.
    """

    longest_run = max((len(match.group()) for match in re.finditer(r"`+", value)), default=0)
    fence = "`" * max(_MINIMUM_MARKDOWN_FENCE_LENGTH, longest_run + 1)
    return f"{fence}text\n{value}\n{fence}"


def changed_patch_paths(applied_diff: str) -> set[str]:
    """Return repository paths named by standard Git patch headers.

    Args:
        applied_diff: Complete patch text returned for a reviewed repository change.

    Returns:
        Repository-relative changed paths without Git's a/ and b/ prefixes.
    """

    paths: set[str] = set()
    # why: A returned single-file patch can contain one paired file header. Multi-file
    # diffs need diff --git markers because hunk text can look like a header.
    accepts_file_headers = True
    for line in applied_diff.splitlines():
        if line.startswith("diff --git "):
            parts = split_shell_words(line)
            if len(parts) == 4:
                paths.update(_normalised_patch_paths(parts[2:]))
            accepts_file_headers = True
        elif line.startswith("@@"):
            accepts_file_headers = False
        elif accepts_file_headers and line.startswith(("--- ", "+++ ")):
            header_words = split_shell_words(line[4:].split("\t", 1)[0])
            if len(header_words) == 1:
                paths.update(_normalised_patch_paths(header_words))
    return paths


def _normalised_patch_paths(paths: Sequence[str]) -> set[str]:
    """Remove Git path prefixes and missing-file markers from patch header paths."""

    return {
        path[2:] if path.startswith(("a/", "b/")) else path
        for path in paths
        if path != "/dev/null"
    }


def require_direct_child(path: Path, *, directory: Path, message: str) -> None:
    """Reject an artifact path outside one approved directory.

    Args:
        path: File selected by the command user.
        directory: Only directory that may contain the selected file.
        message: Complete error text when the selected path is outside the directory.

    Raises:
        ValueError: If ``path`` is not a direct child of ``directory``.
    """

    if path.resolve().parent != directory.resolve():
        raise ValueError(message)
