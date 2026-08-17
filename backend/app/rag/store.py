"""Pluggable vector store with metadata-aware retrieval.

The default `LocalVectorStore` is a pure-Python store using the configured
embedder + cosine similarity, persisted to a JSON file. Chroma/Qdrant can be
swapped in behind the same `VectorStore` interface via config.

Runtime study data is NEVER added to this store — it is kept strictly outside
the RAG corpus (see docs/architecture.md).
"""
from __future__ import annotations

import json
import math
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from app.config import get_settings
from app.rag.embeddings import LocalTfidfEmbedder, get_embedder, tokenize
from app.rag.kb_seed import KBDocument, all_documents
from app.schemas.contracts import Citation


@dataclass
class Chunk:
    chunk_id: str
    document_id: str
    title: str
    document_type: str
    version: str
    effective_date: str
    status: str
    scope: str
    tags: list[str]
    section: str
    text: str
    tokens: list[str] = field(default_factory=list)
    embedding: list[float] = field(default_factory=list)


class VectorStore(Protocol):
    def is_populated(self) -> bool: ...
    def seed(self, documents: list[KBDocument]) -> None: ...
    def retrieve(self, query: str, *, top_k: int = 5,
                 document_type: str | None = None,
                 tags: list[str] | None = None,
                 status: str | None = None,
                 document_ids: list[str] | None = None,
                 score_threshold: float = 0.0) -> list[tuple[Chunk, float]]: ...


class LocalVectorStore:
    """In-process cosine store backed by the embedder, persisted to JSON."""

    def __init__(self, embedder=None, path: Path | None = None) -> None:
        self.embedder = embedder or get_embedder()
        s = get_settings()
        self.path = path or s.vector_store_path
        self.chunks: list[Chunk] = []
        self._loaded = False

    # -- persistence -------------------------------------------------------
    def _load(self) -> None:
        if self._loaded:
            return
        self._loaded = True
        if self.path.exists():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                self.chunks = [Chunk(**c) for c in raw.get("chunks", [])]
            except Exception:  # noqa: BLE001
                self.chunks = []
        if not self.chunks:
            self.seed(all_documents())
        else:
            # refit the embedder on the persisted corpus so query encoding works
            self._fit_embedder_on_chunks()

    def _fit_embedder_on_chunks(self) -> None:
        emb = self.embedder
        if isinstance(emb, LocalTfidfEmbedder) and not emb._fitted:
            emb.fit([c.text for c in self.chunks])

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {"chunks": [c.__dict__ for c in self.chunks]}
        self.path.write_text(json.dumps(data), encoding="utf-8")

    # -- interface ---------------------------------------------------------
    def is_populated(self) -> bool:
        self._load()
        return bool(self.chunks)

    def seed(self, documents: list[KBDocument]) -> None:
        # build corpus of all section texts then fit embedder
        docs = documents or all_documents()
        corpus: list[str] = []
        chunk_specs: list[tuple[KBDocument, str, str]] = []
        for d in docs:
            corpus.append(d.abstract)
            chunk_specs.append((d, "Abstract", d.abstract))
            for sec in d.sections:
                corpus.append(f"{sec.heading} {sec.body}")
                chunk_specs.append((d, sec.heading, f"{sec.heading}\n{sec.body}"))
        emb = self.embedder
        if isinstance(emb, LocalTfidfEmbedder):
            emb.fit(corpus)
        self.chunks = []
        for (d, heading, text) in chunk_specs:
            toks = tokenize(text)
            self.chunks.append(Chunk(
                chunk_id=f"chk-{uuid.uuid4().hex[:10]}",
                document_id=d.document_id, title=d.title,
                document_type=d.document_type, version=d.version,
                effective_date=d.effective_date, status=d.status, scope=d.scope,
                tags=list(d.tags), section=heading, text=text, tokens=toks,
                embedding=emb.encode(text),
            ))
        self._save()

    def retrieve(self, query: str, *, top_k: int = 5,
                 document_type: str | None = None,
                 tags: list[str] | None = None,
                 status: str | None = None,
                 document_ids: list[str] | None = None,
                 score_threshold: float = 0.0) -> list[tuple[Chunk, float]]:
        self._load()
        if not self.chunks:
            return []
        qv = self.embedder.encode(query)
        scored: list[tuple[Chunk, float]] = []
        for c in self.chunks:
            if document_type and c.document_type != document_type:
                continue
            if status and c.status != status:
                continue
            if document_ids and c.document_id not in document_ids:
                continue
            if tags and not set(tags) & set(c.tags):
                continue
            score = _cosine(qv, c.embedding)
            if score >= score_threshold:
                scored.append((c, score))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]


def _cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


# ─────────────────────────────────────────────────────────────────────────────
# Convenience: retrieve and build Citation objects
# ─────────────────────────────────────────────────────────────────────────────


def get_store() -> VectorStore:
    s = get_settings()
    if s.vector_store == "local":
        return LocalVectorStore()
    # chroma / qdrant adapters would be returned here based on config
    return LocalVectorStore()


def retrieve_citations(query: str, *, top_k: int = 5,
                       document_ids: list[str] | None = None,
                       document_type: str | None = None,
                       tags: list[str] | None = None,
                       score_threshold: float = 0.0) -> list[Citation]:
    store = get_store()
    hits = store.retrieve(query, top_k=top_k, document_ids=document_ids,
                          document_type=document_type, tags=tags)
    citations: list[Citation] = []
    emb = getattr(store, "embedder", None)
    for chunk, score in hits:
        if score < score_threshold:
            continue
        why_terms: list[str] = []
        if isinstance(emb, LocalTfidfEmbedder):
            why_terms = emb.explain(query, chunk.tokens)
        why = ("Top matching terms: " + ", ".join(why_terms)) if why_terms else (
            "Semantic similarity to query.")
        citations.append(Citation(
            document_id=chunk.document_id, title=chunk.title,
            document_type=chunk.document_type, version=chunk.version,
            section=chunk.section, excerpt=chunk.text[:280],
            why_retrieved=why, score=round(score, 4),
        ))
    return citations


__all__ = ["Chunk", "VectorStore", "LocalVectorStore", "get_store", "retrieve_citations"]