import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Calculator, ChevronDown, ChevronRight } from "lucide-react";
import type { Calculation } from "../types/contracts";
import { prettyJson } from "../lib/ui";

/**
 * Provenance trace for a deterministic calculation — inputs, result, formula,
 * filter conditions, dataset id, timestamp. Collapsible per calc.
 */
export function CalcTrace({ calcs, compact = false }: { calcs: Calculation[]; compact?: boolean }) {
  const [open, setOpen] = useState<string | null>(null);
  if (!calcs.length) return null;
  return (
    <div className="space-y-1">
      <div className="section-title flex items-center gap-1">
        <Calculator size={11} /> Calculation provenance ({calcs.length})
      </div>
      {calcs.map((c) => (
        <div key={c.calc_id} className="rounded border border-ink-100 bg-ink-50/50">
          <button
            className="flex w-full items-center gap-2 px-2 py-1 text-left"
            onClick={() => setOpen(open === c.calc_id ? null : c.calc_id)}
          >
            {open === c.calc_id ? <ChevronDown size={12} className="text-ink-400" /> : <ChevronRight size={12} className="text-ink-400" />}
            <span className="font-mono text-[10px] text-ink-500">{c.name}</span>
            <span className="ml-auto text-[10px] text-ink-400">{fmtResult(c.result)}</span>
          </button>
          <AnimatePresence initial={false}>
            {open === c.calc_id && (
              <motion.div
                initial={{ height: 0, opacity: 0 }}
                animate={{ height: "auto", opacity: 1 }}
                exit={{ height: 0, opacity: 0 }}
                transition={{ duration: 0.2 }}
                className="overflow-hidden"
              >
                <div className="border-t border-ink-100 px-2 py-1.5 text-[10px]">
                  <Row k="calc_id" v={c.calc_id} mono />
                  <Row k="formula" v={c.formula} />
                  {c.dataset_id && <Row k="dataset" v={c.dataset_id} mono />}
                  {c.filter_conditions && Object.keys(c.filter_conditions).length > 0 && (
                    <Row k="filter" v={prettyJson(c.filter_conditions)} mono />
                  )}
                  <div className="mt-1">
                    <div className="text-ink-400">inputs</div>
                    <pre className="mt-0.5 overflow-x-auto rounded bg-ink-900 p-1.5 text-[9px] text-ink-100">{prettyJson(c.inputs)}</pre>
                  </div>
                  <div className="mt-1">
                    <div className="text-ink-400">result</div>
                    <pre className="mt-0.5 overflow-x-auto rounded bg-ink-900 p-1.5 text-[9px] text-ink-100">{prettyJson(c.result)}</pre>
                  </div>
                  {c.notes && <Row k="notes" v={c.notes} />}
                  <Row k="timestamp" v={fmtTime(c.timestamp)} />
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      ))}
      {!compact && <p className="text-[10px] text-ink-400">Every number is reproducible — no LLM in the material calculations.</p>}
    </div>
  );
}

function Row({ k, v, mono }: { k: string; v: string; mono?: boolean }) {
  return (
    <div className="flex justify-between gap-2 py-0.5">
      <span className="text-ink-400">{k}</span>
      <span className={`text-right text-ink-700 ${mono ? "font-mono" : ""} ${v.length > 60 ? "break-all" : ""}`}>{v}</span>
    </div>
  );
}

function fmtResult(r: unknown): string {
  if (typeof r === "number") return String(r);
  if (typeof r === "string") return r;
  try {
    return JSON.stringify(r);
  } catch {
    return String(r);
  }
}

function fmtTime(t: string) {
  try {
    return new Date(t).toLocaleString();
  } catch {
    return t;
  }
}