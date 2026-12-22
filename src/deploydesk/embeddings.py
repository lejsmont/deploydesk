"""Env-selected text embeddings for offline tests and local semantic retrieval.

The default hash provider gives CI the same vectors every run. The local provider uses a
cached CPU ONNX model and lets ingestion, rather than query traffic, download a
missing model artifact.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path
from typing import Any, Protocol

from deploydesk.config import (
    configured_embedding_mode,
    configured_embedding_model_cache,
)

# why: 96 dimensions keep offline tests fast while giving the hash vector enough buckets.
# Rerun the tests that pin hash-search results, and rebuild every hash index, before changing it.
HASH_EMBEDDING_DIMENSIONS = 96
# why: This is FastEmbed's published dimension for the pinned BGE-small ONNX model.
# Recheck it against the model's published dimension whenever the pinned model changes.
LOCAL_EMBEDDING_DIMENSIONS = 384
HASH_EMBEDDING_MODEL = "deploydesk-token-hash-v1"
LOCAL_EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "can",
    "for",
    "from",
    "get",
    "how",
    "i",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "the",
    "to",
}


class EmbeddingModel(Protocol):
    """Embed text with a stable vector dimension for one persistence generation."""

    @property
    def dimension(self) -> int:
        """Return the fixed number of floats produced for every text."""

        ...

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """Return vectors in input order for the supplied texts."""

        ...


class HashEmbedder:
    """Token-hash embedder used by default in tests and CI; same text, same vector."""

    @property
    def dimension(self) -> int:
        """Return the hash provider's fixed vector size."""

        return HASH_EMBEDDING_DIMENSIONS

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed text with hashing vectors of length 1 that never change between runs.

        Args:
            texts: Text values to tokenize and embed in input order.

        Returns:
            Hashing vectors in the same order as ``texts``.
        """

        return [_hash_embed_text(text) for text in texts]


class LocalEmbedder:
    """CPU ONNX embedder backed by one FastEmbed model artifact cache."""

    def __init__(self, cache_dir: Path, *, allow_model_download: bool) -> None:
        """Load the configured local model from cache, optionally warming it during ingest.

        Args:
            cache_dir: Directory shared by ingest and cache-only retrieval processes.
            allow_model_download: Whether FastEmbed may fetch a missing model artifact.

        Raises:
            RuntimeError: If the optional FastEmbed runtime is unavailable.

        Assumes:
            Only ingestion passes ``True``; queries must never initiate a download.
        """

        self._model = _new_local_model(
            model_name=LOCAL_EMBEDDING_MODEL,
            cache_dir=str(cache_dir),
            providers=["CPUExecutionProvider"],
            local_files_only=not allow_model_download,
        )

    @property
    def dimension(self) -> int:
        """Return the FastEmbed model's documented fixed output dimension."""

        return LOCAL_EMBEDDING_DIMENSIONS

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed input text through the cached CPU ONNX model.

        Args:
            texts: Text values to embed in input order.

        Returns:
            384-dimensional vectors in the same order as ``texts``.

        Raises:
            RuntimeError: If the configured model returns an unexpected vector size.
        """

        vectors = [[float(value) for value in vector] for vector in self._model.embed(list(texts))]
        if any(len(vector) != self.dimension for vector in vectors):
            raise RuntimeError(
                f"local embedding model returned a vector dimension other than {self.dimension}"
            )
        return vectors


def tokenize(text: str) -> list[str]:
    """Normalize text into searchable tokens.

    Args:
        text: Raw text to lowercase, split, stopword-filter, and normalize.

    Returns:
        Ordered normalized tokens suitable for lexical scoring and local embeddings.

    Assumes:
        Tokens are ASCII alphanumeric because the synthetic corpus uses English policy text.
    """

    return [
        _normalize_token(token)
        for token in TOKEN_PATTERN.findall(text.lower())
        if token not in STOPWORDS
    ]


def embed_text(text: str) -> list[float]:
    """Embed one query using the configured provider without downloading a model.

    Args:
        text: Raw text to tokenize and embed.

    Returns:
        A vector with the configured provider's fixed dimension. Empty or
        stopword-only hash input returns the all-zero vector.

    Assumes:
        Local mode requires a model artifact previously cached during ingestion.
    """

    return configured_embedder().embed_texts([text])[0]


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed multiple texts through the env-selected provider.

    Args:
        texts: Text values to embed in input order.

    Returns:
        Embedding vectors in the same order as ``texts``.

    Assumes:
        Local mode requires a model artifact previously cached during ingestion.
    """

    return configured_embedder().embed_texts(texts)


def configured_embedder(*, allow_model_download: bool = False) -> EmbeddingModel:
    """Return the provider selected by ``EMBEDDINGS``.

    Args:
        allow_model_download: Permit a missing local ONNX artifact to download.

    Returns:
        The hash provider, whose output never changes, or a local CPU provider
        cached for the life of the process.

    Raises:
        ValueError: If ``EMBEDDINGS`` is unsupported.
        RuntimeError: If local mode is selected without its installed runtime.
    """

    if configured_embedding_mode() == "hash":
        return _hash_embedder()
    return _local_embedder(str(configured_embedding_model_cache()), allow_model_download)


def configured_embedding_model() -> str:
    """Return the stable identifier for the selected embedding implementation.

    Returns:
        The token-hash implementation identifier in hash mode, or the pinned
        FastEmbed model identifier in local mode.

    Raises:
        ValueError: If ``EMBEDDINGS`` names an unsupported mode.
    """

    if configured_embedding_mode() == "hash":
        return HASH_EMBEDDING_MODEL
    return LOCAL_EMBEDDING_MODEL


@lru_cache(maxsize=1)
def _hash_embedder() -> HashEmbedder:
    return HashEmbedder()


@lru_cache(maxsize=2)
def _local_embedder(cache_dir: str, allow_model_download: bool) -> LocalEmbedder:
    return LocalEmbedder(Path(cache_dir), allow_model_download=allow_model_download)


def _new_local_model(
    *,
    model_name: str,
    cache_dir: str,
    providers: list[str],
    local_files_only: bool,
) -> Any:
    """Build the optional FastEmbed client without exposing it to hash-only callers."""

    try:
        from fastembed import TextEmbedding
    except ImportError as exc:
        raise RuntimeError(
            "fastembed is required for EMBEDDINGS=local; install the project runtime dependencies"
        ) from exc
    return TextEmbedding(
        model_name=model_name,
        cache_dir=cache_dir,
        providers=providers,
        local_files_only=local_files_only,
    )


def _hash_embed_text(text: str) -> list[float]:
    """Embed text into the hash provider's vector of length 1."""

    counts = Counter(tokenize(text))
    vector = [0.0] * HASH_EMBEDDING_DIMENSIONS

    for token, count in counts.items():
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        bucket = int.from_bytes(digest, "big") % HASH_EMBEDDING_DIMENSIONS
        vector[bucket] += 1.0 + math.log(count)

    magnitude = math.sqrt(sum(value * value for value in vector))
    if magnitude == 0:
        return vector
    return [value / magnitude for value in vector]


def _normalize_token(token: str) -> str:
    # why: A tiny plural heuristic improves lexical matching without pulling in a stemmer.
    if len(token) > 4 and token.endswith("s"):
        return token[:-1]
    return token
