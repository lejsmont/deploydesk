"""Deterministic local text embeddings for offline retrieval tests.

The embedding implementation uses token hashing rather than an external model so
Ring 1 tests stay reproducible and do not require network access or secrets.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections import Counter


# why: 96 dimensions keep offline tests fast while giving the hash vector enough buckets.
EMBEDDING_DIMENSIONS = 96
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
    """Embed text into a deterministic unit-length hashing vector.

    Args:
        text: Raw text to tokenize and embed.

    Returns:
        A vector with ``EMBEDDING_DIMENSIONS`` floats. Empty or stopword-only text returns
        the all-zero vector.

    Assumes:
        The vector is intended for small synthetic policy documents, not semantic parity
        with a production embedding model.
    """

    counts = Counter(tokenize(text))
    vector = [0.0] * EMBEDDING_DIMENSIONS

    for token, count in counts.items():
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        bucket = int.from_bytes(digest, "big") % EMBEDDING_DIMENSIONS
        vector[bucket] += 1.0 + math.log(count)

    magnitude = math.sqrt(sum(value * value for value in vector))
    if magnitude == 0:
        return vector
    return [value / magnitude for value in vector]


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed multiple texts using ``embed_text``.

    Args:
        texts: Text values to embed in input order.

    Returns:
        Embedding vectors in the same order as ``texts``.
    """

    return [embed_text(text) for text in texts]


def _normalize_token(token: str) -> str:
    # why: A tiny plural heuristic improves lexical matching without pulling in a stemmer.
    if len(token) > 4 and token.endswith("s"):
        return token[:-1]
    return token
