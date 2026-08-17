import { useState } from "react";
import { Link } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import {
  AlertTriangle, Check, CheckCircle2, ChevronDown, ChevronRight, FileText, GitBranch,
  ShieldCheck, Sliders, Sparkles, Wrench, X,
} from "lucide-react";
import type {
  Calculation, Clarification, DataProfile, FigureSpec, TableSpec, ValidationFinding,
  Recommendation, AnalysisPlan, NarrativeClaim, ReportSection, ApprovalRecord,
} from "../../types/contracts";
import { SEV_COLOR, SEV_DOT, STATUS_COLOR } from "../../lib/ui";
import { FigureChart } from "../charts/FigureChart";
import { Card } from "../primitives/Card";
import { CalcTrace } from "../CalcTrace";
import { ApprovalHistory } from "../ApprovalHistory";

/* ───────── Clarifications ───────── */
export function ClarificationsCard({
  clarifications, onAnswer, disabled,
}: { clarifications: Clarification[]; onAnswer: (answers: Record<string, string>) => void; disabled?: boolean }) {
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const allAnswered = clarifications.filter((c) => c.required).every((c) => answers[c.question_id]);
  return (
    <Card className="p-3 mb-3">
      <div className="flex items-center gap-2 mb-2">
        <HelpBubble /> <span className="text-sm font-semibold">Clarification needed</span>
        <span className="chip bg-amber-100 text-amber-800">No-Assumption Principle</span>
      </div>
      <AnimatePresence initial={false}>
        {clarifications.map((c) => (
          <motion.div
            key={c.question_id}
            layout
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto", transition: { type: "spring", stiffness: 260, damping: 30 } }}
            exit={{ opacity: 0, height: 0 }}
            className="mb-2 overflow-hidden rounded-lg border border-amber-200 bg-amber-50/60 p-2.5"
          >
            <div className="text-sm text-ink-800">{c.question}</div>
            {c.rationale && <div className="mt-1 text-xs text-ink-500">Why: {c.rationale}</div>}
            <div className="mt-2 flex flex-wrap gap-1.5">
              {c.options.map((o) => (
                <button key={o} disabled={disabled}
                  onClick={() => setAnswers((a) => ({ ...a, [c.question_id]: o }))}
                  className={`btn text-xs px-2.5 py-1.5 ${answers[c.question_id] === o ? "bg-brand-600 text-white" : "bg-white border border-ink-300 text-ink-700 hover:bg-ink-50"}`}>
                  {o}
                </button>
              ))}
            </div>
          </motion.div>
        ))}
      </AnimatePresence>
      <div className="mt-2 flex justify-end">
        <button className="btn-primary" disabled={disabled || !allAnswered} onClick={() => onAnswer(answers)}>
          <Check size={15} /> Submit answers
        </button>
      </div>
    </Card>
  );
}

