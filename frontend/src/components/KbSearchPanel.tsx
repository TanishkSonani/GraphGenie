import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import { Loader2, Search, X } from "lucide-react";
import { useApp } from "../store/app";
import type { Citation } from "../types/contracts";

/** RAG search panel — queries /api/kb/search and shows citation results. */
export function KbSearchPanel() {
  const { searchKb, kbResults, kbSearching, clearKbSearch } = useApp();
  const navigate = useNavigate();
  const [q, setQ] = useState("");
  const [topK, setTopK] = useState(5);

  const submit = (value: string) => {
    setQ(value);
    searchKb({ q: value, top_k: topK });
  };

  return (
    <div className="card p-3">
      <div className="section-title mb-2">Search the knowledge base (RAG)</div>
      <div className="flex items-center gap-2 rounded-lg border border-ink-300 bg-white px-2.5 py-1.5">
        <Search size={15} className="text-ink-400" />
        <input
          value={q}
          onChange={(e) => submit(e.target.value)}
          placeholder="e.g. error bars SE vs SD, analysis population denominator…"
          className="focus-ring flex-1 bg-transparent text-sm outline-none"
        />
        {kbSearching ? <Loader2 size={14} className="animate-spin text-brand-500" /> : q ? <button onClick={() => { setQ(""); clearKbSearch(); }}><X size={14} className="text-ink-400" /></button> : null}
      </div>
      <div className="mt-2 flex items-center gap-2 text-[11px] text-ink-500">
        <span>top_k</span>
        <select value={topK} onChange={(e) => setTopK(Number(e.target.value))} className="focus-ring rounded border border-ink-300 px-1 py-0.5">
          {[3, 5, 8, 12].map((n) => (
            <option key={n} value={n}>{n}</option>
          ))}
        </select>
        <span className="ml-auto">{kbResults.length} match(es)</span>
      </div>

      <div className="mt-2 space-y-1.5">
        <AnimatePresence mode="popLayout">
          {kbResults.map((c) => (
            <ResultCard key={`${c.document_id}-${c.section ?? c.excerpt.slice(0, 12)}`} c={c} onOpen={() => navigate(`/kb/${c.document_id}`)} />
          ))}
        </AnimatePresence>
        {!kbResults.length && q && !kbSearching && (
          <div className="rounded border border-ink-100 bg-ink-50/50 px-2 py-3 text-center text-xs text-ink-400">No matching documents.</div>
        )}
      </div>
    </div>
  );
}

function ResultCard({ c, onOpen }: { c: Citation; onOpen: () => void }) {
  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -4 }}
      transition={{ type: "spring", stiffness: 320, damping: 26 }}
      className="rounded-lg border border-ink-200 bg-white p-2"
    >
      <div className="flex items-center justify-between">
        <button onClick={onOpen} className="font-semibold text-brand-700 hover:underline">{c.document_id}{c.section ? ` · ${c.section}` : ""}</button>
        <span className="text-[10px] text-ink-400">score {c.score.toFixed(3)}</span>
      </div>
      <div className="text-[10px] text-ink-500">{c.title}</div>
      <p className="mt-1 line-clamp-3 text-[11px] text-ink-600">{c.excerpt}</p>
      <div className="mt-1 text-[10px] text-brand-700">why: {c.why_retrieved}</div>
    </motion.div>
  );
}