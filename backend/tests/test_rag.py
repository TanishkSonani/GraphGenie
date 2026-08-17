"""Tests for the RAG layer — TF-IDF embedder, local vector store retrieval, and
the synthetic KB seed. Offline / deterministic."""
from app.rag.embeddings import LocalTfidfEmbedder, tokenize
from app.rag.kb_seed import DOCUMENTS, all_documents, get_document
from app.rag.store import LocalVectorStore


# ── embedder ──────────────────────────────────────────────────────────────────

def test_tokenize_lowercases_and_strips_punctuation():
    toks = tokenize("Error-bars, SE vs SD: a Figure annotation.")
    assert "error-bars" in toks or "error" in toks
    assert all(t == t.lower() for t in toks)


def test_embedder_fit_encode_shape_and_nonzero():
    emb = LocalTfidfEmbedder()
    emb.fit(["analysis population denominator N", "responder rate percentage", "causal claim"])
    v = emb.encode("analysis population")
    assert isinstance(v, list) and len(v) > 0
    assert any(abs(x) > 0 for x in v)


def test_embedder_semantic_closeness():
    emb = LocalTfidfEmbedder()
    emb.fit(["responder rate percentage reconciliation", "causal claim association causation",
             "analysis population denominator"])
    from app.rag.store import _cosine
    v_rate = emb.encode("responder rate percentage")
    v_causal = emb.encode("responder rate percentage")
    # same query -> cosine 1.0
    assert abs(_cosine(v_rate, v_causal) - 1.0) < 1e-6
    # queries sharing corpus tokens rank above queries sharing none
    rel = _cosine(emb.encode("responder rate"), emb.encode("responder rate reconciliation"))
    unrel = _cosine(emb.encode("responder rate"), emb.encode("causal claim association"))
    assert rel > unrel
    assert rel > 0.0 and unrel == 0.0


# ── KB seed ───────────────────────────────────────────────────────────────────

def test_kb_seed_has_expected_documents():
    ids = {d.document_id for d in DOCUMENTS}
    for expected in ["SOP-001", "SOP-002", "SOP-003", "SOP-004", "STD-005",
                     "GUIDE-006", "NOTE-007", "SOP-011"]:
        assert expected in ids, f"missing {expected}"
    assert len(DOCUMENTS) >= 10
    # all labelled synthetic/illustrative somewhere in text
    for d in DOCUMENTS:
        assert d.is_synthetic is True
        assert "synthetic" in d.full_text().lower() or "illustrative" in d.full_text().lower()


def test_get_document_roundtrip():
    d = get_document("SOP-001")
    assert d is not None and d.title
    assert get_document("NOPE-999") is None


def test_all_documents_matches_DOCUMENTS():
    assert len(all_documents()) == len(DOCUMENTS)


# ── store retrieval ───────────────────────────────────────────────────────────

def test_store_seeds_and_retrieves_relevant(tmp_path):
    store = LocalVectorStore(path=tmp_path / "vec.json")
    store.seed(DOCUMENTS)
    assert store.is_populated()
    hits = store.retrieve("analysis population denominator N reconciliation", top_k=3)
    assert len(hits) > 0
    # top hit should be a SOP/standards doc, score > 0
    top_chunk, top_score = hits[0]
    assert top_score > 0.0
    assert top_chunk.document_id in {d.document_id for d in DOCUMENTS}


def test_store_metadata_filter_by_type(tmp_path):
    store = LocalVectorStore(path=tmp_path / "vec.json")
    store.seed(DOCUMENTS)
    hits = store.retrieve("standard", top_k=20, document_type="SOP")
    assert hits and all(c.document_type == "SOP" for c, _ in hits)


def test_store_self_seeds_from_kb_when_no_persisted_file(tmp_path):
    """With no persisted vector file, the store auto-populates from the
    synthetic KB on first use (so the PoC is usable offline with zero setup)."""
    store = LocalVectorStore(path=tmp_path / "nope.json")
    assert store.is_populated()
    hits = store.retrieve("analysis population denominator", top_k=3)
    assert len(hits) > 0


def test_store_persistence_refits_embedder(tmp_path):
    p = tmp_path / "vec.json"
    s1 = LocalVectorStore(path=p)
    s1.seed(DOCUMENTS)
    n1 = len(s1.retrieve("responder rate", top_k=5))
    # fresh instance loads from disk and refits the embedder
    s2 = LocalVectorStore(path=p)
    n2 = len(s2.retrieve("responder rate", top_k=5))
    assert n1 > 0 and n2 == n1