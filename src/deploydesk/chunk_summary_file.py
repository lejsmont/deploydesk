"""Read and write the data file that adds one summary line to each corpus chunk."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

from deploydesk.config import project_root_from

PROJECT_ROOT = project_root_from(Path(__file__))
DEFAULT_CHUNK_SUMMARIES_PATH = PROJECT_ROOT / "data" / "chunk-summaries.jsonl"


class ChunkSummaryFileError(ValueError):
    """Raised when a chunk-summary file cannot be trusted or matched to the corpus."""


class StaleChunkSummaryError(ChunkSummaryFileError):
    """Raised when a summary names text that has changed since the summary was written."""


class ChunkSummarySource(BaseModel):
    """Describe who wrote the summary lines in one data file.

    Attributes:
        record_type: Fixed label that identifies the file's first JSONL record.
        written_by: Whether a person or a model wrote the lines.
        model: Model identifier when ``written_by`` is ``"model"``.
        written_on: UTC calendar date when the file was written.
        corpus_sha256: Hash of every corpus document supplied to a model-written batch.
    """

    record_type: Literal["source"] = "source"
    written_by: Literal["person", "model"]
    model: str | None = None
    written_on: date
    corpus_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def model_matches_writer(self) -> ChunkSummarySource:
        """Require model details only when a model wrote the lines.

        Returns:
            The validated source record.

        Raises:
            ValueError: If a model-written file has no model name or corpus
                hash, or a person-written file names a model.
        """

        if self.written_by == "model" and (self.model is None or not self.model.strip()):
            raise ValueError("a model-written summary file must name the model")
        if self.written_by == "model" and self.corpus_sha256 is None:
            raise ValueError("a model-written summary file must name the corpus SHA-256")
        if self.written_by == "person" and self.model is not None:
            raise ValueError("a person-written summary file must not name a model")
        return self


class ChunkSummaryRecord(BaseModel):
    """Store one summary line and the exact corpus chunk it describes.

    Attributes:
        record_type: Fixed label for a chunk-summary JSONL record.
        chunk_id: Chunk identifier produced by the corpus splitter.
        doc_id: Source document identifier.
        summary: One line placed before the chunk during a summary load.
        chunk_sha256: SHA-256 of the unsummarized chunk text.
    """

    record_type: Literal["chunk_summary"] = "chunk_summary"
    chunk_id: str = Field(min_length=1)
    doc_id: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    chunk_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    @field_validator("summary")
    @classmethod
    def summary_is_one_line(cls, value: str) -> str:
        """Reject blank, padded, or multiline summary text.

        Args:
            value: Summary text read from a JSONL record.

        Returns:
            The unchanged one-line summary.

        Raises:
            ValueError: If the summary has padding or a line break.
        """

        if value != value.strip():
            raise ValueError("chunk summary must not have leading or trailing whitespace")
        if "\n" in value or "\r" in value:
            raise ValueError("chunk summary must fit on one line")
        return value


class ChunkSummaryFile(BaseModel):
    """Hold the source record and every parsed chunk-summary record.

    Attributes:
        source: First record from the JSONL file.
        summaries: Summary records in file order.
    """

    source: ChunkSummarySource
    summaries: list[ChunkSummaryRecord]


def chunk_text_sha256(text: str) -> str:
    """Return the SHA-256 of one chunk's UTF-8 text.

    Args:
        text: Unsummarized chunk text exactly as ingestion produced it.

    Returns:
        Lowercase hexadecimal SHA-256 digest.
    """

    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_chunk_summary_file(path: Path) -> ChunkSummaryFile:
    """Read one source record followed by unique chunk-summary records.

    Args:
        path: JSONL file to read.

    Returns:
        Parsed source details and summary records in file order.

    Raises:
        ChunkSummaryFileError: If the file is missing, unreadable, empty,
            malformed, starts with another record type, or repeats a chunk id.
    """

    try:
        lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    except (OSError, UnicodeError) as exc:
        raise ChunkSummaryFileError(f"cannot read chunk-summary file {path}") from exc
    if not lines:
        raise ChunkSummaryFileError(f"chunk-summary file {path} is empty")

    source = _parse_record(ChunkSummarySource, lines[0], path=path, line_number=1)
    summaries = [
        _parse_record(ChunkSummaryRecord, line, path=path, line_number=line_number)
        for line_number, line in enumerate(lines[1:], start=2)
    ]
    duplicate_ids = sorted(_duplicates(record.chunk_id for record in summaries))
    if duplicate_ids:
        raise ChunkSummaryFileError(
            "chunk-summary file repeats chunk ids: " + ", ".join(duplicate_ids)
        )
    return ChunkSummaryFile(source=source, summaries=summaries)


def write_chunk_summary_file(
    path: Path,
    *,
    source: ChunkSummarySource,
    summaries: list[ChunkSummaryRecord],
) -> Path:
    """Write one source record followed by unique chunk summaries as JSONL.

    Args:
        path: Exact output path.
        source: Description of who wrote the lines and when.
        summaries: Summary records in corpus chunk order.

    Returns:
        The path that was written.

    Raises:
        ChunkSummaryFileError: If ``summaries`` repeats a chunk id.
        OSError: If the output directory or file cannot be written.
    """

    duplicate_ids = sorted(_duplicates(record.chunk_id for record in summaries))
    if duplicate_ids:
        raise ChunkSummaryFileError(
            "chunk-summary output repeats chunk ids: " + ", ".join(duplicate_ids)
        )
    records = [source.model_dump(mode="json"), *(item.model_dump(mode="json") for item in summaries)]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(json.dumps(record, sort_keys=True) for record in records) + "\n",
        encoding="utf-8",
    )
    return path


def _parse_record[RecordType: BaseModel](
    record_type: type[RecordType],
    line: str,
    *,
    path: Path,
    line_number: int,
) -> RecordType:
    """Parse one typed JSONL record and name its file position on failure."""

    try:
        return record_type.model_validate_json(line)
    except (json.JSONDecodeError, ValidationError) as exc:
        raise ChunkSummaryFileError(
            f"invalid chunk-summary record at {path}:{line_number}"
        ) from exc


def _duplicates(values: Iterable[str]) -> set[str]:
    """Return strings that appear more than once in an iterable value."""

    seen: set[str] = set()
    repeated: set[str] = set()
    for value in values:
        if value in seen:
            repeated.add(value)
        seen.add(value)
    return repeated
