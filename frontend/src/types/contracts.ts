// TypeScript mirror of backend/app/schemas/contracts.ts
// Hand-maintained; keep in sync. Enums are union literals for ergonomics.

export type Journey = "author" | "review";

export type Severity = "Critical" | "High" | "Medium" | "Low" | "Info";

export type FindingCategory =
  | "Data Integrity" | "Statistical" | "Scientific"
  | "Visual" | "Cross-Content" | "Standards";

export type FindingStatus =
  | "Open" | "Accepted" | "Resolved" | "Rejected" | "Deferred";

export type WorkflowState =
  | "Ready" | "Processing" | "Needs Your Input" | "Validation Warning"
  | "Critical Finding" | "Recommendation" | "Awaiting Approval"
  | "Approved" | "Needs Revision";

export interface SourceRef {
  kind: "dataset" | "analysis_output" | "kb_document" | "report_element" | "calculation" | "user_input";
  id: string;
  label: string;
  location?: string | null;
  snippet?: string | null;
  metadata?: Record<string, unknown>;
}

export interface Calculation {
  calc_id: string;
  name: string;
  formula: string;
  inputs: Record<string, unknown>;
  result: unknown;
  dataset_id?: string | null;
  filter_conditions?: Record<string, unknown>;
  timestamp: string;
  notes?: string | null;
}

export interface Citation {
  document_id: string;
  title: string;
  document_type: string;
  version?: string | null;
  section?: string | null;
  page?: string | null;
  excerpt: string;
  why_retrieved: string;
  score: number;
}

export interface Clarification {
  question_id: string;
  question: string;
  field: string;
  options: string[];
  allow_multi: boolean;
  required: boolean;
  rationale?: string | null;
}

export interface TaskContext {
  task_id: string;
  journey: Journey;
  study_id?: string | null;
  user_objective: string;
  audience?: string | null;
  output_type?: string | null;
  publication_target?: string | null;
  selected_sop_ids: string[];
  pending_clarifications: Clarification[];
  resolved_clarifications: Clarification[];
  created_at: string;
}

export interface EndpointDef {
  name: string;
  unit?: string | null;
  direction?: string | null;
  is_primary: boolean;
  definition?: string | null;
  confirmed_by_user: boolean;
}

export interface StudyContext {
  study_id?: string | null;
  study_title?: string | null;
  study_version?: string | null;
  population?: string | null;
  analysis_population_n?: number | null;
  population_confirmed: boolean;
  cohorts: string[];
  timepoints: string[];
  endpoints: EndpointDef[];
  primary_endpoint?: string | null;
  statistical_method?: string | null;
  statistical_method_confirmed: boolean;
  notes?: string | null;
  ambiguity_flags: string[];
}

export interface ColumnProfile {
  name: string;
  dtype: string;
  non_null: number;
  null_count: number;
  null_pct: number;
  unique_count: number;
  unit?: string | null;
  is_candidate_key: boolean;
  sample_values: unknown[];
}

export interface DataQualityIssue {
  severity: Severity;
  code: string;
  message: string;
  column?: string | null;
}

export interface DataProfile {
  dataset_id: string;
  dataset_name: string;
  study_id?: string | null;
  version?: string | null;
  source?: string | null;
  timestamp: string;
  row_count: number;
  column_count: number;
  columns: ColumnProfile[];
  duplicate_row_count: number;
  missing_values_total: number;
  units: Record<string, string>;
  categorical_labels: Record<string, string[]>;
  issues: DataQualityIssue[];
  is_synthetic: boolean;
}

export interface DatasetRecord {
  dataset_id: string;
  dataset_name: string;
  study_id?: string | null;
  version?: string | null;
  source: string;
  filename: string;
  stored_path: string;
  row_count: number;
  schema_map: Record<string, string>;
  unit_metadata: Record<string, string>;
  data_dictionary: Record<string, string>;
  uploaded_at: string;
  is_synthetic: boolean;
}

export interface KBDocumentMeta {
  document_id: string;
  title: string;
  document_type: string;
  version: string;
  effective_date: string;
  status: string;
  scope: string;
  tags: string[];
  sections: string[];
  abstract?: string | null;
}

