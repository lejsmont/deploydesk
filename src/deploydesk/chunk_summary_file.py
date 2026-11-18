"""Read and write the data file that adds one summary line to each corpus chunk."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping
from collections.abc import Set as AbstractSet
from datetime import date
from pathlib import Path
from stat import S_IMODE
from tempfile import NamedTemporaryFile
from typing import Literal, Self

from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

from deploydesk.config import project_root_from

PROJECT_ROOT = project_root_from(Path(__file__))
DEFAULT_CHUNK_SUMMARIES_PATH = PROJECT_ROOT / "data" / "chunk-summaries.jsonl"


class ChunkSummaryFileError(ValueError):
    """Raised when a chunk-summary file cannot be trusted or matched to the corpus."""


class StaleChunkSummaryError(ChunkSummaryFileError):
    """Raised when a summary names text that has changed since the summary was written."""


class _SummaryAuthor(BaseModel):
    """Share the writer and UTC date fields between the first batch and later batches."""

    written_by: Literal["person", "model"]
    model: str | None = None
    written_on: date

    def _check_writer(self) -> None:
        """Check that the model name agrees with who wrote the lines.

        Raises:
            ValueError: If a model-written batch has no model name or a person-written batch
                names a model.
        """

        if self.written_by == "model" and (self.model is None or not self.model.strip()):
            raise ValueError("a model-written summary file must name the model")
        if self.written_by == "person" and self.model is not None:
            raise ValueError("a person-written summary file must not name a model")


class ChunkSummaryBatch(_SummaryAuthor):
    """Name the author and member chunks of one batch.

    Attributes:
        written_by: Whether a person or a model wrote the lines.
        model: Model identifier when ``written_by`` is ``"model"``.
        written_on: UTC date when the run began.
        chunk_ids: IDs of the summary lines this batch wrote.
    """

    chunk_ids: list[str]

    @model_validator(mode="after")
    def _validate_writer(self) -> Self:
        """Check the author before accepting this batch."""

        self._check_writer()
        return self


class ChunkSummarySource(_SummaryAuthor):
    """Describe the current corpus and record who wrote each batch.

    Attributes:
        record_type: Fixed label for the first JSONL record.
        written_by: Whether a person or a model wrote the first batch.
        model: Model identifier for the first batch, when a model wrote it.
        written_on: UTC date when the first batch began.
        corpus_sha256: Hash of the document names and text used by the latest run.
        later_batches: Authors and chunk IDs for batches after the first one.
        drop_document: Document selected for replacement in a restart file, if any.
    """

    record_type: Literal["source"] = "source"
    corpus_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    later_batches: list[ChunkSummaryBatch] = Field(default_factory=list)
    drop_document: str | None = None

    @model_validator(mode="after")
    def model_matches_writer(self) -> Self:
        """Require a model name and corpus hash when a model wrote the first batch.

        Returns:
            The validated source record.

        Raises:
            ValueError: If the writer, model name, and corpus hash disagree.
        """

        self._check_writer()
        if self.written_by == "model" and self.corpus_sha256 is None:
            raise ValueError("a model-written summary file must name the corpus SHA-256")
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
    """Hold the source record and the summary lines in their parsed and original forms.

    Attributes:
        source: First record from the JSONL file.
        summaries: Summary records in file order.
        summary_lines: Original JSONL text by chunk ID, including line endings.
    """

    source: ChunkSummarySource
    summaries: list[ChunkSummaryRecord]
    summary_lines: dict[str, str] = Field(default_factory=dict, exclude=True)

    @property
    def batches(self) -> list[ChunkSummaryBatch]:
        """Return batches in writing order, with the first batch included.

        A file without later batch details assigns all its summary lines to the first batch.
        """

        later_ids = {chunk_id for batch in self.source.later_batches for chunk_id in batch.chunk_ids}
        first = ChunkSummaryBatch(
            written_by=self.source.written_by,
            model=self.source.model,
            written_on=self.source.written_on,
            chunk_ids=[record.chunk_id for record in self.summaries if record.chunk_id not in later_ids],
        )
        return [first, *self.source.later_batches]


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
        Parsed source details and summary records with their original lines in file order.

    Raises:
        ChunkSummaryFileError: If the file is missing, unreadable, empty,
            malformed, has an invalid batch assignment, or repeats a chunk ID.
    """

    try:
        # why: Reading without translating line endings lets a later run copy each line exactly.
        with path.open(encoding="utf-8", newline="") as input_file:
            lines = [(number, line) for number, line in enumerate(input_file, start=1) if line.strip()]
    except (OSError, UnicodeError) as exc:
        raise ChunkSummaryFileError(f"cannot read chunk-summary file {path}") from exc
    if not lines:
        raise ChunkSummaryFileError(f"chunk-summary file {path} is empty")

    source_number, source_line = lines[0]
    source = _parse_record(ChunkSummarySource, source_line, path=path, line_number=source_number)
    summaries: list[ChunkSummaryRecord] = []
    summary_lines: dict[str, str] = {}
    for number, line in lines[1:]:
        summary = _parse_record(ChunkSummaryRecord, line, path=path, line_number=number)
        summaries.append(summary)
        summary_lines[summary.chunk_id] = line
    duplicate_ids = sorted(_duplicates(record.chunk_id for record in summaries))
    if duplicate_ids:
        raise ChunkSummaryFileError(
            "chunk-summary file repeats chunk ids: " + ", ".join(duplicate_ids)
        )
    _check_batch_ids(source, summary_lines.keys())
    return ChunkSummaryFile(source=source, summaries=summaries, summary_lines=summary_lines)


