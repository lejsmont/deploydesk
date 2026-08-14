"""Behavior tests for the standalone corpus-ingestion command."""

from __future__ import annotations

import hashlib
import importlib.util
from datetime import UTC, datetime
from io import StringIO
from pathlib import Path

import pytest

import deploydesk.ingest as ingest_module
from deploydesk.embeddings import embed_text
from deploydesk.ingest import (
    ReplacementCycleError,
    ReplacementTargetNotFoundError,
    index_load_record_path,
    load_corpus_chunks,
    load_corpus_docs,
    main,
    read_index_load_record,
    write_index_load_record,
)
from deploydesk.retrieval.chroma_store import ChromaVectorStore
from deploydesk.retrieve import retrieve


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
    assert written.extra_file_sha256 == hashlib.sha256(added_file.read_bytes()).hexdigest()
    assert written.embedding_model == "deploydesk-token-hash-v1"
    assert written.loaded_at == loaded_at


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

    ingest_module.ingest_corpus(corpus_dir=corpus_dir, chroma_dir=chroma_dir)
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
    ) -> int:
        """Capture command parameters instead of connecting to Postgres."""

        captured.update(
            {
                "corpus_dir": corpus_dir,
                "chroma_dir": chroma_dir,
                "vector_store": vector_store,
                "database_url": database_url,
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
    ) -> int:
        """Capture the configured store selection without connecting to Postgres."""

        captured["vector_store"] = vector_store
        captured["database_url"] = database_url
        return 2

    monkeypatch.setenv("VECTOR_STORE", "pgvector")
    monkeypatch.setattr(ingest_module, "ingest_corpus", ingest_for_configured_store)

    exit_code = main([], output=StringIO(), error=StringIO())

    assert exit_code == 0
    assert captured == {"vector_store": "pgvector", "database_url": None}


def test_src_ingest_shim_exposes_deploydesk_ingest_main() -> None:
    """Assert the milestone's ``python -m src.ingest`` module uses the package command."""

    shim_path = Path(__file__).resolve().parents[1] / "src" / "ingest.py"
    spec = importlib.util.spec_from_file_location("milestone_ingest_shim", shim_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module.main is main
