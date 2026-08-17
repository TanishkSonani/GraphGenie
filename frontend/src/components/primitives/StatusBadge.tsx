import { STATE_STYLE } from "../../lib/ui";
import type { WorkflowState, Severity } from "../../types/contracts";

/** Compact workflow-state pill (Linear/Vercel style). */
export function StatePill({ state }: { state: WorkflowState }) {
  const st = STATE_STYLE[state] ?? STATE_STYLE["Ready"];
  return (
    <span className={`chip ${st.bg} ${st.text} border border-transparent`}>{st.label}</span>
  );
}

const SEV_BADGE: Record<Severity, string> = {
  Critical: "bg-sev-critical/10 text-sev-critical border-sev-critical/30",
  High: "bg-sev-high/10 text-sev-high border-sev-high/30",
  Medium: "bg-sev-medium/10 text-sev-medium border-sev-medium/30",
  Low: "bg-sev-low/10 text-sev-low border-sev-low/30",
  Info: "bg-ink-100 text-ink-600 border-ink-200",
};

/** Severity badge. */
export function SeverityBadge({ severity }: { severity: Severity }) {
  return <span className={`chip border ${SEV_BADGE[severity]}`}>{severity}</span>;
}

/** Generic status dot — colored bullet used in lists/tables. */
export function StatusDot({ color, className = "" }: { color: string; className?: string }) {
  return <span className={`inline-block h-2 w-2 shrink-0 rounded-full ${className}`} style={{ background: color }} />;
}