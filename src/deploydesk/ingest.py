"""Ingest Markdown billing-policy documents into the configured vector store.

Markdown files from ``data/corpus`` are chunked, embedded with the selected
provider, and persisted for retrieval tests and demos.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING, Any, TextIO, cast

from pydantic import ValidationError

from deploydesk.chunk_summary_file import (
    DEFAULT_CHUNK_SUMMARIES_PATH,
    ChunkSummaryFileError,
    StaleChunkSummaryError,
    chunk_text_sha256,
    load_chunk_summary_file,
)
from deploydesk.config import (
    VectorStoreName,
    configured_database_url,
    configured_embedding_mode,
    configured_vector_store,
    load_local_env,
    project_root_from,
    suppress_chroma_telemetry_logging,
)
from deploydesk.data_version import DEFAULT_DATA_DIR, data_version
from deploydesk.embeddings import configured_embedder, configured_embedding_model
from deploydesk.retrieval.pgvector_store import PgvectorVectorStore
from deploydesk.retrieval.store import ChunkRecord, DocumentStatus, IndexLoadRecord

if TYPE_CHECKING:
    import chromadb

logger = logging.getLogger(__name__)

PROJECT_ROOT = project_root_from(Path(__file__))
DEFAULT_CORPUS_DIR = PROJECT_ROOT / "data" / "corpus"
DEFAULT_CHROMA_DIR = PROJECT_ROOT / ".chroma"
COLLECTION_NAME = "deploydesk_corpus"
LOAD_RECORD_FILENAME = "deploydesk-load.json"
# why: This keeps chunks narrow enough for source-grounded snippets while preserving paragraphs.
# Re-measure search on the frozen 53 eval questions, and rebuild the chunk summaries, before
# changing it.
MAX_CHUNK_WORDS = 140
REPLACEMENT_FIELD_PATTERN = re.compile(
    r"^[ \t]*<!--[ \t]*replaced_by[ \t]*:[ \t]*"
    r"(?P<replaced_by>[^\s>]+)[ \t]*-->[ \t]*(?:\n|$)",
    flags=re.IGNORECASE | re.MULTILINE,
)


class ReplacementTargetNotFoundError(ValueError):
    """Raised when a replacement link names no loaded corpus document."""


class ReplacementCycleError(ValueError):
    """Raised when replacement links never reach an active document."""


class ChunkSummaryDefault(Enum):
    """Named summary choices that are neither a file nor an explicit plain load."""

    ADOPTED = "adopted"


# why: ``None`` must keep meaning an explicit plain load. This third value lets an
# omitted CLI option follow the measured local-embedding default without changing hash or
# PostgreSQL loads.
ADOPTED_CHUNK_SUMMARIES = ChunkSummaryDefault.ADOPTED
type ChunkSummarySelection = Path | ChunkSummaryDefault | None


@dataclass(frozen=True)
class _CorpusDocument:
    """Loaded document text and its resolved replacement labels."""

    text: str
    status: DocumentStatus
    replaced_by: str | None


def load_corpus_docs(corpus_dir: Path = DEFAULT_CORPUS_DIR) -> dict[str, str]:
    """Load Markdown corpus documents keyed by filename.

    Args:
        corpus_dir: Directory containing ``*.md`` policy documents.

    Returns:
        Mapping of document filename to stripped UTF-8 document text.

    Raises:
        ReplacementTargetNotFoundError: If a replacement field names no document.
        ReplacementCycleError: If replacement fields form a loop.
        ValueError: If ``corpus_dir`` contains no Markdown documents.

    Assumes:
        Corpus filenames are stable source identifiers used by retrieval results.
    """

    return {
        doc_id: document.text
        for doc_id, document in _load_corpus_documents(corpus_dir).items()
    }


def load_corpus_chunks(corpus_dir: Path = DEFAULT_CORPUS_DIR) -> list[ChunkRecord]:
    """Load corpus chunks with the replacement labels used by both stores.

    Args:
        corpus_dir: Directory containing Markdown policy documents.

    Returns:
        Ordered chunk records with ``status`` and resolved ``replaced_by`` labels.

    Raises:
        ReplacementTargetNotFoundError: If a replacement link names no document.
        ReplacementCycleError: If replacement links form a loop.
        ValueError: If ``corpus_dir`` contains no Markdown documents.
    """

    return _chunks_from_documents(_load_corpus_documents(corpus_dir))


def chunk_document(doc_id: str, text: str, max_words: int = MAX_CHUNK_WORDS) -> list[dict[str, str]]:
    """Split a document into paragraph chunks that each name their source document.

    Args:
        doc_id: Stable source identifier, usually the Markdown filename.
        text: Full document text, split wherever a blank line ends a paragraph.
        max_words: Soft maximum number of words per chunk.

    Returns:
        Ordered chunk dictionaries with ``doc_id``, ``chunk_id``, and ``text`` keys.

    Assumes:
        Paragraphs remain intact even when an individual paragraph exceeds ``max_words``.
    """

    paragraphs = [paragraph.strip() for paragraph in text.split("\n\n") if paragraph.strip()]
    chunks: list[dict[str, str]] = []
    current: list[str] = []
    current_word_count = 0

    for paragraph in paragraphs:
        paragraph_word_count = len(paragraph.split())
        if current and current_word_count + paragraph_word_count > max_words:
            chunks.append(_make_chunk(doc_id, len(chunks), current))
            current = []
            current_word_count = 0

        current.append(paragraph)
        current_word_count += paragraph_word_count

    if current:
        chunks.append(_make_chunk(doc_id, len(chunks), current))

    return chunks


def ingest_corpus(
    corpus_dir: Path = DEFAULT_CORPUS_DIR,
    chroma_dir: Path = DEFAULT_CHROMA_DIR,
    vector_store: VectorStoreName | None = None,
    database_url: str | None = None,
    chunk_summaries: ChunkSummarySelection = ADOPTED_CHUNK_SUMMARIES,
) -> int:
    """Persist the Markdown corpus as embedded chunks in the configured store.

    Args:
        corpus_dir: Directory containing source Markdown policy documents.
        chroma_dir: Directory where the Chroma collection should be persisted.
        vector_store: Optional adapter override. Defaults to ``VECTOR_STORE``.
        database_url: Optional Postgres URL override for pgvector ingestion.
        chunk_summaries: JSONL file whose one-line summaries are placed before
            their current chunks. ``ADOPTED_CHUNK_SUMMARIES`` uses the adopted
            file with local embeddings and plain chunks with hash embeddings.
            Passing ``None`` requests plain chunks for every configuration.

    Returns:
        Number of chunks written to the collection.

    Raises:
        ChunkSummaryFileError: If the selected summary file cannot be matched
            exactly to the current corpus chunks.
        ValueError: If no Markdown documents or chunks are available.

    Assumes:
        Re-ingestion may replace the existing vector-store contents.
    """

    selected_store = vector_store or configured_vector_store()
    selected_summaries = _chunk_summaries_for_load(chunk_summaries)

    documents = _load_corpus_documents(corpus_dir)
    chunks = _chunks_from_documents(documents)
    if not chunks:
        raise ValueError(f"no chunks produced from {corpus_dir}")

    indexed_chunks = (
        add_chunk_summaries(chunks, selected_summaries)
        if selected_summaries is not None
        else chunks
    )
    texts = [chunk["text"] for chunk in indexed_chunks]
    # why: Ingest is the only path allowed to warm a missing local model artifact cache.
    embedder = configured_embedder(allow_model_download=True)
    embeddings = embedder.embed_texts(texts)
    if selected_store == "pgvector":
        load_record = build_load_record(
            load_name="chunk summaries" if selected_summaries is not None else "plain",
            extra_file=selected_summaries,
            vector_store=selected_store,
            # why: The hash reads corpus/ and the files beside it. Under another folder name,
            # it could describe documents this load didn't use.
            data_dir=corpus_dir.parent if corpus_dir.name == "corpus" else None,
        )
        chunk_count = PgvectorVectorStore(database_url or configured_database_url()).replace_chunks(
            indexed_chunks,
            embeddings,
            embedding_dimension=embedder.dimension,
            load_record=load_record,
        )
        logger.info(
            "corpus_ingested",
            extra={
                "chunk_count": chunk_count,
                "document_count": len(documents),
                "corpus_dir": str(corpus_dir),
                "embedding_dimension": embedder.dimension,
                "embedding_mode": configured_embedding_mode(),
                "vector_store": selected_store,
            },
        )
        return chunk_count

    chunk_count = _ingest_chroma(
        indexed_chunks,
        texts,
        embeddings,
        chroma_dir,
        embedder.dimension,
    )
    write_index_load_record(
        chroma_dir,
        load_name="chunk summaries" if selected_summaries is not None else "plain",
        extra_file=selected_summaries,
        vector_store=selected_store,
        data_dir=corpus_dir.parent if corpus_dir.name == "corpus" else None,
    )
    logger.info(
        "corpus_ingested",
        extra={
            "chunk_count": chunk_count,
            "document_count": len(documents),
            "corpus_dir": str(corpus_dir),
            "chroma_dir": str(chroma_dir),
            "collection_name": COLLECTION_NAME,
            "embedding_dimension": embedder.dimension,
            "embedding_mode": configured_embedding_mode(),
            "vector_store": selected_store,
            "chunk_summaries": (
                str(selected_summaries) if selected_summaries is not None else None
            ),
        },
    )
    return chunk_count


def add_chunk_summaries(chunks: list[ChunkRecord], summary_path: Path) -> list[ChunkRecord]:
    """Place a checked summary line before every current chunk.

    Args:
        chunks: Plain corpus chunks in the order ingestion will store them.
        summary_path: JSONL file with one source record and one summary line per chunk.

    Returns:
        New chunk records whose text starts with the matching summary line.

    Raises:
        ChunkSummaryFileError: If the file has invalid batches, or if chunk IDs are
            missing, unknown, or attached to the wrong document.
        StaleChunkSummaryError: If any stored text hash differs from the current chunk.

    Assumes:
        The summary file must describe every chunk exactly once so a partial
        summary load cannot be mistaken for a complete experiment.
    """

    summary_file = load_chunk_summary_file(summary_path)
    summaries_by_id = {record.chunk_id: record for record in summary_file.summaries}
    chunks_by_id = {chunk["chunk_id"]: chunk for chunk in chunks}
    missing_ids = sorted(chunks_by_id.keys() - summaries_by_id.keys())
    unknown_ids = sorted(summaries_by_id.keys() - chunks_by_id.keys())
    if missing_ids or unknown_ids:
        details: list[str] = []
        if missing_ids:
            details.append("missing: " + ", ".join(missing_ids))
        if unknown_ids:
            details.append("unknown: " + ", ".join(unknown_ids))
        raise ChunkSummaryFileError(
            f"chunk-summary ids in {summary_path} do not match the corpus; "
            + "; ".join(details)
            + ". Use --no-chunk-summaries for a plain load, or use "
            "--chunk-summaries <path> with a complete file for this corpus."
        )

    indexed_chunks: list[ChunkRecord] = []
    for chunk in chunks:
        summary = summaries_by_id[chunk["chunk_id"]]
        if summary.doc_id != chunk["doc_id"]:
            raise ChunkSummaryFileError(
                f"chunk summary {summary.chunk_id!r} names document {summary.doc_id!r}, "
                f"not {chunk['doc_id']!r}"
            )
        current_hash = chunk_text_sha256(chunk["text"])
        if summary.chunk_sha256 != current_hash:
            raise StaleChunkSummaryError(
                f"chunk summary {summary.chunk_id!r} was written for different text"
            )
        indexed_chunks.append(
            {
                **chunk,
                "text": f"{summary.summary}\n\n{chunk['text']}",
            }
        )
    return indexed_chunks


def index_load_record_path(chroma_dir: Path) -> Path:
    """Return the sidecar path used to describe the local index load.

    Args:
        chroma_dir: Directory containing the local Chroma index.

    Returns:
        JSON file path adjacent to the Chroma data files.
    """

    return chroma_dir / LOAD_RECORD_FILENAME


def read_index_load_record(chroma_dir: Path) -> IndexLoadRecord | None:
    """Read the completed local-index load record when it is available.

    Args:
        chroma_dir: Directory containing the local Chroma index.

    Returns:
        Parsed load details, or ``None`` when the sidecar is missing or cannot
        be trusted.
    """

    record_path = index_load_record_path(chroma_dir)
    try:
        return IndexLoadRecord.model_validate_json(record_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValidationError, json.JSONDecodeError) as exc:
        logger.warning(
            "index_load_record_unavailable",
            extra={"record_path": str(record_path), "error_type": type(exc).__name__},
        )
        return None


def write_index_load_record(
    chroma_dir: Path,
    *,
    load_name: str,
    extra_file: Path | None,
    vector_store: VectorStoreName,
    loaded_at: datetime | None = None,
    data_dir: Path | None = DEFAULT_DATA_DIR,
) -> IndexLoadRecord:
    """Write the local-index load details after chunks have been persisted.

    Args:
        chroma_dir: Directory containing the local Chroma index.
        load_name: Name for the source material added by this load.
        extra_file: Optional added file whose SHA-256 identifies its bytes.
        vector_store: Store that received the chunks.
        loaded_at: UTC timestamp override used by tests.
        data_dir: Folder holding the policy, summary and account files; None for an alternate corpus folder.

    Returns:
        The record written beside the index.

    Raises:
        ValueError: If ``load_name`` is blank or ``loaded_at`` has no timezone.
        OSError: If the sidecar cannot be written.
    """

    load_record = build_load_record(
        load_name=load_name,
        extra_file=extra_file,
        vector_store=vector_store,
        loaded_at=loaded_at,
        data_dir=data_dir,
    )
    record_path = index_load_record_path(chroma_dir)
    record_path.parent.mkdir(parents=True, exist_ok=True)
    record_path.write_text(load_record.model_dump_json() + "\n", encoding="utf-8")
    logger.info(
        "index_load_record_written",
        extra={
            "record_path": str(record_path),
            "load_name": load_record.load_name,
            "vector_store": load_record.vector_store,
            "extra_file_present": load_record.extra_file_path is not None,
            "extra_file_path": load_record.extra_file_path,
        },
    )
    return load_record


def build_load_record(
    *,
    load_name: str,
    extra_file: Path | None,
    vector_store: VectorStoreName,
    loaded_at: datetime | None = None,
    data_dir: Path | None = DEFAULT_DATA_DIR,
) -> IndexLoadRecord:
    """Build the details that identify a completed corpus load.

    Args:
        load_name: Name for the source material added by this load.
        extra_file: Optional added file whose SHA-256 identifies its bytes.
        vector_store: Store that received the chunks.
        loaded_at: UTC time for a local-index record or tests. PostgreSQL
            replaces it with the time when its chunk write finishes.
        data_dir: Folder holding the policy, summary and account files; None for an alternate corpus folder.

    Returns:
        Validated completed-load details for either vector store.

    Raises:
        ValueError: If ``load_name`` is blank or ``loaded_at`` has no timezone.
    """

    if not load_name.strip():
        raise ValueError("load_name must not be blank")
    completed_at = loaded_at or datetime.now(UTC)
    if completed_at.tzinfo is None:
        raise ValueError("loaded_at must include a timezone")
    # why: A retest reuses an earlier run as its before-run only when the data versions match. So
    # only the load this mode adopts may claim one; a load built another way records "".
    mode = configured_embedding_mode()
    adopted = data_dir is not None and (
        (mode == "hash" and extra_file is None)
        or (mode == "local" and extra_file is not None
            and extra_file.resolve() == (data_dir / "chunk-summaries.jsonl").resolve())
    )
    version = data_version(data_dir) if adopted and data_dir is not None else ""
    return IndexLoadRecord(
        load_name=load_name,
        extra_file_path=str(extra_file) if extra_file is not None else None,
        extra_file_sha256=(
            hashlib.sha256(extra_file.read_bytes()).hexdigest() if extra_file is not None else None
        ),
        embedding_model=configured_embedding_model(),
        embedding_mode=mode,
        vector_store=vector_store,
        loaded_at=completed_at.astimezone(UTC),
        data_version=version,
    )


def main(
    argv: Sequence[str] | None = None,
    *,
    output: TextIO | None = None,
    error: TextIO | None = None,
) -> int:
    """Populate the configured vector store from the local policy corpus.

    Args:
        argv: Command-line arguments excluding the executable name.
        output: Stream for successful ingestion output.
        error: Stream for configuration or ingestion errors.

    Returns:
        Process-style exit code: ``0`` on success and ``1`` for an invalid
        ingestion configuration or corpus.
    """

    load_local_env()
    parsed = _parse_args(argv)
    out = output or sys.stdout
    err = error or sys.stderr

    try:
        selected_store = parsed.store or configured_vector_store()
        chunk_count = ingest_corpus(
            corpus_dir=parsed.corpus_dir,
            chroma_dir=parsed.chroma_dir,
            vector_store=selected_store,
            database_url=parsed.database_url,
            chunk_summaries=parsed.chunk_summaries,
        )
    except ValueError as exc:
        print(str(exc), file=err)
        return 1

    print(f"Ingested {chunk_count} chunks into {selected_store}.", file=out)
    return 0


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    """Parse arguments for the standalone corpus-ingestion command.

    Args:
        argv: Command-line arguments excluding the executable name.

    Returns:
        Parsed command-line options for corpus and store selection.
    """

    parser = argparse.ArgumentParser(description="Populate a DeployDesk vector store.")
    parser.add_argument("--corpus-dir", type=Path, default=DEFAULT_CORPUS_DIR)
    parser.add_argument("--chroma-dir", type=Path, default=DEFAULT_CHROMA_DIR)
    parser.add_argument(
        "--store",
        choices=("chroma", "pgvector"),
        help="Override VECTOR_STORE for this ingestion run.",
    )
    parser.add_argument(
        "--database-url",
        help="Override DATABASE_URL for a pgvector ingestion run.",
    )
    summary_group = parser.add_mutually_exclusive_group()
    summary_group.add_argument(
        "--chunk-summaries",
        type=Path,
        default=ADOPTED_CHUNK_SUMMARIES,
        help="Use another checked summary file for this corpus load.",
    )
    summary_group.add_argument(
        "--no-chunk-summaries",
        dest="chunk_summaries",
        action="store_const",
        const=None,
        help="Load plain corpus chunks without the adopted summary lines.",
    )
    return parser.parse_args(argv)


def _chunk_summaries_for_load(
    requested: ChunkSummarySelection,
) -> Path | None:
    """Resolve a summary choice from the configured embedding mode.

    Args:
        requested: Explicit file, explicit plain choice, or the adopted default.
            The adopted default reads ``EMBEDDINGS`` through the configured
            embedding mode.

    Returns:
        The file to prefix, or ``None`` for a plain load.
    """

    # why: Only the local embedding mode was measured with these lines. Explicit ``None`` and
    # the fast hash stand-in remain plain until a separate comparison supports changing them.
    if requested == ADOPTED_CHUNK_SUMMARIES:
        if configured_embedding_mode() == "local":
            return DEFAULT_CHUNK_SUMMARIES_PATH
        return None
    return requested


def _ingest_chroma(
    chunks: list[ChunkRecord],
    texts: list[str],
    embeddings: list[list[float]],
    chroma_dir: Path,
    embedding_dimension: int,
) -> int:
    # why: The demo export reads the same chunks without starting Chroma's search runtime.
    import chromadb
    from chromadb.config import Settings

    suppress_chroma_telemetry_logging()
    client = chromadb.PersistentClient(
        path=str(chroma_dir),
        settings=Settings(anonymized_telemetry=False),
    )
    if _collection_exists(client, COLLECTION_NAME):
        client.delete_collection(COLLECTION_NAME)

    collection = client.get_or_create_collection(
        COLLECTION_NAME,
        metadata={"embedding_dimension": embedding_dimension},
    )
    collection.add(
        ids=[chunk["chunk_id"] for chunk in chunks],
        documents=texts,
        metadatas=[
            {
                "doc_id": chunk["doc_id"],
                "chunk_id": chunk["chunk_id"],
                "status": chunk["status"],
                # why: Chroma metadata cannot store null, so an empty value represents no link.
                "replaced_by": chunk["replaced_by"] or "",
            }
            for chunk in chunks
        ],
        # why: Chroma accepts list[list[float]] at runtime, but its public stub is narrower.
        embeddings=cast(Any, embeddings),
    )
    return len(chunks)


def _collection_exists(client: chromadb.ClientAPI, collection_name: str) -> bool:
    collection_names: set[str] = set()
    for collection in client.list_collections():
        # why: Chroma 0.6 returns names; older versions returned collection objects.
        if isinstance(collection, str):
            collection_names.add(collection)
            continue
        collection_names.add(collection.name)
    return collection_name in collection_names


def _make_chunk(doc_id: str, index: int, paragraphs: list[str]) -> dict[str, str]:
    chunk_id = f"{doc_id}::chunk-{index}"
    return {
        "doc_id": doc_id,
        "chunk_id": chunk_id,
        "text": "\n\n".join(paragraphs),
    }


def _load_corpus_documents(corpus_dir: Path) -> dict[str, _CorpusDocument]:
    """Load documents and resolve every replacement link before chunking.

    Args:
        corpus_dir: Directory containing Markdown policy documents.

    Returns:
        Documents keyed by filename with active or replaced labels.

    Raises:
        ReplacementTargetNotFoundError: If a replacement field names no document.
        ReplacementCycleError: If replacement fields form a loop.
        ValueError: If the directory contains no Markdown documents.
    """

    raw_texts = {
        path.name: path.read_text(encoding="utf-8").strip()
        for path in sorted(corpus_dir.glob("*.md"))
    }
    if not raw_texts:
        raise ValueError(f"no markdown docs found in {corpus_dir}")

    direct_links = {
        doc_id: _replacement_target(doc_id, text)
        for doc_id, text in raw_texts.items()
    }
    return {
        doc_id: _CorpusDocument(
            # why: The field is for ingestion, not retrieved policy prose; removing it keeps
            # the stored text and embedding unchanged when the label is added, and the test
            # checks that no indexed chunk can retrieve the field.
            text=_strip_replacement_field(text),
            status="replaced" if direct_links[doc_id] is not None else "active",
            replaced_by=_resolve_replacement(doc_id, direct_links),
        )
        for doc_id, text in raw_texts.items()
    }


def _chunks_from_documents(documents: dict[str, _CorpusDocument]) -> list[ChunkRecord]:
    """Turn loaded documents into store records without losing replacement labels."""

    chunks: list[ChunkRecord] = []
    for doc_id, document in documents.items():
        for chunk in chunk_document(doc_id, document.text):
            chunks.append(
                {
                    "doc_id": chunk["doc_id"],
                    "chunk_id": chunk["chunk_id"],
                    "text": chunk["text"],
                    "status": document.status,
                    "replaced_by": document.replaced_by,
                }
            )
    return chunks


def _replacement_target(doc_id: str, text: str) -> str | None:
    """Read one machine-readable replacement field from a document."""

    matches = list(REPLACEMENT_FIELD_PATTERN.finditer(text))
    if len(matches) > 1:
        raise ValueError(f"{doc_id} contains multiple replaced_by fields")
    return None if not matches else matches[0].group("replaced_by")


def _strip_replacement_field(text: str) -> str:
    """Remove the ingestion-only replacement field before chunking policy prose."""

    return REPLACEMENT_FIELD_PATTERN.sub("", text).strip()


def _resolve_replacement(doc_id: str, direct_links: dict[str, str | None]) -> str | None:
    """Resolve one document's direct link to the final active document."""

    visited: list[str] = []
    current = doc_id
    while True:
        target = direct_links[current]
        if target is None:
            return None if current == doc_id else current
        if target not in direct_links:
            raise ReplacementTargetNotFoundError(
                f"replacement target {target!r} from {current!r} does not exist"
            )
        if target in visited or target == current:
            cycle = " -> ".join([*visited, current, target])
            raise ReplacementCycleError(f"replacement links form a loop: {cycle}")
        visited.append(current)
        current = target


if __name__ == "__main__":
    raise SystemExit(main())
