"""Directory settings for the offline self-improvement loop.

The loop writes worksheets, event views, and proposals under one directory. By
default that is ``improvement_loop/data/loop`` inside the repository; a person can
point ``IMPROVEMENT_LOOP_DIR`` at a scratch directory outside the repository to
try the loop without changing tracked files.
"""

from __future__ import annotations

import os
from pathlib import Path

from deploydesk.config import PROJECT_ROOT

DEFAULT_IMPROVEMENT_LOOP_DIR = PROJECT_ROOT / "improvement_loop" / "data" / "loop"


def configured_improvement_loop_dir() -> Path:
    """Return the directory used for improvement worksheets and event views.

    Returns:
        ``IMPROVEMENT_LOOP_DIR`` when set, or ``improvement_loop/data/loop`` when it
        is unset. A relative configured path is relative to the repository root.

    Raises:
        ValueError: If the configured directory is inside the repository but is not
            the normal ``improvement_loop/data/loop`` directory.

    Assumes:
        Proposal files share the parent directory, so a configured loop at
        ``/tmp/improve/loop`` writes proposals at ``/tmp/improve/proposals``.
    """

    configured_path = os.environ.get("IMPROVEMENT_LOOP_DIR", "").strip()
    candidate = Path(configured_path).expanduser() if configured_path else DEFAULT_IMPROVEMENT_LOOP_DIR
    loop_dir = candidate if candidate.is_absolute() else PROJECT_ROOT / candidate
    resolved_loop_dir = loop_dir.resolve()
    repository_root = PROJECT_ROOT.resolve()
    proposals_dir = loop_dir.parent / "proposals"
    if (
        resolved_loop_dir != DEFAULT_IMPROVEMENT_LOOP_DIR.resolve()
        and (
            resolved_loop_dir.is_relative_to(repository_root)
            or proposals_dir.resolve().is_relative_to(repository_root)
        )
    ):
        raise ValueError(
            "IMPROVEMENT_LOOP_DIR must be improvement_loop/data/loop or a scratch "
            "directory outside the repository"
        )
    return loop_dir
