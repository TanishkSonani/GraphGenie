import { motion, AnimatePresence } from "framer-motion";
import { CheckCircle2, XCircle, AlertCircle } from "lucide-react";
import type { ApprovalRecord } from "../types/contracts";

/** History of human approval decisions on a workspace. */
export function ApprovalHistory({ approvals }: { approvals: ApprovalRecord[] }) {
  if (!approvals.length) return null;
  return (
    <div className="mt-2">
      <div className="section-title mb-1">Approval history</div>
      <div className="space-y-1">
        <AnimatePresence initial={false}>
          {approvals.map((a) => {
            const Icon = a.decision === "approved" ? CheckCircle2 : a.decision === "rejected" ? XCircle : AlertCircle;
            const color = a.decision === "approved" ? "text-emerald-600" : a.decision === "rejected" ? "text-sev-critical" : "text-amber-600";
            return (
              <motion.div
                key={a.approval_id}
                layout
                initial={{ opacity: 0, x: -6 }}
                animate={{ opacity: 1, x: 0 }}
                className="flex items-start gap-2 rounded border border-ink-100 bg-ink-50/50 px-2 py-1.5 text-[11px]"
              >
                <Icon size={13} className={`mt-0.5 shrink-0 ${color}`} />
                <div className="min-w-0 flex-1">
                  <div className="text-ink-800">
                    <span className="font-semibold capitalize">{a.decision}</span> by {a.reviewer}
                    {a.is_publication_ready && <span className="ml-1 chip bg-emerald-100 text-emerald-700">Publication Ready</span>}
                  </div>
                  <div className="text-[10px] text-ink-400">
                    {a.open_findings_count} open finding(s){a.open_critical_or_high ? " · open Critical/High" : ""} · {fmtTime(a.timestamp)}
                  </div>
                  {a.comment && <div className="mt-0.5 text-ink-600">“{a.comment}”</div>}
                </div>
              </motion.div>
            );
          })}
        </AnimatePresence>
      </div>
    </div>
  );
}

function fmtTime(t: string) {
  try {
    return new Date(t).toLocaleString();
  } catch {
    return t;
  }
}