"""Check which policy, summary and account-file changes invalidate saved runs."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from deploydesk.schema import SavedAnswer


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    """Return a small data folder with a policy, summary and nested account record."""
    for name, content in (("corpus/policy.md", b"Policy A"),
                          ("chunk-summaries.jsonl", b"Summary A"),
                          ("fixtures/nested/account.json", b"Account A")):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    return tmp_path


@pytest.mark.parametrize("name", ["corpus/policy.md", "chunk-summaries.jsonl",
                                  "fixtures/nested/account.json"])
def test_data_version_changes_with_one_byte(data_dir: Path, name: str) -> None:
    """Each input family must invalidate runs even when file lengths stay the same."""
    from deploydesk.data_version import data_version

    before = data_version(data_dir)
    path = data_dir / name
    path.write_bytes(path.read_bytes().replace(b"A", b"B"))
    assert before and data_version(data_dir) != before


def test_data_version_hashes_sorted_relative_paths_lengths_and_bytes(data_dir: Path) -> None:
    """The hash ignores absolute folders and unrelated files, but includes file names."""
    from deploydesk.data_version import data_version

    (data_dir / "corpus/ignored.txt").write_bytes(b"ignored")
    digest = hashlib.sha256()
    for name in ("chunk-summaries.jsonl", "corpus/policy.md", "fixtures/nested/account.json"):
        content = (data_dir / name).read_bytes()
        digest.update(f"{name}\n{len(content)}\n".encode())
        digest.update(content)
    assert data_version(data_dir) == digest.hexdigest()[:12]
    (data_dir / "fixtures/nested/account.json").rename(data_dir / "fixtures/account.json")
    assert data_version(data_dir) != digest.hexdigest()[:12]


def test_data_version_missing_summaries_matches_nothing(data_dir: Path) -> None:
    """An incomplete data folder cannot claim a version eligible for reuse."""
    from deploydesk.data_version import data_version

    (data_dir / "chunk-summaries.jsonl").unlink()
    assert data_version(data_dir) == ""


def test_old_saved_answer_reads_with_empty_data_version() -> None:
    """The saved answer from before this field existed still opens without changing its bytes."""
    path = Path(__file__).resolve().parents[1] / "prompt_loop/tests/fixtures/saved_answer_2026_09_20.jsonl"
    assert SavedAnswer.model_validate_json(path.read_bytes()).data_version == ""


def test_fixture_change_requires_index_reload(data_dir: Path, caplog) -> None:
    """Changing an account record invalidates the run version until the next completed load."""
    from deploydesk.data_version import data_version, verified_data_version
    from deploydesk.ingest import ingest_corpus, read_index_load_record

    index = data_dir / "index"
    ingest_corpus(corpus_dir=data_dir / "corpus", chroma_dir=index)
    assert verified_data_version(read_index_load_record(index), data_dir) == data_version(data_dir)
    (data_dir / "fixtures/nested/account.json").write_bytes(b"Account B")
    assert verified_data_version(read_index_load_record(index), data_dir) == ""
    assert any(row.message == "data_version_mismatch" for row in caplog.records)
    ingest_corpus(corpus_dir=data_dir / "corpus", chroma_dir=index)
    assert verified_data_version(read_index_load_record(index), data_dir) == data_version(data_dir)


@pytest.mark.parametrize("alternate", ["corpus", "summary"])
def test_alternate_load_inputs_cannot_claim_canonical_data_version(data_dir, alternate, monkeypatch) -> None:
    """An alternate policy folder or summary file cannot claim the canonical files' hash."""
    from deploydesk.ingest import ingest_corpus, read_index_load_record

    corpus = data_dir / "corpus"
    summary = None
    if alternate == "corpus":
        corpus = data_dir / "other-corpus"
        corpus.mkdir()
        (corpus / "other.md").write_text("Another policy")
    else:
        summary = data_dir / "other-summary.jsonl"
        summary.write_text("Another summary")
        monkeypatch.setattr("deploydesk.ingest.add_chunk_summaries", lambda chunks, _: chunks)
    index = data_dir / "index"
    ingest_corpus(corpus_dir=corpus, chroma_dir=index, chunk_summaries=summary)
    assert read_index_load_record(index).data_version == ""


def test_local_load_records_version_only_with_adopted_summaries(data_dir, monkeypatch):
    """Only a local load with the adopted summary file can match a before-run."""

    from deploydesk import ingest
    from deploydesk.data_version import data_version

    class StandInEmbedder:
        dimension = 2

        def embed_texts(self, texts):
            return [[1.0, 0.0] for _ in texts]

    monkeypatch.setenv("EMBEDDINGS", "local")
    monkeypatch.setattr(ingest, "configured_embedder", lambda **_: StandInEmbedder())
    monkeypatch.setattr(ingest, "DEFAULT_CHUNK_SUMMARIES_PATH", data_dir / "chunk-summaries.jsonl")
    monkeypatch.setattr(ingest, "add_chunk_summaries", lambda chunks, _: chunks)
    index = data_dir / "index"
    ingest.ingest_corpus(corpus_dir=data_dir / "corpus", chroma_dir=index, chunk_summaries=None)
    assert ingest.read_index_load_record(index).data_version == ""
    ingest.ingest_corpus(corpus_dir=data_dir / "corpus", chroma_dir=index)
    assert ingest.read_index_load_record(index).data_version == data_version(data_dir)
