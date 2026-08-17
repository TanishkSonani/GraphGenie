"""Structured contracts for GraphGenie.

These Pydantic models are the single source of truth for inter-agent and
client/server communication. A TypeScript mirror is generated for the frontend
(see frontend/src/types/contracts.ts).

Everything that carries a material number or scientific claim also carries
provenance fields so it can be traced: report element → source data/analysis →
KB rule → recommendation → user approval.
"""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ─────────────────────────────────────────────────────────────────────────────
# Enums
# ─────────────────────────────────────────────────────────────────────────────


class Journey(str, Enum):
    author = "author"
    review = "review"


class Severity(str, Enum):
    critical = "Critical"
    high = "High"
    medium = "Medium"
    low = "Low"
    info = "Info"


class FindingCategory(str, Enum):
    data_integrity = "Data Integrity"
    statistical = "Statistical"
    scientific = "Scientific"
    visual = "Visual"
    cross_content = "Cross-Content"
    standards = "Standards"


class FindingStatus(str, Enum):
    open = "Open"
    accepted = "Accepted"          # user accepted a remediation
    resolved = "Resolved"          # revalidated and cleared
    rejected = "Rejected"          # user rejected the recommendation
    deferred = "Deferred"


class WorkflowState(str, Enum):
    ready = "Ready"
    processing = "Processing"
    needs_input = "Needs Your Input"
    validation_warning = "Validation Warning"
    critical_finding = "Critical Finding"
    recommendation = "Recommendation"
    awaiting_approval = "Awaiting Approval"
    approved = "Approved"
    needs_revision = "Needs Revision"


# ─────────────────────────────────────────────────────────────────────────────
# Provenance primitives
# ─────────────────────────────────────────────────────────────────────────────


class SourceRef(BaseModel):
    """A traceable pointer to evidence."""
    kind: Literal["dataset", "analysis_output", "kb_document", "report_element",
                  "calculation", "user_input"] = "dataset"
    id: str                                   # dataset_id / doc_id / element_id / calc_id
    label: str                                # human readable
    location: str | None = None               # row/section/page/cell as applicable
    snippet: str | None = None                # short excerpt
    metadata: dict[str, Any] = Field(default_factory=dict)


class Calculation(BaseModel):
    """A deterministic calculation with full provenance."""
    calc_id: str
    name: str
    formula: str
    inputs: dict[str, Any]                    # raw inputs (values / column refs)
    result: Any
    dataset_id: str | None = None
    filter_conditions: dict[str, Any] = Field(default_factory=dict)
    timestamp: str = Field(default_factory=_now_iso)
    notes: str | None = None


class Citation(BaseModel):
    """Citation for a retrieved KB excerpt."""
    document_id: str
    title: str
    document_type: str
    version: str | None = None
    section: str | None = None
    page: str | None = None
    excerpt: str
    why_retrieved: str                         # explanation of relevance
    score: float = 0.0


# ─────────────────────────────────────────────────────────────────────────────
# TaskContext (Intake)
# ─────────────────────────────────────────────────────────────────────────────


class Clarification(BaseModel):
    """A focused question that pauses the workflow (No-Assumption Principle)."""
    question_id: str
    question: str
    field: str                                 # which TaskContext/StudyContext field
    options: list[str] = Field(default_factory=list)
    allow_multi: bool = False
    required: bool = True
    rationale: str | None = None               # why we are asking


class TaskContext(BaseModel):
    task_id: str
    journey: Journey
    study_id: str | None = None
    user_objective: str
    audience: str | None = None
    output_type: str | None = None             # figure / table / report / slide
    publication_target: str | None = None
    selected_sop_ids: list[str] = Field(default_factory=list)
    pending_clarifications: list[Clarification] = Field(default_factory=list)
    resolved_clarifications: list[Clarification] = Field(default_factory=list)
    created_at: str = Field(default_factory=_now_iso)


# ─────────────────────────────────────────────────────────────────────────────
# StudyContext
# ─────────────────────────────────────────────────────────────────────────────


class EndpointDef(BaseModel):
    name: str
    unit: str | None = None
    direction: str | None = None               # higher_better / lower_better / none
    is_primary: bool = False
    definition: str | None = None
    confirmed_by_user: bool = False


class StudyContext(BaseModel):
    study_id: str | None = None
    study_title: str | None = None
    study_version: str | None = None
    population: str | None = None
    analysis_population_n: int | None = None
    population_confirmed: bool = False
    cohorts: list[str] = Field(default_factory=list)
    timepoints: list[str] = Field(default_factory=list)
    endpoints: list[EndpointDef] = Field(default_factory=list)
    primary_endpoint: str | None = None
    statistical_method: str | None = None
    statistical_method_confirmed: bool = False
    notes: str | None = None
    ambiguity_flags: list[str] = Field(default_factory=list)


