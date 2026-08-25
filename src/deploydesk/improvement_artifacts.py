"""Share rendering, selection, and path rules for offline improvement artifacts.

The eval, diagnosis, proposal, and ledger commands use these helpers so they apply the
same Markdown and artifact rules without each carrying another copy of a rule.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path
from shlex import split as split_shell_words
from typing import TYPE_CHECKING

from deploydesk.config import project_root_from

if TYPE_CHECKING:
    from deploydesk.schema import DiagnosisRecord

PROJECT_ROOT = project_root_from(Path(__file__))
SAVED_RESULTS_DIR = PROJECT_ROOT / "evals" / "results"
PROPOSALS_DIR = PROJECT_ROOT / "dev" / "proposals"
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
    # why: Older patch-first records can contain one paired file header. Multi-file
    # plain diffs need diff --git markers because hunk text can look like a header.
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


def require_allowed_change_paths(
    changed_paths: set[str],
    *,
    change_kind: str,
    record_name: str,
) -> None:
    """Reject a patch that changes frozen labels or omits a required test.

    Args:
        changed_paths: Repository paths read from the returned patch headers.
        change_kind: Reviewed kind selected for the requested repository change.
        record_name: Name used to explain which saved record the command rejected.

    Returns:
        None when the patch paths are allowed for the selected change kind.

    Raises:
        ValueError: If a path changes evals/datasets/ or a new_regression_test
            patch names no file below tests/.
    """

    if any(path.startswith("evals/datasets/") for path in changed_paths):
        raise ValueError(f"{record_name} must not change the frozen eval dataset")
    if change_kind == "new_regression_test" and not any(
        path.startswith("tests/") for path in changed_paths
    ):
        raise ValueError(f"a new_regression_test {record_name} must change a file under tests/")


def _normalised_patch_paths(paths: Sequence[str]) -> set[str]:
    """Remove Git path prefixes and missing-file markers from patch header paths."""

    return {
        path[2:] if path.startswith(("a/", "b/")) else path
        for path in paths
        if path != "/dev/null"
    }


def safe_evidence_path(path: Path, *, project_root: Path = PROJECT_ROOT) -> str:
    """Return a repository-relative evidence path without external directory names.

    Args:
        path: Evidence file selected with either a relative or absolute path.
        project_root: Root used to turn a repository file into a relative path.

    Returns:
        The path below the repository root, or only its file name when it is outside
        the repository.
    """

    try:
        return str(path.resolve().relative_to(project_root.resolve()))
    except ValueError:
        return path.name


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


def select_diagnosis(
    diagnoses: Sequence[DiagnosisRecord],
    *,
    case_id: str | None,
) -> DiagnosisRecord:
    """Return one saved diagnosis selected by case id or a one-row file.

    Args:
        diagnoses: Classifications available for review or ledger recording.
        case_id: Case selected by the reviewer, if the file has several rows.

    Returns:
        The diagnosis selected for the next lifecycle step.

    Raises:
        ValueError: If the selected case is absent or a multi-row file is ambiguous.
    """

    if case_id is not None:
        for diagnosis in diagnoses:
            if diagnosis.case_id == case_id:
                return diagnosis
        raise ValueError(f"diagnosis does not contain case id: {case_id}")
    if len(diagnoses) != 1:
        raise ValueError("--case-id is required when a diagnosis file contains more than one record")
    return diagnoses[0]
