"""SQLite persistence for the PoC.

Lightweight schema (sqlite3, no ORM) for:
- studies        : run index (journey, study_id, title, state, timestamps)
- datasets       : uploaded dataset metadata
- kb_selections  : selected SOPs per run
- audit_events   : provenance / audit trail
- approvals      : human approval records

The in-memory WorkflowEngine is the source of truth for live runs; this module
persists the index, audit trail and approvals so they survive restarts and
power the "Recent activity" / audit views. All Material numbers/claims remain
in the run objects (serialized to artifacts on demand).
"""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import get_settings

_LOCK = threading.Lock()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _connect() -> sqlite3.Connection:
    s = get_settings()
    s.db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(s.db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn


_CONN: sqlite3.Connection | None = None


def get_conn() -> sqlite3.Connection:
    global _CONN
    if _CONN is None:
        _CONN = _connect()
        init_db(_CONN)
    return _CONN


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS studies (
        run_id TEXT PRIMARY KEY,
        task_id TEXT,
        journey TEXT,
        study_id TEXT,
        title TEXT,
        state TEXT,
        created_at TEXT,
        updated_at TEXT
    );
    CREATE TABLE IF NOT EXISTS datasets (
        dataset_id TEXT PRIMARY KEY,
        run_id TEXT,
        dataset_name TEXT,
        study_id TEXT,
        filename TEXT,
        row_count INTEGER,
        is_synthetic INTEGER,
        uploaded_at TEXT
    );
    CREATE TABLE IF NOT EXISTS kb_selections (
        run_id TEXT,
        document_id TEXT,
        selected_at TEXT,
        PRIMARY KEY (run_id, document_id)
    );
    CREATE TABLE IF NOT EXISTS audit_events (
        event_id TEXT PRIMARY KEY,
        run_id TEXT,
        agent TEXT,
        action TEXT,
        detail TEXT,
        timestamp TEXT
    );
    CREATE TABLE IF NOT EXISTS approvals (
        approval_id TEXT PRIMARY KEY,
        run_id TEXT,
        decision TEXT,
        reviewer TEXT,
        open_findings_count INTEGER,
        open_critical_or_high INTEGER,
        is_publication_ready INTEGER,
        comment TEXT,
        timestamp TEXT
    );
    """)


# ─────────────────────────────────────────────────────────────────────────────
# Studies
# ─────────────────────────────────────────────────────────────────────────────


def upsert_study(run_id: str, task_id: str, journey: str, study_id: str | None,
                 title: str | None, state: str) -> None:
    with _LOCK:
        c = get_conn()
        now = _now()
        c.execute(
            "INSERT INTO studies(run_id,task_id,journey,study_id,title,state,created_at,updated_at) "
            "VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(run_id) DO UPDATE SET "
            "state=excluded.state, title=excluded.title, updated_at=excluded.updated_at",
            (run_id, task_id, journey, study_id, title, state, now, now))
        c.commit()


def list_studies() -> list[dict]:
    c = get_conn()
    rows = c.execute("SELECT * FROM studies ORDER BY updated_at DESC").fetchall()
    return [dict(r) for r in rows]


# ─────────────────────────────────────────────────────────────────────────────
# Datasets
# ─────────────────────────────────────────────────────────────────────────────


def insert_dataset(dataset_id: str, run_id: str, name: str, study_id: str | None,
                   filename: str, row_count: int, is_synthetic: bool) -> None:
    with _LOCK:
        c = get_conn()
        c.execute(
            "INSERT OR REPLACE INTO datasets(dataset_id,run_id,dataset_name,study_id,"
            "filename,row_count,is_synthetic,uploaded_at) VALUES(?,?,?,?,?,?,?,?)",
            (dataset_id, run_id, name, study_id, filename, row_count,
             1 if is_synthetic else 0, _now()))
        c.commit()


# ─────────────────────────────────────────────────────────────────────────────
# KB selections
# ─────────────────────────────────────────────────────────────────────────────


def set_kb_selections(run_id: str, document_ids: list[str]) -> None:
    with _LOCK:
        c = get_conn()
        c.execute("DELETE FROM kb_selections WHERE run_id=?", (run_id,))
        c.executemany("INSERT INTO kb_selections(run_id,document_id,selected_at) VALUES(?,?,?)",
                      [(run_id, d, _now()) for d in document_ids])
        c.commit()


# ─────────────────────────────────────────────────────────────────────────────
# Audit + approvals
# ─────────────────────────────────────────────────────────────────────────────


def log_audit(event_id: str, run_id: str, agent: str, action: str, detail: dict) -> None:
    with _LOCK:
        c = get_conn()
        c.execute(
            "INSERT OR REPLACE INTO audit_events(event_id,run_id,agent,action,detail,timestamp) "
            "VALUES(?,?,?,?,?,?)",
            (event_id, run_id, agent, action, json.dumps(detail, default=str), _now()))
        c.commit()


def log_audit_batch(events: list[dict]) -> None:
    with _LOCK:
        c = get_conn()
        c.executemany(
            "INSERT OR REPLACE INTO audit_events(event_id,run_id,agent,action,detail,timestamp) "
            "VALUES(?,?,?,?,?,?)",
            [(e["event_id"], e["run_id"], e["agent"], e["action"],
              json.dumps(e.get("detail", {}), default=str), e["timestamp"]) for e in events])
        c.commit()


def list_audit(run_id: str) -> list[dict]:
    c = get_conn()
    rows = c.execute("SELECT * FROM audit_events WHERE run_id=? ORDER BY timestamp",
                     (run_id,)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        try:
            d["detail"] = json.loads(d.get("detail") or "{}")
        except json.JSONDecodeError:
            pass
        out.append(d)
    return out


def insert_approval(rec: dict) -> None:
    with _LOCK:
        c = get_conn()
        c.execute(
            "INSERT OR REPLACE INTO approvals(approval_id,run_id,decision,reviewer,"
            "open_findings_count,open_critical_or_high,is_publication_ready,comment,timestamp) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (rec["approval_id"], rec["task_id"] if "task_id" in rec else rec["run_id"],
             rec["decision"], rec["reviewer"], rec.get("open_findings_count", 0),
             1 if rec.get("open_critical_or_high") else 0,
             1 if rec.get("is_publication_ready") else 0, rec.get("comment"),
             rec.get("timestamp", _now())))
        c.commit()


def list_approvals(run_id: str) -> list[dict]:
    c = get_conn()
    rows = c.execute("SELECT * FROM approvals WHERE run_id=? ORDER BY timestamp",
                     (run_id,)).fetchall()
    return [dict(r) for r in rows]


__all__ = [
    "get_conn", "init_db", "upsert_study", "list_studies", "insert_dataset",
    "set_kb_selections", "log_audit", "log_audit_batch", "list_audit",
    "insert_approval", "list_approvals",
]