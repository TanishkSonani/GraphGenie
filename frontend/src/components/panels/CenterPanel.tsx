import { useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  Download, FlaskConical, Loader2, Play, ScanSearch, Send, Sparkles, Upload, Wand2,
} from "lucide-react";
import { useApp } from "../../store/app";
import { api } from "../../api/client";
import type { WorkflowRun } from "../../types/contracts";
import { WorkflowStepper, InlineAlert } from "../WorkflowStepper";
import {
  AnalysisPlanCard, ApprovalCard, ClarificationsCard, DataProfilesCard,
  FigureCard, FindingsCard, NarrativeCard, SopSelectionCard, TableCard,
} from "../cards/Cards";
import { SkeletonCard } from "../primitives/Skeleton";

export function CenterPanel() {
  const { run, call, loading, error, clearError, pushToast } = useApp();
  const fileRef = useRef<HTMLInputElement>(null);
  const [followup, setFollowup] = useState("");

  if (!run) return <EmptyCenter />;

  const rid = run.run_id;
  const journey = run.journey;
  const tc = run.task_context;
  const hasProfiles = run.data_profiles.length > 0;
  const hasReport = run.data_profiles.some((p) => p.dataset_name === "manually_prepared_report");
  const needsClarifications = (tc?.pending_clarifications?.length ?? 0) > 0;
  const needsSops = !!run.evidence?.needs_user_selection && (tc?.selected_sop_ids?.length ?? 0) === 0;
  const hasFigures = run.figures.length > 0;
  const hasFindings = run.findings.length > 0;
  const hasPlan = !!run.analysis_plan;
  const popConfirmed = !!run.study_context?.population_confirmed;
  const sopsSelected = (tc?.selected_sop_ids?.length ?? 0) > 0;
  const openCritHigh = run.findings.some(
    (f) => (f.severity === "Critical" || f.severity === "High") && f.status !== "Resolved",
  );

  const handle = (fn: () => Promise<WorkflowRun>) => call(fn);

  // Contextual primary action
  let primary: { label: string; icon: React.ReactNode; onClick: () => void; disabled?: boolean } | null = null;
  if (journey === "author") {
    if (!hasProfiles)
      primary = { label: "Load Authoring Demo data", icon: <FlaskConical size={15} />, onClick: () => handle(() => api.loadAuthoringDemo(rid)) };
    else if (!needsClarifications && popConfirmed && sopsSelected && !hasFigures && !hasPlan)
      primary = { label: "Create longitudinal response figure", icon: <Wand2 size={15} />, onClick: () => handle(() => api.run(rid)) };
  } else {
    if (!hasReport)
      primary = { label: "Load Review Demo (seeded report)", icon: <ScanSearch size={15} />, onClick: () => handle(() => api.loadReviewDemo(rid)) };
    else if (sopsSelected && !hasFindings)
      primary = { label: "Run independent assurance review", icon: <Play size={15} />, onClick: () => handle(() => api.run(rid)) };
  }

  const exportCorrected = async () => {
    try {
      const res = await api.exportCorrected(rid);
      downloadCsv(res.filename, res.rows);
      pushToast("success", "Corrected report exported", res.is_synthetic ? "Synthetic / illustrative CSV" : undefined);
    } catch (e) {
      pushToast("error", "Export failed", String(e));
    }
  };

  const sendFollowup = () => {
    if (!followup.trim()) return;
    handle(() => api.run(rid, followup.trim()));
    setFollowup("");
  };

  return (
    <main className="flex min-w-0 flex-1 flex-col">
      {/* conversation scroll area */}
      <div className="flex-1 overflow-y-auto px-6 py-4">
        <div className="mx-auto max-w-3xl">
          <WorkflowStepper steps={run.steps} state={run.state} />
          <InlineAlert msg={error} />
          {error && <button className="btn-ghost mt-1 text-xs" onClick={clearError}>dismiss</button>}

          {/* conversation messages */}
          <div className="mt-3 space-y-3">
            <AnimatePresence initial={false}>
              {run.messages.map((m, i) => (
                <motion.div
                  key={i}
                  layout
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0, transition: { type: "spring", stiffness: 320, damping: 26 } }}
                  exit={{ opacity: 0, transition: { duration: 0.15 } }}
                  className={m.role === "user" ? "flex justify-end" : ""}
                >
                  {m.role === "user" ? (
                    <div className="max-w-[80%] rounded-2xl rounded-br-sm bg-brand-600 px-3 py-2 text-sm text-white">{m.content}</div>
                  ) : (
                    <AssistantBubble content={m.content} agent={m.agent} />
                  )}
                </motion.div>
              ))}
            </AnimatePresence>
          </div>

          {/* structured result cards (workflow order) */}
          <div className="mt-3">
            {needsClarifications && (
              <ClarificationsCard clarifications={tc!.pending_clarifications} disabled={loading}
                onAnswer={(a) => handle(() => api.answerClarifications(rid, a))} />
            )}
            {needsSops && run.evidence && (
              <SopSelectionCard candidates={run.evidence.candidate_sop_ids} selected={[]} disabled={loading}
                onSelect={(ids) => handle(() => api.selectSops(rid, ids))} />
            )}
            {hasProfiles && <DataProfilesCard profiles={run.data_profiles} />}
            {hasPlan && <AnalysisPlanCard plan={run.analysis_plan!} />}
            {run.figures.map((f) => <FigureCard key={f.figure_id} figure={f} runId={rid} />)}
            {run.tables.map((t) => <TableCard key={t.table_id} table={t} />)}
            {run.sections.length > 0 && <NarrativeCard sections={run.sections} calcs={run.analysis_plan?.calculations} />}
            {hasFindings && (
              <FindingsCard findings={run.findings} recommendations={run.recommendations} disabled={loading}
                onApply={(ids) => handle(() => api.remediation(rid, ids))} />
            )}
            {(run.state === "Awaiting Approval" || run.state === "Needs Revision" || run.state === "Approved") && (
              <ApprovalCard openCriticalOrHigh={openCritHigh} disabled={loading} approvals={run.approvals}
                onApprove={(d, rev, comment) => handle(() => api.approve(rid, d, rev, comment))} />
            )}
            {loading && !primary && <SkeletonCard />}
          </div>
        </div>
      </div>

      {/* action bar */}
      <div className="shrink-0 border-t border-ink-200 bg-white px-6 py-3">
        <div className="mx-auto flex max-w-3xl items-center gap-2">
          <input ref={fileRef} type="file" multiple accept=".csv,.xlsx,.json,.pdf,.docx,.pptx" className="hidden"
            onChange={(e) => { const fs = Array.from(e.target.files ?? []); if (fs.length) handle(() => api.upload(rid, fs)); e.target.value = ""; }} />
          <button className="btn-outline" onClick={() => fileRef.current?.click()} disabled={loading}>
            <Upload size={15} /> Upload
          </button>
          {primary && (
            <button className="btn-primary" onClick={primary.onClick} disabled={loading || primary.disabled}>
              {loading ? <Loader2 size={15} className="animate-spin" /> : primary.icon} {primary.label}
            </button>
          )}
          {journey === "review" && hasFindings && (
            <button className="btn-outline" onClick={exportCorrected} disabled={loading} title="Download corrected report (synthetic)">
              <Download size={15} /> Export corrected
            </button>
          )}
          <div className="ml-auto flex flex-1 items-center justify-end gap-1.5">
            <input
              value={followup}
              onChange={(e) => setFollowup(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && sendFollowup()}
              placeholder="Instruction for GraphGenie…"
              className="focus-ring w-56 rounded-lg border border-ink-300 px-2 py-1.5 text-xs"
            />
            <button className="btn-ghost" title="Send follow-up instruction" disabled={loading || !followup.trim()} onClick={sendFollowup}>
              <Send size={15} />
            </button>
          </div>
        </div>
        <div className="mx-auto mt-1 flex max-w-3xl items-center gap-1 text-[10px] text-ink-400">
          <Sparkles size={11} className="text-brand-500" /> GraphGenie Copilot · offline · all content synthetic / illustrative
        </div>
      </div>
    </main>
  );
}

