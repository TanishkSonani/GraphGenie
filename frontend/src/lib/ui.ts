import type { Severity, WorkflowState, FindingStatus } from "../types/contracts";

export const SEV_COLOR: Record<Severity, string> = {
  Critical: "bg-sev-critical/10 text-sev-critical border-sev-critical/30",
  High: "bg-sev-high/10 text-sev-high border-sev-high/30",
  Medium: "bg-sev-medium/10 text-sev-medium border-sev-medium/30",
  Low: "bg-sev-low/10 text-sev-low border-sev-low/30",
  Info: "bg-ink-100 text-ink-600 border-ink-200",
};

export const SEV_DOT: Record<Severity, string> = {
  Critical: "#dc2626", High: "#ea580c", Medium: "#ca8a04", Low: "#2563eb", Info: "#6b7280",
};

export const STATE_STYLE: Record<WorkflowState, { bg: string; text: string; label: string }> = {
  "Ready": { bg: "bg-ink-100", text: "text-ink-700", label: "Ready" },
  "Processing": { bg: "bg-brand-100", text: "text-brand-700", label: "Processing" },
  "Needs Your Input": { bg: "bg-amber-100", text: "text-amber-800", label: "Needs Your Input" },
  "Validation Warning": { bg: "bg-sev-medium/10", text: "text-sev-medium", label: "Validation Warning" },
  "Critical Finding": { bg: "bg-sev-critical/10", text: "text-sev-critical", label: "Critical Finding" },
  "Recommendation": { bg: "bg-violet-100", text: "text-violet-700", label: "Recommendation" },
  "Awaiting Approval": { bg: "bg-sky-100", text: "text-sky-700", label: "Awaiting Approval" },
  "Approved": { bg: "bg-emerald-100", text: "text-emerald-700", label: "Approved" },
  "Needs Revision": { bg: "bg-rose-100", text: "text-rose-700", label: "Needs Revision" },
};

export const STATUS_COLOR: Record<FindingStatus, string> = {
  Open: "bg-sev-critical/10 text-sev-critical",
  Accepted: "bg-sky-100 text-sky-700",
  Resolved: "bg-emerald-100 text-emerald-700",
  Rejected: "bg-ink-100 text-ink-500",
  Deferred: "bg-amber-100 text-amber-700",
};

export function stateBadge(s: WorkflowState) {
  const st = STATE_STYLE[s] ?? STATE_STYLE["Ready"];
  return st;
}

export function prettyJson(v: unknown): string {
  try {
    return JSON.stringify(v, null, 2);
  } catch {
    return String(v);
  }
}