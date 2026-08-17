# GraphGenie — Acceptance Checklist (20 items)

Each criterion is mapped to the concrete evidence that verifies it. All evidence
was produced by the verification run: **47 backend pytest tests pass**, the
**frontend typechecks and builds clean**, and the **executive e2e demo
(`tests/demo_e2e.py`) passes both journeys end-to-end over HTTP**.

> All demo content is **synthetic / illustrative** — no real patient data; nothing
> clinically or regulatorily validated.

| # | Criterion | Status | Evidence |
|---|-----------|--------|----------|
| 1 | Both journeys (Author/Create + Review/Assure) supported by one state machine | ✅ PASS | `demo_e2e.py` Journey 1 & 2 both reach `Approved`; `tests/test_state_machine.py::test_authoring_full_flow_approves`, `test_review_full_flow_finds_all_defects_then_approves_after_remediation` |
| 2 | 10 logical agents run as ordered phases (intake → profiling → context → evidence → analysis → viz → assurance → recommendation → approval) | ✅ PASS | `run.steps` populated and audited; `test_audit_trail_recorded_for_every_agent` checks `journey_started`, `demo_loaded`, `clarifications_answered`, `sops_selected`, `analysis_plan_built`, `figure_authored`, `independent_validation`, `approval_recorded` |
| 3 | No-Assumption: workflow pauses for clarifications before any rendering; analysis population initially unconfirmed | ✅ PASS | `test_authoring_blocks_figure_until_context_confirmed`; e2e "3 clarifications emitted" + "population NOT assumed"; `answer_clarifications` only sets `population_confirmed` after user answer |
| 4 | SOP/standards selection is user-driven; GraphGenie never silently chooses among multiple candidates | ✅ PASS | e2e "SOPs require user selection"; `test_authoring_blocks_figure_until_sops_selected`; `evidence.needs_user_selection` true until `select_sops` called |
| 5 | Evidence-first pipeline: DATA → validated analytical object → FigureSpec → deterministic render → independent assurance → human approval (never RAW→LLM→FINAL GRAPHIC) | ✅ PASS | `request_figure` builds `AnalysisPlan` (deterministic calcs) → `FigureSpec` → `validate_authoring`; LLM never performs material calculations (`app/analytics/deterministic.py`) |
| 6 | Deterministic analytics with full `Calculation` provenance (formula, inputs, dataset_id, filter_conditions, timestamp) | ✅ PASS | `test_all_calcs_carry_provenance`; `test_descriptive_stats_se_formula` (SE = SD/√N) |
| 7 | Independent validation — the agent that authors content is not the only agent that validates it | ✅ PASS | `validate_authoring` (assurance) is separate from `_author_artifacts` (viz); `test_validate_authoring_*` |
| 8 | All 5 seeded defects (F-001..F-005) detected **generically** by reconciling report vs source truth/stats (not hard-coded strings) | ✅ PASS | `test_review_detects_all_five_seeded_defects` (ids == {F-001..F-005}); canonical IDs assigned by defect category in `assurance._CANONICAL_ID` |
| 9 | Findings severity-ranked, each with source evidence, applicable rule/SOP refs and a recommendation | ✅ PASS | `test_rank_findings_orders_by_severity`; `test_findings_carry_evidence_and_rules`; e2e "findings severity-ranked with evidence" |
| 10 | Auto-fixable vs requires-SME-review distinction enforced; F-003 (causal claim) requires SME, not auto-fix | ✅ PASS | e2e "F-003 flagged requires_sme_review"; `test_f003_causal_claim_requires_sme` (`auto_fixable=False`, `requires_sme_review=True`) |
| 11 | Remediation applies safe corrections + SME sign-off; revalidation does not resurrect already-resolved findings | ✅ PASS | `test_review_full_flow_*` all-resolved after remediation; cumulative `prior_resolved`/`prior_deferred` in `apply_remediation` |
| 12 | SME sign-off provenance preserved through revalidation (not overwritten by a generic note) | ✅ PASS | e2e "F-003 resolved via SME sign-off (provenance preserved)"; `apply_remediation` keeps SME note for `sme_signed` findings |
| 13 | Human approval gate blocks approval while open Critical/High findings remain → status `Needs Revision` | ✅ PASS | e2e "approval BLOCKED … → Needs Revision"; `test_review_partial_remediation_keeps_f003_open_blocks_approval`; `approve` returns `needs_revision` when `open_critical_or_high` |
| 14 | "Approved" / "Publication Ready" granted only via explicit human approval — never automatically | ✅ PASS | `is_publication_ready = (decision=="approved" and not open_ch)`; `test_review_full_flow_*` final approve; never set without `approve()` call |
| 15 | Full audit trail captured across every agent with timestamps | ✅ PASS | `test_audit_trail_recorded_for_every_agent`; `run.audit` persisted to SQLite (`app/db/models.py`) |
| 16 | Conversation/provenance thread with messages attributed to the originating agent | ✅ PASS | `test_messages_thread_present` (assistant messages carry `agent`) |
| 17 | RAG: pluggable vector store, metadata-aware retrieval with citations; synthetic KB seeded (≥10 docs) | ✅ PASS | `test_kb_seed_has_expected_documents`; `test_store_seeds_and_retrieves_relevant`; `test_store_metadata_filter_by_type`; `test_store_persistence_refits_embedder`; `VectorStore` Protocol swappable (Chroma/Qdrant) |
| 18 | Provider-agnostic LLM; runs offline/deterministic by default with zero credentials | ✅ PASS | `/api/health` → `llm_provider: offline`; `app/llm/adapter.py` (`OfflineLLM` default, `HttpLLM` via `.env`); no keys required |
| 19 | All demo content labelled synthetic/illustrative; no patient-identifiable data; no clinical/regulatory validation claimed | ✅ PASS | `test_demo_content_labelled_synthetic`; `test_kb_seed_has_expected_documents` (every doc carries synthetic note); README + demo disclaimers; `is_synthetic=True` on all dataset records |
| 20 | Frontend: three-pane Copilot UX compiles (tsc + production build) and reflects run state | ✅ PASS | `npm run typecheck` clean; `npm run build` → `dist/` produced (197 kB JS / 60 kB gzip); `FigureChart` deterministic SVG renderer; state-driven cards |

## Verification commands

```bash
# Backend (from backend/)
python -m pytest tests/ -q                 # 47 passed
python tests/demo_e2e.py                   # both journeys OK (requires uvicorn on :8000)

# Frontend (from frontend/)
npm run typecheck                          # clean
npm run build                              # dist/ produced
```

## Seeded defects (review demo)

| ID | Severity | Category | Issue |
|----|----------|----------|-------|
| F-001 | Critical | Data Integrity | Report N=120 vs source analysis N=117 |
| F-002 | High | Data Integrity | Cohort C responder rate 28.4% vs source 18.4% |
| F-003 | Critical | Scientific | Unsupported causal claim ("biomarker *caused* improvement") |
| F-004 | Medium | Statistical | "Mean ± SE" but SE not defined in outputs |
| F-005 | High | Standards | "Ready for publication" while critical/high issues open |