function AssistantBubble({ content, agent }: { content: string; agent?: string | null }) {
  return (
    <div className="flex gap-2">
      <div className="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-full bg-brand-600 text-white">
        <Sparkles size={14} />
      </div>
      <div className="max-w-[85%]">
        {agent && <div className="text-[10px] font-semibold uppercase tracking-wide text-brand-700">{agent}</div>}
        <div className="rounded-2xl rounded-tl-sm bg-white px-3 py-2 text-sm text-ink-800 shadow-card border border-ink-100"
          dangerouslySetInnerHTML={{ __html: md(content) }} />
      </div>
    </div>
  );
}

function EmptyCenter() {
  return (
    <main className="flex flex-1 items-center justify-center p-8">
      <div className="max-w-md text-center">
        <div className="mx-auto mb-3 grid h-12 w-12 place-items-center rounded-2xl bg-brand-600 text-white">
          <Sparkles size={22} />
        </div>
        <h2 className="text-lg font-bold text-ink-900">GraphGenie</h2>
        <p className="mt-1 text-sm text-ink-500">
          AI-assisted scientific & business content authoring and assurance. Start an
          <strong> Authoring</strong> study to create evidence-grounded figures, or a
          <strong> Review</strong> to independently assure an existing report.
        </p>
        <p className="mt-2 text-xs text-ink-400">All demo content is synthetic / illustrative.</p>
      </div>
    </main>
  );
}

// tiny markdown: **bold** and `code`
function md(s: string): string {
  return s
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/`(.+?)`/g, "<code class='font-mono text-[12px] bg-ink-100 px-1 rounded'>$1</code>");
}

/** Client-side CSV download from the corrected-report endpoint payload. */
function downloadCsv(filename: string, rows: Record<string, unknown>[]) {
  if (!rows.length) return;
  const headers = Object.keys(rows[0]);
  const esc = (v: unknown) => {
    const s = v == null ? "" : String(v);
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const csv = [headers.join(","), ...rows.map((r) => headers.map((h) => esc(r[h])).join(","))].join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename.endsWith(".csv") ? filename : `${filename}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}