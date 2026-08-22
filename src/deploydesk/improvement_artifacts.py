"""Share selection and path rules for offline improvement artifacts.

The eval, diagnosis, proposal, and ledger commands use these helpers so they apply
the same rules without each carrying another copy of the rule.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from deploydesk.config import project_root_from
from deploydesk.schema import DiagnosisRecord

PROJECT_ROOT = project_root_from(Path(__file__))
SAVED_RESULTS_DIR = PROJECT_ROOT / "evals" / "results"
PROPOSALS_DIR = PROJECT_ROOT / "dev" / "proposals"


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
