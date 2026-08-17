"""Provider-agnostic embeddings.

Default `local` provider: a deterministic TF-IDF style encoder with no external
dependencies. Other providers (OpenAI, etc.) can be added behind the same
`Embedder` interface and selected via config.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from typing import Protocol

from app.config import get_settings


_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9\-._]*")
_STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "for", "on", "with", "by",
    "is", "are", "be", "as", "at", "it", "this", "that", "these", "those",
    "from", "into", "shall", "should", "must", "may", "can", "will", "if",
    "then", "than", "but", "not", "no", "all", "any", "each", "such", "which",
    "who", "whom", "whose", "when", "where", "while", "about", "their", "its",
    "his", "her", "they", "them", "he", "she", "we", "you", "your", "our",
    "i", "me", "my", "we", "us", "so", "do", "does", "did", "done", "been",
    "being", "have", "has", "had", "having", "was", "were", "via", "per",
    "use", "used", "using", "etc", "e.g", "i.e", "fig", "figure", "table",
}


def tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN_RE.findall(text.lower()) if t not in _STOPWORDS and len(t) > 1]


class Embedder(Protocol):
    dim: int

    def fit(self, corpus: list[str]) -> None: ...
    def encode(self, text: str) -> list[float]: ...


class LocalTfidfEmbedder:
    """Deterministic TF-IDF cosine embedder (no external deps)."""

    def __init__(self) -> None:
        self.dim = 0
        self.vocab: dict[str, int] = {}
        self.idf: dict[str, float] = {}
        self._fitted = False

    def fit(self, corpus: list[str]) -> None:
        df: Counter[str] = Counter()
        N = len(corpus)
        for doc in corpus:
            for tok in set(tokenize(doc)):
                df[tok] += 1
        self.vocab = {tok: i for i, tok in enumerate(sorted(df))}
        self.idf = {tok: math.log((1 + N) / (1 + cnt)) + 1.0 for tok, cnt in df.items()}
        self.dim = len(self.vocab)
        self._fitted = True

    def encode(self, text: str) -> list[float]:
        if not self._fitted:
            raise RuntimeError("Embedder not fitted")
        toks = tokenize(text)
        tf = Counter(toks)
        vec = [0.0] * self.dim
        for tok, cnt in tf.items():
            idx = self.vocab.get(tok)
            if idx is None:
                continue
            vec[idx] = (cnt / len(toks)) * self.idf.get(tok, 1.0) if toks else 0.0
        # l2 normalize
        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0:
            vec = [v / norm for v in vec]
        return vec

    def explain(self, query: str, doc_tokens: list[str]) -> list[str]:
        """Return the top overlapping terms (for why_retrieved)."""
        q = set(tokenize(query))
        overlap = [t for t in doc_tokens if t in q]
        # sort by idf weight descending
        overlap.sort(key=lambda t: self.idf.get(t, 0.0), reverse=True)
        return overlap[:5]


def get_embedder() -> Embedder:
    s = get_settings()
    if s.embedding_provider == "local":
        return LocalTfidfEmbedder()
    # other providers would be implemented here and selected via config
    return LocalTfidfEmbedder()


__all__ = ["Embedder", "LocalTfidfEmbedder", "get_embedder", "tokenize"]