def write_chunk_summary_file(
    path: Path,
    *,
    source: ChunkSummarySource,
    summaries: list[ChunkSummaryRecord],
    preserved_lines: Mapping[str, str] | None = None,
) -> Path:
    """Replace a JSONL file with one source record and all its summary lines.

    Args:
        path: Exact output path.
        source: Current corpus hash and the authors and dates of the batches.
        summaries: Summary records in output order.
        preserved_lines: Original lines to copy, keyed by chunk ID. Each line needs its ending.

    Returns:
        The path that was written.

    Raises:
        ChunkSummaryFileError: If IDs or original lines disagree, or an original line lacks an ending.
        OSError: If the output directory or file cannot be written.
    """

    duplicate_ids = sorted(_duplicates(record.chunk_id for record in summaries))
    if duplicate_ids:
        raise ChunkSummaryFileError(
            "chunk-summary output repeats chunk ids: " + ", ".join(duplicate_ids)
        )
    _check_batch_ids(source, {record.chunk_id for record in summaries})
    source_fields = source.model_dump(mode="json")
    if not source.later_batches:
        del source_fields["later_batches"]
    if source.drop_document is None:
        del source_fields["drop_document"]
    lines = [json.dumps(source_fields, sort_keys=True) + "\n"]
    original = preserved_lines or {}
    for record in summaries:
        fields = record.model_dump(mode="json")
        line = original.get(record.chunk_id)
        if line is None:
            lines.append(json.dumps(fields, sort_keys=True) + "\n")
            continue
        if _parse_record(ChunkSummaryRecord, line, path=path, line_number=len(lines)) != record:
            raise ChunkSummaryFileError(f"original summary line differs for chunk {record.chunk_id!r}")
        if not line.endswith(("\n", "\r")):
            raise ChunkSummaryFileError(f"original summary line for chunk {record.chunk_id!r} lacks a line ending")
        lines.append(line)

    path.parent.mkdir(parents=True, exist_ok=True)
    # why: An interrupted write must leave the prior restart file or completed output readable.
    with NamedTemporaryFile(dir=path.parent, delete_on_close=False) as temporary:
        temporary.write("".join(lines).encode("utf-8"))
        temporary.close()
        try:
            mode = S_IMODE(path.stat().st_mode)
        except FileNotFoundError:
            # why: A new file gets the read access that a plain write would give it.
            mode = 0o644
        temporary_path = Path(temporary.name)
        temporary_path.chmod(mode)
        temporary_path.replace(path)
    return path


def _check_batch_ids(source: ChunkSummarySource, summary_ids: AbstractSet[str]) -> None:
    """Require each later batch to name its own lines and leave a first batch."""

    batch_ids = [chunk_id for batch in source.later_batches for chunk_id in batch.chunk_ids]
    unique_ids = set(batch_ids)
    if (
        any(not batch.chunk_ids for batch in source.later_batches)
        or len(batch_ids) != len(unique_ids)
        or unique_ids - summary_ids
        or (source.later_batches and unique_ids == summary_ids)
    ):
        raise ChunkSummaryFileError("later batches must name distinct summary lines and leave a first batch")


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
