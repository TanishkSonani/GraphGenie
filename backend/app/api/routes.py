"""FastAPI routes for GraphGenie.

Thin layer over the in-memory WorkflowEngine. After each mutating call it
persists the index, audit trail, approvals and dataset metadata to SQLite and
serializes the run for the frontend.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.agents.state_machine import get_engine
from app.config import get_safe_settings_view, get_settings, update_settings
from app.db import models
from app.llm.adapter import reset_llm
from app.parsing.documents import parse_bytes
from app.policy import get_policy, update_policy
from app.rag.kb_seed import all_documents, get_document
from app.rag.store import get_store, retrieve_citations
from app.schemas.contracts import Journey, WorkflowRun

router = APIRouter(prefix="/api")


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────


def _serialize(run: WorkflowRun) -> dict[str, Any]:
    return run.model_dump(mode="json")


def _persist(run: WorkflowRun) -> None:
    """Persist index + audit + approvals + datasets for a run."""
    title = None
    if run.study_context:
        title = run.study_context.study_title
    models.upsert_study(run.run_id, run.task_id, run.journey.value,
                        run.study_context.study_id if run.study_context else
                        (run.task_context.study_id if run.task_context else None),
                        title, run.state.value)
    # audit (append-only; re-log all is idempotent due to OR REPLACE on event_id)
    models.log_audit_batch([{
        "event_id": e.event_id, "run_id": run.task_id, "agent": e.agent,
        "action": e.action, "detail": e.detail, "timestamp": e.timestamp,
    } for e in run.audit])
    for rec in run.approvals:
        models.insert_approval({
            "approval_id": rec.approval_id, "run_id": rec.task_id,
            "decision": rec.decision, "reviewer": rec.reviewer,
            "open_findings_count": rec.open_findings_count,
            "open_critical_or_high": rec.open_critical_or_high,
            "is_publication_ready": rec.is_publication_ready,
            "comment": rec.comment, "timestamp": rec.timestamp,
        })


def _require_run(run_id: str) -> WorkflowRun:
    run = get_engine().get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
    return run


def _run_and_persist(run: WorkflowRun) -> dict[str, Any]:
    _persist(run)
    return _serialize(run)


# ─────────────────────────────────────────────────────────────────────────────
# Health
# ─────────────────────────────────────────────────────────────────────────────


@router.get("/health")
def health() -> dict[str, Any]:
    s = get_settings()
    return {"status": "ok", "env": s.env, "llm_provider": s.llm_provider,
            "vector_store": s.vector_store, "embedding_provider": s.embedding_provider}


# ─────────────────────────────────────────────────────────────────────────────
# Knowledge base
# ─────────────────────────────────────────────────────────────────────────────


@router.get("/kb/documents")
def kb_documents() -> list[dict[str, Any]]:
    return get_engine().list_kb_documents()


@router.get("/kb/documents/{document_id}")
def kb_document(document_id: str) -> dict[str, Any]:
    d = get_document(document_id)
    if d is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"document_id": d.document_id, "title": d.title,
            "document_type": d.document_type, "version": d.version,
            "effective_date": d.effective_date, "status": d.status,
            "scope": d.scope, "tags": d.tags, "abstract": d.abstract,
            "sections": [{"heading": s.heading, "body": s.body} for s in d.sections],
            "is_synthetic": d.is_synthetic}


@router.get("/kb/search")
def kb_search(q: str, top_k: int = 5,
              document_type: str | None = None,
              tags: str | None = None,
              document_ids: str | None = None,
              score_threshold: float = 0.0) -> list[dict[str, Any]]:
    tag_list = [t.strip() for t in tags.split(",")] if tags else None
    doc_id_list = [d.strip() for d in document_ids.split(",")] if document_ids else None
    cites = retrieve_citations(q, top_k=top_k, document_type=document_type,
                               tags=tag_list, document_ids=doc_id_list,
                               score_threshold=score_threshold)
    return [c.model_dump(mode="json") for c in cites]


@router.post("/kb/reseed")
def kb_reseed() -> dict[str, Any]:
    """Rebuild the local vector store and refit the embedder from KB seeds."""
    store = get_store()
    store.seed(all_documents())
    chunks = len(getattr(store, "chunks", []))
    return {"reseeded": True, "chunks": chunks}


# ─────────────────────────────────────────────────────────────────────────────
# Studies / runs
# ─────────────────────────────────────────────────────────────────────────────


@router.get("/studies")
def list_studies() -> list[dict[str, Any]]:
    return models.list_studies()


@router.post("/studies")
def create_study(payload: dict[str, Any]) -> dict[str, Any]:
    journey = payload.get("journey", "author")
    eng = get_engine()
    if journey == "review":
        run = eng.start_review(study_id=payload.get("study_id"),
                               user_objective=payload.get("objective"))
    else:
        run = eng.start_authoring(study_id=payload.get("study_id"),
                                  study_title=payload.get("study_title"),
                                  user_objective=payload.get("objective"))
    return _run_and_persist(run)


@router.get("/studies/{run_id}")
def get_study(run_id: str) -> dict[str, Any]:
    return _serialize(_require_run(run_id))


# ── authoring / review demo loaders ──────────────────────────────────────────


@router.post("/studies/{run_id}/load-authoring-demo")
def load_authoring_demo(run_id: str) -> dict[str, Any]:
    eng = get_engine()
    run = eng.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    if run.journey != Journey.author:
        raise HTTPException(status_code=400, detail="Run is not an authoring journey")
    run = eng.load_authoring_demo(run_id)
    st = eng.get_state(run_id)
    for rec in st.dataset_records:
        models.insert_dataset(rec.dataset_id, run_id, rec.dataset_name,
                              rec.study_id, rec.filename, rec.row_count, rec.is_synthetic)
    return _run_and_persist(run)


@router.post("/studies/{run_id}/load-review-demo")
def load_review_demo(run_id: str) -> dict[str, Any]:
    eng = get_engine()
    run = eng.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    if run.journey != Journey.review:
        raise HTTPException(status_code=400, detail="Run is not a review journey")
    run = eng.load_review_demo(run_id)
    st = eng.get_state(run_id)
    for rec in st.dataset_records:
        models.insert_dataset(rec.dataset_id, run_id, rec.dataset_name,
                              rec.study_id, rec.filename, rec.row_count, rec.is_synthetic)
    return _run_and_persist(run)


# ── generic file upload ──────────────────────────────────────────────────────


@router.post("/studies/{run_id}/upload")
async def upload_datasets(run_id: str, files: list[UploadFile] = File(...)) -> dict[str, Any]:
    eng = get_engine()
    st = eng.get_state(run_id)
    if st is None:
        raise HTTPException(status_code=404, detail="Run not found")
    s = get_settings()
    stored_dir = s.artifact_dir / run_id / "uploads"
    stored_dir.mkdir(parents=True, exist_ok=True)
    from app.analytics.profiling import profile_dataframe
    added = 0
    for f in files:
        data = await f.read()
        parsed = parse_bytes(data, f.filename)
        if parsed.dataframe is None or parsed.kind == "error":
            continue
        # save copy
        path = stored_dir / f.filename
        path.write_bytes(data)
        from app.agents.state_machine import _uid  # reuse id helper
        ds_id = _uid("ds")
        name = Path(f.filename).stem
        st.datasets[ds_id] = parsed.dataframe
        from app.schemas.contracts import DatasetRecord
        rec = DatasetRecord(dataset_id=ds_id, dataset_name=name,
                            study_id=st.run.study_context.study_id if st.run.study_context else None,
                            version="uploaded", source="upload", filename=f.filename,
                            stored_path=str(path), row_count=int(parsed.dataframe.shape[0]),
                            is_synthetic=True)
        st.dataset_records.append(rec)
        st.run.data_profiles.append(profile_dataframe(
            parsed.dataframe, dataset_id=ds_id, dataset_name=name, source="upload",
            is_synthetic=True))
        models.insert_dataset(rec.dataset_id, run_id, rec.dataset_name,
                              rec.study_id, rec.filename, rec.row_count, rec.is_synthetic)
        added += 1
    eng._audit(st, "data_profile", "files_uploaded", count=added)  # noqa: SLF001
    return _run_and_persist(st.run)


# ── clarifications ───────────────────────────────────────────────────────────


@router.post("/studies/{run_id}/clarifications")
def answer_clarifications(run_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    answers = payload.get("answers", {})
    eng = get_engine()
    run = eng.answer_clarifications(run_id, answers)
    return _run_and_persist(run)


# ── SOP selection ────────────────────────────────────────────────────────────


@router.post("/studies/{run_id}/sops")
def select_sops(run_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    sop_ids = payload.get("sop_ids", [])
    eng = get_engine()
    run = eng.select_sops(run_id, sop_ids)
    models.set_kb_selections(run_id, sop_ids)
    return _run_and_persist(run)


# ── run (author figure / run review) ─────────────────────────────────────────


@router.post("/studies/{run_id}/run")
def run_phase(run_id: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    eng = get_engine()
    run = eng.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    objective = (payload or {}).get("objective")
    if run.journey == Journey.review:
        run = eng.run_review(run_id)
    else:
        run = eng.request_figure(run_id, objective)
    return _run_and_persist(run)


# ── remediation ──────────────────────────────────────────────────────────────


@router.post("/studies/{run_id}/remediation")
def apply_remediation(run_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    finding_ids = payload.get("finding_ids", [])
    eng = get_engine()
    run = eng.apply_remediation(run_id, finding_ids)
    return _run_and_persist(run)


# ── approval ─────────────────────────────────────────────────────────────────


@router.post("/studies/{run_id}/approve")
def approve(run_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    decision = payload.get("decision", "approved")
    reviewer = payload.get("reviewer", "reviewer@demo")
    comment = payload.get("comment")
    eng = get_engine()
    run = eng.approve(run_id, decision, reviewer, comment)
    return _run_and_persist(run)


# ── audit ────────────────────────────────────────────────────────────────────


@router.get("/studies/{run_id}/audit")
def get_audit(run_id: str) -> list[dict[str, Any]]:
    run = get_engine().get_run(run_id)
    rid = run.task_id if run else run_id
    return models.list_audit(rid)


# ── export corrected report (review) ─────────────────────────────────────────


@router.get("/studies/{run_id}/export/corrected-report")
def export_corrected_report(run_id: str) -> dict[str, Any]:
    eng = get_engine()
    st = eng.get_state(run_id)
    if st is None or st.corrected_report_df is None:
        raise HTTPException(status_code=404, detail="No corrected report for this run")
    rows = json.loads(st.corrected_report_df.to_json(orient="records"))
    return {"filename": "manually_prepared_report_content_corrected.csv",
            "rows": rows, "is_synthetic": True}


# ── figure re-computation (customization) ────────────────────────────────────


@router.post("/studies/{run_id}/recompute-figure")
def recompute_figure(run_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    eng = get_engine()
    st = eng.get_state(run_id)
    if st is None:
        raise HTTPException(status_code=404, detail="Run not found")
    if not payload.get("figure_id"):
        raise HTTPException(status_code=400, detail="figure_id is required")
    try:
        run = eng.recompute_figure(run_id, payload)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return _run_and_persist(run)


# ── settings ─────────────────────────────────────────────────────────────────


@router.get("/settings")
def get_settings_view() -> dict[str, Any]:
    return get_safe_settings_view()


@router.patch("/settings")
def patch_settings(payload: dict[str, Any]) -> dict[str, Any]:
    from pydantic import ValidationError
    persist = bool(payload.pop("persist", False))
    # write-only secrets are accepted but never echoed back
    try:
        update_settings(payload, persist=persist)
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=e.errors())
    # LLM/embedding/provider changes must rebuild the adapter singleton
    if any(k in payload for k in ("llm_provider", "llm_model", "llm_api_base",
                                  "llm_api_key", "llm_timeout",
                                  "embedding_provider", "embedding_model",
                                  "embedding_api_base", "embedding_api_key")):
        reset_llm()
    return get_safe_settings_view()


# ── assurance & approval policy ──────────────────────────────────────────────


@router.get("/policy")
def get_policy_view() -> dict[str, Any]:
    return get_policy().to_safe_view()


@router.patch("/policy")
def patch_policy(payload: dict[str, Any]) -> dict[str, Any]:
    persist = bool(payload.pop("persist", False))
    try:
        update_policy(payload, persist=persist)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return get_policy().to_safe_view()


__all__ = ["router"]