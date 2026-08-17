import { Link } from "react-router-dom";
import { BookOpen, CheckCircle2, Database, GitBranch, Layers, ScrollText } from "lucide-react";
import { useApp } from "../../store/app";
import { Collapsible } from "../Collapsible";

export function RightPanel() {
  const { run } = useApp();
  if (!run) return <EmptyRight />;
  const sc = run.study_context;
  const ev = run.evidence;
  const profiles = run.data_profiles;
  const audit = run.audit;
  const tc = run.task_context;
  const resolved = tc?.resolved_clarifications ?? [];

  return (
    <aside className="flex w-80 shrink-0 flex-col gap-2 overflow-y-auto border-l border-ink-200 bg-white p-3">
      <Collapsible title="Study Context" icon={<GitBranch size={14} />} defaultOpen>
        {sc ? (
          <div className="space-y-1 text-xs">
            <Row k="Study" v={sc.study_id ?? "—"} />
            <Row k="Title" v={sc.study_title ?? "—"} />
            <Row k="Population" v={sc.population ?? (sc.population_confirmed ? "confirmed" : "unconfirmed")} />
            <Row k="Analysis N" v={sc.analysis_population_n?.toString() ?? "—"} />
            <Row k="Cohorts" v={sc.cohorts.join(", ")} />
            <Row k="Timepoints" v={sc.timepoints.join(", ")} />
            <Row k="Primary endpoint" v={sc.primary_endpoint ?? "—"} />
            <Row k="Statistical method" v={sc.statistical_method ?? "—"} />
            {sc.endpoints.length > 0 && (
              <div className="mt-1.5">
                <div className="section-title mb-1">Endpoints</div>
                {sc.endpoints.map((e) => (
                  <div key={e.name} className="mb-1 rounded border border-ink-100 bg-ink-50/50 px-1.5 py-1">
                    <div className="flex items-center justify-between">
                      <span className="font-medium text-ink-800">{e.name}</span>
                      {e.is_primary && <span className="chip bg-brand-50 text-brand-700 text-[9px]">primary</span>}
                    </div>
                    <div className="text-[10px] text-ink-500">
                      {e.unit ? `unit: ${e.unit} · ` : ""}{e.direction ? `dir: ${e.direction}` : ""}
                    </div>
                    {e.definition && <div className="text-[10px] text-ink-500">{e.definition}</div>}
                    <div className="text-[10px] text-ink-400">
                      {e.confirmed_by_user ? "confirmed by user" : "not confirmed"}
                    </div>
                  </div>
                ))}
              </div>
            )}
            {sc.ambiguity_flags.map((f, i) => (
              <div key={i} className="mt-1 rounded bg-amber-50 px-1.5 py-1 text-[11px] text-amber-800">⚠ {f}</div>
            ))}
          </div>
        ) : <Muted>Awaiting study context.</Muted>}
      </Collapsible>

      {resolved.length > 0 && (
        <Collapsible title={`Resolved clarifications (${resolved.length})`} icon={<CheckCircle2 size={14} />}>
          <div className="space-y-1 text-[11px]">
            {resolved.map((c) => (
              <div key={c.question_id} className="rounded border border-emerald-100 bg-emerald-50/40 px-1.5 py-1">
                <div className="text-ink-700">{c.question}</div>
              </div>
            ))}
          </div>
        </Collapsible>
      )}

      <Collapsible title="Evidence & Sources" icon={<Layers size={14} />}>
        {ev ? (
          <div className="space-y-1.5 text-xs">
            {ev.citations.length === 0 && ev.needs_user_selection && (
              <Muted>Candidate SOPs retrieved — select applicable ones in the conversation.</Muted>
            )}
            {ev.citations.map((c, i) => (
              <div key={i} className="rounded border border-ink-100 bg-ink-50/50 px-2 py-1">
                <Link to={`/kb/${c.document_id}`} className="font-semibold text-ink-800 hover:text-brand-700">
                  {c.document_id}{c.section ? ` · ${c.section}` : ""}
                </Link>
                <div className="text-[10px] text-ink-500">{c.title}</div>
                <div className="text-[10px] text-brand-700">why: {c.why_retrieved}</div>
                <div className="text-[10px] text-ink-400">score {c.score}</div>
              </div>
            ))}
          </div>
        ) : <Muted>No evidence retrieved yet.</Muted>}
      </Collapsible>

      <Collapsible title="Selected SOPs" icon={<BookOpen size={14} />}>
        {tc?.selected_sop_ids?.length ? (
          <div className="flex flex-wrap gap-1">
            {tc.selected_sop_ids.map((id) => <span key={id} className="chip bg-brand-50 text-brand-700">{id}</span>)}
          </div>
        ) : <Muted>None selected yet.</Muted>}
      </Collapsible>

      <Collapsible title={`Data Sources (${profiles.length})`} icon={<Database size={14} />}>
        <div className="space-y-1 text-xs">
          {profiles.map((p) => (
            <div key={p.dataset_id} className="flex items-center justify-between">
              <span className="truncate text-ink-700">{p.dataset_name}</span>
              <span className="text-[10px] text-ink-400">{p.row_count} rows</span>
            </div>
          ))}
          {!profiles.length && <Muted>No datasets loaded.</Muted>}
        </div>
      </Collapsible>

      <Collapsible title={`Provenance / Audit (${audit.length})`} icon={<ScrollText size={14} />}>
        <div className="space-y-1 text-[11px]">
          {audit.slice(-8).reverse().map((e) => (
            <div key={e.event_id} className="border-l-2 border-brand-200 pl-2">
              <div className="text-ink-700"><span className="font-semibold">{e.agent}</span> · {e.action}</div>
              <div className="text-[10px] text-ink-400">{fmtTime(e.timestamp)}</div>
            </div>
          ))}
          {!audit.length && <Muted>No audit events yet.</Muted>}
          <Link to={`/studies/${run.run_id}/audit`} className="btn-ghost mt-1 inline-flex text-[11px]">
            View full audit trail →
          </Link>
        </div>
      </Collapsible>
    </aside>
  );
}

function EmptyRight() {
  return (
    <aside className="flex w-80 shrink-0 items-center justify-center border-l border-ink-200 bg-white p-4 text-center text-xs text-ink-400">
      Start a workspace to see study context, evidence, selected SOPs, data sources and provenance.
    </aside>
  );
}
function Row({ k, v }: { k: string; v: string }) { return <div className="flex justify-between gap-2"><span className="text-ink-400">{k}</span><span className="text-right text-ink-800">{v}</span></div>; }
function Muted({ children }: { children: React.ReactNode }) { return <div className="text-[11px] text-ink-400">{children}</div>; }
function fmtTime(t: string) { try { return new Date(t).toLocaleTimeString(); } catch { return t; } }