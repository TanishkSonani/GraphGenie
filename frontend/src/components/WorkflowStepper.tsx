import { Check, Circle, Loader2, AlertTriangle } from "lucide-react";
import { motion } from "framer-motion";
import type { AgentStep, WorkflowState } from "../types/contracts";
import { STATE_STYLE } from "../lib/ui";
import { stepperProgress } from "../lib/motion";

export { StatePill } from "./primitives/StatusBadge";

export function WorkflowStepper({ steps, state }: { steps: AgentStep[]; state: WorkflowState }) {
  const pct = steps.length > 0 ? Math.round((steps.length - 1) / Math.max(1, steps.length) * 100) : 0;
  return (
    <div className="card p-3">
      <div className="mb-2 flex items-center justify-between">
        <div className="section-title">Workflow Progress</div>
        <span className="text-[10px] text-ink-400">{steps.length} steps</span>
      </div>
      {/* progress bar — width animates as steps accumulate */}
      <div className="mb-2 h-1 w-full overflow-hidden rounded-full bg-ink-100">
        <motion.div
          className="h-full rounded-full bg-gradient-brand"
          variants={stepperProgress}
          initial="initial"
          animate="animate"
          custom={pct}
        />
      </div>
      <ol className="space-y-1.5">
        {steps.map((s, i) => {
          const isLast = i === steps.length - 1;
          const icon = isLast && (state === "Processing")
            ? <Loader2 size={14} className="text-brand-600 animate-spin" />
            : <Check size={14} className="text-emerald-600" />;
          return (
            <motion.li
              key={i}
              layout
              initial={{ opacity: 0, x: -6 }}
              animate={{ opacity: 1, x: 0, transition: { duration: 0.2, delay: i * 0.03 } }}
              className="flex gap-2"
            >
              <span className="mt-0.5 shrink-0">{icon}</span>
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-semibold text-ink-800">{s.agent}</span>
                  {isLast && (
                    <span className={`chip ${STATE_STYLE[s.state]?.bg} ${STATE_STYLE[s.state]?.text}`}>
                      {s.state}
                    </span>
                  )}
                </div>
                <div className="text-xs text-ink-500 truncate">{s.title}</div>
              </div>
            </motion.li>
          );
        })}
        {!steps.length && (
          <li className="flex gap-2 text-xs text-ink-400">
            <Circle size={14} /> No steps yet — start a workspace to begin.
          </li>
        )}
      </ol>
    </div>
  );
}

export function InlineAlert({ msg }: { msg: string | null }) {
  if (!msg) return null;
  return (
    <div className="flex items-start gap-2 rounded-lg border border-sev-critical/30 bg-sev-critical/5 p-2 text-xs text-sev-critical">
      <AlertTriangle size={14} className="mt-0.5 shrink-0" />
      <span>{msg}</span>
    </div>
  );
}