# ─────────────────────────────────────────────────────────────────────────────
# DataProfile
# ─────────────────────────────────────────────────────────────────────────────


class ColumnProfile(BaseModel):
    name: str
    dtype: str
    non_null: int
    null_count: int
    null_pct: float
    unique_count: int
    unit: str | None = None
    is_candidate_key: bool = False
    sample_values: list[Any] = Field(default_factory=list)


class DataQualityIssue(BaseModel):
    severity: Severity = Severity.low
    code: str
    message: str
    column: str | None = None


class DataProfile(BaseModel):
    dataset_id: str
    dataset_name: str
    study_id: str | None = None
    version: str | None = None
    source: str | None = None
    timestamp: str = Field(default_factory=_now_iso)
    row_count: int
    column_count: int
    columns: list[ColumnProfile] = Field(default_factory=list)
    duplicate_row_count: int = 0
    missing_values_total: int = 0
    units: dict[str, str] = Field(default_factory=dict)
    categorical_labels: dict[str, list[str]] = Field(default_factory=dict)
    issues: list[DataQualityIssue] = Field(default_factory=list)
    is_synthetic: bool = True


class DatasetRecord(BaseModel):
    dataset_id: str
    dataset_name: str
    study_id: str | None = None
    version: str | None = None
    source: str
    filename: str
    stored_path: str
    row_count: int
    schema_map: dict[str, str] = Field(default_factory=dict)
    unit_metadata: dict[str, str] = Field(default_factory=dict)
    data_dictionary: dict[str, str] = Field(default_factory=dict)
    uploaded_at: str = Field(default_factory=_now_iso)
    is_synthetic: bool = True


# ─────────────────────────────────────────────────────────────────────────────
# Evidence / RAG
# ─────────────────────────────────────────────────────────────────────────────


class KBDocumentMeta(BaseModel):
    document_id: str
    title: str
    document_type: str
    version: str
    effective_date: str
    status: str
    scope: str
    tags: list[str] = Field(default_factory=list)
    sections: list[str] = Field(default_factory=list)
    abstract: str | None = None


class EvidenceSource(BaseModel):
    evidence_id: str
    citations: list[Citation] = Field(default_factory=list)
    selected_sop_ids: list[str] = Field(default_factory=list)
    candidate_sop_ids: list[str] = Field(default_factory=list)
    needs_user_selection: bool = False
    note: str | None = None


# ─────────────────────────────────────────────────────────────────────────────
# AnalysisPlan
# ─────────────────────────────────────────────────────────────────────────────


class AnalysisVariable(BaseModel):
    name: str
    role: Literal["grouping", "timepoint", "outcome", "subject", "covariate"]
    source_dataset: str | None = None
    unit: str | None = None


class AnalysisPlan(BaseModel):
    plan_id: str
    objective: str
    population: str
    cohorts: list[str] = Field(default_factory=list)
    timepoints: list[str] = Field(default_factory=list)
    endpoint: str
    endpoint_unit: str | None = None
    variables: list[AnalysisVariable] = Field(default_factory=list)
    statistical_method: str
    statistical_basis_note: str
    calculations: list[Calculation] = Field(default_factory=list)
    recommended_visualization: str
    visualization_rationale: str
    insufficient_evidence_flags: list[str] = Field(default_factory=list)


# ─────────────────────────────────────────────────────────────────────────────
# FigureSpec & Narrative
# ─────────────────────────────────────────────────────────────────────────────


class FigureSpec(BaseModel):
    figure_id: str
    title: str
    chart_type: str                            # line / bar / scatter / box / etc.
    x_field: str | None = None
    y_field: str | None = None
    group_field: str | None = None
    x_label: str | None = None
    y_label: str | None = None
    y_unit: str | None = None
    legend_label: str | None = None
    error_bar: str | None = None               # SD / SE / CI95 / None
    error_bar_defined: bool = True             # False if the statistic is undefined in source
    annotations: list[str] = Field(default_factory=list)
    data: list[dict[str, Any]] = Field(default_factory=list)   # deterministic series
    render_spec: dict[str, Any] = Field(default_factory=dict)  # Plotly figure JSON
    caption: str | None = None
    source_calc_ids: list[str] = Field(default_factory=list)
    applicable_rule_ids: list[str] = Field(default_factory=list)


class TableSpec(BaseModel):
    table_id: str
    title: str
    columns: list[str] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list)
    caption: str | None = None
    source_calc_ids: list[str] = Field(default_factory=list)


