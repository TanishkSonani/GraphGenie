/** Types for the Phase E customization endpoints (settings, policy, figure recompute, KB doc detail). */

export interface KBDocumentSection {
  heading: string;
  body: string;
}

/** Full KB document (GET /api/kb/documents/:id) — sections have bodies, not just headings. */
export interface KBDocumentFull {
  document_id: string;
  title: string;
  document_type: string;
  version: string;
  effective_date: string;
  status: string;
  scope: string;
  tags: string[];
  abstract?: string | null;
  sections: KBDocumentSection[];
  is_synthetic: boolean;
}

export interface SettingsFields {
  env: string;
  host: string;
  port: number;
  data_dir: string;
  artifact_dir: string;
  db_path: string;
  llm_provider: "offline" | "openai" | "anthropic" | "openai_compatible";
  llm_model: string;
  llm_api_base: string | null;
  llm_timeout: number;
  embedding_provider: "local" | "openai" | "none";
  embedding_model: string;
  embedding_api_base: string | null;
  vector_store: "local" | "chroma" | "qdrant";
  vector_store_path: string;
  authoring_demo_dir: string;
  review_demo_dir: string;
}

/** Safe settings view (GET/PATCH /api/settings) — secrets replaced by *_set booleans. */
export interface SettingsView {
  fields: SettingsFields;
  llm_api_key_set: boolean;
  embedding_api_key_set: boolean;
  runtime: {
    env: string;
    llm_provider: string;
    vector_store: string;
    embedding_provider: string;
  };
}

/** PATCH /api/settings body — all optional; secrets are write-only. */
export interface SettingsPatch {
  llm_provider?: SettingsFields["llm_provider"];
  llm_model?: string;
  llm_api_base?: string | null;
  llm_api_key?: string; // write-only
  llm_timeout?: number;
  embedding_provider?: SettingsFields["embedding_provider"];
  embedding_model?: string;
  embedding_api_base?: string | null;
  embedding_api_key?: string; // write-only
  vector_store?: SettingsFields["vector_store"];
  persist?: boolean;
}

export interface Policy {
  block_approval_on_severity: string[];
  auto_fix_enabled: boolean;
  require_sme_review_categories: string[];
  min_severity_to_report: string;
  require_human_approval_for_publication: boolean;
  revalidation_mode: "reconcile" | "rerun";
}

export interface PolicyPatch {
  block_approval_on_severity?: string[];
  auto_fix_enabled?: boolean;
  require_sme_review_categories?: string[];
  min_severity_to_report?: string;
  require_human_approval_for_publication?: boolean;
  revalidation_mode?: "reconcile" | "rerun";
  persist?: boolean;
}

export interface RecomputeFigureParams {
  figure_id: string;
  chart_type?: "line" | "grouped_bar";
  error_bar?: "SD" | "SE" | "none";
  cohorts?: string[];
  timepoints?: string[];
  palette?: string[];
  title?: string;
  x_label?: string;
  y_label?: string;
  y_unit?: string;
  legend_label?: string;
  annotations?: string[];
}

/** Viz defaults persisted to localStorage and used as recompute defaults. */
export interface VizDefaults {
  chart_type: "line" | "grouped_bar";
  error_bar: "SD" | "SE" | "none";
  palette: string[];
  legend_label: string;
}