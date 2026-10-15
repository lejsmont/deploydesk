"""Behavior tests for env-selected hash and local embedding providers."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import Mock

import pytest

import deploydesk.embeddings as embeddings_module
from deploydesk.config import configured_embedding_mode
from deploydesk.embeddings import (
    LOCAL_EMBEDDING_DIMENSIONS,
    LOCAL_EMBEDDING_MODEL,
    LocalEmbedder,
    configured_embedder,
)


def test_local_embedder_factory_uses_cached_cpu_model(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Build the configured local provider with downloads disabled in the SDK constructor."""

    import fastembed

    model = Mock()
    model.embed.return_value = [[1.0] * LOCAL_EMBEDDING_DIMENSIONS]
    factory = Mock(return_value=model)
    monkeypatch.setattr(fastembed, "TextEmbedding", factory)
    monkeypatch.setenv("EMBEDDINGS", "local")
    monkeypatch.setenv("EMBEDDING_MODEL_CACHE", str(tmp_path))
    embeddings_module._local_embedder.cache_clear()
    try:
        embedder = configured_embedder()
        assert embedder.embed_texts(["policy"]) == [[1.0] * LOCAL_EMBEDDING_DIMENSIONS]
        factory.assert_called_once_with(model_name=LOCAL_EMBEDDING_MODEL, cache_dir=str(tmp_path),
                                        providers=["CPUExecutionProvider"], local_files_only=True)
        assert configured_embedder() is embedder
    finally:
        embeddings_module._local_embedder.cache_clear()


def test_hash_embedding_without_words_returns_zero_vectors() -> None:
    """Keep zero magnitude text as a zero vector instead of dividing by zero."""

    assert configured_embedder().embed_texts(["!!!", "   "]) == [[0.0] * 96, [0.0] * 96]


def test_configured_embedding_mode_defaults_to_hash(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert offline hash embeddings remain the default CI-safe mode.

    Args:
        monkeypatch: Pytest fixture for isolated environment mutation.
    """

    monkeypatch.delenv("EMBEDDINGS", raising=False)

    assert configured_embedding_mode() == "hash"
    assert configured_embedder().dimension == 96


def test_configured_embedding_mode_accepts_local(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert the local ONNX provider is explicitly selectable.

    Args:
        monkeypatch: Pytest fixture for isolated environment mutation.
    """

    monkeypatch.setenv("EMBEDDINGS", "local")

    assert configured_embedding_mode() == "local"


def test_configured_embedder_selects_local_provider_without_download(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert local mode reaches the embedding provider without building a network client.

    Args:
        monkeypatch: Pytest fixture for environment and provider-factory replacement.
    """

    class FakeLocalEmbedder:
        """Minimal local provider chosen through the configured embedding mode."""

        dimension = LOCAL_EMBEDDING_DIMENSIONS

        def embed_texts(self, texts: list[str]) -> list[list[float]]:
            """Return one known local-shaped vector per text."""

            return [[0.0] * self.dimension for _text in texts]

    fake_embedder = FakeLocalEmbedder()
    captured: dict[str, object] = {}

    def local_provider(cache_dir: str, allow_model_download: bool) -> FakeLocalEmbedder:
        """Capture the query-time cache-only policy."""

        captured["cache_dir"] = cache_dir
        captured["allow_model_download"] = allow_model_download
        return fake_embedder

    monkeypatch.setenv("EMBEDDINGS", "local")
    monkeypatch.setattr(embeddings_module, "_local_embedder", local_provider)

    assert configured_embedder() is fake_embedder
    assert captured["allow_model_download"] is False


def test_configured_embedding_mode_rejects_unknown_value(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert unsupported embedding modes fail before a store query.

    Args:
        monkeypatch: Pytest fixture for isolated environment mutation.
    """

    monkeypatch.setenv("EMBEDDINGS", "remote")

    with pytest.raises(ValueError, match="EMBEDDINGS"):
        configured_embedding_mode()


def test_local_embedder_uses_cpu_model_cache_without_download(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert retrieval-mode local embeddings only load an already cached CPU model.

    Args:
        tmp_path: Pytest-managed model-cache directory.
        monkeypatch: Pytest fixture for replacing the FastEmbed constructor.
    """

    captured: dict[str, object] = {}

    class FakeModel:
        """Minimal FastEmbed replacement returning one known-size vector."""

        def embed(self, texts: list[str]) -> list[list[float]]:
            """Return a local-model-shaped vector for each input text."""

            return [[0.25] * LOCAL_EMBEDDING_DIMENSIONS for _text in texts]

    def build_model(**kwargs: object) -> FakeModel:
        """Capture the constructor policy without touching the network."""

        captured.update(kwargs)
        return FakeModel()

    monkeypatch.setattr(embeddings_module, "_new_local_model", build_model)

    embedder = LocalEmbedder(tmp_path, allow_model_download=False)

    assert embedder.embed_texts(["refund policy"]) == [[0.25] * LOCAL_EMBEDDING_DIMENSIONS]
    assert captured == {
        "model_name": LOCAL_EMBEDDING_MODEL,
        "cache_dir": str(tmp_path),
        "providers": ["CPUExecutionProvider"],
        "local_files_only": True,
    }


def test_local_embedder_rejects_unexpected_model_dimension(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert model-version drift cannot silently enter a fixed-dimension store.

    Args:
        tmp_path: Pytest-managed model-cache directory.
        monkeypatch: Pytest fixture for replacing the FastEmbed constructor.
    """

    class WrongSizedModel:
        """Minimal FastEmbed replacement returning a malformed vector."""

        def embed(self, texts: list[str]) -> list[list[float]]:
            """Return one short vector for every input text."""

            return [[0.0] * 3 for _text in texts]

    monkeypatch.setattr(embeddings_module, "_new_local_model", lambda **kwargs: WrongSizedModel())

    with pytest.raises(RuntimeError, match="dimension"):
        LocalEmbedder(tmp_path, allow_model_download=False).embed_texts(["refund policy"])
