# GraphGenie — Architecture

## 1. Design principles
1. **No-assumption** — the system never silently assumes study ID, population,
   endpoint, unit, timepoints, cohorts, statistical method, denominators,
   publication target or applicable SOPs. Missing/ambiguous info → a focused
   clarification question that pauses the workflow.
2. **Evidence-first generation** — `DATA → validated analytical object →
   structured insight → FigureSpec → deterministic rendering → independent
   assurance → human approval`. Never `RAW DATA → LLM → FINAL GRAPHIC`.
3. **Independent validation** — the agent that authors content is not the one
   that validates it.
4. **Human governance** — nothing is "Approved"/"Publication Ready" without an
   explicit human approval record.
5. **Provenance** — every material number, claim, figure, table and
   recommendation traces: report element → source data/analysis → KB rule →
   recommendation → user approval.

## 2. High-level architecture
```
┌──────────────────────────── Frontend (React/TS/Vite/Tailwind) ────────────────────────────┐
│  Left nav   │   Center: Copilot conversation + rich cards + workflow + findings + approval │ Right context │
│  Studies    │   file upload, clarification questions, result cards                          │ Study context  │
│  Reviews    │                                                                          │ Evidence       │
│  KB         │                                                                          │ Selected SOPs  │
│  Activity   │                                                                          │ Data sources   │
│             │                                                                          │ Provenance     │
└─────────────────────────────────────── HTTP /SSE ──────────────────────────────────────────┘
                                              │
┌──────────────────────────────── Backend (FastAPI) ─────────────────────────────────────────┐
│  api/ routes  →  agents/ state machine  →  analytics (pandas) + rag (vector store) + llm    │
│  db/ SQLite (studies, datasets, findings, approvals, audit)   artifacts/ (files/figures)    │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

## 3. Multi-agent state machine
An explicit state machine (`agents/state_machine.py`) implements the 10 logical
agents as ordered phases. Each phase emits structured objects and audit events,
and may return a `Clarification` that pauses execution until the user answers.

| # | Agent | Produces |
|---|-------|----------|
| 1 | Conversation / Intake | `TaskContext`, journey (author/review), clarification questions |
| 2 | Study Context | `StudyContext` (population, cohorts, endpoints, visits, units) |
| 3 | Data Profiling & Quality | `DataProfile` (schema, rows, missing, duplicates, units, issues) |
| 4 | Evidence / RAG | `EvidenceSource[]` with citations + why-retrieved |
| 5 | Analysis | `AnalysisPlan` (variables, method, viz recommendation) |
| 6 | Visualization & Authoring | `FigureSpec`, tables, `NarrativeClaim[]`, captions |
| 7 | Assurance / Review | `ValidationFinding[]` (severity-ranked, evidence + rules) |
| 8 | Recommendation / Remediation | `Recommendation[]` (auto-fixable vs human decision) |
| 9 | Provenance / Audit | `AuditEvent[]`, full traceability chain |
| 10 | Human Approval Gate | `ApprovalRecord` (no auto publication) |

Two top-level journeys reuse the same agents in different orders:
- **Authoring:** intake → study context → data profile → KB select → evidence →
  analysis → viz/authoring → assurance → remediation → approval → export.
- **Review:** intake → upload report + sources → parse report → extract
  figures/tables/claims → data reconciliation → statistical validation →
  scientific claim validation → visual QA → standards QA → findings →
  recommendations → user-approved remediation → revalidation → approval.

## 4. Deterministic analytics
`analytics/deterministic.py` performs all material calculations with pandas:
counts, percentages, mean/median, SD/SE, CI, change-from-baseline, responder
rates, and reconciliation checks. Each calculation returns a `Calculation`
record (inputs, formula, result, dataset, filter conditions, timestamp) so the
LLM never invents important numbers.

## 5. RAG / Knowledge base
`rag/store.py` defines a provider-agnostic `VectorStore` interface with a
pure-Python default (TF-IDF-style local encoder + cosine). Chroma/Qdrant can be
swapped via config. `rag/kb_seed.py` seeds synthetic SOPs, standards and
research articles, each with full metadata (document_id, type, version,
effective_date, status, scope, tags, section). Retrieval is metadata-aware,
returns citations with `why_retrieved`, and **never** includes runtime study
data (kept strictly outside the corpus). When several SOPs look relevant, the
system recommends candidates and asks the user to select — never silently picks.

## 6. LLM adapter
`llm/adapter.py` exposes a `LLMAdapter` with an `offline` deterministic engine
(default) plus OpenAI / Anthropic / OpenAI-compatible implementations behind
the same interface. The offline engine produces scripted, reproducible agent
outputs so the demo runs with zero credentials.

## 7. Persistence
- **SQLite** (`db/models.py`): studies, datasets, KB selections, conversations,
  findings, recommendations, approvals, audit events.
- **Filesystem** (`artifacts/`): uploaded source files, generated figures
  (Plotly JSON + PNG), exported reports.
- **Vector store**: KB embeddings + metadata.

## 8. Structured contracts
See `schemas/contracts.py`: `TaskContext`, `StudyContext`, `DataProfile`,
`EvidenceSource`, `AnalysisPlan`, `FigureSpec`, `NarrativeClaim`,
`ValidationFinding`, `Recommendation`, `ApprovalRecord`, `AuditEvent`.
TypeScript mirrors live in `frontend/src/types/`.

## 9. Review-demo seeded defects
The review journey is demonstrated against a synthetic GNE-myopathy report with
five controlled defects (see `docs/demo_script.md`): F-001 population N (120 vs
117), F-002 responder rate (28.4% vs 18.4%), F-003 unsupported causal claim,
F-004 undefined SE in "Mean ± SE", F-005 premature "publication ready" status.