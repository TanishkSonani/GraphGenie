import { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import { ArrowLeft, ChevronDown, ChevronRight, ScrollText } from "lucide-react";
import { useApp } from "../store/app";
import { PageTransition } from "../components/primitives/PageTransition";
import { SkeletonCard } from "../components/primitives/Skeleton";
import { prettyJson } from "../lib/ui";
import type { AuditEvent } from "../types/contracts";

export function AuditPage() {
  const { runId } = useParams<{ runId: string }>();
  const { auditByRun, loadAudit } = useApp();
  const [loading, setLoading] = useState(false);
  const [agentFilter, setAgentFilter] = useState<string>("");
  const [open, setOpen] = useState<string | null>(null);

  useEffect(() => {
    if (!runId) return;
    if (auditByRun[runId]) return;
    setLoading(true);
    loadAudit(runId).finally(() => setLoading(false));
  }, [runId, auditByRun, loadAudit]);

  const events: AuditEvent[] = runId ? auditByRun[runId] ?? [] : [];
  const agents = Array.from(new Set(events.map((e) => e.agent)));
  const filtered = agentFilter ? events.filter((e) => e.agent === agentFilter) : events;

  return (
    <PageTransition>
      <main className="flex-1 overflow-y-auto p-6">
        <div className="mx-auto max-w-3xl">
          <Link to={`/studies/${runId}`} className="btn-ghost mb-3 -ml-2 text-xs">
            <ArrowLeft size={14} /> Back to workspace
          </Link>
          <div className="mb-3 flex items-center gap-2">
            <ScrollText size={18} className="text-brand-600" />
            <h2 className="text-base font-bold">Audit trail</h2>
            <span className="chip bg-ink-100 text-ink-600">{events.length} events</span>
          </div>

          {agents.length > 0 && (
            <div className="mb-3 flex flex-wrap gap-1">
              <button
                onClick={() => setAgentFilter("")}
                className={`btn text-xs px-2.5 py-1 ${!agentFilter ? "bg-brand-600 text-white" : "bg-white border border-ink-300 text-ink-700"}`}
              >
                All
              </button>
              {agents.map((a) => (
                <button
                  key={a}
                  onClick={() => setAgentFilter(a)}
                  className={`btn text-xs px-2.5 py-1 ${agentFilter === a ? "bg-brand-600 text-white" : "bg-white border border-ink-300 text-ink-700"}`}
                >
                  {a}
                </button>
              ))}
            </div>
          )}

          {loading ? (
            <div className="space-y-2">
              <SkeletonCard />
              <SkeletonCard />
            </div>
          ) : (
            <ol className="space-y-1.5">
              {filtered.map((e) => (
                <li key={e.event_id} className="card p-2.5">
                  <button
                    className="flex w-full items-center gap-2 text-left"
                    onClick={() => setOpen(open === e.event_id ? null : e.event_id)}
                  >
                    <span className="mt-0.5 h-3 w-3 shrink-0 rounded-full border-2 border-brand-400" />
                    <div className="min-w-0 flex-1">
                      <div className="text-xs text-ink-800">
                        <span className="font-semibold">{e.agent}</span> · {e.action}
                      </div>
                      <div className="text-[10px] text-ink-400">{fmtTime(e.timestamp)}</div>
                    </div>
                    {open === e.event_id ? <ChevronDown size={14} className="text-ink-400" /> : <ChevronRight size={14} className="text-ink-400" />}
                  </button>
                  <AnimatePresence initial={false}>
                    {open === e.event_id && (
                      <motion.div
                        initial={{ height: 0, opacity: 0 }}
                        animate={{ height: "auto", opacity: 1 }}
                        exit={{ height: 0, opacity: 0 }}
                        transition={{ duration: 0.2 }}
                        className="overflow-hidden"
                      >
                        <pre className="mt-2 overflow-x-auto rounded-lg bg-ink-900 p-2 text-[10px] text-ink-100">
                          {prettyJson(e.detail)}
                        </pre>
                      </motion.div>
                    )}
                  </AnimatePresence>
                </li>
              ))}
              {!filtered.length && (
                <li className="card p-6 text-center text-sm text-ink-400">No audit events.</li>
              )}
            </ol>
          )}
        </div>
      </main>
    </PageTransition>
  );
}

function fmtTime(t: string) {
  try {
    return new Date(t).toLocaleString();
  } catch {
    return t;
  }
}