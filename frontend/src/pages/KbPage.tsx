import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { BookOpen } from "lucide-react";
import { useApp } from "../store/app";
import { PageTransition } from "../components/primitives/PageTransition";
import { KbSearchPanel } from "../components/KbSearchPanel";

export function KbPage() {
  const { kbDocs, refreshKb } = useApp();
  const navigate = useNavigate();

  useEffect(() => {
    refreshKb();
  }, [refreshKb]);

  return (
    <PageTransition>
      <main className="flex-1 overflow-y-auto p-6">
        <div className="mx-auto max-w-4xl">
          <div className="mb-3 flex items-center gap-2">
            <BookOpen size={18} className="text-brand-600" />
            <h2 className="text-base font-bold">Knowledge Base</h2>
            <span className="chip bg-ink-100 text-ink-600">{kbDocs.length} documents</span>
            <span className="ml-auto text-xs text-ink-400">SOPs · standards · guides · articles (synthetic / illustrative)</span>
          </div>
          <div className="mb-4">
            <KbSearchPanel />
          </div>
          <div className="grid gap-2 md:grid-cols-2">
            {kbDocs.map((d) => (
              <button
                key={d.document_id}
                onClick={() => navigate(`/kb/${d.document_id}`)}
                className="card p-3 text-left hover:shadow-md transition-shadow"
              >
                <div className="flex items-center justify-between">
                  <span className="chip bg-brand-50 text-brand-700">{d.document_id}</span>
                  <span className="text-[10px] text-ink-400">{d.document_type}</span>
                </div>
                <div className="mt-1.5 text-sm font-semibold text-ink-900">{d.title}</div>
                {d.abstract && <div className="mt-1 text-xs text-ink-500 line-clamp-3">{d.abstract}</div>}
                <div className="mt-2 flex flex-wrap gap-1">
                  {d.tags.map((t) => (
                    <span key={t} className="chip bg-ink-100 text-ink-600">{t}</span>
                  ))}
                </div>
                <div className="mt-2 text-[10px] text-ink-400">
                  v{d.version} · effective {d.effective_date} · {d.status} · {d.sections.length} sections
                </div>
              </button>
            ))}
            {!kbDocs.length && <div className="text-sm text-ink-400">Loading knowledge base…</div>}
          </div>
        </div>
      </main>
    </PageTransition>
  );
}