"""Regression tests for corpus ingestion and retrieval ranking."""

import math
import os
from pathlib import Path

import psycopg
import pytest

import deploydesk.ingest as ingest_module
import deploydesk.retrieval.chroma_store as chroma_store_module
import deploydesk.retrieve as retrieve_module
from deploydesk.chunk_summary_file import DEFAULT_CHUNK_SUMMARIES_PATH
from deploydesk.embeddings import embed_text, embed_texts
from deploydesk.ingest import (
    DEFAULT_CORPUS_DIR,
    add_chunk_summaries,
    chunk_document,
    ingest_corpus,
    load_corpus_chunks,
)
from deploydesk.retrieval.chroma_store import ChromaVectorStore
from deploydesk.retrieval.pgvector_store import (
    EmbeddingDimensionMismatchError,
    PgvectorVectorStore,
)
from deploydesk.retrieval.store import Candidate, ChunkRecord, IndexLoadRecord
from deploydesk.retrieve import Chunk, retrieval_step, retrieve


def test_chunk_document_returns_source_identifiers() -> None:
    """Assert chunking preserves stable source identifiers."""

    chunks = chunk_document(
        "refunds-policy.md",
        "# Refunds\n\nRefunds are limited.\n\nEscalate duplicate charges.",
        max_words=4,
    )

    assert [chunk["chunk_id"] for chunk in chunks] == [
        "refunds-policy.md::chunk-0",
        "refunds-policy.md::chunk-1",
        "refunds-policy.md::chunk-2",
    ]
    assert all(chunk["doc_id"] == "refunds-policy.md" for chunk in chunks)


def test_retrieval_step_preserves_ranks_and_scores() -> None:
    """Assert the shared trace helper records the retrieval ordering unchanged."""

    step = retrieval_step(
        "What is the refund window?",
        [
            Chunk(
                doc_id="refunds-policy.md",
                chunk_id="refunds-policy.md::chunk-1",
                text="Renewal refunds have a 30-day window.",
                score=0.9,
            ),
            Chunk(
                doc_id="billing-faq.md",
                chunk_id="billing-faq.md::chunk-2",
                text="Invoice questions are answered by support.",
                score=0.4,
            ),
        ],
    )

    assert step.query == "What is the refund window?"
    assert [(hit.chunk_id, hit.rank, hit.score) for hit in step.hits] == [
        ("refunds-policy.md::chunk-1", 1, 0.9),
        ("billing-faq.md::chunk-2", 2, 0.4),
    ]
    assert [hit.score_method for hit in step.hits] == [
        "reciprocal_rank_fusion",
        "reciprocal_rank_fusion",
    ]
    assert [hit.base_rank for hit in step.hits] == [None, None]
    assert [hit.text for hit in step.hits] == [
        "Renewal refunds have a 30-day window.",
        "Invoice questions are answered by support.",
    ]


