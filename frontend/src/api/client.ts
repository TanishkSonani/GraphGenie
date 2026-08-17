import type { WorkflowRun, KBDocumentMeta, Citation, AuditEvent } from "../types/contracts";
import type {
  KBDocumentFull, SettingsView, SettingsPatch, Policy, PolicyPatch, RecomputeFigureParams,
} from "../types/settings";

const BASE = import.meta.env.VITE_API_BASE ?? "";

async function jfetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}/api${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text().catch(() => res.statusText);
    throw new Error(`${res.status} ${text}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => jfetch<{ status: string }>("/health"),

  // KB
  kbDocuments: () => jfetch<KBDocumentMeta[]>("/kb/documents"),
  kbDocument: (id: string) => jfetch<KBDocumentFull>(`/kb/documents/${id}`),
  kbSearch: (params: {
    q: string;
    top_k?: number;
    document_type?: string;
    tags?: string;
    score_threshold?: number;
    document_ids?: string;
  }) => {
    const sp = new URLSearchParams();
    sp.set("q", params.q);
    if (params.top_k != null) sp.set("top_k", String(params.top_k));
    if (params.document_type) sp.set("document_type", params.document_type);
    if (params.tags) sp.set("tags", params.tags);
    if (params.score_threshold != null) sp.set("score_threshold", String(params.score_threshold));
    if (params.document_ids) sp.set("document_ids", params.document_ids);
    return jfetch<Citation[]>(`/kb/search?${sp.toString()}`);
  },

  // studies
  listStudies: () =>
    jfetch<Array<Record<string, string>>>("/studies"),
  createStudy: (body: { journey: "author" | "review"; study_id?: string; study_title?: string; objective?: string }) =>
    jfetch<WorkflowRun>("/studies", { method: "POST", body: JSON.stringify(body) }),
  getStudy: (runId: string) => jfetch<WorkflowRun>(`/studies/${runId}`),

  loadAuthoringDemo: (runId: string) =>
    jfetch<WorkflowRun>(`/studies/${runId}/load-authoring-demo`, { method: "POST", body: "{}" }),
  loadReviewDemo: (runId: string) =>
    jfetch<WorkflowRun>(`/studies/${runId}/load-review-demo`, { method: "POST", body: "{}" }),

  upload: (runId: string, files: File[]) => {
    const fd = new FormData();
    files.forEach((f) => fd.append("files", f));
    return fetch(`${BASE}/api/studies/${runId}/upload`, { method: "POST", body: fd }).then((r) =>
      r.json(),
    ) as Promise<WorkflowRun>;
  },

  answerClarifications: (runId: string, answers: Record<string, string>) =>
    jfetch<WorkflowRun>(`/studies/${runId}/clarifications`, { method: "POST", body: JSON.stringify({ answers }) }),
  selectSops: (runId: string, sopIds: string[]) =>
    jfetch<WorkflowRun>(`/studies/${runId}/sops`, { method: "POST", body: JSON.stringify({ sop_ids: sopIds }) }),
  run: (runId: string, objective?: string) =>
    jfetch<WorkflowRun>(`/studies/${runId}/run`, { method: "POST", body: JSON.stringify({ objective }) }),
  remediation: (runId: string, findingIds: string[]) =>
    jfetch<WorkflowRun>(`/studies/${runId}/remediation`, { method: "POST", body: JSON.stringify({ finding_ids: findingIds }) }),
  approve: (runId: string, decision: string, reviewer: string, comment?: string) =>
    jfetch<WorkflowRun>(`/studies/${runId}/approve`, { method: "POST", body: JSON.stringify({ decision, reviewer, comment }) }),

  audit: (runId: string) =>
    jfetch<AuditEvent[]>(`/studies/${runId}/audit`),
  exportCorrected: (runId: string) =>
    jfetch<{ filename: string; rows: Record<string, unknown>[]; is_synthetic: boolean }>(`/studies/${runId}/export/corrected-report`),

  // figure re-computation (customization; no recalculation, no LLM)
  recomputeFigure: (runId: string, params: RecomputeFigureParams) =>
    jfetch<WorkflowRun>(`/studies/${runId}/recompute-figure`, { method: "POST", body: JSON.stringify(params) }),

  // settings (secrets write-only / never echoed)
  getSettings: () => jfetch<SettingsView>("/settings"),
  patchSettings: (patch: SettingsPatch) =>
    jfetch<SettingsView>("/settings", { method: "PATCH", body: JSON.stringify(patch) }),

  // KB reseed (rebuild local vector store + refit embedder)
  reseedKb: () => jfetch<{ reseeded: boolean; chunks: number }>("/kb/reseed", { method: "POST", body: "{}" }),

  // assurance & approval policy
  getPolicy: () => jfetch<Policy>("/policy"),
  patchPolicy: (patch: PolicyPatch) =>
    jfetch<Policy>("/policy", { method: "PATCH", body: JSON.stringify(patch) }),
};