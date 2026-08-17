import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Clock, FileSearch, FlaskConical, Search } from "lucide-react";
import { useApp } from "../store/app";
import { PageTransition } from "../components/primitives/PageTransition";
import { stateDot } from "../components/LeftNav";

export function StudiesPage() {
  const { studies, refreshStudies } = useApp();
  const navigate = useNavigate();
  const [filter, setFilter] = useState("");

  useEffect(() => {
    refreshStudies();
  }, [refreshStudies]);

  const filtered = studies.filter((s) => {
    const q = filter.toLowerCase();
    return !q || (s.title ?? "").toLowerCase().includes(q) || (s.run_id ?? "").toLowerCase().includes(q) || (s.journey ?? "").includes(q);
  });

  return (
    <PageTransition>
      <main className="flex-1 overflow-y-auto p-6">
        <div className="mx-auto max-w-4xl">
          <div className="mb-3 flex items-center gap-2">
            <Clock size={18} className="text-brand-600" />
            <h2 className="text-base font-bold">Studies & Reviews</h2>
            <span className="chip bg-ink-100 text-ink-600">{studies.length} workspaces</span>
            <div className="ml-auto flex items-center gap-1.5 rounded-lg border border-ink-300 bg-white px-2 py-1">
              <Search size={13} className="text-ink-400" />
              <input
                value={filter}
                onChange={(e) => setFilter(e.target.value)}
                placeholder="Filter…"
                className="focus-ring w-40 bg-transparent text-xs outline-none"
              />
            </div>
          </div>
          <div className="card overflow-hidden">
            <table className="w-full text-sm">
              <thead className="bg-ink-50 text-left text-[11px] uppercase tracking-wide text-ink-400">
                <tr>
                  <th className="px-3 py-2">Type</th>
                  <th className="px-3 py-2">Title / ID</th>
                  <th className="px-3 py-2">State</th>
                  <th className="px-3 py-2">Updated</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-ink-100">
                {filtered.map((s) => (
                  <tr
                    key={s.run_id}
                    onClick={() => navigate(`/studies/${s.run_id}`)}
                    className="cursor-pointer hover:bg-brand-50/50"
                  >
                    <td className="px-3 py-2">
                      <span className="inline-flex items-center gap-1 text-ink-600">
                        {s.journey === "review" ? <FileSearch size={14} /> : <FlaskConical size={14} />}
                        {s.journey}
                      </span>
                    </td>
                    <td className="px-3 py-2">
                      <div className="font-medium text-ink-800">{s.title || (s.journey === "review" ? "Review workspace" : "Authoring study")}</div>
                      <div className="text-[10px] text-ink-400">{s.run_id}</div>
                    </td>
                    <td className="px-3 py-2">
                      <span className="inline-flex items-center gap-1.5">
                        <span className={`h-2 w-2 rounded-full ${stateDot(s.state)}`} /> {s.state}
                      </span>
                    </td>
                    <td className="px-3 py-2 text-xs text-ink-400">{s.updated_at ?? "—"}</td>
                  </tr>
                ))}
                {!filtered.length && (
                  <tr>
                    <td colSpan={4} className="px-3 py-6 text-center text-sm text-ink-400">
                      No workspaces match.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      </main>
    </PageTransition>
  );
}