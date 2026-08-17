# GraphGenie — Executive Demo Script (10–15 min)

> All content is **synthetic / illustrative**. Study `SYN-GNEM-016` is a
> fabricated GNE-myopathy scenario. No real patient data.

## Executive message
> GraphGenie moves scientific reporting from **Create → Review → Rework** to
> **Create → Validate → Recommend → Approve**, with evidence and provenance
> built into every step.

---

## PART 1 — CREATE (Authoring journey)

1. **Start a new study workspace** — click *New Study* → name it, pick the
   UX016/GNEM demo template. A `StudyContext` shell is created with the
   analysis population and primary endpoint left **to be confirmed**.
2. **Upload synthetic datasets** — one-click *Load Authoring Demo* loads
   demographics, treatment, visits, functional assessments, biomarker,
   adverse events + statistical outputs (all labelled synthetic).
3. **GraphGenie profiles data** — the Data Profiling agent reports row counts,
   schema, missing values, duplicates, units and data-quality notes per
   dataset (produces `DataProfile`).
4. **GraphGenie asks clarifications** (No-Assumption Principle) — e.g.
   *"The dataset contains a functional endpoint but the analysis population is
   not defined. Please confirm the analysis population."* and *"Which endpoint
   is the primary visualization target?"* Workflow pauses at **Needs Your Input**.
5. **User selects applicable SOPs** — KB surfaces candidate SOPs (SOP-001
   figure authoring, SOP-002 traceability, SOP-003 graphic selection,
   SOP-004 publication readiness). User explicitly selects; GraphGenie never
   silently chooses.
6. **User requests a longitudinal treatment-response figure** — e.g.
   *"Create a publication-ready figure showing longitudinal treatment response
   over time and summarize the evidence."*
7. **GraphGenie proposes the approach** — Analysis agent emits an
   `AnalysisPlan` (variables, cohorts, timepoints, method, viz type) and
   explains *why* before rendering.
8. **GraphGenie creates the deterministic figure** — Visualization agent emits
   a `FigureSpec` → deterministic Plotly render (no LLM in the numbers).
9. **GraphGenie creates evidence-backed caption/summary** — `NarrativeClaim`s
   each linked to source data + KB rule.
10. **GraphGenie independently validates** — Assurance agent (separate from
    authoring) checks data, statistics, claims, visuals, cross-content,
    standards. Findings severity-ranked.

## PART 2 — REVIEW (Assurance journey)

1. **Switch to *Review Existing Report*** — new review workspace.
2. **Load Review Demo** — uploads the manually-prepared report (with seeded
   errors) + source truth + statistical outputs.
3. **Select SOPs** — same KB selection step.
4. **GraphGenie finds the five seeded issues:**

   | ID | Severity | Category | Issue |
   |----|----------|----------|-------|
   | F-001 | Critical | Data Integrity | Report N=120 vs source analysis N=117 |
   | F-002 | High | Data Integrity | Cohort C responder rate 28.4% vs source 18.4% |
   | F-003 | Critical | Scientific | Unsupported causal claim ("biomarker *caused* improvement") |
   | F-004 | Medium | Statistical | "Mean ± SE" but SE not defined in outputs |
   | F-005 | High | Standards | "Ready for publication" while critical/high issues open |

5. **User drills into evidence** — each finding shows affected element,
   source evidence, applicable rule/SOP, recommendation, auto-fixable vs
   human decision.
6. **GraphGenie recommends corrections** — Remediation agent.
7. **User accepts safe corrections** — F-001, F-002, F-004, F-005 are
   auto-fixable; F-003 requires SME review (human decision).
8. **GraphGenie revalidates** — findings re-checked; status moves to
   **Needs Revision** until resolved.
9. **Human reviewer approves** — approval gate; only then does status become
   **Approved / Publication Ready**. Audit trail retained.

## Acceptance checklist (20 items)

See [`docs/acceptance_checklist.md`](acceptance_checklist.md) — every criterion
mapped to passing evidence (47 backend tests, clean frontend build, and the
`tests/demo_e2e.py` HTTP demo).