class NarrativeClaim(BaseModel):
    claim_id: str
    text: str
    evidence_refs: list[SourceRef] = Field(default_factory=list)
    calculation_refs: list[str] = Field(default_factory=list)   # calc_ids
    applicable_rule_refs: list[str] = Field(default_factory=list)
    causal_language: bool = False
    interpretive: bool = False                 # needs SME review if true


class ReportSection(BaseModel):
    section_id: str
    heading: str
    body: str
    claims: list[NarrativeClaim] = Field(default_factory=list)
    figure_ids: list[str] = Field(default_factory=list)
    table_ids: list[str] = Field(default_factory=list)


# ─────────────────────────────────────────────────────────────────────────────
# ValidationFinding & Recommendation
# ─────────────────────────────────────────────────────────────────────────────


class ValidationFinding(BaseModel):
    finding_id: str
    severity: Severity
    category: FindingCategory
    affected_element: str
    reported_value: Any | None = None
    source_value: Any | None = None
    expected_value: Any | None = None
    description: str
    evidence: list[SourceRef] = Field(default_factory=list)
    applicable_rules: list[SourceRef] = Field(default_factory=list)
    recommendation: str
    auto_fixable: bool = False
    requires_sme_review: bool = False
    status: FindingStatus = FindingStatus.open
    resolution_note: str | None = None


class Recommendation(BaseModel):
    recommendation_id: str
    finding_id: str
    action: str
    rationale: str
    safe_to_automate: bool = False
    requires_user_decision: bool = False
    requires_sme_review: bool = False
    affected_artifact_ids: list[str] = Field(default_factory=list)
    status: FindingStatus = FindingStatus.open


# ─────────────────────────────────────────────────────────────────────────────
# Approval & Audit
# ─────────────────────────────────────────────────────────────────────────────


class ApprovalRecord(BaseModel):
    approval_id: str
    task_id: str
    artifact_type: str                         # figure / report / review
    artifact_id: str
    decision: Literal["approved", "rejected", "needs_revision"]
    reviewer: str
    open_findings_count: int = 0
    open_critical_or_high: bool = False
    comment: str | None = None
    timestamp: str = Field(default_factory=_now_iso)
    is_publication_ready: bool = False


class AuditEvent(BaseModel):
    event_id: str
    task_id: str
    agent: str
    action: str
    detail: dict[str, Any] = Field(default_factory=dict)
    timestamp: str = Field(default_factory=_now_iso)


# ─────────────────────────────────────────────────────────────────────────────
# Workflow run envelope (what the state machine yields to the UI)
# ─────────────────────────────────────────────────────────────────────────────


class AgentStep(BaseModel):
    agent: str
    state: WorkflowState
    title: str
    summary: str
    started_at: str | None = None
    finished_at: str | None = None
    artifacts: list[str] = Field(default_factory=list)   # human labels


class WorkflowRun(BaseModel):
    run_id: str
    task_id: str
    journey: Journey
    state: WorkflowState
    steps: list[AgentStep] = Field(default_factory=list)
    task_context: TaskContext | None = None
    study_context: StudyContext | None = None
    data_profiles: list[DataProfile] = Field(default_factory=list)
    evidence: EvidenceSource | None = None
    analysis_plan: AnalysisPlan | None = None
    figures: list[FigureSpec] = Field(default_factory=list)
    tables: list[TableSpec] = Field(default_factory=list)
    sections: list[ReportSection] = Field(default_factory=list)
    findings: list[ValidationFinding] = Field(default_factory=list)
    recommendations: list[Recommendation] = Field(default_factory=list)
    approvals: list[ApprovalRecord] = Field(default_factory=list)
    audit: list[AuditEvent] = Field(default_factory=list)
    messages: list["ChatMessage"] = Field(default_factory=list)
    pending_clarifications: list[Clarification] = Field(default_factory=list)
    completed: bool = False


class ChatMessage(BaseModel):
    role: Literal["user", "assistant", "system"]
    content: str
    timestamp: str = Field(default_factory=_now_iso)
    cards: list[dict[str, Any]] = Field(default_factory=list)   # rich UI cards
    agent: str | None = None


# Forward ref resolution
WorkflowRun.model_rebuild()


__all__ = [
    "Journey", "Severity", "FindingCategory", "FindingStatus", "WorkflowState",
    "SourceRef", "Calculation", "Citation",
    "Clarification", "TaskContext",
    "EndpointDef", "StudyContext",
    "ColumnProfile", "DataQualityIssue", "DataProfile", "DatasetRecord",
    "KBDocumentMeta", "EvidenceSource",
    "AnalysisVariable", "AnalysisPlan",
    "FigureSpec", "TableSpec", "NarrativeClaim", "ReportSection",
    "ValidationFinding", "Recommendation",
    "ApprovalRecord", "AuditEvent",
    "AgentStep", "WorkflowRun", "ChatMessage",
]