/* ───────── SOP selection ───────── */
export function SopSelectionCard({
  candidates, selected, onSelect, disabled,
}: { candidates: string[]; selected: string[]; onSelect: (ids: string[]) => void; disabled?: boolean }) {
  const [picked, setPicked] = useState<string[]>(selected);
  const toggle = (id: string) => setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id]));
  return (
    <Card className="p-3 mb-3">
      <div className="flex items-center gap-2 mb-2">
        <ShieldCheck size={16} className="text-brand-600" />
        <span className="text-sm font-semibold">Select applicable SOPs / standards</span>
      </div>
      <p className="text-xs text-ink-500 mb-2">
        Several SOPs appear potentially applicable. GraphGenie will not choose for you — select the ones that apply.
      </p>
      <div className="flex flex-wrap gap-1.5">
        <AnimatePresence>
          {candidates.map((id) => (
            <motion.button
              key={id}
              layout
              initial={{ scale: 0.9, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              disabled={disabled}
              onClick={() => toggle(id)}
              className={`btn text-xs px-2.5 py-1.5 ${picked.includes(id) ? "bg-brand-600 text-white" : "bg-white border border-ink-300 text-ink-700 hover:bg-ink-50"}`}
            >
              {picked.includes(id) ? <Check size={13} /> : null} {id}
            </motion.button>
          ))}
        </AnimatePresence>
      </div>
      <div className="mt-2 flex justify-end gap-2">
        <span className="text-xs text-ink-500 self-center">{picked.length} selected</span>
        <button className="btn-primary" disabled={disabled || !picked.length} onClick={() => onSelect(picked)}>
          Confirm selection
        </button>
      </div>
    </Card>
  );
}

/* ───────── Data profiles ───────── */
export function DataProfilesCard({ profiles }: { profiles: DataProfile[] }) {
  const [open, setOpen] = useState<string | null>(profiles[0]?.dataset_id ?? null);
  return (
    <Card className="p-3 mb-3">
      <div className="flex items-center gap-2 mb-2">
        <FileText size={16} className="text-brand-600" />
        <span className="text-sm font-semibold">Data profiles ({profiles.length})</span>
        <span className="chip bg-ink-100 text-ink-600">Synthetic</span>
      </div>
      <div className="space-y-1">
        {profiles.map((p) => (
          <div key={p.dataset_id} className="rounded-lg border border-ink-200">
            <button className="flex w-full items-center justify-between px-2.5 py-1.5 text-left"
              onClick={() => setOpen(open === p.dataset_id ? null : p.dataset_id)}>
              <span className="text-xs font-medium text-ink-800">{p.dataset_name}</span>
              <span className="flex items-center gap-2">
                <span className="text-[11px] text-ink-500">{p.row_count} rows · {p.column_count} cols</span>
                {open === p.dataset_id ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
              </span>
            </button>
            <AnimatePresence initial={false}>
              {open === p.dataset_id && (
                <motion.div
                  initial={{ height: 0, opacity: 0 }}
                  animate={{ height: "auto", opacity: 1 }}
                  exit={{ height: 0, opacity: 0 }}
                  transition={{ duration: 0.2 }}
                  className="overflow-hidden border-t border-ink-100 px-2.5 py-2 text-xs"
                >
                  <div className="grid grid-cols-2 gap-x-3 gap-y-0.5 mb-1.5">
                    <Meta k="Missing values" v={String(p.missing_values_total)} />
                    <Meta k="Duplicate rows" v={String(p.duplicate_row_count)} />
                    <Meta k="Units tracked" v={String(Object.keys(p.units).length)} />
                    <Meta k="Categorical cols" v={String(Object.keys(p.categorical_labels).length)} />
                  </div>
                  {p.issues.length > 0 && (
                    <div className="mb-1.5">
                      <div className="section-title mb-1">Quality issues</div>
                      {p.issues.map((i, idx) => (
                        <div key={idx} className="flex items-center gap-1.5 text-ink-600">
                          <AlertTriangle size={11} className="text-sev-medium" /> {i.message}
                        </div>
                      ))}
                    </div>
                  )}
                  <div className="section-title mb-1">Columns</div>
                  <div className="space-y-1">
                    {p.columns.slice(0, 12).map((c) => (
                      <div key={c.name} className="rounded bg-ink-50/50 px-1.5 py-1">
                        <div className="flex items-center justify-between">
                          <span className="truncate text-ink-700">{c.name}</span>
                          <span className="text-[10px] text-ink-400">{c.dtype}{c.unit ? ` · ${c.unit}` : ""}</span>
                        </div>
                        {c.sample_values.length > 0 && (
                          <div className="text-[10px] text-ink-400">
                            sample: {c.sample_values.slice(0, 3).map((v) => String(v)).join(", ")}
                          </div>
                        )}
                        {p.categorical_labels[c.name] && (
                          <div className="mt-0.5 flex flex-wrap gap-1">
                            {p.categorical_labels[c.name].slice(0, 6).map((l) => (
                              <span key={l} className="chip bg-violet-50 text-violet-700 text-[9px]">{l}</span>
                            ))}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        ))}
      </div>
    </Card>
  );
}

/* ───────── Analysis plan ───────── */
export function AnalysisPlanCard({ plan }: { plan: AnalysisPlan }) {
  return (
    <Card className="p-3 mb-3">
      <div className="flex items-center gap-2 mb-2">
        <GitBranch size={16} className="text-brand-600" />
        <span className="text-sm font-semibold">Proposed approach (Analysis Plan)</span>
      </div>
      <div className="grid grid-cols-2 gap-x-3 gap-y-1 text-xs mb-2">
        <Meta k="Endpoint" v={plan.endpoint} />
        <Meta k="Unit" v={plan.endpoint_unit ?? "—"} />
        <Meta k="Population" v={plan.population} />
        <Meta k="Method" v={plan.statistical_method} />
        <Meta k="Cohorts" v={plan.cohorts.join(", ")} />
        <Meta k="Timepoints" v={plan.timepoints.join(", ")} />
      </div>
      {plan.insufficient_evidence_flags.length > 0 && (
        <div className="mb-2 flex flex-wrap gap-1">
          {plan.insufficient_evidence_flags.map((f, i) => (
            <span key={i} className="chip bg-amber-100 text-amber-800"><AlertTriangle size={11} /> {f}</span>
          ))}
        </div>
      )}
      <div className="rounded-lg bg-brand-50/60 p-2 text-xs text-ink-700">
        <span className="font-semibold">Recommended visualization: </span>{plan.recommended_visualization}
      </div>
      <div className="mt-1 text-xs text-ink-500">{plan.visualization_rationale}</div>
      <div className="mt-1 text-xs text-ink-500">
        <span className="font-semibold">Deterministic calculations: </span>{plan.calculations.length} ·
        <span className="font-semibold"> Statistical basis: </span>{plan.statistical_basis_note}
      </div>
      <div className="mt-2">
        <CalcTrace calcs={plan.calculations} />
      </div>
    </Card>
  );
}

/* ───────── Figure ───────── */
export function FigureCard({ figure, runId }: { figure: FigureSpec; runId?: string }) {
  return (
    <Card className="p-3 mb-3">
      <div className="flex items-center gap-2 mb-1">
        <Sparkles size={16} className="text-brand-600" />
        <span className="text-sm font-semibold">Authored figure</span>
        <span className="chip bg-ink-100 text-ink-600">Deterministic render</span>
        {runId && (
          <Link to={`/studies/${runId}/figure/${figure.figure_id}`} className="btn-ghost ml-auto !px-2 !py-1 text-xs">
            <Sliders size={13} /> Customize
          </Link>
        )}
      </div>
      <FigureChart figure={figure} />
      {figure.caption && <p className="mt-1 text-xs text-ink-600">{figure.caption}</p>}
      <div className="mt-1 flex flex-wrap gap-1">
        {figure.applicable_rule_ids.map((r) => <span key={r} className="chip bg-brand-50 text-brand-700">{r}</span>)}
        {figure.source_calc_ids.map((r) => <span key={r} className="chip bg-ink-100 text-ink-500 font-mono">{r.slice(0, 18)}</span>)}
      </div>
    </Card>
  );
}

/* ───────── Table ───────── */
export function TableCard({ table }: { table: TableSpec }) {
  return (
    <Card className="p-3 mb-3">
      <div className="flex items-center gap-2 mb-1">
        <FileText size={16} className="text-brand-600" />
        <span className="text-sm font-semibold">{table.title}</span>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <thead><tr className="border-b border-ink-200 text-left text-ink-500">
            {table.columns.map((c) => <th key={c} className="py-1 pr-3 font-medium">{c}</th>)}
          </tr></thead>
          <tbody>
            {table.rows.map((r, i) => (
              <tr key={i} className="border-b border-ink-100">
                {table.columns.map((c) => <td key={c} className="py-1 pr-3 text-ink-800">{String(r[c] ?? "")}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {table.caption && <p className="mt-1 text-xs text-ink-500">{table.caption}</p>}
    </Card>
  );
}

/* ───────── Narrative ───────── */
export function NarrativeCard({ sections, calcs }: { sections: ReportSection[]; calcs?: Calculation[] }) {
  return (
    <Card className="p-3 mb-3">
      <div className="flex items-center gap-2 mb-2">
        <FileText size={16} className="text-brand-600" />
        <span className="text-sm font-semibold">Evidence-grounded narrative</span>
      </div>
      {sections.map((s) => (
        <div key={s.section_id} className="mb-2">
          <div className="text-xs font-semibold text-ink-800">{s.heading}</div>
          <p className="text-xs text-ink-600">{s.body}</p>
          <div className="mt-1 space-y-1">
            {s.claims.map((c) => <ClaimRow key={c.claim_id} c={c} calcs={calcs} />)}
          </div>
        </div>
      ))}
    </Card>
  );
}

function ClaimRow({ c, calcs }: { c: NarrativeClaim; calcs?: Calculation[] }) {
  const [open, setOpen] = useState(false);
  const referenced = calcs?.filter((x) => c.calculation_refs.includes(x.calc_id)) ?? [];
  return (
    <div className="rounded border border-ink-100 bg-ink-50/50 px-2 py-1">
      <button className="flex w-full items-center justify-between text-left" onClick={() => setOpen(!open)}>
        <span className="text-[11px] text-ink-700">{c.text}</span>
        <span className="flex items-center gap-1">
          {c.causal_language && <span className="chip bg-sev-critical/10 text-sev-critical text-[9px]">causal</span>}
          {c.interpretive && <span className="chip bg-amber-100 text-amber-700 text-[9px]">interpretive</span>}
          {open ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
        </span>
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="overflow-hidden"
          >
            <div className="mt-1 text-[10px] text-ink-500">
              <div>Rules: {c.applicable_rule_refs.join(", ") || "none"}</div>
              <div>Evidence: {c.evidence_refs.map((e) => e.label).join(", ") || "none"}</div>
            </div>
            {referenced.length > 0 && (
              <div className="mt-1">
                <CalcTrace calcs={referenced} compact />
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

/* ───────── Findings ───────── */
export function FindingsCard({
  findings, recommendations, onApply, disabled,
}: {
  findings: ValidationFinding[];
  recommendations: Recommendation[];
  onApply: (ids: string[]) => void;
  disabled?: boolean;
}) {
  const [open, setOpen] = useState<string | null>(findings[0]?.finding_id ?? null);
  const [picked, setPicked] = useState<string[]>([]);
  const recByFinding = (id: string) => recommendations.find((r) => r.finding_id === id);
  const toggle = (id: string) => setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id]));
  const openCount = findings.filter((f) => f.status !== "Resolved").length;
  // severity rank for stable ordering
  const rank: Record<string, number> = { Critical: 0, High: 1, Medium: 2, Low: 3, Info: 4 };
  const sorted = [...findings].sort((a, b) => (rank[a.severity] ?? 9) - (rank[b.severity] ?? 9));
  return (
    <Card className="p-3 mb-3">
      <div className="flex items-center gap-2 mb-2">
        <ShieldCheck size={16} className="text-brand-600" />
        <span className="text-sm font-semibold">Assurance findings ({findings.length})</span>
        <span className="chip bg-ink-100 text-ink-600">{openCount} open</span>
        <span className="chip bg-brand-50 text-brand-700">Independently validated</span>
      </div>
      <div className="space-y-1.5">
        {sorted.map((f) => {
          const rec = recByFinding(f.finding_id);
          const isOpen = f.status !== "Resolved";
          return (
            <motion.div
              key={f.finding_id}
              layout
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              className={`rounded-lg border ${isOpen ? "border-ink-200" : "border-emerald-200 bg-emerald-50/40"}`}
            >
              <button className="flex w-full items-center gap-2 px-2.5 py-2 text-left"
                onClick={() => setOpen(open === f.finding_id ? null : f.finding_id)}>
                <span className="h-2.5 w-2.5 rounded-full shrink-0" style={{ background: SEV_DOT[f.severity] }} />
                <span className="font-mono text-[11px] text-ink-500">{f.finding_id}</span>
                <span className={`chip ${SEV_COLOR[f.severity]} border`}>{f.severity}</span>
                <span className="chip bg-ink-100 text-ink-600">{f.category}</span>
                <span className={`text-xs text-ink-700 truncate flex-1 ${!isOpen ? "line-through" : ""}`}>{f.affected_element}</span>
                {!isOpen && <CheckCircle2 size={13} className="text-emerald-600" />}
                <span className={`chip ${STATUS_COLOR[f.status]}`}>{f.status}</span>
                {open === f.finding_id ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
              </button>
              <AnimatePresence initial={false}>
                {open === f.finding_id && (
                  <motion.div
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: "auto", opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                    transition={{ duration: 0.2 }}
                    className="overflow-hidden border-t border-ink-100 px-2.5 py-2 text-xs"
                  >
                    <div className="mb-1.5 text-ink-700">{f.description}</div>
                    <div className="grid grid-cols-2 gap-x-3 gap-y-0.5 mb-1.5">
                      {f.reported_value != null && <Meta k="Reported" v={String(f.reported_value)} />}
                      {f.source_value != null && <Meta k="Source of truth" v={String(f.source_value)} />}
                      {f.expected_value != null && <Meta k="Expected" v={String(f.expected_value)} />}
                    </div>
                    <Detail title="Source evidence" items={f.evidence.map((e) => `${e.label}${e.location ? ` (${e.location})` : ""}${e.snippet ? `: ${e.snippet.slice(0, 80)}` : ""}`)} />
                    <Detail title="Applicable rules / SOPs" items={f.applicable_rules.map((r) => `${r.id}${r.location ? ` §${r.location}` : ""}`)} />
                    <div className="mt-1 rounded bg-violet-50/60 p-1.5 text-ink-700">
                      <span className="font-semibold">Recommendation: </span>{f.recommendation}
                    </div>
                    <div className="mt-1 flex items-center gap-2">
                      {f.auto_fixable && <span className="chip bg-emerald-100 text-emerald-700">auto-fixable</span>}
                      {f.requires_sme_review && <span className="chip bg-amber-100 text-amber-700">needs SME review</span>}
                      {rec?.safe_to_automate && <span className="chip bg-sky-100 text-sky-700">safe to automate</span>}
                    </div>
                    {f.resolution_note && (
                      <div className="mt-1 rounded bg-emerald-50 p-1.5 text-[11px] text-emerald-800">
                        <span className="font-semibold">Resolution: </span>{f.resolution_note}
                      </div>
                    )}
                    {isOpen && f.auto_fixable && (
                      <label className="mt-1.5 flex items-center gap-1.5 text-ink-700">
                        <input type="checkbox" checked={picked.includes(f.finding_id)} onChange={() => toggle(f.finding_id)} />
                        Accept safe correction
                      </label>
                    )}
                    {isOpen && f.requires_sme_review && (
                      <label className="mt-1.5 flex items-center gap-1.5 text-ink-700">
                        <input type="checkbox" checked={picked.includes(f.finding_id)} onChange={() => toggle(f.finding_id)} />
                        Confirm SME review complete
                      </label>
                    )}
                  </motion.div>
                )}
              </AnimatePresence>
            </motion.div>
          );
        })}
      </div>
      {picked.length > 0 && (
        <div className="mt-2 flex justify-end gap-2">
          <button className="btn-primary" disabled={disabled} onClick={() => { onApply(picked); setPicked([]); }}>
            <Wrench size={14} /> Apply {picked.length} correction(s) & revalidate
          </button>
        </div>
      )}
    </Card>
  );
}

/* ───────── Approval ───────── */
export function ApprovalCard({
  openCriticalOrHigh, onApprove, disabled, approvals,
}: {
  openCriticalOrHigh: boolean;
  onApprove: (decision: "approved" | "rejected", reviewer: string, comment: string) => void;
  disabled?: boolean;
  approvals?: ApprovalRecord[];
}) {
  const [reviewer, setReviewer] = useState("reviewer@demo");
  const [comment, setComment] = useState("");
  return (
    <Card className="p-3 mb-3">
      <div className="flex items-center gap-2 mb-2">
        <ShieldCheck size={16} className="text-brand-600" />
        <span className="text-sm font-semibold">Human approval gate</span>
      </div>
      <AnimatePresence initial={false}>
        {openCriticalOrHigh ? (
          <motion.div
            key="blocked"
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ type: "spring", stiffness: 260, damping: 30 }}
            className="mb-2 flex items-start gap-2 overflow-hidden rounded-lg border border-sev-critical/30 bg-sev-critical/5 p-2 text-xs text-sev-critical"
          >
            <AlertTriangle size={14} className="mt-0.5" /> Open Critical/High findings remain. Status is
            <strong> Needs Revision</strong> — approval is blocked until they are resolved and human approval is recorded.
          </motion.div>
        ) : (
          <motion.p
            key="open"
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            className="mb-2 overflow-hidden text-xs text-ink-600"
          >
            All Critical/High findings resolved. Publication-ready status requires explicit human approval — it is never assigned automatically.
          </motion.p>
        )}
      </AnimatePresence>
      <textarea
        value={comment}
        onChange={(e) => setComment(e.target.value)}
        placeholder="Approval comment (optional)…"
        rows={2}
        className="focus-ring mb-2 w-full rounded-lg border border-ink-300 px-2 py-1.5 text-xs"
      />
      <div className="flex items-center gap-2">
        <input value={reviewer} onChange={(e) => setReviewer(e.target.value)}
          className="focus-ring flex-1 rounded-lg border border-ink-300 px-2 py-1.5 text-xs" placeholder="reviewer@org" />
        <button className="btn-primary" disabled={disabled || openCriticalOrHigh}
          onClick={() => onApprove("approved", reviewer, comment)}>
          <Check size={14} /> Approve
        </button>
        <button className="btn-outline" disabled={disabled} onClick={() => onApprove("rejected", reviewer, comment)}>
          <X size={14} /> Reject
        </button>
      </div>
      {approvals && approvals.length > 0 && <ApprovalHistory approvals={approvals} />}
    </Card>
  );
}

/* ───────── small helpers ───────── */
function Meta({ k, v }: { k: string; v: string }) {
  return <div className="flex justify-between gap-2"><span className="text-ink-400">{k}</span><span className="text-ink-800 text-right truncate">{v}</span></div>;
}
function Detail({ title, items }: { title: string; items: string[] }) {
  if (!items.length) return null;
  return <div className="mb-1"><div className="section-title">{title}</div>{items.map((i, idx) => <div key={idx} className="text-ink-600">{i}</div>)}</div>;
}
function HelpBubble() { return <span className="grid h-5 w-5 place-items-center rounded-full bg-amber-500 text-white text-[11px] font-bold">?</span>; }