def test_retrieval_trace_keeps_score_and_records_preordering_rank(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert status ordering changes rank without changing the computed score."""

    class FakeStore:
        """Small store whose score order puts the replaced chunk first."""

        def query(self, embedding: list[float], n_results: int) -> list[Candidate]:
            """Return one replaced and one active candidate."""

            return [
                Candidate(
                    doc_id="violet-notice.md",
                    chunk_id="violet-notice.md::chunk-0",
                    text="lantern maintenance schedule",
                    distance=0.01,
                    status="replaced",
                    replaced_by="copper-notice.md",
                ),
                Candidate(
                    doc_id="copper-notice.md",
                    chunk_id="copper-notice.md::chunk-0",
                    text="current operator guidance",
                    distance=0.90,
                    status="active",
                ),
            ]

    fake_store = FakeStore()
    monkeypatch.setattr(retrieve_module, "ChromaVectorStore", lambda chroma_dir: fake_store)

    chunks = retrieve("lantern maintenance schedule", k=2, chroma_dir=tmp_path / "unused")
    trace = retrieval_step("lantern maintenance schedule", chunks)

    assert [chunk.doc_id for chunk in chunks] == ["copper-notice.md", "violet-notice.md"]
    assert trace.hits[0].score == chunks[0].score
    assert trace.hits[1].score == chunks[1].score
    assert [(hit.status, hit.base_rank, hit.rank) for hit in trace.hits] == [
        ("active", 2, 1),
        ("replaced", 1, 2),
    ]


def test_combined_score_sums_reciprocal_positions() -> None:
    """Assert the stored score means the two one-based ranking positions."""

    score = retrieve_module._combined_score(vector_rank=1, lexical_rank=3)

    assert score == pytest.approx(
        1.0 / (retrieve_module.RRF_K + 1)
        + 1.0 / (retrieve_module.RRF_K + 3)
    )
    assert score > retrieve_module._combined_score(vector_rank=4, lexical_rank=4)


def test_retrieve_stabilizes_equal_fused_scores_across_store_order(tmp_path: Path) -> None:
    """Assert equal candidate scores do not inherit vector-store return order."""

    candidates = [
        Candidate(
            doc_id=f"{name}.md",
            chunk_id=f"{name}.md::chunk-0",
            text="cancel",
            distance=0.5,
        )
        for name in ("alpha", "bravo", "charlie")
    ]

    class FakeStore:
        """Return the supplied candidates without changing their order."""

        def __init__(self, ordered_candidates: list[Candidate]) -> None:
            self.ordered_candidates = ordered_candidates

        def query(self, embedding: list[float], n_results: int) -> list[Candidate]:
            """Return equal-score candidates in the configured adapter order."""

            return self.ordered_candidates

    result_orders = [
        [
            chunk.chunk_id
            for chunk in retrieve_module._retrieve_from_store(
                "cancel",
                2,
                FakeStore(ordered_candidates),
                vector_store_name="chroma",
                chroma_dir=tmp_path / "unused",
            )
        ]
        for ordered_candidates in (candidates, list(reversed(candidates)))
    ]

    assert result_orders == [
        ["alpha.md::chunk-0", "bravo.md::chunk-0"],
        ["alpha.md::chunk-0", "bravo.md::chunk-0"],
    ]


def test_lexical_scores_raise_rare_words_above_common_words() -> None:
    """Assert word matches use document frequency and reduce repeated matches."""

    scores = retrieve_module._lexical_scores(
        "payment resolved",
        [
            "payment payment",
            "payment policy",
            "payment days",
            "payment invoice",
            "payment charge",
            "resolved",
        ],
    )

    assert scores[5] > scores[0]
    assert max(range(len(scores)), key=scores.__getitem__) == 5


def test_ingest_persists_and_refund_query_retrieves_refund_policy(tmp_path: Path) -> None:
    """Assert a refund query retrieves the refund policy after ingestion.

    Args:
        tmp_path: Pytest-managed temporary directory for an isolated Chroma store.
    """

    chroma_dir = tmp_path / "chroma"

    chunk_count = ingest_corpus(
        corpus_dir=DEFAULT_CORPUS_DIR,
        chroma_dir=chroma_dir,
    )
    chunks = retrieve(
        "Can I get a refund after 40 days on a renewal?",
        k=3,
        chroma_dir=chroma_dir,
    )

    assert chunk_count >= 8
    assert chunks, "retrieval should return ranked chunks"
    assert chunks[0].doc_id == "refunds-policy.md"
    assert chunks[0].chunk_id.startswith("refunds-policy.md::chunk-")
    assert "refund" in chunks[0].text.lower()
    assert chunks[0].score >= chunks[-1].score


def test_ingest_replaces_existing_collection(tmp_path: Path) -> None:
    """Assert re-ingestion works when a Chroma collection already exists.

    Args:
        tmp_path: Pytest-managed temporary directory for an isolated Chroma store.
    """

    chroma_dir = tmp_path / "chroma"

    first_count = ingest_corpus(
        corpus_dir=DEFAULT_CORPUS_DIR,
        chroma_dir=chroma_dir,
    )
    second_count = ingest_corpus(
        corpus_dir=DEFAULT_CORPUS_DIR,
        chroma_dir=chroma_dir,
    )

    assert first_count == second_count


def test_retrieve_prefers_active_unseen_replacement_document(tmp_path: Path) -> None:
    """Assert an active document outranks its replaced document in a new corpus.

    Args:
        tmp_path: Pytest-managed corpus and Chroma directories.
    """

    active_name = "copper-notice.md"
    replaced_name = "violet-notice.md"
    corpus_dir = tmp_path / "corpus"
    _write_replacement_pair(
        corpus_dir,
        active_name=active_name,
        replaced_name=replaced_name,
    )
    chroma_dir = tmp_path / "chroma"

    ingest_corpus(
        corpus_dir=corpus_dir,
        chroma_dir=chroma_dir,
        chunk_summaries=None,
    )
    chunks = retrieve("lantern maintenance schedule", k=2, chroma_dir=chroma_dir)

    assert [chunk.doc_id for chunk in chunks] == [active_name, replaced_name]
    assert [chunk.base_rank for chunk in chunks] == [2, 1]


def test_retrieve_applies_replacement_order_with_one_result_window(tmp_path: Path) -> None:
    """Assert the replacement rule still runs when only one result is returned."""

    active_name = "copper-notice.md"
    replaced_name = "violet-notice.md"
    corpus_dir = tmp_path / "corpus"
    _write_replacement_pair(
        corpus_dir,
        active_name=active_name,
        replaced_name=replaced_name,
    )
    chroma_dir = tmp_path / "chroma"

    ingest_corpus(
        corpus_dir=corpus_dir,
        chroma_dir=chroma_dir,
        chunk_summaries=None,
    )
    chunks = retrieve("lantern maintenance schedule", k=1, chroma_dir=chroma_dir)

    assert [chunk.doc_id for chunk in chunks] == [active_name]
    assert chunks[0].base_rank == 2


def test_retrieve_replacement_order_survives_document_renaming(tmp_path: Path) -> None:
    """Assert replacement ordering follows the link rather than document names.

    Args:
        tmp_path: Pytest-managed directory for two isolated corpus and Chroma pairs.
    """

    corpus_variants = (
        ("copper-notice.md", "violet-notice.md"),
        ("marble-note.md", "saffron-note.md"),
    )
    role_orders: list[list[str]] = []

    for variant_number, (active_name, replaced_name) in enumerate(corpus_variants):
        corpus_dir = tmp_path / f"corpus-{variant_number}"
        _write_replacement_pair(
            corpus_dir,
            active_name=active_name,
            replaced_name=replaced_name,
        )
        chroma_dir = tmp_path / f"chroma-{variant_number}"
        ingest_corpus(
            corpus_dir=corpus_dir,
            chroma_dir=chroma_dir,
            chunk_summaries=None,
        )
        chunks = retrieve("lantern maintenance schedule", k=2, chroma_dir=chroma_dir)
        role_by_name = {active_name: "active", replaced_name: "replaced"}
        role_orders.append([role_by_name[chunk.doc_id] for chunk in chunks])

    assert role_orders == [["active", "replaced"], ["active", "replaced"]]


def _write_replacement_pair(
    corpus_dir: Path,
    *,
    active_name: str,
    replaced_name: str,
) -> None:
    """Write two unrelated policy documents with one replacement link.

    Args:
        corpus_dir: Temporary directory that receives both documents.
        active_name: Filename assigned to the active document.
        replaced_name: Filename assigned to the replaced document.
    """

    corpus_dir.mkdir()
    (corpus_dir / active_name).write_text(
        "# Lantern service\n\n"
        "This guidance covers incident routing and contact ownership.\n\n"
        "Operators use this guidance for ordinary service requests.",
        encoding="utf-8",
    )
    (corpus_dir / replaced_name).write_text(
        "# Former lantern service\n\n"
        f"<!-- replaced_by: {active_name} -->\n\n"
        "The lantern maintenance schedule lists the lantern maintenance schedule "
        "and service window for ordinary operators.\n\n"
        f"[Lantern service]({active_name}) replaced every rule in this document.",
        encoding="utf-8",
    )


def test_ingest_chroma_recreates_collection_for_active_embedding_dimension(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a re-ingest replaces Chroma metadata when the embedder dimension changes.

    Args:
        tmp_path: Pytest-managed directories for corpus and Chroma state.
        monkeypatch: Pytest fixture for replacing the configured embedder.
    """

    class ThreeDimensionEmbedder:
        """Small fixed substitute for a local model with a different vector size."""

        dimension = 3

        def embed_texts(self, texts: list[str]) -> list[list[float]]:
            """Return a three-value vector per source chunk."""

            return [[0.0, 0.5, 1.0] for _text in texts]

    corpus_dir = tmp_path / "corpus"
    corpus_dir.mkdir()
    (corpus_dir / "refunds.md").write_text("# Refunds\n\nRefunds are limited.", encoding="utf-8")
    chroma_dir = tmp_path / "chroma"

    ingest_corpus(
        corpus_dir=corpus_dir,
        chroma_dir=chroma_dir,
        chunk_summaries=None,
    )
    monkeypatch.setattr(ingest_module, "configured_embedder", lambda **kwargs: ThreeDimensionEmbedder())
    ingest_corpus(
        corpus_dir=corpus_dir,
        chroma_dir=chroma_dir,
        chunk_summaries=None,
    )

    store = ChromaVectorStore(chroma_dir)
    assert len(store.query([0.0, 0.5, 1.0], n_results=1)) == 1


def test_chroma_query_rejects_embedding_dimension_mismatch(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert a stale Chroma collection cannot be queried with another embedder's vector.

    Args:
        tmp_path: Pytest-managed directory for a fake Chroma collection.
        monkeypatch: Pytest fixture for replacing the Chroma client.
    """

    class Collection:
        """Minimal populated collection with known embedding metadata."""

        metadata = {"embedding_dimension": 96}

        def count(self) -> int:
            """Return one row so dimension metadata is mandatory."""

            return 1

    class FakeClient:
        """Minimal Chroma client returning the populated collection."""

        def get_collection(self, name: str) -> Collection:
            """Return the collection for the fixed test name."""

            return Collection()

    monkeypatch.setattr(chroma_store_module.chromadb, "PersistentClient", lambda **kwargs: FakeClient())

    with pytest.raises(EmbeddingDimensionMismatchError, match="expected 96, got 3"):
        ChromaVectorStore(tmp_path / "chroma").query([0.0, 0.5, 1.0], n_results=1)


def test_ingest_pgvector_uses_same_chunks_and_embeddings(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert pgvector ingestion writes the same chunks through the shared store interface.

    Args:
        tmp_path: Pytest-managed directory for a small isolated corpus.
        monkeypatch: Pytest fixture for replacing the pgvector adapter.
    """

    corpus_dir = tmp_path / "corpus"
    corpus_dir.mkdir()
    (corpus_dir / "refunds.md").write_text("Refunds are limited.\n\nEscalate cash payouts.")
    captured: dict[str, object] = {}

    class FakePgvectorStore:
        """Minimal pgvector store stub for ingestion selection."""

        def __init__(self, database_url: str) -> None:
            """Capture the configured database URL."""

            captured["database_url"] = database_url

        def replace_chunks(
            self,
            chunks: list[dict[str, str]],
            embeddings: list[list[float]],
            *,
            embedding_dimension: int,
            load_record: IndexLoadRecord,
        ) -> int:
            """Capture chunks and embeddings that would be persisted."""

            captured["chunks"] = chunks
            captured["embeddings"] = embeddings
            captured["embedding_dimension"] = embedding_dimension
            captured["load_record"] = load_record
            return len(chunks)

    monkeypatch.setattr(ingest_module, "PgvectorVectorStore", FakePgvectorStore)

    chunk_count = ingest_corpus(
        corpus_dir=corpus_dir,
        vector_store="pgvector",
        database_url="postgresql://example",
    )

    chunks = captured["chunks"]
    assert chunk_count == 1
    assert captured["database_url"] == "postgresql://example"
    assert isinstance(chunks, list)
    assert chunks[0]["chunk_id"] == "refunds.md::chunk-0"
    assert captured["embeddings"] == [embed_text(chunks[0]["text"])]
    assert captured["embedding_dimension"] == 96
    assert captured["load_record"].vector_store == "pgvector"
    assert captured["load_record"].load_name == "plain"


def test_ingest_allows_local_model_download_only_while_warming_corpus(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert local artifact downloads are enabled by ingest rather than retrieval.

    Args:
        tmp_path: Pytest-managed corpus directory.
        monkeypatch: Pytest fixture for replacing the provider and the Chroma writes.
    """

    class FakeLocalEmbedder:
        """Minimal three-number provider returned by the embedding selector."""

        dimension = 3

        def embed_texts(self, texts: list[str]) -> list[list[float]]:
            """Return one fixed-size vector per text."""

            return [[0.0, 0.5, 1.0] for _text in texts]

    corpus_dir = tmp_path / "corpus"
    corpus_dir.mkdir()
    (corpus_dir / "refunds.md").write_text("# Refunds\n\nRefunds are limited.", encoding="utf-8")
    download_flags: list[bool] = []
    captured: dict[str, object] = {}

    def configured_local_embedder(*, allow_model_download: bool) -> FakeLocalEmbedder:
        """Capture whether ingestion is allowed to warm the model-file cache."""

        download_flags.append(allow_model_download)
        return FakeLocalEmbedder()

    def ingest_without_chroma(
        chunks: list[dict[str, str]],
        texts: list[str],
        embeddings: list[list[float]],
        chroma_dir: Path,
        embedding_dimension: int,
    ) -> int:
        """Capture local provider output without creating a real collection."""

        captured["embeddings"] = embeddings
        captured["embedding_dimension"] = embedding_dimension
        return len(chunks)

    monkeypatch.setattr(ingest_module, "configured_embedder", configured_local_embedder)
    monkeypatch.setattr(ingest_module, "_ingest_chroma", ingest_without_chroma)

    assert (
        ingest_corpus(
            corpus_dir=corpus_dir,
            chroma_dir=tmp_path / "chroma",
            chunk_summaries=None,
        )
        == 1
    )
    assert download_flags == [True]
    assert captured == {"embeddings": [[0.0, 0.5, 1.0]], "embedding_dimension": 3}


def test_retrieve_empty_query_returns_no_chunks(tmp_path: Path) -> None:
    """Assert blank retrieval queries short-circuit to no chunks.

    Args:
        tmp_path: Pytest-managed temporary directory for an isolated Chroma store.
    """

    ingest_corpus(
        corpus_dir=DEFAULT_CORPUS_DIR,
        chroma_dir=tmp_path / "chroma",
    )

    assert retrieve("   ", chroma_dir=tmp_path / "chroma") == []


def test_retrieve_missing_collection_raises_value_error(tmp_path: Path) -> None:
    """Assert retrieval reports an uncreated corpus with the public exception contract.

    Args:
        tmp_path: Pytest-managed temporary directory for an empty Chroma store.
    """

    with pytest.raises(ValueError, match="has not been created"):
        retrieve("refund policy", chroma_dir=tmp_path / "chroma")


def test_retrieve_empty_collection_returns_no_chunks(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Assert empty Chroma collections short-circuit without querying.

    Args:
        tmp_path: Pytest-managed temporary directory for an unused Chroma path.
        monkeypatch: Pytest fixture for replacing the Chroma client.
        caplog: Pytest fixture for asserting retrieval log events stay unchanged.
    """

    class EmptyCollection:
        """Minimal Chroma collection stub with no stored rows."""

        def count(self) -> int:
            """Return the fake collection size."""

            return 0

        def query(self, **kwargs: object) -> dict[str, list[object]]:
            """Fail if retrieval tries to query an empty collection."""

            raise AssertionError("empty collections should not be queried")

    class FakeClient:
        """Minimal Chroma client stub returning the empty collection."""

        def get_collection(self, name: str) -> EmptyCollection:
            """Return the fake collection for any requested name."""

            return EmptyCollection()

    monkeypatch.setattr(chroma_store_module.chromadb, "PersistentClient", lambda **kwargs: FakeClient())

    with caplog.at_level("INFO", logger=retrieve_module.logger.name):
        chunks = retrieve("refund policy", chroma_dir=tmp_path / "chroma")

    assert chunks == []
    assert "retrieval_completed" not in [record.message for record in caplog.records]


def test_retrieve_clamps_chroma_query_to_stored_count(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert retrieval does not ask Chroma for more rows than exist.

    Args:
        tmp_path: Pytest-managed temporary directory for an unused Chroma path.
        monkeypatch: Pytest fixture for replacing the Chroma client.
    """

    captured: dict[str, int] = {}

    class SmallCollection:
        """Minimal Chroma collection stub with fewer rows than rerank candidates."""

        metadata = {"embedding_dimension": 96}

        def count(self) -> int:
            """Return the fake collection size."""

            return 2

        def query(self, **kwargs: object) -> dict[str, list[object]]:
            """Capture query size and return two fake chunks."""

            captured["n_results"] = int(kwargs["n_results"])
            return {
                "documents": [["Refunds are limited.", "Cancellation stops renewal."]],
                "metadatas": [
                    [
                        {
                            "doc_id": "refunds-policy.md",
                            "chunk_id": "refunds-policy.md::chunk-0",
                        },
                        {
                            "doc_id": "cancellation.md",
                            "chunk_id": "cancellation.md::chunk-0",
                        },
                    ]
                ],
                "distances": [[0.1, 0.2]],
            }

    class FakeClient:
        """Minimal Chroma client stub returning a small collection."""

        def get_collection(self, name: str) -> SmallCollection:
            """Return the fake collection for any requested name."""

            return SmallCollection()

    monkeypatch.setattr(chroma_store_module.chromadb, "PersistentClient", lambda **kwargs: FakeClient())

    chunks = retrieve("refund policy", k=8, chroma_dir=tmp_path / "chroma")

    assert captured["n_results"] == 2
    assert [chunk.doc_id for chunk in chunks] == ["refunds-policy.md", "cancellation.md"]


def test_retrieve_embeds_query_then_reranks_store_candidates(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Assert retrieve logs the answer-window count after embedding and rank fusion.

    Args:
        tmp_path: Pytest-managed temporary directory passed through the retriever contract.
        monkeypatch: Pytest fixture for replacing the store constructor.
        caplog: Pytest log capture fixture for the completed retrieval fields.
    """

    captured: dict[str, object] = {}

    class FakeStore:
        """Minimal vector-store implementation returning raw candidates."""

        def query(self, embedding: list[float], n_results: int) -> list[Candidate]:
            """Capture the vector query and return candidates for reranking."""

            captured["embedding"] = embedding
            captured["n_results"] = n_results
            return [
                Candidate(
                    doc_id="cancellation.md",
                    chunk_id="cancellation.md::chunk-0",
                    text="Cancellation stops renewal.",
                    distance=0.01,
                ),
                Candidate(
                    doc_id="refunds-policy.md",
                    chunk_id="refunds-policy.md::chunk-0",
                    text="Refund policy for renewal charges.",
                    distance=0.50,
                ),
                Candidate(
                    doc_id="billing-faq.md",
                    chunk_id="billing-faq.md::chunk-0",
                    text="Policy guidance for invoice questions.",
                    distance=0.60,
                ),
                Candidate(
                    doc_id="renewals.md",
                    chunk_id="renewals.md::chunk-0",
                    text="Refunds are described for renewal charges.",
                    distance=0.70,
                ),
            ]

    fake_store = FakeStore()
    monkeypatch.setattr(
        retrieve_module,
        "ChromaVectorStore",
        lambda chroma_dir: fake_store,
    )

    with caplog.at_level("INFO", logger=retrieve_module.logger.name):
        chunks = retrieve("refund policy", k=1, chroma_dir=tmp_path / "chroma")

    completed_logs = [
        record for record in caplog.records if record.message == "retrieval_completed"
    ]

    assert captured == {
        "embedding": embed_text("refund policy"),
        "n_results": 4,
    }
    assert [chunk.chunk_id for chunk in chunks] == ["refunds-policy.md::chunk-0"]
    assert len(completed_logs) == 1
    assert completed_logs[0].requested_k == 1
    assert completed_logs[0].candidate_pool_count == 4
    assert completed_logs[0].returned_count == len(chunks) == 1


def test_pgvector_l2_candidate_ranking_matches_chroma_on_fixture_queries(
    tmp_path: Path,
) -> None:
    """Assert pgvector-style L2 candidates preserve Chroma top-k results.

    Args:
        tmp_path: Pytest-managed temporary directory for an isolated Chroma store.
    """

    chroma_dir = tmp_path / "chroma"
    ingest_corpus(
        corpus_dir=DEFAULT_CORPUS_DIR,
        chroma_dir=chroma_dir,
        chunk_summaries=None,
    )
    chunks = load_corpus_chunks(DEFAULT_CORPUS_DIR)
    store = ExactEuclideanStore(chunks)

    for query in (
        "Can I get a refund after 40 days on a renewal?",
        "How are downgrade credits applied to future invoices?",
        "What happens after a subscription enters dunning?",
    ):
        chroma_chunk_ids = [
            chunk.chunk_id
            for chunk in retrieve(query, k=8, chroma_dir=chroma_dir)
        ]
        pgvector_chunk_ids = [
            chunk.chunk_id
            for chunk in retrieve_module._retrieve_from_store(
                query,
                8,
                store,
                vector_store_name="pgvector",
                chroma_dir=tmp_path / "unused",
            )
        ]

        assert pgvector_chunk_ids == chroma_chunk_ids


@pytest.mark.skipif(
    not os.environ.get("DATABASE_URL", "").strip(),
    reason="DATABASE_URL is required for the live pgvector parity test",
)
@pytest.mark.requires_database_url
def test_pgvector_store_matches_chroma_top_k_with_live_postgres(tmp_path: Path) -> None:
    """Assert the real pgvector adapter preserves Chroma top-k ranking.

    Args:
        tmp_path: Pytest-managed temporary directory for an isolated Chroma store.
    """

    database_url = os.environ["DATABASE_URL"]
    chroma_dir = tmp_path / "chroma"
    ingest_corpus(
        corpus_dir=DEFAULT_CORPUS_DIR,
        chroma_dir=chroma_dir,
        chunk_summaries=DEFAULT_CHUNK_SUMMARIES_PATH,
    )
    ingest_corpus(
        corpus_dir=DEFAULT_CORPUS_DIR,
        vector_store="pgvector",
        database_url=database_url,
        chunk_summaries=DEFAULT_CHUNK_SUMMARIES_PATH,
    )
    chunks = load_corpus_chunks(DEFAULT_CORPUS_DIR)
    expected_text_by_chunk_id = {
        chunk["chunk_id"]: chunk["text"]
        for chunk in add_chunk_summaries(chunks, DEFAULT_CHUNK_SUMMARIES_PATH)
    }
    query_embedding = embed_text("refund policy")
    chroma_text_by_chunk_id = {
        candidate.chunk_id: candidate.text
        for candidate in ChromaVectorStore(chroma_dir).query(
            query_embedding,
            n_results=len(expected_text_by_chunk_id),
        )
    }
    pgvector_store = PgvectorVectorStore(database_url)
    pgvector_text_by_chunk_id = {
        candidate.chunk_id: candidate.text
        for candidate in pgvector_store.query(
            query_embedding,
            n_results=len(expected_text_by_chunk_id),
        )
    }
    load_record = pgvector_store.read_load_record()

    assert chroma_text_by_chunk_id == expected_text_by_chunk_id
    assert pgvector_text_by_chunk_id == expected_text_by_chunk_id
    assert load_record is not None
    assert load_record.load_name == "chunk summaries"
    assert load_record.extra_file_path == str(DEFAULT_CHUNK_SUMMARIES_PATH)
    assert load_record.vector_store == "pgvector"

    for query in (
        "Can I get a refund after 40 days on a renewal?",
        "How are downgrade credits applied to future invoices?",
        "What happens after a subscription enters dunning?",
    ):
        chroma_chunk_ids = [
            chunk.chunk_id
            for chunk in retrieve(query, k=8, chroma_dir=chroma_dir)
        ]
        pgvector_chunk_ids = [
            chunk.chunk_id
            for chunk in retrieve(
                query,
                k=8,
                vector_store="pgvector",
                database_url=database_url,
            )
        ]

        assert pgvector_chunk_ids == chroma_chunk_ids

    ingest_corpus(
        corpus_dir=DEFAULT_CORPUS_DIR,
        vector_store="pgvector",
        database_url=database_url,
        chunk_summaries=None,
    )
    replaced_record = PgvectorVectorStore(database_url).read_load_record()

    assert replaced_record is not None
    assert replaced_record.load_name == "plain"
    assert replaced_record.extra_file_path is None
    with psycopg.connect(database_url) as connection:
        row = connection.execute(
            "SELECT COUNT(*) FROM deploydesk_corpus_chunks_load_record"
        ).fetchone()

    assert row == (1,)


def test_retrieve_selects_pgvector_from_environment(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert ``VECTOR_STORE=pgvector`` selects the pgvector adapter.

    Args:
        tmp_path: Pytest-managed temporary directory passed through the retriever contract.
        monkeypatch: Pytest fixture for replacing env vars and the store constructor.
    """

    captured: dict[str, object] = {}

    class FakePgvectorStore:
        """Minimal pgvector store stub returning one candidate."""

        def __init__(self, database_url: str) -> None:
            """Capture the configured database URL."""

            captured["database_url"] = database_url

        def query(self, embedding: list[float], n_results: int) -> list[Candidate]:
            """Capture the vector query and return a candidate."""

            captured["embedding"] = embedding
            captured["n_results"] = n_results
            return [
                Candidate(
                    doc_id="refunds-policy.md",
                    chunk_id="refunds-policy.md::chunk-0",
                    text="Refund policy.",
                    distance=0.1,
                )
            ]

    monkeypatch.setenv("VECTOR_STORE", "pgvector")
    monkeypatch.setenv("DATABASE_URL", "postgresql://example")
    monkeypatch.setattr(retrieve_module, "PgvectorVectorStore", FakePgvectorStore)

    chunks = retrieve("refund policy", k=1, chroma_dir=tmp_path / "unused")

    assert captured == {
        "database_url": "postgresql://example",
        "embedding": embed_text("refund policy"),
        "n_results": 4,
    }
    assert [chunk.chunk_id for chunk in chunks] == ["refunds-policy.md::chunk-0"]


class ExactEuclideanStore:
    """In-memory store that mirrors pgvector's Euclidean L2 candidate ordering."""

    def __init__(self, chunks: list[ChunkRecord]) -> None:
        """Embed chunks for exact in-memory distance comparison.

        Args:
            chunks: Corpus chunks with the labels written by ingestion.
        """

        self._chunks = chunks
        self._embeddings = embed_texts([chunk["text"] for chunk in chunks])

    def query(self, embedding: list[float], n_results: int) -> list[Candidate]:
        """Return nearest candidates with Chroma-compatible squared distance.

        Args:
            embedding: Query embedding.
            n_results: Maximum number of candidates to return.

        Returns:
            Candidates sorted by lower-is-better vector distance.
        """

        ranked = sorted(
            zip(self._chunks, self._embeddings, strict=True),
            key=lambda item: _euclidean_distance(embedding, item[1]),
        )
        return [
            Candidate(
                doc_id=chunk["doc_id"],
                chunk_id=chunk["chunk_id"],
                text=chunk["text"],
                distance=_euclidean_distance(embedding, chunk_embedding) ** 2,
                status=chunk["status"],
                replaced_by=chunk["replaced_by"],
            )
            for chunk, chunk_embedding in ranked[:n_results]
        ]


def _euclidean_distance(left: list[float], right: list[float]) -> float:
    return math.sqrt(
        sum(
            (left_value - right_value) ** 2
            for left_value, right_value in zip(left, right, strict=True)
        )
    )


def test_lexical_query_without_words_scores_every_candidate_zero() -> None:
    """Leave punctuation-only searches without word-match evidence."""

    assert retrieve_module._lexical_scores("!!!", ["Refund terms", "Other policy"]) == [0.0, 0.0]