export interface EvidenceSource {
  evidence_id: string;
  citations: Citation[];
  selected_sop_ids: string[];
  candidate_sop_ids: string[];
  needs_user_selection: boolean;
  note?: string | null;
}

export interface AnalysisVariable {
  name: string;
  role: "grouping" | "timepoint" | "outcome" | "subject" | "covariate";
  source_dataset?: string | null;
  unit?: string | null;
}

export interface AnalysisPlan {
  plan_id: string;
  objective: string;
  population: string;
  cohorts: string[];
  timepoints: string[];
  endpoint: string;
  endpoint_unit?: string | null;
  variables: AnalysisVariable[];
  statistical_method: string;
  statistical_basis_note: string;
  calculations: Calculation[];
  recommended_visualization: string;
  visualization_rationale: string;
  insufficient_evidence_flags: string[];
}

export interface FigureSpec {
  figure_id: string;
  title: string;
  chart_type: string;
  x_field?: string | null;
  y_field?: string | null;
  group_field?: string | null;
  x_label?: string | null;
  y_label?: string | null;
  y_unit?: string | null;
  legend_label?: string | null;
  error_bar?: string | null;
  error_bar_defined: boolean;
  annotations: string[];
  data: Record<string, unknown>[];
  render_spec: Record<string, unknown>;
  caption?: string | null;
  source_calc_ids: string[];
  applicable_rule_ids: string[];
}

export interface TableSpec {
  table_id: string;
  title: string;
  columns: string[];
  rows: Record<string, unknown>[];
  caption?: string | null;
  source_calc_ids: string[];
}

export interface NarrativeClaim {
  claim_id: string;
  text: string;
  evidence_refs: SourceRef[];
  calculation_refs: string[];
  applicable_rule_refs: string[];
  causal_language: boolean;
  interpretive: boolean;
}

export interface ReportSection {
  section_id: string;
  heading: string;
  body: string;
  claims: NarrativeClaim[];
  figure_ids: string[];
  table_ids: string[];
}

export interface ValidationFinding {
  finding_id: string;
  severity: Severity;
  category: FindingCategory;
  affected_element: string;
  reported_value?: unknown | null;
  source_value?: unknown | null;
  expected_value?: unknown | null;
  description: string;
  evidence: SourceRef[];
  applicable_rules: SourceRef[];
  recommendation: string;
  auto_fixable: boolean;
  requires_sme_review: boolean;
  status: FindingStatus;
  resolution_note?: string | null;
}

export interface Recommendation {
  recommendation_id: string;
  finding_id: string;
  action: string;
  rationale: string;
  safe_to_automate: boolean;
  requires_user_decision: boolean;
  requires_sme_review: boolean;
  affected_artifact_ids: string[];
  status: FindingStatus;
}

export interface ApprovalRecord {
  approval_id: string;
  task_id: string;
  artifact_type: string;
  artifact_id: string;
  decision: "approved" | "rejected" | "needs_revision";
  reviewer: string;
  open_findings_count: number;
  open_critical_or_high: boolean;
  comment?: string | null;
  timestamp: string;
  is_publication_ready: boolean;
}

export interface AuditEvent {
  event_id: string;
  task_id: string;
  agent: string;
  action: string;
  detail: Record<string, unknown>;
  timestamp: string;
}

export interface AgentStep {
  agent: string;
  state: WorkflowState;
  title: string;
  summary: string;
  started_at?: string | null;
  finished_at?: string | null;
  artifacts: string[];
}

export interface ChatMessage {
  role: "user" | "assistant" | "system";
  content: string;
  timestamp: string;
  cards: Record<string, unknown>[];
  agent?: string | null;
}

export interface WorkflowRun {
  run_id: string;
  task_id: string;
  journey: Journey;
  state: WorkflowState;
  steps: AgentStep[];
  task_context?: TaskContext | null;
  study_context?: StudyContext | null;
  data_profiles: DataProfile[];
  evidence?: EvidenceSource | null;
  analysis_plan?: AnalysisPlan | null;
  figures: FigureSpec[];
  tables: TableSpec[];
  sections: ReportSection[];
  findings: ValidationFinding[];
  recommendations: Recommendation[];
  approvals: ApprovalRecord[];
  audit: AuditEvent[];
  messages: ChatMessage[];
  pending_clarifications: Clarification[];
  completed: boolean;
}