# GraphGenie — AI Scientific & Business Content Authoring and Assurance (PoC)

> **Synthetic / illustrative demo.** All study data, reports, findings and
> knowledge-base documents are fabricated for demonstration. No real
> patient-identifiable information is used. Nothing here is clinically or
> regulatorially validated. Do not use for clinical, regulatory or treatment
> decisions.

GraphGenie is an enterprise PoC with two journeys:

1. **Author / Create** — build accurate scientific/business figures, tables and
   narratives from study data, analysis outputs and selected standards.
2. **Review / Assure** — upload an existing report + source data + SOPs and let
   GraphGenie independently check numerical accuracy, statistical consistency,
   scientific claims, visual correctness, cross-content consistency, standards
   compliance and publication readiness.

Core principles: **No-assumption** (pause and ask when info is missing),
**Evidence-first** generation, **independent** validation, **human governance**
(approval before "publication ready"), and full **provenance**.

## Stack
- **Frontend:** React + TypeScript + Vite + Tailwind (three-pane Copilot-style UX)
- **Backend:** Python + FastAPI, SQLite metadata, filesystem artifacts
- **Orchestration:** explicit multi-agent state machine (10 logical agents)
- **LLM:** provider-agnostic adapter; runs offline in deterministic demo mode
  by default (zero credentials), or against OpenAI / Anthropic / OpenAI-compatible
  endpoints when configured via `.env`
- **RAG:** pluggable vector store (pure-Python default; Chroma/Qdrant swappable),
  metadata-aware retrieval with citations
- **Analytics:** deterministic pandas calculations with full provenance
- **Viz:** deterministic Plotly figures generated from a structured FigureSpec

## Quick start

### Backend
```bash
cd backend
python -m venv .venv && . .venv/Scripts/activate   # Windows
pip install -r requirements.txt
cp .env.example .env            # defaults run offline — no keys needed
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev                     # http://localhost:5173
```

## Project layout
```
GraphGenie/
  backend/
    app/
      config.py            env-driven settings (provider-agnostic)
      schemas/             Pydantic contracts (TaskContext, FigureSpec, ...)
      analytics/           deterministic pandas calcs + provenance
      parsing/             CSV/XLSX/JSON/PDF/DOCX/PPTX
      rag/                 pluggable vector store + synthetic KB seed
      llm/                 provider-agnostic adapter (offline default)
      agents/              10-agent state machine (authoring + review)
      db/                  SQLite models + audit
      api/                 FastAPI routes
    data/
      authoring_demo/      synthetic study datasets (SYN-GNEM-016)
      review_demo/         seeded-defect report + expected findings
    tests/
  frontend/                React + TS + Vite + Tailwind
  docs/
    architecture.md
    demo_script.md
  docker-compose.yml
```

See `docs/architecture.md` and `docs/demo_script.md` for detail.