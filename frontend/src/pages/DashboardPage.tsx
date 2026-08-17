import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { Activity, CheckCircle2, Clock, FlaskConical, ScanSearch, Sparkles } from "lucide-react";
import { useApp } from "../store/app";
import { PageTransition } from "../components/primitives/PageTransition";
import { stateDot } from "../components/LeftNav";

export function DashboardPage() {
  const { newStudy, studies, refreshStudies, refreshHealth, health } = useApp();
  const navigate = useNavigate();

  useEffect(() => {
    refreshStudies();
    refreshHealth();
  }, [refreshStudies, refreshHealth]);

  const start = async (journey: "author" | "review") => {
    const r = await newStudy(journey);
    if (r) navigate(`/studies/${r.run_id}`);
  };

  const recent = studies.slice(0, 5);
  const active = studies.filter((s) => s.state !== "Approved").length;
  const awaiting = studies.filter((s) => s.state === "Awaiting Approval" || s.state === "Needs Revision").length;
  const approved = studies.filter((s) => s.state === "Approved").length;

  const kpis = [
    { label: "Active workspaces", value: active, icon: <Clock size={16} />, tone: "text-brand-600 bg-brand-50" },
    { label: "Awaiting approval", value: awaiting, icon: <Activity size={16} />, tone: "text-amber-600 bg-amber-50" },
    { label: "Approved", value: approved, icon: <CheckCircle2 size={16} />, tone: "text-emerald-600 bg-emerald-50" },
  ];

  return (
    <PageTransition>
      <main className="flex-1 overflow-y-auto">
        {/* hero */}
        <div className="bg-gradient-hero border-b border-ink-200 px-8 py-10">
          <div className="mx-auto max-w-5xl">
            <span className="chip bg-amber-100 text-amber-800">Synthetic / Illustrative PoC</span>
            <h1 className="mt-3 text-2xl font-bold text-ink-900">GraphGenie</h1>
            <p className="mt-1 max-w-2xl text-sm text-ink-600">
              AI-assisted scientific & business content authoring and assurance. Create evidence-grounded
              figures, or independently assure an existing report — with deterministic analytics, full
              provenance, and a human approval gate.
            </p>
            <div className="mt-4 flex gap-2">
              <button className="btn-primary" onClick={() => start("author")}>
                <FlaskConical size={15} /> New Authoring Study
              </button>
              <button className="btn-outline" onClick={() => start("review")}>
                <ScanSearch size={15} /> New Review / Assurance
              </button>
            </div>
          </div>
        </div>

        <div className="mx-auto max-w-5xl px-8 py-6">
          {/* KPI cards */}
          <div className="mb-6 grid gap-3 sm:grid-cols-3">
            {kpis.map((k, i) => (
              <motion.div
                key={k.label}
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0, transition: { delay: i * 0.06, type: "spring", stiffness: 320, damping: 26 } }}
                className="card p-4"
              >
                <div className="flex items-center gap-2">
                  <span className={`grid h-8 w-8 place-items-center rounded-lg ${k.tone}`}>{k.icon}</span>
                  <div>
                    <div className="text-2xl font-bold text-ink-900">{k.value}</div>
                    <div className="text-xs text-ink-500">{k.label}</div>
                  </div>
                </div>
              </motion.div>
            ))}
          </div>

          {/* health + recent activity */}
          <div className="grid gap-4 md:grid-cols-3">
            <div className="card p-4">
              <div className="section-title mb-2">Backend health</div>
              {health ? (
                <div className="space-y-1 text-xs">
                  <HealthRow k="status" v={health.status} ok={health.status === "ok"} />
                  <HealthRow k="llm provider" v={health.llm_provider ?? "?"} />
                  <HealthRow k="vector store" v={health.vector_store ?? "?"} />
                  <HealthRow k="embedding" v={health.embedding_provider ?? "?"} />
                </div>
              ) : (
                <div className="text-xs text-ink-400">Checking backend…</div>
              )}
            </div>

            <div className="md:col-span-2">
              <div className="mb-2 flex items-center gap-2">
                <Sparkles size={16} className="text-brand-600" />
                <h2 className="text-sm font-bold">Recent activity</h2>
                <span className="chip bg-ink-100 text-ink-600">{studies.length} workspaces</span>
              </div>
              <div className="card divide-y divide-ink-100">
                {recent.map((s) => (
                  <button
                    key={s.run_id}
                    onClick={() => navigate(`/studies/${s.run_id}`)}
                    className="flex w-full items-center gap-3 px-3 py-2.5 text-left hover:bg-brand-50/50"
                  >
                    {s.journey === "review" ? <ScanSearch size={15} className="text-ink-400" /> : <FlaskConical size={15} className="text-ink-400" />}
                    <div className="min-w-0 flex-1">
                      <div className="text-sm font-medium text-ink-800">{s.title || (s.journey === "review" ? "Review workspace" : "Authoring study")}</div>
                      <div className="text-[10px] text-ink-400">{s.journey} · {s.run_id}</div>
                    </div>
                    <span className="inline-flex items-center gap-1.5 text-xs text-ink-600">
                      <span className={`h-2 w-2 rounded-full ${stateDot(s.state)}`} /> {s.state}
                    </span>
                  </button>
                ))}
                {!recent.length && (
                  <div className="px-3 py-6 text-center text-sm text-ink-400">No workspaces yet — start one above.</div>
                )}
              </div>
            </div>
          </div>
        </div>
      </main>
    </PageTransition>
  );
}

function HealthRow({ k, v, ok }: { k: string; v: string; ok?: boolean }) {
  return (
    <div className="flex justify-between gap-2">
      <span className="text-ink-400">{k}</span>
      <span className="flex items-center gap-1.5 text-ink-800">
        {ok != null && <span className={`h-1.5 w-1.5 rounded-full ${ok ? "bg-emerald-500" : "bg-sev-critical"}`} />}
        {v}
      </span>
    </div>
  );
}