import { NavLink, useNavigate } from "react-router-dom";
import {
  BookOpen, Clock, FileSearch, FlaskConical, Home, Plus, ScanSearch, Settings, Sliders,
} from "lucide-react";
import { useApp } from "../store/app";

export function LeftNav() {
  const { newStudy, studies, run, health } = useApp();
  const navigate = useNavigate();

  const start = async (journey: "author" | "review") => {
    const r = await newStudy(journey);
    if (r) navigate(`/studies/${r.run_id}`);
  };

  const convTo = run ? `/studies/${run.run_id}` : "/";

  return (
    <nav className="flex w-60 shrink-0 flex-col border-r border-ink-200 bg-white">
      <div className="p-3">
        <button className="btn-primary w-full" onClick={() => start("author")}>
          <Plus size={15} /> New Authoring Study
        </button>
        <button className="btn-outline mt-2 w-full" onClick={() => start("review")}>
          <ScanSearch size={15} /> New Review / Assurance
        </button>
      </div>

      <div className="px-3">
        <div className="section-title mb-1">Navigate</div>
        <NavItem to={convTo} icon={<Home size={16} />} label="Dashboard" end />
        <NavItem to={convTo} icon={<FlaskConical size={16} />} label="Conversation" />
        <NavItem to="/kb" icon={<BookOpen size={16} />} label="Knowledge Base" />
        <NavItem to="/studies" icon={<Clock size={16} />} label="Studies & Reviews" />
        <NavItem to="/settings" icon={<Settings size={16} />} label="Settings & Policy" />
      </div>

      <div className="mt-3 flex-1 overflow-y-auto px-3">
        <div className="section-title mb-1">Workspaces</div>
        {studies.length === 0 && <div className="px-2 py-1 text-xs text-ink-400">No workspaces yet.</div>}
        {studies.map((s) => (
          <NavLink
            key={s.run_id}
            to={`/studies/${s.run_id}`}
            className={({ isActive }) => `nav-item w-full text-left ${isActive ? "active" : ""}`}
          >
            {s.journey === "review" ? <FileSearch size={15} /> : <FlaskConical size={15} />}
            <span className="min-w-0 flex-1 truncate">{s.title || (s.journey === "review" ? "Review workspace" : "Authoring study")}</span>
            <span className={`h-2 w-2 rounded-full ${stateDot(s.state)}`} />
          </NavLink>
        ))}
      </div>

      <div className="border-t border-ink-100 p-3 text-[10px] text-ink-400">
        {run?.figures.length ? (
          <div className="mb-1">
            <Sliders size={11} className="mr-1 inline" />
            {run.figures.length} figure(s) · open via figure card
          </div>
        ) : null}
        Provider: {health?.llm_provider ?? "offline"} · {health?.vector_store ?? "local"} · deterministic demo mode
      </div>
    </nav>
  );
}

function NavItem({ to, icon, label, end }: { to: string; icon: React.ReactNode; label: string; end?: boolean }) {
  return (
    <NavLink to={to} end={end} className={({ isActive }) => `nav-item w-full text-left ${isActive ? "active" : ""}`}>
      {icon} {label}
    </NavLink>
  );
}

export function stateDot(state?: string): string {
  if (!state) return "bg-ink-300";
  if (state === "Approved") return "bg-emerald-500";
  if (state === "Needs Revision" || state === "Critical Finding") return "bg-sev-critical";
  if (state === "Needs Your Input") return "bg-amber-500";
  if (state === "Awaiting Approval") return "bg-sky-500";
  return "bg-brand-500";
}