"""Behavior tests for the standalone corpus-ingestion command."""

from __future__ import annotations

import hashlib
import importlib.util
import sys
from datetime import UTC, datetime
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import chromadb
import pytest

import deploydesk.ingest as ingest_module
from deploydesk.chunk_summary_file import (
    ChunkSummaryRecord,
    ChunkSummarySource,
    StaleChunkSummaryError,
    chunk_text_sha256,
    write_chunk_summary_file,
)
from deploydesk.embeddings import embed_text
from deploydesk.ingest import (
    ADOPTED_CHUNK_SUMMARIES,
    ReplacementCycleError,
    ReplacementTargetNotFoundError,
    add_chunk_summaries,
    index_load_record_path,
    load_corpus_chunks,
    load_corpus_docs,
    main,
    read_index_load_record,
    write_index_load_record,
)
from deploydesk.retrieval.chroma_store import ChromaVectorStore
from deploydesk.retrieval.store import ChunkRecord, IndexLoadRecord
from deploydesk.retrieve import retrieve


def test_ingest_empty_document_refuses_without_chunks(tmp_path: Path) -> None:
    """Refuse an existing Markdown document whose content produces no chunks."""

    (tmp_path / "empty.md").write_text("   \n")
    with pytest.raises(ValueError) as raised:
        ingest_module.ingest_corpus(tmp_path, tmp_path / "index", chunk_summaries=None)
    assert str(raised.value) == f"no chunks produced from {tmp_path}"
    assert not (tmp_path / "index").exists()


@pytest.mark.parametrize("content", ["not JSON", "{}"])
def test_ingest_invalid_load_record_warns_and_returns_none(
    tmp_path: Path, content: str, caplog: pytest.LogCaptureFixture,
) -> None:
    """Flag an unreadable load record instead of trusting its metadata."""

    path = index_load_record_path(tmp_path)
    path.write_text(content)
    assert read_index_load_record(tmp_path) is None
    event = next(record for record in caplog.records if record.message == "index_load_record_unavailable")
    assert event.record_path == str(path)
    assert event.error_type == "ValidationError"


def test_ingest_unreadable_load_record_warns_and_returns_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """Treat a filesystem read failure as unavailable load metadata."""

    monkeypatch.setattr(Path, "read_text", Mock(side_effect=PermissionError("denied")))
    assert read_index_load_record(tmp_path) is None
    event = next(record for record in caplog.records if record.message == "index_load_record_unavailable")
    assert event.record_path == str(index_load_record_path(tmp_path))
    assert event.error_type == "PermissionError"


