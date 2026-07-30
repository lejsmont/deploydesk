"""Ingest Markdown billing-policy documents into the configured vector store.

Markdown files from ``data/corpus`` are chunked, embedded with the selected
provider, and persisted for retrieval tests and demos.
"""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any, TextIO, cast

import chromadb
from chromadb.config import Settings

from deploydesk.config import (
    VectorStoreName,
    configured_database_url,
    configured_embedding_mode,
    configured_vector_store,
    load_local_env,
    project_root_from,
    suppress_chroma_telemetry_logging,
)
from deploydesk.embeddings import configured_embedder
from deploydesk.retrieval.pgvector_store import PgvectorVectorStore

logger = logging.getLogger(__name__)

PROJECT_ROOT = project_root_from(Path(__file__))
DEFAULT_CORPUS_DIR = PROJECT_ROOT / "data" / "corpus"
DEFAULT_CHROMA_DIR = PROJECT_ROOT / ".chroma"
COLLECTION_NAME = "deploydesk_corpus"
# why: This keeps chunks narrow enough for source-grounded snippets while preserving paragraphs.
MAX_CHUNK_WORDS = 140


def load_corpus_docs(corpus_dir: Path = DEFAULT_CORPUS_DIR) -> dict[str, str]:
    """Load Markdown corpus documents keyed by filename.

    Args:
        corpus_dir: Directory containing ``*.md`` policy documents.

    Returns:
        Mapping of document filename to stripped UTF-8 document text.

    Raises:
        ValueError: If ``corpus_dir`` contains no Markdown documents.

    Assumes:
        Corpus filenames are stable source identifiers used by retrieval results.
    """

    docs = {
        path.name: path.read_text(encoding="utf-8").strip()
        for path in sorted(corpus_dir.glob("*.md"))
    }
    if not docs:
        raise ValueError(f"no markdown docs found in {corpus_dir}")
    return docs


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
) -> int:
    """Persist the Markdown corpus as embedded chunks in the configured store.

    Args:
        corpus_dir: Directory containing source Markdown policy documents.
        chroma_dir: Directory where the Chroma collection should be persisted.
        vector_store: Optional adapter override. Defaults to ``VECTOR_STORE``.
        database_url: Optional Postgres URL override for pgvector ingestion.

    Returns:
        Number of chunks written to the collection.

    Raises:
        ValueError: If no Markdown documents or chunks are available.

    Assumes:
        Re-ingestion may replace the existing vector-store contents.
    """

    docs = load_corpus_docs(corpus_dir)
    chunks = [
        chunk
        for doc_id, text in docs.items()
        for chunk in chunk_document(doc_id, text)
    ]
    if not chunks:
        raise ValueError(f"no chunks produced from {corpus_dir}")

    texts = [chunk["text"] for chunk in chunks]
    # why: Ingest is the only path allowed to warm a missing local model artifact cache.
    embedder = configured_embedder(allow_model_download=True)
    embeddings = embedder.embed_texts(texts)
    selected_store = vector_store or configured_vector_store()
    if selected_store == "pgvector":
        chunk_count = PgvectorVectorStore(database_url or configured_database_url()).replace_chunks(
            chunks,
            embeddings,
            embedding_dimension=embedder.dimension,
        )
        logger.info(
            "corpus_ingested",
            extra={
                "chunk_count": chunk_count,
                "document_count": len(docs),
                "corpus_dir": str(corpus_dir),
                "embedding_dimension": embedder.dimension,
                "embedding_mode": configured_embedding_mode(),
                "vector_store": selected_store,
            },
        )
        return chunk_count

    chunk_count = _ingest_chroma(chunks, texts, embeddings, chroma_dir, embedder.dimension)
    logger.info(
        "corpus_ingested",
        extra={
            "chunk_count": chunk_count,
            "document_count": len(docs),
            "corpus_dir": str(corpus_dir),
            "chroma_dir": str(chroma_dir),
            "collection_name": COLLECTION_NAME,
            "embedding_dimension": embedder.dimension,
            "embedding_mode": configured_embedding_mode(),
            "vector_store": selected_store,
        },
    )
    return chunk_count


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
    return parser.parse_args(argv)


def _ingest_chroma(
    chunks: list[dict[str, str]],
    texts: list[str],
    embeddings: list[list[float]],
    chroma_dir: Path,
    embedding_dimension: int,
) -> int:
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
        metadatas=[{"doc_id": chunk["doc_id"], "chunk_id": chunk["chunk_id"]} for chunk in chunks],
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


if __name__ == "__main__":
    raise SystemExit(main())
