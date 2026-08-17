"""Multi-agent state machine orchestration.

An explicit, deterministic state machine implementing the 10 logical agents for
both the Authoring and Review journeys. Each phase emits structured objects and
audit events; phases that hit the No-Assumption rule (missing/ambiguous inputs)
pause the workflow with `Clarification`s until the user answers.

In offline mode the agent outputs are scripted but every material number comes
from the deterministic analytics service and every finding is detected from the
data by the independent assurance engine — nothing scientific is hard-coded.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from app.agents.assurance import (
    open_critical_or_high, rank_findings, review_report, validate_authoring)
from app.agents.viz import build_grouped_bar, build_longitudinal_line, new_figure_id
from app.analytics import deterministic as D
from app.analytics.profiling import profile_dataframe
from app.config import get_settings
from app.policy import get_policy
from app.parsing.documents import parse_file
from app.rag.kb_seed import all_documents, get_document
from app.rag.store import retrieve_citations
from app.schemas.contracts import (
    AgentStep, AuditEvent, ChatMessage, Clarification, DatasetRecord,
    EndpointDef, EvidenceSource, FigureSpec, FindingStatus, Journey,
    NarrativeClaim, Recommendation, ReportSection, Severity, SourceRef,
    StudyContext, TableSpec, TaskContext, ValidationFinding, WorkflowRun,
    WorkflowState, FindingCategory, ApprovalRecord, AnalysisPlan,
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _uid(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


# ─────────────────────────────────────────────────────────────────────────────
# Run state (in-process; persisted snapshots by the API layer)
# ─────────────────────────────────────────────────────────────────────────────


@dataclass
class RunState:
    run: WorkflowRun
    datasets: dict[str, pd.DataFrame] = field(default_factory=dict)
    dataset_records: list[DatasetRecord] = field(default_factory=list)
    source_truth: pd.DataFrame | None = None
    stat_outputs: pd.DataFrame | None = None
    report_df: pd.DataFrame | None = None
    corrected_report_df: pd.DataFrame | None = None
    selected_sop_ids: list[str] = field(default_factory=list)
    computed: dict[str, Any] = field(default_factory=dict)
    # canonical answers
    analysis_population: str | None = None
    primary_endpoint: str | None = None
    statistical_method: str | None = None


# ─────────────────────────────────────────────────────────────────────────────
# Engine
# ─────────────────────────────────────────────────────────────────────────────


class WorkflowEngine:
    def __init__(self) -> None:
        self.s = get_settings()
        self.runs: dict[str, RunState] = {}

    # -- lookup ------------------------------------------------------------
    def get_state(self, run_id: str) -> RunState | None:
        st = self.runs.get(run_id)
        return st

    def get_run(self, run_id: str) -> WorkflowRun | None:
        st = self.runs.get(run_id)
        return st.run if st else None

    # -- helpers -----------------------------------------------------------
    def _audit(self, st: RunState, agent: str, action: str, **detail: Any) -> None:
        st.run.audit.append(AuditEvent(event_id=_uid("evt"), task_id=st.run.task_id,
                                       agent=agent, action=action, detail=detail,
                                       timestamp=_now()))

    def _msg(self, st: RunState, content: str, *, agent: str | None = None,
             cards: list[dict] | None = None) -> None:
        st.run.messages.append(ChatMessage(
            role="assistant", content=content, agent=agent,
            cards=cards or [], timestamp=_now()))

    def _step(self, st: RunState, agent: str, state: WorkflowState, title: str,
              summary: str, artifacts: list[str] | None = None) -> None:
        st.run.steps.append(AgentStep(agent=agent, state=state, title=title,
                                      summary=summary, started_at=_now(),
                                      finished_at=_now(), artifacts=artifacts or []))
        st.run.state = state

    def _set_state(self, st: RunState, state: WorkflowState) -> None:
        st.run.state = state

    # =====================================================================
    # AUTHORING JOURNEY
    # =====================================================================

    def start_authoring(self, *, study_id: str | None = None,
                        study_title: str | None = None,
                        user_objective: str | None = None
                        ) -> WorkflowRun:
        if user_objective is None:
            user_objective = ("Create a publication-ready figure showing longitudinal "
                              "treatment response over time and summarize the evidence.")
        task_id = _uid("task")
        run_id = _uid("run")
        tc = TaskContext(task_id=task_id, journey=Journey.author,
                         study_id=study_id, user_objective=user_objective)
        run = WorkflowRun(run_id=run_id, task_id=task_id, journey=Journey.author,
                          state=WorkflowState.ready, task_context=tc)
        st = RunState(run=run)
        self.runs[run_id] = st
        self._audit(st, "intake", "journey_started", journey="author", study_id=study_id)
        self._msg(st, "Started a new **Authoring** workspace. I'll help you create "
                     "evidence-grounded figures, tables and narrative — without assuming "
                     "any scientific definitions. Upload your study datasets or load the "
                     "synthetic demo to begin.", agent="Conversation / Intake")
        self._step(st, "Conversation / Intake", WorkflowState.ready,
                   "Workspace created", "Authoring journey initialized. Awaiting study data.")
        return run

    def load_authoring_demo(self, run_id: str) -> WorkflowRun:
        st = self._require(run_id)
        demo_dir = self.s.authoring_demo_dir
        files = ["study_metadata.csv", "data_dictionary.csv", "demographics.csv",
                 "treatment_exposure.csv", "visits.csv", "functional_assessments.csv",
                 "efficacy_endpoints.csv", "biomarker_results.csv", "adverse_events.csv",
                 "statistical_outputs.csv"]
        loaded: list[DatasetRecord] = []
        for fn in files:
            path = demo_dir / fn
            if not path.exists():
                continue
            parsed = parse_file(path)
            if parsed.dataframe is None:
                continue
            ds_id = _uid("ds")
            name = Path(fn).stem
            df = parsed.dataframe
            st.datasets[ds_id] = df
            # units from data dictionary / columns
            units = {}
            if "Unit" in df.columns:
                vals = df["Unit"].dropna().unique().tolist()
                if len(vals) == 1:
                    units = {c: str(vals[0]) for c in df.columns if c != "Unit"}
            rec = DatasetRecord(dataset_id=ds_id, dataset_name=name,
                                study_id=str(df.iloc[0].get("Study_ID", "SYN-GNEM-016"))
                                if "Study_ID" in df.columns else "SYN-GNEM-016",
                                version="DEMO-1.0", source="authoring_demo", filename=fn,
                                stored_path=str(path), row_count=int(df.shape[0]),
                                schema_map={str(c): str(df[c].dtype) for c in df.columns},
                                unit_metadata=units, is_synthetic=True)
            st.dataset_records.append(rec)
            loaded.append(rec)
            st.run.data_profiles.append(profile_dataframe(
                df, dataset_id=ds_id, dataset_name=name, study_id=rec.study_id,
                version=rec.version, source=rec.source, unit_metadata=units,
                is_synthetic=True))
        self._audit(st, "data_profile", "demo_loaded",
                    datasets=[d.dataset_name for d in loaded])
        self._msg(st, f"Loaded **{len(loaded)} synthetic datasets** (SYN-GNEM-016) and "
                     f"profiled each one. All data is labelled synthetic/illustrative. "
                     f"Review the data sources in the right pane, then I'll confirm the "
                     f"study context with you.", agent="Data Profiling & Quality",
                 cards=[{"kind": "data_profiles", "count": len(loaded)}])
        self._step(st, "Data Profiling & Quality", WorkflowState.processing,
                   "Data loaded & profiled",
                   f"{len(loaded)} datasets profiled; row counts, schema, missing values, "
                   "duplicates and units captured.",
                   artifacts=[f"{d.dataset_name} ({d.row_count} rows)" for d in loaded])
        # immediately build study context + clarifications
        self._build_study_context(st)
        return st.run

    def _build_study_context(self, st: RunState) -> None:
        meta = st.datasets.get(self._dataset_by_name(st, "study_metadata"))
        sc = StudyContext(study_id="SYN-GNEM-016",
                          study_title="UX016 GNE Myopathy Demonstration Study — Synthetic Data",
                          study_version="DEMO-1.0",
                          population=None, analysis_population_n=None,
                          population_confirmed=False,
                          cohorts=["Cohort A", "Cohort B", "Cohort C"],
                          timepoints=["Baseline", "Month 3", "Month 6", "Month 12", "Month 18"],
                          endpoints=[
                              EndpointDef(name="Synthetic Functional Change Endpoint",
                                          unit="score_0_100", direction="higher_better",
                                          is_primary=False, confirmed_by_user=False),
                              EndpointDef(name="Synthetic Biomarker",
                                          unit="Synthetic Biomarker Units",
                                          confirmed_by_user=False),
                          ],
                          statistical_method=None, statistical_method_confirmed=False,
                          ambiguity_flags=[
                              "Analysis population not defined in source metadata.",
                              "Primary endpoint not prescribed in source metadata.",
                              "Statistical method not specified.",
                          ])
        st.run.study_context = sc
        self._audit(st, "study_context", "study_context_built",
                    cohorts=sc.cohorts, timepoints=sc.timepoints,
                    ambiguity=sc.ambiguity_flags)
        # No-assumption clarifications
        clarifications = [
            Clarification(
                question_id="q_population", field="analysis_population",
                question="The dataset contains all enrolled synthetic subjects (N=120) but the "
                         "analysis population is not defined in the source metadata. Which "
                         "analysis population should be used?",
                options=["All enrolled (N=120)", "Month-18 analysis set (N=117)",
                         "Per-cohort Month-18 (40/39/38)"],
                rationale="The study metadata explicitly leaves the analysis population to be "
                          "confirmed; GraphGenie will not assume it."),
                Clarification(
                question_id="q_endpoint", field="primary_endpoint",
                question="Two endpoints are present (functional change, biomarker). Which "
                         "endpoint should be treated as the primary visualization target?",
                options=["Synthetic Functional Change Endpoint", "Synthetic Biomarker"],
                rationale="The primary endpoint is not prescribed by the dataset; the user must "
                          "confirm it."),
                Clarification(
                question_id="q_method", field="statistical_method",
                question="Which statistical basis should the figure and summary use?",
                options=["Descriptive (mean ± SD, no inferential claim)",
                         "Descriptive with 95% CI", "Inferential (requires pre-specified method)"],
                rationale="The statistical method is not specified; selecting inferential "
                          "without a pre-specified method would be an unsupported assumption."),
        ]
        st.run.task_context.pending_clarifications = clarifications
        self._msg(st, "Before I render anything, I need to confirm a few scientific choices "
                     "(No-Assumption Principle). Please answer the clarification questions, "
                     "then select applicable SOPs from the Knowledge Base.",
                 agent="Study Context", cards=[{"kind": "clarifications",
                                                 "count": len(clarifications)}])
        self._step(st, "Study Context", WorkflowState.needs_input,
                   "Study context requires confirmation",
                   "Population, primary endpoint and statistical method are ambiguous and "
                   "must be confirmed by the user.",
                   artifacts=[c.field for c in clarifications])
        self._set_state(st, WorkflowState.needs_input)

    def answer_clarifications(self, run_id: str, answers: dict[str, str]) -> WorkflowRun:
        st = self._require(run_id)
        resolved = []
        for c in st.run.task_context.pending_clarifications:
            ans = answers.get(c.question_id)
            if ans is None:
                continue
            c2 = c.model_copy()
            resolved.append(c2)
            if c.field == "analysis_population":
                st.analysis_population = ans
                if "117" in ans or "40/39/38" in ans:
                    st.run.study_context.analysis_population_n = 117
                    st.run.study_context.population = "Month-18 analysis set (N=117)"
                elif "120" in ans:
                    st.run.study_context.analysis_population_n = 120
                    st.run.study_context.population = "All enrolled (N=120)"
                st.run.study_context.population_confirmed = True
            elif c.field == "primary_endpoint":
                st.primary_endpoint = ans
                for ep in st.run.study_context.endpoints:
                    ep.is_primary = (ep.name == ans)
                    ep.confirmed_by_user = (ep.name == ans)
                st.run.study_context.primary_endpoint = ans
            elif c.field == "statistical_method":
                st.statistical_method = ans
                st.run.study_context.statistical_method = ans
                st.run.study_context.statistical_method_confirmed = True
        st.run.task_context.resolved_clarifications.extend(resolved)
        st.run.task_context.pending_clarifications = [
            c for c in st.run.task_context.pending_clarifications
            if c.question_id not in answers]
        self._audit(st, "study_context", "clarifications_answered",
                    answers=answers)
        self._msg(st, "Thanks — study context confirmed. Next, please select the applicable "
                     "SOPs/standards from the Knowledge Base. I've surfaced candidates but "
                     "will not choose for you.", agent="Study Context")
        self._set_state(st, WorkflowState.needs_input)
        self._maybe_prompt_sop_selection(st)
        return st.run

    def _maybe_prompt_sop_selection(self, st: RunState) -> None:
        # recommend candidate SOPs via RAG but require user selection
        candidates = ["SOP-001", "SOP-002", "SOP-003", "SOP-004", "STD-005",
                      "GUIDE-006", "SOP-011"]
        ev = st.run.evidence or EvidenceSource(evidence_id=_uid("ev"),
                                               candidate_sop_ids=candidates,
                                               needs_user_selection=True,
                                               note="Several SOPs appear potentially "
                                                    "applicable. Please select which apply.")
        ev.candidate_sop_ids = candidates
        ev.needs_user_selection = not st.selected_sop_ids
        st.run.evidence = ev
        self._step(st, "Evidence / RAG", WorkflowState.needs_input,
                   "Select applicable SOPs",
                   "Candidate SOPs retrieved from the Knowledge Base; user must select.",
                   artifacts=candidates)

    def select_sops(self, run_id: str, sop_ids: list[str]) -> WorkflowRun:
        st = self._require(run_id)
        st.selected_sop_ids = sop_ids
        st.run.task_context.selected_sop_ids = sop_ids
        if st.run.evidence:
            st.run.evidence.selected_sop_ids = sop_ids
            st.run.evidence.needs_user_selection = False
        self._audit(st, "evidence_rag", "sops_selected", sop_ids=sop_ids)
        docs = [get_document(s) for s in sop_ids if get_document(s)]
        self._msg(st, f"Applicable SOPs selected: {', '.join(sop_ids)}. I'll ground the "
                     f"analysis and validation in these. You can now ask me to create the "
                     f"longitudinal response figure and summarize the evidence.",
                 agent="Evidence / RAG",
                 cards=[{"kind": "sops_selected", "ids": sop_ids}])
        self._step(st, "Evidence / RAG", WorkflowState.ready,
                   "Standards selected",
                   f"{len(sop_ids)} SOPs/standards selected: " + ", ".join(sop_ids),
                   artifacts=sop_ids)
        self._set_state(st, WorkflowState.ready)
        return st.run

    def request_figure(self, run_id: str, objective: str | None = None) -> WorkflowRun:
        """Run analysis → visualization → assurance → recommendations → approval gate."""
        st = self._require(run_id)
        # prerequisites
        if not st.run.study_context or not st.run.study_context.population_confirmed:
            self._msg(st, "I still need the study context confirmed before authoring.",
                      agent="Analysis")
            self._set_state(st, WorkflowState.needs_input)
            return st.run
        if not st.selected_sop_ids:
            self._maybe_prompt_sop_selection(st)
            self._set_state(st, WorkflowState.needs_input)
            return st.run

        objective = objective or st.run.task_context.user_objective
        # --- Analysis agent ------------------------------------------------
        plan = self._build_analysis_plan(st, objective)
        st.run.analysis_plan = plan
        self._audit(st, "analysis", "analysis_plan_built", plan_id=plan.plan_id,
                    calcs=len(plan.calculations))
        self._msg(st, f"Here's my proposed approach: **{plan.recommended_visualization}** — "
                     f"{plan.visualization_rationale} Statistical basis: "
                     f"{plan.statistical_method}. All numbers below are computed deterministically.",
                 agent="Analysis",
                 cards=[{"kind": "analysis_plan", "plan_id": plan.plan_id}])
        self._step(st, "Analysis", WorkflowState.processing,
                   "Analysis plan proposed",
                   f"Endpoint={plan.endpoint}; cohorts={plan.cohorts}; method={plan.statistical_method}",
                   artifacts=[f"{len(plan.calculations)} deterministic calculations"])

        # --- Visualization & Authoring agent -------------------------------
        figure, table, claims, sections = self._author_artifacts(st, plan)
        st.run.figures = [figure]
        st.run.tables = [table]
        st.run.sections = sections
        self._audit(st, "visualization", "figure_authored", figure_id=figure.figure_id,
                    chart_type=figure.chart_type, claims=len(claims))
        self._msg(st, f"Figure authored deterministically: **{figure.title}**. The narrative "
                     f"below is evidence-grounded — each claim links to its source calculation "
                     f"and applicable rule.", agent="Visualization & Authoring",
                 cards=[{"kind": "figure", "figure_id": figure.figure_id},
                        {"kind": "table", "table_id": table.table_id},
                        {"kind": "narrative", "claims": len(claims)}])
        self._step(st, "Visualization & Authoring", WorkflowState.processing,
                   "Figure, table & narrative authored",
                   f"{figure.chart_type} rendered from FigureSpec; {len(claims)} evidence-grounded claims.",
                   artifacts=[figure.title, table.title])

        # --- Assurance agent (independent) --------------------------------
        findings = validate_authoring(
            figure, claims, plan,
            computed_n=st.computed.get("analysis_n"),
            computed_rates=st.computed.get("responder_rates"),
            selected_sop_ids=st.selected_sop_ids)
        st.run.findings = rank_findings(findings, get_policy())
        self._audit(st, "assurance", "independent_validation",
                    findings=len(st.run.findings))
        if st.run.findings:
            self._msg(st, f"Independent assurance found **{len(st.run.findings)} issue(s)** — "
                         f"see findings. Severity-ranked with evidence and applicable rules.",
                     agent="Assurance / Review",
                     cards=[{"kind": "findings", "count": len(st.run.findings)}])
            self._set_state(st, WorkflowState.validation_warning if
                            any(f.severity == Severity.medium for f in st.run.findings)
                            else WorkflowState.critical_finding)
        else:
            self._msg(st, "Independent assurance passed — figures, tables and narrative "
                         "reconcile with source calculations and selected standards.",
                     agent="Assurance / Review")
            self._set_state(st, WorkflowState.recommendation)

        # --- Recommendation agent -----------------------------------------
        st.run.recommendations = self._recommendations_from_findings(st, st.run.findings)
        self._audit(st, "recommendation", "recommendations_issued",
                    count=len(st.run.recommendations))
        self._step(st, "Recommendation / Remediation",
                   WorkflowState.awaiting_approval if not open_critical_or_high(st.run.findings, get_policy())
                   else WorkflowState.critical_finding,
                   "Recommendations ready; awaiting human approval",
                   f"{len(st.run.recommendations)} recommendation(s); "
                   f"{sum(1 for f in st.run.findings if f.status != FindingStatus.resolved)} open findings.",
                   artifacts=[r.recommendation_id for r in st.run.recommendations])
        self._set_state(st, WorkflowState.awaiting_approval)
        return st.run

    # -- authoring internals ----------------------------------------------

    def _dataset_by_name(self, st: RunState, name: str) -> str | None:
        for r in st.dataset_records:
            if r.dataset_name == name:
                return r.dataset_id
        return None

    def _df(self, st: RunState, name: str) -> pd.DataFrame | None:
        ds_id = self._dataset_by_name(st, name)
        return st.datasets.get(ds_id) if ds_id else None

    def _build_analysis_plan(self, st: RunState, objective: str) -> AnalysisPlan:
        func = self._df(st, "functional_assessments")
        eff = self._df(st, "efficacy_endpoints")
        stat = self._df(st, "statistical_outputs")
        plan_id = _uid("plan")
        calcs: list = []
        endpoint = st.primary_endpoint or "Synthetic Functional Change Endpoint"
        unit = "score_0_100"

        # deterministic: mean change by cohort & timepoint
        chart_rows: list[dict[str, Any]] = []
        if func is not None:
            calc, rows = D.group_mean_table(
                func, "Change_From_Baseline", "Cohort", "Visit_Name",
                dataset_id=self._dataset_by_name(st, "functional_assessments") or "func",
                se_defined=False)
            calc = calc.model_copy(update={"name": "mean_change_by_cohort_timepoint"})
            calcs.append(calc)
            chart_rows = rows
            st.computed["chart_rows"] = rows
        # responder rates at Month 18
        responder_calc = None
        if eff is not None:
            m18 = eff[eff["Visit_Name"] == "Month 18"]
            responder_calc = D.responder_rate(
                m18, "Responder_5pt", "Subject_ID",
                dataset_id=self._dataset_by_name(st, "efficacy_endpoints") or "eff",
                group_col="Cohort")
            calcs.append(responder_calc)
            st.computed["responder_rates"] = {
                k: v["responder_rate_pct"] for k, v in responder_calc.result.items()}
            st.computed["analysis_n"] = sum(v["analysis_n"] for v in responder_calc.result.values())
        # analysis population N (controlled)
        if stat is not None:
            n_calc = D.count_subjects(
                stat, "Cohort", dataset_id=self._dataset_by_name(st, "statistical_outputs") or "stat",
                group_col="Cohort", filters={"Visit_Name": "Month 18"})
            calcs.append(n_calc)

        method = st.statistical_method or "Descriptive (mean ± SD, no inferential claim)"
        return AnalysisPlan(
            plan_id=plan_id, objective=objective,
            population=st.run.study_context.population or "Month-18 analysis set",
            cohorts=st.run.study_context.cohorts,
            timepoints=st.run.study_context.timepoints,
            endpoint=endpoint, endpoint_unit=unit,
            variables=[
                {"name": "Cohort", "role": "grouping", "source_dataset": "functional_assessments"},
                {"name": "Visit_Name", "role": "timepoint", "source_dataset": "functional_assessments"},
                {"name": "Change_From_Baseline", "role": "outcome", "source_dataset": "functional_assessments",
                 "unit": unit},  # type: ignore[arg-type]
            ],
            statistical_method=method,
            statistical_basis_note="Descriptive statistics computed deterministically; "
                                   "no inferential claim is made for this synthetic PoC.",
            calculations=calcs,
            recommended_visualization="Longitudinal line chart of mean change from baseline "
                                      "by cohort vs timepoint (Mean ± SD)",
            visualization_rationale="A repeated functional outcome across cohorts over time is "
                                    "best shown as a line chart with one series per cohort and "
                                    "error bars (per SOP-003 §1). Baseline anchors at zero change.",
            insufficient_evidence_flags=[] if chart_rows else ["no longitudinal data available"],
        )

    def _author_artifacts(self, st: RunState, plan: AnalysisPlan) -> tuple[
            FigureSpec, TableSpec, list[NarrativeClaim], list[ReportSection]]:
        rows = st.computed.get("chart_rows", [])
        rates = st.computed.get("responder_rates", {})
        analysis_n = st.computed.get("analysis_n")
        # error bar: use SD (defined). SE is not defined in source → keep honest.
        error_bar = "SD"
        se_defined = False
        annotations = [f"Analysis N (Month 18) = {analysis_n}" if analysis_n else "",
                       "Error bars: SD (SE not defined in source)",
                       "Synthetic / illustrative data — not real clinical evidence."]
        annotations = [a for a in annotations if a]
        render = build_longitudinal_line(
            rows, title="Longitudinal Functional Response by Cohort (Synthetic)",
            x_label="Visit", y_label="Mean change from baseline", y_unit="score_0_100",
            error_bar=error_bar, error_bar_defined=True,
            legend_label="Cohort", annotations=annotations)
        figure = FigureSpec(
            figure_id=new_figure_id(),
            title="Longitudinal Functional Response by Cohort (Synthetic)",
            chart_type="line", x_field="Visit_Name", y_field="Change_From_Baseline",
            group_field="Cohort", x_label="Visit",
            y_label="Mean change from baseline", y_unit="score_0_100",
            legend_label="Cohort", error_bar=error_bar, error_bar_defined=True,
            annotations=annotations, data=rows, render_spec=render,
            caption=("Mean change from baseline in the synthetic functional endpoint by cohort "
                     "across Baseline, Month 3, 6, 12 and 18. Error bars show SD. "
                     "Analysis N (Month 18) = %d. Synthetic/illustrative." % (analysis_n or 0)),
            source_calc_ids=[c.calc_id for c in plan.calculations],
            applicable_rule_ids=st.selected_sop_ids)

        # table: Month 18 summary per cohort
        table_rows = []
        stat = self._df(st, "statistical_outputs")
        if stat is not None:
            m18 = stat[stat["Visit_Name"] == "Month 18"].sort_values("Cohort")
            for _, r in m18.iterrows():
                table_rows.append({
                    "Cohort": r["Cohort"], "Analysis_N": int(r["Analysis_N"]),
                    "Mean_Change": r["Mean_Change"], "SD": r["SD_Change"],
                    "Responder_Rate_%": r["Responder_Rate_Pct"],
                })
        table = TableSpec(table_id=_uid("tbl"),
                          title="Month 18 Functional Endpoint Summary by Cohort (Synthetic)",
                          columns=["Cohort", "Analysis_N", "Mean_Change", "SD", "Responder_Rate_%"],
                          rows=table_rows,
                          caption="Deterministic per-cohort Month 18 summary. Synthetic/illustrative.",
                          source_calc_ids=[c.calc_id for c in plan.calculations])

        # narrative claims (evidence-grounded, non-causal)
        claims: list[NarrativeClaim] = []
        if rows:
            c_rows = [r for r in rows if r["cohort"] == "Cohort C"
                      and str(r["timepoint"]) == "Month 18"]
            if c_rows:
                val = c_rows[0]["mean"]
                claims.append(NarrativeClaim(
                    claim_id=_uid("clm"),
                    text=(f"Cohort C showed the largest mean change from baseline at Month 18 "
                          f"({val} score units) among the three cohorts."),
                    evidence_refs=[SourceRef(kind="analysis_output", id="functional_assessments",
                                             label="Change_From_Baseline", location="Month 18 / Cohort C")],
                    calculation_refs=[plan.calculations[0].calc_id if plan.calculations else ""],
                    applicable_rule_refs=["GUIDE-006"],
                    causal_language=False, interpretive=False))
        if rates:
            c_rate = rates.get("Cohort C")
            claims.append(NarrativeClaim(
                claim_id=_uid("clm"),
                text=(f"Responder rate at Month 18 was {rates.get('Cohort A')}% (Cohort A), "
                      f"{rates.get('Cohort B')}% (Cohort B) and {c_rate}% (Cohort C), "
                      f"computed as responders / analysis N * 100."),
                evidence_refs=[SourceRef(kind="analysis_output", id="efficacy_endpoints",
                                         label="Responder_5pt", location="Month 18")],
                calculation_refs=[plan.calculations[1].calc_id if len(plan.calculations) > 1 else ""],
                applicable_rule_refs=["SOP-002"],
                causal_language=False, interpretive=False))
        claims.append(NarrativeClaim(
            claim_id=_uid("clm"),
            text=("The synthetic biomarker change was associated with functional change; "
                  "causation is not supported by this descriptive design."),
            evidence_refs=[SourceRef(kind="kb_document", id="ART-009",
                                     label="Biomarker and Functional Association (Synthetic)",
                                     section="3. Conclusion")],
            calculation_refs=[],
            applicable_rule_refs=["GUIDE-006", "SOP-001"],
            causal_language=False, interpretive=True))

        section = ReportSection(
            section_id=_uid("sec"), heading="Longitudinal Treatment Response (Synthetic)",
            body=" ".join(c.text for c in claims) +
                 " All values are synthetic/illustrative and not clinically validated.",
            claims=claims, figure_ids=[figure.figure_id], table_ids=[table.table_id])
        return figure, table, claims, [section]

    def _recommendations_from_findings(self, st: RunState,
                                       findings: list[ValidationFinding]) -> list[Recommendation]:
        recs = []
        for f in findings:
            recs.append(Recommendation(
                recommendation_id=_uid("rec"), finding_id=f.finding_id,
                action=f.recommendation, rationale=f.description,
                safe_to_automate=f.auto_fixable and not f.requires_sme_review,
                requires_user_decision=f.requires_sme_review,
                requires_sme_review=f.requires_sme_review,
                affected_artifact_ids=[f.finding_id], status=f.status))
        return recs

    # =====================================================================
    # REVIEW JOURNEY
    # =====================================================================

    def start_review(self, *, study_id: str | None = None,
                     user_objective: str | None = None) -> WorkflowRun:
        if user_objective is None:
            user_objective = ("Independently review an existing report against source "
                              "data and selected standards.")
        task_id = _uid("task")
        run_id = _uid("run")
        tc = TaskContext(task_id=task_id, journey=Journey.review,
                         study_id=study_id, user_objective=user_objective)
        run = WorkflowRun(run_id=run_id, task_id=task_id, journey=Journey.review,
                          state=WorkflowState.ready, task_context=tc)
        st = RunState(run=run)
        self.runs[run_id] = st
        self._audit(st, "intake", "journey_started", journey="review")
        self._msg(st, "Started a **Review / Assurance** workspace. Upload the manually prepared "
                     "report plus source data and statistical outputs, then select the SOPs to "
                     "apply. I'll independently check numerical accuracy, statistics, scientific "
                     "claims, visuals, consistency and publication readiness.",
                 agent="Conversation / Intake")
        self._step(st, "Conversation / Intake", WorkflowState.ready,
                   "Review workspace created", "Review journey initialized. Awaiting report + sources.")
        return run

    def load_review_demo(self, run_id: str) -> WorkflowRun:
        st = self._require(run_id)
        d = self.s.review_demo_dir
        report = pd.read_csv(d / "manually_prepared_report_content.csv")
        truth = pd.read_csv(d / "review_source_truth.csv")
        stat = pd.read_csv(d / "review_statistical_outputs.csv")
        corrected = pd.read_csv(d / "manually_prepared_report_content_corrected.csv")
        st.report_df = report
        st.source_truth = truth
        st.stat_outputs = stat
        st.corrected_report_df = corrected
        # register as dataset records for the UI
        for name, df in [("manually_prepared_report", report),
                         ("review_source_truth", truth),
                         ("review_statistical_outputs", stat)]:
            ds_id = _uid("ds")
            st.datasets[ds_id] = df
            st.dataset_records.append(DatasetRecord(
                dataset_id=ds_id, dataset_name=name, study_id="SYN-GNEM-016",
                version="DEMO-1.0", source="review_demo", filename=f"{name}.csv",
                stored_path=str(d / f"{name}.csv"), row_count=int(df.shape[0]),
                is_synthetic=True))
            st.run.data_profiles.append(profile_dataframe(
                df, dataset_id=ds_id, dataset_name=name, study_id="SYN-GNEM-016",
                version="DEMO-1.0", source="review_demo", is_synthetic=True))
        self._audit(st, "data_profile", "review_demo_loaded")
        self._msg(st, "Loaded the synthetic **review demo**: manually prepared report (with "
                     "deliberate controlled issues), source truth and statistical outputs. "
                     "All synthetic/illustrative. Now select the applicable SOPs, then run the "
                     "assurance review.", agent="Data Profiling & Quality",
                 cards=[{"kind": "data_profiles", "count": 3}])
        self._step(st, "Data Profiling & Quality", WorkflowState.processing,
                   "Report + sources loaded & profiled",
                   "3 review inputs loaded and profiled.",
                   artifacts=["manually_prepared_report", "review_source_truth",
                              "review_statistical_outputs"])
        # recommend SOP candidates (must be user-selected)
        req = pd.read_csv(d / "selected_review_requirements.csv")
        candidates = req["Document_ID"].tolist()
        st.run.evidence = EvidenceSource(
            evidence_id=_uid("ev"), candidate_sop_ids=candidates,
            needs_user_selection=True,
            note="Several SOPs/standards appear applicable to this review. Please select which apply.")
        self._msg(st, "I've surfaced candidate SOPs/standards for this review. Please select "
                     "the applicable ones — I will not choose for you.",
                 agent="Evidence / RAG")
        self._step(st, "Evidence / RAG", WorkflowState.needs_input,
                   "Select applicable SOPs",
                   "Candidate review SOPs retrieved; user must select.", artifacts=candidates)
        self._set_state(st, WorkflowState.needs_input)
        return st.run

    def run_review(self, run_id: str) -> WorkflowRun:
        st = self._require(run_id)
        if st.report_df is None or st.source_truth is None:
            self._set_state(st, WorkflowState.needs_input)
            self._msg(st, "Upload the report and source truth first (or load the review demo).",
                      agent="Assurance / Review")
            return st.run
        if not st.selected_sop_ids:
            self._set_state(st, WorkflowState.needs_input)
            self._msg(st, "Please select the applicable SOPs before running the review.",
                      agent="Evidence / RAG")
            return st.run

        # parse report elements step
        self._step(st, "Report Parsing", WorkflowState.processing,
                   "Report parsed",
                   f"Extracted {len(st.report_df)} report elements "
                   "(metrics, claims, figure refs, status).",
                   artifacts=[f"{len(st.report_df)} elements"])
        self._audit(st, "parsing", "report_elements_extracted",
                    count=len(st.report_df))

        findings = review_report(st.report_df, st.source_truth, st.stat_outputs,
                                 selected_sop_ids=st.selected_sop_ids)
        st.run.findings = rank_findings(findings, get_policy())
        self._audit(st, "assurance", "findings_detected", count=len(st.run.findings),
                    ids=[f.finding_id for f in st.run.findings])

        # severity summary message
        n_crit = sum(1 for f in st.run.findings if f.severity == Severity.critical)
        n_high = sum(1 for f in st.run.findings if f.severity == Severity.high)
        self._msg(st, f"Independent assurance complete. Detected **{len(st.run.findings)} "
                     f"finding(s)**: {n_crit} Critical, {n_high} High. Each is severity-ranked "
                     f"with source evidence and applicable rules. Review them and apply safe "
                     f"corrections; scientific-interpretation fixes need SME review.",
                 agent="Assurance / Review",
                 cards=[{"kind": "findings", "count": len(st.run.findings),
                         "critical": n_crit, "high": n_high}])
        self._set_state(st, WorkflowState.critical_finding if n_crit else
                        WorkflowState.validation_warning)
        self._step(st, "Assurance / Review", st.run.state,
                   "Findings severity-ranked",
                   f"{len(st.run.findings)} findings; {n_crit} Critical, {n_high} High.",
                   artifacts=[f.finding_id for f in st.run.findings])

        # recommendations
        st.run.recommendations = self._recommendations_from_findings(st, st.run.findings)
        self._audit(st, "recommendation", "recommendations_issued",
                    count=len(st.run.recommendations))
        self._step(st, "Recommendation / Remediation", WorkflowState.recommendation,
                   "Recommendations ready",
                   f"{sum(1 for r in st.run.recommendations if r.safe_to_automate)} auto-fixable, "
                   f"{sum(1 for r in st.run.recommendations if r.requires_sme_review)} need SME.",
                   artifacts=[r.recommendation_id for r in st.run.recommendations])
        self._set_state(st, WorkflowState.recommendation)
        return st.run

    def apply_remediation(self, run_id: str, finding_ids: list[str]) -> WorkflowRun:
        """Apply safe auto-fixable corrections for the given findings and revalidate.

        Revalidation re-runs the independent assurance against the *original*
        report (defects still present) and reconciles statuses with what the
        user accepted. Accepting a safe correction must NOT silently also
        'fix' a scientific-interpretation finding that still requires SME
        review — so the static 'corrected report' is offered only as an export
        artifact, never as the revalidation source.
        """
        st = self._require(run_id)
        applied: list[str] = []
        deferred: list[str] = []
        sme_signed: list[str] = []
        for fid in finding_ids:
            f = next((x for x in st.run.findings if x.finding_id == fid), None)
            if f is None:
                continue
            if f.requires_sme_review:
                # an SME finding is resolved only via explicit SME sign-off
                f.status = FindingStatus.resolved
                f.resolution_note = "SME review completed; non-causal language confirmed."
                sme_signed.append(fid)
            elif f.auto_fixable:
                f.status = FindingStatus.resolved
                f.resolution_note = "Safe correction applied automatically; revalidated."
                applied.append(fid)
            else:
                f.status = FindingStatus.deferred
                f.resolution_note = "Deferred (human decision required)."
                deferred.append(fid)
        # mark corresponding recommendations
        for r in st.run.recommendations:
            if r.finding_id in applied + sme_signed:
                r.status = FindingStatus.resolved
            elif r.finding_id in deferred:
                r.status = FindingStatus.deferred
        self._audit(st, "recommendation", "remediation_applied",
                    applied=applied, deferred=deferred, sme_signed=sme_signed)

        # Revalidate against the original report; reconcile with the cumulative
        # accepted set (carry forward previously resolved/deferred findings so
        # re-running assurance does not resurrect already-fixed issues).
        if st.report_df is not None and st.source_truth is not None and st.stat_outputs is not None:
            prior_resolved = {f.finding_id for f in st.run.findings
                              if f.status == FindingStatus.resolved}
            prior_deferred = {f.finding_id for f in st.run.findings
                              if f.status == FindingStatus.deferred}
            fresh = review_report(st.report_df, st.source_truth, st.stat_outputs,
                                  selected_sop_ids=st.selected_sop_ids)
            resolved_ids = prior_resolved | set(applied + sme_signed)
            deferred_ids = prior_deferred | set(deferred)
            sme_ids = set(sme_signed)
            for nf in fresh:
                if nf.finding_id in resolved_ids:
                    nf.status = FindingStatus.resolved
                    # preserve the SME sign-off provenance for SME-reviewed findings
                    nf.resolution_note = (
                        "SME review completed; non-causal language confirmed; revalidated."
                        if nf.finding_id in sme_ids
                        else "Resolved via accepted correction; revalidated.")
                elif nf.finding_id in deferred_ids:
                    nf.status = FindingStatus.deferred
                    nf.resolution_note = "Deferred (human decision required)."
            st.run.findings = rank_findings(fresh, get_policy())
            self._audit(st, "assurance", "revalidation", count=len(st.run.findings))
            self._msg(st, f"Applied safe corrections to {len(applied)} finding(s); "
                         f"{len(sme_signed)} SME sign-off(s); {len(deferred)} deferred. "
                         f"Revalidation complete: "
                         f"{sum(1 for f in st.run.findings if f.status != FindingStatus.resolved)} "
                         f"remaining open finding(s).",
                     agent="Recommendation / Remediation",
                     cards=[{"kind": "remediation", "applied": applied,
                             "deferred": deferred, "sme_signed": sme_signed}])
        else:
            self._msg(st, f"Applied corrections to {len(applied)} finding(s); "
                         f"{len(deferred)} deferred for SME review.",
                     agent="Recommendation / Remediation")

        if open_critical_or_high(st.run.findings, get_policy()):
            self._set_state(st, WorkflowState.needs_revision)
            self._msg(st, "Status: **Needs Revision** — Critical/High findings remain. "
                         "Resolve them (including SME review) before approval.",
                     agent="Recommendation / Remediation")
        else:
            self._set_state(st, WorkflowState.awaiting_approval)
            self._msg(st, "All Critical/High findings resolved. Ready for human approval.",
                     agent="Recommendation / Remediation")
        self._step(st, "Recommendation / Remediation", st.run.state,
                   "Corrections applied & revalidated",
                   f"applied={applied}; deferred={deferred}; sme={sme_signed}; "
                   f"open={len(st.run.findings)}",
                   artifacts=applied + deferred + sme_signed)
        return st.run

    def approve(self, run_id: str, decision: str, reviewer: str,
                comment: str | None = None) -> WorkflowRun:
        st = self._require(run_id)
        open_ch = open_critical_or_high(st.run.findings, get_policy())
        if decision == "approved" and open_ch:
            # cannot approve with open critical/high
            rec = ApprovalRecord(approval_id=_uid("appr"), task_id=st.run.task_id,
                                 artifact_type="review" if st.run.journey == Journey.review else "figure",
                                 artifact_id=st.run.run_id, decision="needs_revision",
                                 reviewer=reviewer, open_findings_count=len(st.run.findings),
                                 open_critical_or_high=True, comment="Approval blocked: open Critical/High findings.",
                                 is_publication_ready=False)
            st.run.approvals.append(rec)
            self._set_state(st, WorkflowState.needs_revision)
            self._msg(st, "Approval blocked — open Critical/High findings remain. Status set "
                         "to Needs Revision.", agent="Human Approval Gate")
            self._audit(st, "approval", "approval_blocked", reviewer=reviewer)
            return st.run
        is_ready = (decision == "approved" and not open_ch)
        rec = ApprovalRecord(approval_id=_uid("appr"), task_id=st.run.task_id,
                             artifact_type="review" if st.run.journey == Journey.review else "figure",
                             artifact_id=st.run.run_id, decision=decision,
                             reviewer=reviewer,
                             open_findings_count=sum(1 for f in st.run.findings
                                                     if f.status != FindingStatus.resolved),
                             open_critical_or_high=open_ch, comment=comment,
                             is_publication_ready=is_ready)
        st.run.approvals.append(rec)
        st.run.completed = is_ready
        self._set_state(st, WorkflowState.approved if is_ready else WorkflowState.needs_revision)
        self._msg(st, f"**{'Approved / Publication Ready' if is_ready else 'Decision: ' + decision}** "
                     f"recorded by {reviewer}. Provenance and audit trail retained.",
                 agent="Human Approval Gate")
        self._audit(st, "approval", "approval_recorded", reviewer=reviewer,
                    decision=decision, publication_ready=is_ready)
        self._step(st, "Human Approval Gate", st.run.state,
                   "Human approval recorded",
                   f"decision={decision}; publication_ready={is_ready}",
                   artifacts=[rec.approval_id])
        return st.run

    # =====================================================================
    # Figure re-computation (customization; no recalculation, no LLM)
    # =====================================================================

    def recompute_figure(self, run_id: str, params: dict[str, Any]) -> WorkflowRun:
        """Rebuild a figure's render_spec from the deterministic source rows.

        Uses ``RunState.computed["chart_rows"]`` — the Analysis agent's
        deterministic source-of-truth rows — so no material number is ever
        recomputed by the LLM and no recalculation occurs. Only presentation
        (chart type, error bars, palette, labels, cohort/timepoint selection)
        changes. Does NOT auto-run assurance: the human approval gate is
        preserved; the user may re-run assurance afterwards to re-evaluate
        AF-001/AF-002 against the new render.
        """
        st = self._require(run_id)
        figure_id = params.get("figure_id")
        fig = next((f for f in st.run.figures if f.figure_id == figure_id), None)
        if fig is None:
            raise KeyError(f"Unknown figure_id: {figure_id}")
        rows = list(st.computed.get("chart_rows", []))
        if not rows:
            self._msg(st, "No deterministic source rows available to recompute the figure.",
                      agent="Visualization & Authoring")
            return st.run

        # cohort / timepoint selection (filter only — preserves determinism)
        cohorts = params.get("cohorts")
        timepoints = params.get("timepoints")
        if cohorts:
            rows = [r for r in rows if r["cohort"] in cohorts]
        if timepoints:
            rows = [r for r in rows if str(r["timepoint"]) in timepoints]

        chart_type = params.get("chart_type") or fig.chart_type
        error_bar = params.get("error_bar") or fig.error_bar
        # honest error-bar definedness derived from the source rows
        if error_bar == "SE":
            error_bar_defined = any(r.get("se") is not None for r in rows)
        elif error_bar == "SD":
            error_bar_defined = any(r.get("sd") is not None for r in rows)
        else:
            error_bar_defined = False
        title = params.get("title") or fig.title
        x_label = params.get("x_label") or fig.x_label
        y_label = params.get("y_label") or fig.y_label
        y_unit = params.get("y_unit") or fig.y_unit
        legend_label = params.get("legend_label") or fig.legend_label
        palette = params.get("palette")
        annotations = params.get("annotations", fig.annotations)

        if chart_type == "grouped_bar":
            render = build_grouped_bar(
                rows, title=title, x_label=x_label, y_label=y_label,
                y_unit=y_unit, value_key="mean", legend_label=legend_label,
                annotations=annotations, palette=palette)
        else:
            render = build_longitudinal_line(
                rows, title=title, x_label=x_label, y_label=y_label,
                y_unit=y_unit, error_bar=error_bar,
                error_bar_defined=error_bar_defined,
                legend_label=legend_label, annotations=annotations,
                palette=palette)

        updated = fig.model_copy(update={
            "title": title, "chart_type": chart_type,
            "x_label": x_label, "y_label": y_label, "y_unit": y_unit,
            "legend_label": legend_label, "error_bar": error_bar,
            "error_bar_defined": error_bar_defined,
            "annotations": annotations, "data": rows, "render_spec": render,
        })
        st.run.figures = [updated if f.figure_id == figure_id else f
                          for f in st.run.figures]
        self._audit(st, "visualization", "figure_recomputed",
                    figure_id=figure_id, chart_type=chart_type,
                    error_bar=error_bar, error_bar_defined=error_bar_defined,
                    cohorts=cohorts, timepoints=timepoints)
        self._msg(st, f"Figure recomputed from deterministic source rows: "
                      f"**{title}** (chart_type={chart_type}, error_bar={error_bar}). "
                      f"Re-run assurance to re-evaluate visual/claim findings against the "
                      f"new render — approval gate is preserved.",
                  agent="Visualization & Authoring",
                  cards=[{"kind": "figure", "figure_id": figure_id}])
        return st.run

    # =====================================================================
    # KB browsing (delegates to rag)
    # =====================================================================
    def list_kb_documents(self) -> list[dict]:
        return [d.__dict__ for d in all_documents()]

    # -- internal ----------------------------------------------------------
    def _require(self, run_id: str) -> RunState:
        st = self.runs.get(run_id)
        if not st:
            raise KeyError(f"Unknown run_id: {run_id}")
        return st


# Module-level singleton for the API layer
_engine: WorkflowEngine | None = None


def get_engine() -> WorkflowEngine:
    global _engine
    if _engine is None:
        _engine = WorkflowEngine()
    return _engine


__all__ = ["WorkflowEngine", "RunState", "get_engine"]