def test_ingest_older_chroma_collection_objects_are_replaced(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Accept the collection objects returned by supported older Chroma versions."""

    (tmp_path / "policy.md").write_text("Policy text.")
    collection = Mock()
    client = Mock()
    client.list_collections.return_value = [SimpleNamespace(name=ingest_module.COLLECTION_NAME)]
    client.get_or_create_collection.return_value = collection
    monkeypatch.setattr(chromadb, "PersistentClient", Mock(return_value=client))
    count = ingest_module.ingest_corpus(tmp_path, tmp_path / "index", chunk_summaries=None)
    assert count == 1
    client.delete_collection.assert_called_once_with(ingest_module.COLLECTION_NAME)
    assert collection.add.call_args.kwargs["documents"] == ["Policy text."]


def test_ingest_missing_markdown_documents_refuses(tmp_path: Path) -> None:
    """Report an empty corpus rather than create an empty index."""

    with pytest.raises(ValueError) as raised:
        load_corpus_docs(tmp_path)
    assert str(raised.value) == f"no markdown docs found in {tmp_path}"


def test_ingest_repeated_replacement_fields_refuses(tmp_path: Path) -> None:
    """Reject two replacement targets before resolving either target."""

    (tmp_path / "old.md").write_text("<!-- replaced_by: first.md -->\n<!-- replaced_by: second.md -->\nOld policy.")
    with pytest.raises(ValueError) as raised:
        load_corpus_docs(tmp_path)
    assert str(raised.value) == "old.md contains multiple replaced_by fields"


def _write_summary_file(path: Path, chunks: list[ChunkRecord]) -> Path:
    """Write a complete summary file for test chunk mappings.

    Args:
        path: Exact JSONL output path.
        chunks: Chunk mappings with string ids and text.

    Returns:
        The written test file path.
    """

    records = [
        ChunkSummaryRecord(
            chunk_id=str(chunk["chunk_id"]),
            doc_id=str(chunk["doc_id"]),
            summary=f"Summary for {chunk['chunk_id']}",
            chunk_sha256=chunk_text_sha256(str(chunk["text"])),
        )
        for chunk in chunks
    ]
    return write_chunk_summary_file(
        path,
        source=ChunkSummarySource(
            written_by="person",
            written_on=datetime(2026, 8, 14, tzinfo=UTC).date(),
        ),
        summaries=records,
    )


def test_ingest_main_populates_chroma_and_replaces_chunks_on_rerun(tmp_path: Path) -> None:
    """Assert the command replaces the target collection when source content changes.

    Args:
        tmp_path: Pytest-managed corpus and Chroma directories.
    """

    corpus_dir = tmp_path / "corpus"
    corpus_dir.mkdir()
    source = corpus_dir / "refunds.md"
    chroma_dir = tmp_path / "chroma"
    source.write_text("# Refunds\n\nOriginal refund terms.", encoding="utf-8")

    first_output = StringIO()
    first_exit_code = main(
        [
            "--corpus-dir",
            str(corpus_dir),
            "--chroma-dir",
            str(chroma_dir),
            "--store",
            "chroma",
            "--no-chunk-summaries",
        ],
        output=first_output,
        error=StringIO(),
    )

    source.write_text("# Refunds\n\nReplacement refund terms.", encoding="utf-8")
    second_output = StringIO()
    second_exit_code = main(
        [
            "--corpus-dir",
            str(corpus_dir),
            "--chroma-dir",
            str(chroma_dir),
            "--store",
            "chroma",
            "--no-chunk-summaries",
        ],
        output=second_output,
        error=StringIO(),
    )
    chunks = retrieve("replacement refund terms", k=1, chroma_dir=chroma_dir)

    assert first_exit_code == 0
    assert second_exit_code == 0
    assert first_output.getvalue() == "Ingested 1 chunks into chroma.\n"
    assert second_output.getvalue() == "Ingested 1 chunks into chroma.\n"
    assert [chunk.text for chunk in chunks] == ["# Refunds\n\nReplacement refund terms."]
    load_record = read_index_load_record(chroma_dir)
    assert load_record is not None
    assert load_record.load_name == "plain"
    assert load_record.extra_file_path is None
    assert load_record.extra_file_sha256 is None
    assert load_record.embedding_mode == "hash"
    assert load_record.vector_store == "chroma"


def test_index_load_record_hashes_an_added_file_and_keeps_its_utc_time(tmp_path: Path) -> None:
    """Assert a local-index sidecar identifies an added file by bytes and load time.

    Args:
        tmp_path: Pytest-managed directory for a load record and added file.
    """

    chroma_dir = tmp_path / "chroma"
    added_file = tmp_path / "generated-lines.jsonl"
    added_file.write_text('{"chunk_id":"sample","line":"one"}\n', encoding="utf-8")
    loaded_at = datetime(2026, 8, 11, 9, 10, 11, tzinfo=UTC)

    written = write_index_load_record(
        chroma_dir,
        load_name="generated-lines",
        extra_file=added_file,
        vector_store="chroma",
        loaded_at=loaded_at,
    )
    read_back = read_index_load_record(chroma_dir)

    assert index_load_record_path(chroma_dir).exists()
    assert read_back == written
    assert written.extra_file_path == str(added_file)
    assert written.extra_file_sha256 == hashlib.sha256(added_file.read_bytes()).hexdigest()
    assert written.embedding_model == "deploydesk-token-hash-v1"
    assert written.loaded_at == loaded_at


def test_old_chroma_load_record_reads_with_empty_data_version(tmp_path: Path) -> None:
    """A sidecar written before data versions existed still opens."""
    record = write_index_load_record(tmp_path, load_name="plain", extra_file=None, vector_store="chroma")
    index_load_record_path(tmp_path).write_text(record.model_dump_json(exclude={"data_version"}))
    assert read_index_load_record(tmp_path).data_version == ""


def test_index_load_record_rejects_blank_load_name(tmp_path: Path) -> None:
    """Assert an index load record names the material that was loaded.

    Args:
        tmp_path: Pytest-managed directory where no record should be written.
    """

    with pytest.raises(ValueError, match="load_name must not be blank"):
        write_index_load_record(
            tmp_path / "chroma",
            load_name=" ",
            extra_file=None,
            vector_store="chroma",
        )


def test_index_load_record_rejects_naive_load_time(tmp_path: Path) -> None:
    """Assert a load record refuses a time whose UTC meaning is unknown.

    Args:
        tmp_path: Pytest-managed directory where no record should be written.
    """

    with pytest.raises(ValueError, match="loaded_at must include a timezone"):
        write_index_load_record(
            tmp_path / "chroma",
            load_name="plain",
            extra_file=None,
            vector_store="chroma",
            loaded_at=datetime(2026, 8, 11, 9, 10, 11),
        )


def test_summary_load_rejects_text_changed_after_summary_was_written(tmp_path: Path) -> None:
    """Assert an edited chunk stops instead of using its old summary line."""

    chunks: list[ChunkRecord] = [
        {
            "doc_id": "policy.md",
            "chunk_id": "policy.md::chunk-0",
            "text": "Current policy wording.",
            "status": "active",
            "replaced_by": None,
        }
    ]
    summary_path = _write_summary_file(tmp_path / "summaries.jsonl", chunks)
    chunks[0]["text"] = "Edited policy wording."

    with pytest.raises(StaleChunkSummaryError, match="written for different text"):
        add_chunk_summaries(chunks, summary_path)


def test_default_summary_mismatch_names_plain_load_recovery(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert an unrelated corpus gets a usable recovery command, not only chunk ids.

    Args:
        tmp_path: Pytest-managed corpus and Chroma directories.
        monkeypatch: Pytest fixture for selecting the adopted embedding configuration.
    """

    corpus_dir = tmp_path / "corpus"
    corpus_dir.mkdir()
    (corpus_dir / "other-policy.md").write_text(
        "# Other policy\n\nThis corpus has no records in the adopted summary file.",
        encoding="utf-8",
    )
    error = StringIO()

    monkeypatch.setenv("EMBEDDINGS", "local")
    exit_code = main(
        [
            "--corpus-dir",
            str(corpus_dir),
            "--chroma-dir",
            str(tmp_path / "chroma"),
            "--store",
            "chroma",
        ],
        output=StringIO(),
        error=error,
    )

    message = error.getvalue()
    assert exit_code == 1
    assert str(ingest_module.DEFAULT_CHUNK_SUMMARIES_PATH) in message
    assert "--no-chunk-summaries" in message


def test_hash_chroma_load_stays_plain_when_summary_option_is_omitted(
    tmp_path: Path,
) -> None:
    """Assert the unmeasured hash configuration does not adopt summary text.

    Args:
        tmp_path: Pytest-managed corpus and Chroma directories.
    """

    corpus_dir = tmp_path / "corpus"
    corpus_dir.mkdir()
    (corpus_dir / "policy.md").write_text(
        "# Policy\n\nThe original policy body.",
        encoding="utf-8",
    )
    chunks = load_corpus_chunks(corpus_dir)
    chroma_dir = tmp_path / "chroma"

    exit_code = main(
        [
            "--corpus-dir",
            str(corpus_dir),
            "--chroma-dir",
            str(tmp_path / "chroma"),
            "--store",
            "chroma",
        ],
        output=StringIO(),
        error=StringIO(),
    )

    stored = ChromaVectorStore(chroma_dir).query(
        embed_text("original policy body"),
        n_results=1,
    )
    load_record = read_index_load_record(chroma_dir)
    assert exit_code == 0
    assert stored[0].text == chunks[0]["text"]
    assert load_record is not None
    assert load_record.load_name == "plain"
    assert load_record.extra_file_path is None


def test_summary_load_prefixes_embedding_input_and_stored_word_ranking_text(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert one prefixed text feeds meaning search and later word ranking.

    Args:
        tmp_path: Pytest-managed corpus, summary, and Chroma directories.
        monkeypatch: Pytest fixture for recording the text passed to embeddings.
    """

    corpus_dir = tmp_path / "corpus"
    corpus_dir.mkdir()
    (corpus_dir / "policy.md").write_text(
        "# Policy\n\nThe original policy body.",
        encoding="utf-8",
    )
    chunks = load_corpus_chunks(corpus_dir)
    summary_path = _write_summary_file(tmp_path / "summaries.jsonl", chunks)
    embedded_texts: list[str] = []

    class RecordingEmbedder:
        """Return small vectors while recording every meaning-index input."""

        dimension = 2

        def embed_texts(self, texts: list[str]) -> list[list[float]]:
            """Record input text and return one same-sized vector per item."""

            embedded_texts.extend(texts)
            return [[0.0, 0.0] for _text in texts]

    monkeypatch.setattr(
        ingest_module,
        "configured_embedder",
        lambda *, allow_model_download: RecordingEmbedder(),
    )
    chroma_dir = tmp_path / "chroma"

    ingest_module.ingest_corpus(
        corpus_dir=corpus_dir,
        chroma_dir=chroma_dir,
        chunk_summaries=summary_path,
    )

    stored = ChromaVectorStore(chroma_dir).query([0.0, 0.0], n_results=1)
    expected_text = f"Summary for {chunks[0]['chunk_id']}\n\n{chunks[0]['text']}"
    load_record = read_index_load_record(chroma_dir)

    assert embedded_texts == [expected_text]
    assert [candidate.text for candidate in stored] == [expected_text]
    assert load_record is not None
    assert load_record.load_name == "chunk summaries"
    assert load_record.extra_file_path == str(summary_path)
    assert load_record.extra_file_sha256 == hashlib.sha256(summary_path.read_bytes()).hexdigest()


def test_plain_load_keeps_chunk_text_unchanged(tmp_path: Path) -> None:
    """Assert the plain-load choice retains the corpus chunk text."""

    corpus_dir = tmp_path / "corpus"
    corpus_dir.mkdir()
    (corpus_dir / "policy.md").write_text(
        "# Policy\n\nThe first plain policy paragraph.\n\nThe second plain policy paragraph.",
        encoding="utf-8",
    )
    expected_chunks = load_corpus_chunks(corpus_dir)
    chroma_dir = tmp_path / "chroma"

    ingest_module.ingest_corpus(
        corpus_dir=corpus_dir,
        chroma_dir=chroma_dir,
        chunk_summaries=None,
    )
    candidates = ChromaVectorStore(chroma_dir).query(
        embed_text("plain policy paragraph"),
        n_results=len(expected_chunks),
    )

    assert {candidate.chunk_id: candidate.text for candidate in candidates} == {
        chunk["chunk_id"]: chunk["text"] for chunk in expected_chunks
    }


def test_local_embedding_chroma_load_uses_adopted_chunk_summaries_by_default(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert the measured embedding configuration prefixes the adopted file.

    Args:
        tmp_path: Pytest-managed corpus, summary, and Chroma directories.
        monkeypatch: Pytest fixture for replacing the checked-in summary path.
    """

    corpus_dir = tmp_path / "corpus"
    corpus_dir.mkdir()
    (corpus_dir / "policy.md").write_text(
        "# Policy\n\nCurrent policy body.",
        encoding="utf-8",
    )
    chunks = load_corpus_chunks(corpus_dir)
    summary_path = _write_summary_file(tmp_path / "summaries.jsonl", chunks)

    class FixedLocalEmbedder:
        """Return test vectors without downloading the configured local model."""

        dimension = 2

        def embed_texts(self, texts: list[str]) -> list[list[float]]:
            """Return one same-sized vector per supplied chunk text."""

            return [[0.0, 0.0] for _text in texts]

    monkeypatch.setenv("EMBEDDINGS", "local")
    monkeypatch.setattr(ingest_module, "DEFAULT_CHUNK_SUMMARIES_PATH", summary_path)
    monkeypatch.setattr(
        ingest_module,
        "configured_embedder",
        lambda *, allow_model_download: FixedLocalEmbedder(),
    )
    chroma_dir = tmp_path / "chroma"

    exit_code = main(
        [
            "--corpus-dir",
            str(corpus_dir),
            "--chroma-dir",
            str(chroma_dir),
            "--store",
            "chroma",
        ],
        output=StringIO(),
        error=StringIO(),
    )

    stored = ChromaVectorStore(chroma_dir).query(
        [0.0, 0.0],
        n_results=1,
    )
    load_record = read_index_load_record(chroma_dir)
    assert exit_code == 0
    assert stored[0].text == f"Summary for {chunks[0]['chunk_id']}\n\n{chunks[0]['text']}"
    assert load_record is not None
    assert load_record.load_name == "chunk summaries"
    assert load_record.extra_file_path == str(summary_path)


def test_summary_load_does_not_import_model_client_module(tmp_path: Path) -> None:
    """Assert loading a prepared summary file makes no model module appear."""

    corpus_dir = tmp_path / "corpus"
    corpus_dir.mkdir()
    (corpus_dir / "policy.md").write_text(
        "# Policy\n\nCurrent policy body.",
        encoding="utf-8",
    )
    chunks = load_corpus_chunks(corpus_dir)
    summary_path = _write_summary_file(tmp_path / "summaries.jsonl", chunks)
    previous_module = sys.modules.pop("deploydesk.llm", None)
    try:
        ingest_module.ingest_corpus(
            corpus_dir=corpus_dir,
            chroma_dir=tmp_path / "chroma",
            chunk_summaries=summary_path,
        )

        assert "deploydesk.llm" not in sys.modules
    finally:
        if previous_module is not None:
            sys.modules["deploydesk.llm"] = previous_module


def test_pgvector_summary_load_passes_prefixed_chunks_and_a_record_to_the_store(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert PostgreSQL receives summary text and the file details that identify it.

    Args:
        tmp_path: Pytest-managed corpus and summary-file paths.
        monkeypatch: Pytest fixture that records the PostgreSQL adapter input.
    """

    corpus_dir = tmp_path / "corpus"
    corpus_dir.mkdir()
    (corpus_dir / "policy.md").write_text(
        "# Policy\n\nThe policy body.",
        encoding="utf-8",
    )
    chunks = load_corpus_chunks(corpus_dir)
    summary_path = _write_summary_file(tmp_path / "summaries.jsonl", chunks)
    captured: dict[str, object] = {}

    class FakePgvectorStore:
        """Record the values that PostgreSQL ingestion would persist."""

        def __init__(self, database_url: str) -> None:
            """Record the PostgreSQL connection string."""

            captured["database_url"] = database_url

        def replace_chunks(
            self,
            stored_chunks: list[dict[str, object]],
            embeddings: list[list[float]],
            *,
            embedding_dimension: int,
            load_record: IndexLoadRecord,
        ) -> int:
            """Record text and metadata from one completed corpus load."""

            captured["chunks"] = stored_chunks
            captured["embeddings"] = embeddings
            captured["embedding_dimension"] = embedding_dimension
            captured["load_record"] = load_record
            return len(stored_chunks)

    monkeypatch.setattr(ingest_module, "PgvectorVectorStore", FakePgvectorStore)

    chunk_count = ingest_module.ingest_corpus(
        corpus_dir=corpus_dir,
        vector_store="pgvector",
        database_url="postgresql://example",
        chunk_summaries=summary_path,
    )

    load_record = captured["load_record"]
    stored_chunks = captured["chunks"]
    expected_text = f"Summary for {chunks[0]['chunk_id']}\n\n{chunks[0]['text']}"
    assert chunk_count == 1
    assert captured["database_url"] == "postgresql://example"
    assert isinstance(load_record, IndexLoadRecord)
    assert load_record.load_name == "chunk summaries"
    assert load_record.extra_file_path == str(summary_path)
    assert load_record.extra_file_sha256 == hashlib.sha256(summary_path.read_bytes()).hexdigest()
    assert load_record.vector_store == "pgvector"
    assert isinstance(stored_chunks, list)
    assert [chunk["text"] for chunk in stored_chunks] == [expected_text]


def test_load_corpus_rejects_missing_replacement_target(tmp_path: Path) -> None:
    """Assert a link to an absent document stops corpus loading with a named error."""

    corpus_dir = tmp_path / "corpus"
    corpus_dir.mkdir()
    (corpus_dir / "copper.md").write_text(
        "# Copper notice\n\n"
        "<!-- replaced_by: missing.md -->\n\n"
        "[Missing notice](missing.md) replaced every rule in this document.",
        encoding="utf-8",
    )

    with pytest.raises(ReplacementTargetNotFoundError, match="does not exist"):
        load_corpus_docs(corpus_dir)


def test_load_corpus_rejects_replacement_loop(tmp_path: Path) -> None:
    """Assert a replacement loop stops loading with a named error."""

    corpus_dir = tmp_path / "corpus"
    corpus_dir.mkdir()
    (corpus_dir / "copper.md").write_text(
        "# Copper notice\n\n"
        "<!-- replaced_by: violet.md -->\n\n"
        "[Violet notice](violet.md) replaced every rule in this document.",
        encoding="utf-8",
    )
    (corpus_dir / "violet.md").write_text(
        "# Violet notice\n\n"
        "<!-- replaced_by: copper.md -->\n\n"
        "[Copper notice](copper.md) replaced every rule in this document.",
        encoding="utf-8",
    )

    with pytest.raises(ReplacementCycleError, match="form a loop"):
        load_corpus_docs(corpus_dir)


def test_ingest_resolves_replacement_chain_to_last_active_document(tmp_path: Path) -> None:
    """Assert every replaced chunk points to the last active document in a chain."""

    corpus_dir = tmp_path / "corpus"
    corpus_dir.mkdir()
    (corpus_dir / "copper.md").write_text(
        "# Copper notice\n\n"
        "<!-- replaced_by: violet.md -->\n\n"
        "[Violet notice](violet.md) replaced every rule in this document.",
        encoding="utf-8",
    )
    (corpus_dir / "violet.md").write_text(
        "# Violet notice\n\n"
        "<!-- replaced_by: marble.md -->\n\n"
        "[Marble notice](marble.md) replaced every rule in this document.",
        encoding="utf-8",
    )
    (corpus_dir / "marble.md").write_text(
        "# Marble notice\n\n"
        "This notice is active for current operator questions.",
        encoding="utf-8",
    )
    chroma_dir = tmp_path / "chroma"

    ingest_module.ingest_corpus(
        corpus_dir=corpus_dir,
        chroma_dir=chroma_dir,
        chunk_summaries=None,
    )
    candidates = ChromaVectorStore(chroma_dir).query(
        embed_text("current operator questions"),
        n_results=3,
    )
    candidates_by_doc = {candidate.doc_id: candidate for candidate in candidates}

    assert candidates_by_doc["copper.md"].status == "replaced"
    assert candidates_by_doc["copper.md"].replaced_by == "marble.md"
    assert candidates_by_doc["violet.md"].status == "replaced"
    assert candidates_by_doc["violet.md"].replaced_by == "marble.md"
    assert candidates_by_doc["marble.md"].status == "active"
    assert candidates_by_doc["marble.md"].replaced_by is None


def test_corpus_loads_replaced_status_with_a_resolved_target() -> None:
    """Assert the checked-in corpus carries at least one usable replacement label."""

    chunks = load_corpus_chunks()
    document_ids = {chunk["doc_id"] for chunk in chunks}
    replaced_documents = {
        (chunk["doc_id"], chunk["replaced_by"])
        for chunk in chunks
        if chunk["status"] == "replaced"
    }

    assert replaced_documents
    assert all(replaced_by in document_ids for _doc_id, replaced_by in replaced_documents)
    assert all("replaced_by" not in chunk["text"].lower() for chunk in chunks)


def test_corpus_reads_the_field_when_prose_marker_is_edited(tmp_path: Path) -> None:
    """Assert changing the human-readable sentence cannot erase the stored label."""

    corpus_dir = tmp_path / "corpus"
    corpus_dir.mkdir()
    (corpus_dir / "current.md").write_text(
        "# Current notice\n\nThis notice is active for current requests.",
        encoding="utf-8",
    )
    (corpus_dir / "retired.md").write_text(
        "# Retired notice\n\n"
        "<!-- replaced_by: current.md -->\n\n"
        "[Unrelated notice](missing.md) replaced every rule in this document.",
        encoding="utf-8",
    )

    chunks = load_corpus_chunks(corpus_dir)
    retired = [chunk for chunk in chunks if chunk["doc_id"] == "retired.md"]

    assert retired
    assert {chunk["status"] for chunk in retired} == {"replaced"}
    assert {chunk["replaced_by"] for chunk in retired} == {"current.md"}


def test_ingest_main_passes_pgvector_overrides_to_shared_implementation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert command-line store overrides reach the single ingestion implementation.

    Args:
        tmp_path: Pytest-managed directory used only for explicit command paths.
        monkeypatch: Pytest fixture for replacing the persistence implementation.
    """

    captured: dict[str, object] = {}

    def ingest_for_command(
        *,
        corpus_dir: Path,
        chroma_dir: Path,
        vector_store: str,
        database_url: str,
        chunk_summaries: ingest_module.ChunkSummarySelection,
    ) -> int:
        """Capture command parameters instead of connecting to Postgres."""

        captured.update(
            {
                "corpus_dir": corpus_dir,
                "chroma_dir": chroma_dir,
                "vector_store": vector_store,
                "database_url": database_url,
                "chunk_summaries": chunk_summaries,
            }
        )
        return 3

    monkeypatch.setattr(ingest_module, "ingest_corpus", ingest_for_command)
    output = StringIO()

    exit_code = main(
        [
            "--corpus-dir",
            str(tmp_path / "corpus"),
            "--chroma-dir",
            str(tmp_path / "chroma"),
            "--store",
            "pgvector",
            "--database-url",
            "postgresql://example",
        ],
        output=output,
        error=StringIO(),
    )

    assert exit_code == 0
    assert captured == {
        "corpus_dir": tmp_path / "corpus",
        "chroma_dir": tmp_path / "chroma",
        "vector_store": "pgvector",
        "database_url": "postgresql://example",
        "chunk_summaries": ADOPTED_CHUNK_SUMMARIES,
    }
    assert output.getvalue() == "Ingested 3 chunks into pgvector.\n"


def test_ingest_main_uses_configured_store_when_not_overridden(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert the command selects the vector store configured in the environment.

    Args:
        monkeypatch: Pytest fixture for isolated environment and ingestion behavior.
    """

    captured: dict[str, object] = {}

    def ingest_for_configured_store(
        *,
        corpus_dir: Path,
        chroma_dir: Path,
        vector_store: str,
        database_url: str | None,
        chunk_summaries: ingest_module.ChunkSummarySelection,
    ) -> int:
        """Capture the configured store selection without connecting to Postgres."""

        captured["vector_store"] = vector_store
        captured["database_url"] = database_url
        captured["chunk_summaries"] = chunk_summaries
        return 2

    monkeypatch.setenv("VECTOR_STORE", "pgvector")
    monkeypatch.setattr(ingest_module, "ingest_corpus", ingest_for_configured_store)

    exit_code = main([], output=StringIO(), error=StringIO())

    assert exit_code == 0
    assert captured == {
        "vector_store": "pgvector",
        "database_url": None,
        "chunk_summaries": ADOPTED_CHUNK_SUMMARIES,
    }


def test_src_ingest_shim_exposes_deploydesk_ingest_main() -> None:
    """Assert the milestone's ``python -m src.ingest`` module uses the package command."""

    shim_path = Path(__file__).resolve().parents[1] / "src" / "ingest.py"
    spec = importlib.util.spec_from_file_location("milestone_ingest_shim", shim_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module.main is main
