"""Identify the policy, summary and account files used by a run or an index load."""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

from deploydesk.config import project_root_from
from deploydesk.retrieval.store import IndexLoadRecord

DEFAULT_DATA_DIR = project_root_from(Path(__file__)) / "data"
logger = logging.getLogger(__name__)


def data_version(data_dir: Path = DEFAULT_DATA_DIR) -> str:
    """Return a 12-character SHA-256 name for the files under ``data_dir``.

    Hash policy Markdown files, the summary file and every fixture file, sorted by relative path.
    Each file contributes its path, a newline, its byte length, a newline, then its bytes.
    Return ``""`` when the summary file is missing. Other read errors pass through as OSError.
    """
    summary = data_dir / "chunk-summaries.jsonl"
    # why: Missing summaries mean this folder is incomplete; it must match no saved run.
    if not summary.exists():
        return ""
    paths = [*data_dir.glob("corpus/*.md"), summary,
             *(path for path in (data_dir / "fixtures").rglob("*") if path.is_file())]
    digest = hashlib.sha256()
    for path in sorted(paths, key=lambda item: item.relative_to(data_dir).as_posix()):
        content = path.read_bytes()
        name = path.relative_to(data_dir).as_posix()
        digest.update(f"{name}\n{len(content)}\n".encode())
        digest.update(content)
    # why: 12 hex characters match prompt versions; re-measure collision risk as saved versions grow.
    return digest.hexdigest()[:12]


def verified_data_version(
    load_record: IndexLoadRecord | None, data_dir: Path = DEFAULT_DATA_DIR,
) -> str:
    """Return the local data version only when the index's completed load names the same files.

    ``load_record`` may be absent or from before data versions existed. In either case, or on a
    mismatch, return ``""`` and log both values. File-read errors pass through as OSError.
    """
    local = data_version(data_dir)
    indexed = load_record.data_version if load_record is not None else ""
    if local and local == indexed:
        return local
    # why: Look-ups read local account files, so the index's version alone cannot identify a run.
    logger.warning("data_version_mismatch", extra={
        "local_data_version": local, "index_data_version": indexed,
    })
    return ""
