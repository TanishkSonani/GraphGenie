import { Activity, Sparkles } from "lucide-react";
import { StatePill } from "./WorkflowStepper";
import { HealthIndicator } from "./HealthIndicator";
import { useApp } from "../store/app";
import type { WorkflowState } from "../types/contracts";

export function TopBar() {
  const { run, loading, health } = useApp();
  return (
    <header className="flex h-12 shrink-0 items-center justify-between border-b border-ink-200 bg-white px-4">
      <div className="flex items-center gap-2">
        <div className="grid h-7 w-7 place-items-center rounded-lg bg-brand-600 text-white">
          <Sparkles size={16} />
        </div>
        <div className="leading-tight">
          <div className="text-sm font-bold text-ink-900">GraphGenie</div>
          <div className="text-[10px] text-ink-400 -mt-0.5">AI Scientific Authoring & Assurance</div>
        </div>
        <span className="chip ml-2 bg-amber-100 text-amber-800">Synthetic / Illustrative PoC</span>
      </div>
      <div className="flex items-center gap-3">
        <HealthIndicator health={health} />
        {run && <StatePill state={run.state as WorkflowState} />}
        {loading && <span className="chip bg-brand-100 text-brand-700"><Activity size={12} className="animate-pulse" /> working</span>}
      </div>
    </header>
  );
}