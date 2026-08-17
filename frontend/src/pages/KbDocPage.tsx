import { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { ArrowLeft, BookOpen } from "lucide-react";
import { api } from "../api/client";
import { PageTransition } from "../components/primitives/PageTransition";
import { SkeletonCard } from "../components/primitives/Skeleton";

interface KbDocFull {
  document_id: string;
  title: string;
  document_type: string;
  version: string;
  effective_date: string;
  status: string;
  scope: string;
  tags: string[];
  abstract?: string | null;
  is_synthetic: boolean;
  sections: { heading: string; body: string }[];
}

export function KbDocPage() {
  const { docId } = useParams<{ docId: string }>();
  const [doc, setDoc] = useState<KbDocFull | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    api
      .kbDocument(docId!)
      .then((r) => alive && setDoc(r as unknown as KbDocFull))
      .catch(() => alive && setDoc(null))
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
    };
  }, [docId]);

  return (
    <PageTransition>
      <main className="flex-1 overflow-y-auto p-6">
        <div className="mx-auto max-w-3xl">
          <Link to="/kb" className="btn-ghost mb-3 -ml-2 text-xs">
            <ArrowLeft size={14} /> Back to Knowledge Base
          </Link>
          {loading ? (
            <div className="space-y-2">
              <SkeletonCard />
              <SkeletonCard />
            </div>
          ) : !doc ? (
            <div className="card p-6 text-center text-sm text-ink-400">Document not found.</div>
          ) : (
            <article className="card p-5">
              <div className="flex items-center justify-between">
                <span className="chip bg-brand-50 text-brand-700">{doc.document_id}</span>
                <span className="text-[10px] text-ink-400">{doc.document_type}</span>
              </div>
              <h1 className="mt-2 flex items-center gap-2 text-lg font-bold text-ink-900">
                <BookOpen size={18} className="text-brand-600" /> {doc.title}
              </h1>
              {doc.is_synthetic && (
                <div className="mt-2 chip bg-amber-100 text-amber-800">Synthetic / illustrative</div>
              )}
              {doc.abstract && <p className="mt-2 text-sm text-ink-600">{doc.abstract}</p>}
              <div className="mt-2 text-[11px] text-ink-400">
                v{doc.version} · effective {doc.effective_date} · {doc.status}
              </div>
              <div className="mt-2 flex flex-wrap gap-1">
                {doc.tags.map((t) => (
                  <span key={t} className="chip bg-ink-100 text-ink-600">{t}</span>
                ))}
              </div>
              <div className="mt-3 rounded-lg bg-ink-50 p-2 text-xs text-ink-600">
                <span className="font-semibold">Scope: </span>{doc.scope}
              </div>
              <div className="mt-4 space-y-3">
                {doc.sections.map((s, i) => (
                  <section key={i}>
                    <h3 className="text-sm font-semibold text-ink-800">{s.heading}</h3>
                    <p className="mt-0.5 whitespace-pre-line text-sm text-ink-600">{s.body}</p>
                  </section>
                ))}
              </div>
            </article>
          )}
        </div>
      </main>
    </PageTransition>
  );
}