"""Behavior tests for the standalone corpus-ingestion command."""

from __future__ import annotations

import importlib.util
from io import StringIO
from pathlib import Path

import pytest

import deploydesk.ingest as ingest_module
from deploydesk.ingest import main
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
