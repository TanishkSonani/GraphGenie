import { useEffect, useState } from "react";
import { Loader2, Lock, RefreshCw, Search, Save, CheckCircle2 } from "lucide-react";
import { useApp } from "../store/app";
import { api } from "../api/client";
import type { Policy, SettingsView } from "../types/settings";

const SEVERITIES = ["Critical", "High", "Medium", "Low", "Info"];
const CATEGORIES = ["Data Integrity", "Statistical", "Scientific", "Visual", "Cross-Content", "Standards"];
const PRESET_PALETTES: { name: string; colors: string[] }[] = [
  { name: "Okabe-Ito", colors: ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#56B4E9", "#E69F00"] },
  { name: "Graphite", colors: ["#111827", "#374151", "#6B7280", "#9CA3AF", "#D1D5DB"] },
  { name: "Clinical", colors: ["#1D4ED8", "#DB2777", "#059669", "#D97706", "#7C3AED"] },
];

function Field({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <label className="block">
      <span className="input-label">{label}</span>
      {children}
      {hint && <span className="mt-0.5 block text-[10px] text-ink-400">{hint}</span>}
    </label>
  );
}

function Select({ value, onChange, options }: { value: string; onChange: (v: string) => void; options: [string, string][] }) {
  return (
    <select className="input-field" value={value} onChange={(e) => onChange(e.target.value)}>
      {options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
    </select>
  );
}

function Toggle({ checked, onChange, label }: { checked: boolean; onChange: (v: boolean) => void; label: string }) {
  return (
    <button type="button" onClick={() => onChange(!checked)} className="flex items-center gap-2 text-xs">
      <span className={`relative h-5 w-9 rounded-full transition-colors ${checked ? "bg-brand-600" : "bg-ink-300"}`}>
        <span className={`absolute top-0.5 h-4 w-4 rounded-full bg-white shadow transition-all ${checked ? "left-4" : "left-0.5"}`} />
      </span>
      <span className="text-ink-700">{label}</span>
    </button>
  );
}

function MultiCheck({ options, selected, onToggle }: { options: string[]; selected: string[]; onToggle: (v: string) => void }) {
  return (
    <div className="flex flex-wrap gap-1">
      {options.map((o) => (
        <button key={o} type="button" onClick={() => onToggle(o)}
          className={`chip ${selected.includes(o) ? "bg-brand-50 text-brand-700 ring-1 ring-brand-300" : "bg-ink-100 text-ink-500"}`}>
          {selected.includes(o) && <CheckCircle2 size={11} />} {o}
        </button>
      ))}
    </div>
  );
}

function SaveButton({ saving, label = "Save", onClick }: { saving: boolean; label?: string; onClick: () => void }) {
  return (
    <button className="btn-primary mt-2" onClick={onClick} disabled={saving}>
      {saving ? <Loader2 size={14} className="animate-spin" /> : <Save size={14} />} {label}
    </button>
  );
}

// ─── LLM ─────────────────────────────────────────────────────────────────────

export function LlmSettingsForm({ settings }: { settings: SettingsView }) {
  const { patchSettings, settingsSaving, refreshHealth, pushToast } = useApp();
  const f = settings.fields;
  const [provider, setProvider] = useState(f.llm_provider);
  const [model, setModel] = useState(f.llm_model);
  const [base, setBase] = useState(f.llm_api_base ?? "");
  const [key, setKey] = useState("");
  const [timeout, setTimeout_] = useState(String(f.llm_timeout));

  useEffect(() => {
    setProvider(f.llm_provider); setModel(f.llm_model); setBase(f.llm_api_base ?? "");
    setTimeout_(String(f.llm_timeout)); setKey("");
  }, [f.llm_provider, f.llm_model, f.llm_api_base, f.llm_timeout]);

  const save = () => patchSettings({
    llm_provider: provider as SettingsView["fields"]["llm_provider"],
    llm_model: model, llm_api_base: base || null,
    llm_api_key: key || undefined, llm_timeout: Number(timeout) || undefined,
  }).then((ok) => ok && pushToast("success", "LLM settings saved", "Adapter rebuilt."));

  return (
    <div className="space-y-2.5 text-xs">
      <Field label="Provider" hint="offline = deterministic, credential-free demo mode.">
        <Select value={provider} onChange={(v) => setProvider(v as SettingsView["fields"]["llm_provider"])} options={[
          ["offline", "Offline (deterministic)"], ["openai", "OpenAI"], ["anthropic", "Anthropic"], ["openai_compatible", "OpenAI-compatible"],
        ]} />
      </Field>
      <Field label="Model"><input className="input-field" value={model} onChange={(e) => setModel(e.target.value)} /></Field>
      <Field label="API base" hint="Optional. Leave blank for provider default.">
        <input className="input-field" value={base} onChange={(e) => setBase(e.target.value)} placeholder="https://api.openai.com/v1" />
      </Field>
      <Field label="API key" hint={settings.llm_api_key_set ? "A key is currently set. Enter a new value to replace it (write-only, never echoed)." : "No key set. Read from .env by default."}>
        <input type="password" className="input-field" value={key} onChange={(e) => setKey(e.target.value)} placeholder={settings.llm_api_key_set ? "•••••••• (set)" : "sk-…"} />
      </Field>
      <Field label="Timeout (s)"><input type="number" className="input-field" value={timeout} onChange={(e) => setTimeout_(e.target.value)} /></Field>
      <div className="flex gap-2">
        <SaveButton saving={settingsSaving} onClick={save} />
        <button className="btn-outline mt-2" onClick={async () => { await refreshHealth(); pushToast("info", "Health refreshed", "See TopBar provider status."); }}>
          <RefreshCw size={14} /> Test connection
        </button>
      </div>
    </div>
  );
}

// ─── RAG / KB ────────────────────────────────────────────────────────────────

export function RagSettingsForm({ settings }: { settings: SettingsView }) {
  const { patchSettings, settingsSaving, reseedKb, pushToast, searchKb, kbResults, kbSearching } = useApp();
  const f = settings.fields;
  const [embProvider, setEmbProvider] = useState(f.embedding_provider);
  const [embModel, setEmbModel] = useState(f.embedding_model);
  const [embBase, setEmbBase] = useState(f.embedding_api_base ?? "");
  const [embKey, setEmbKey] = useState("");
  const [vstore, setVstore] = useState(f.vector_store);
  const [q, setQ] = useState("");

  useEffect(() => {
    setEmbProvider(f.embedding_provider); setEmbModel(f.embedding_model);
    setEmbBase(f.embedding_api_base ?? ""); setVstore(f.vector_store); setEmbKey("");
  }, [f.embedding_provider, f.embedding_model, f.embedding_api_base, f.vector_store]);

  const save = () => patchSettings({
    embedding_provider: embProvider as SettingsView["fields"]["embedding_provider"],
    embedding_model: embModel, embedding_api_base: embBase || null,
    embedding_api_key: embKey || undefined, vector_store: vstore as SettingsView["fields"]["vector_store"],
  }).then((ok) => ok && pushToast("success", "RAG settings saved", "Applies on next retrieval."));

  return (
    <div className="space-y-2.5 text-xs">
      <Field label="Embedding provider" hint="local = pure-Python TF-IDF (offline, deterministic).">
        <Select value={embProvider} onChange={(v) => setEmbProvider(v as SettingsView["fields"]["embedding_provider"])} options={[["local", "Local (TF-IDF)"], ["openai", "OpenAI"], ["none", "None"]]} />
      </Field>
      <Field label="Embedding model"><input className="input-field" value={embModel} onChange={(e) => setEmbModel(e.target.value)} /></Field>
      <Field label="Embedding API base"><input className="input-field" value={embBase} onChange={(e) => setEmbBase(e.target.value)} /></Field>
      <Field label="Embedding API key" hint={settings.embedding_api_key_set ? "A key is set (write-only)." : "No key set."}>
        <input type="password" className="input-field" value={embKey} onChange={(e) => setEmbKey(e.target.value)} placeholder={settings.embedding_api_key_set ? "•••••••• (set)" : "sk-…"} />
      </Field>
      <Field label="Vector store"><Select value={vstore} onChange={(v) => setVstore(v as SettingsView["fields"]["vector_store"])} options={[["local", "Local (JSON)"], ["chroma", "Chroma"], ["qdrant", "Qdrant"]]} /></Field>
      <SaveButton saving={settingsSaving} onClick={save} />
      <div className="my-2 border-t border-ink-100" />
      <div className="section-title">Rebuild index</div>
      <button className="btn-outline" onClick={() => reseedKb()}><RefreshCw size={14} /> Reseed knowledge base</button>
      <div className="mt-2 section-title">Search test</div>
      <div className="flex gap-1.5">
        <input className="input-field" value={q} onChange={(e) => setQ(e.target.value)} placeholder="query…" onKeyDown={(e) => e.key === "Enter" && searchKb({ q })} />
        <button className="btn-ghost" onClick={() => searchKb({ q })} disabled={kbSearching || !q.trim()}><Search size={14} /></button>
      </div>
      {kbSearching && <div className="text-[10px] text-ink-400">Searching…</div>}
      {!kbSearching && kbResults.length > 0 && <div className="text-[10px] text-ink-500">{kbResults.length} result(s) — see Knowledge Base page.</div>}
    </div>
  );
}

// ─── Viz defaults (frontend-only prefs) ──────────────────────────────────────

export function VizDefaultsForm() {
  const { pushToast } = useApp();
  const [chartType, setChartType] = useState("line");
  const [errorBar, setErrorBar] = useState("SD");
  const [palette, setPalette] = useState<string[]>(PRESET_PALETTES[0].colors);
  const [legend, setLegend] = useState("Cohort");

  useEffect(() => {
    try {
      const raw = localStorage.getItem("graphgenie.vizDefaults");
      if (raw) {
        const v = JSON.parse(raw);
        setChartType(v.chart_type ?? "line"); setErrorBar(v.error_bar ?? "SD");
        setPalette(v.palette ?? PRESET_PALETTES[0].colors); setLegend(v.legend_label ?? "Cohort");
      }
    } catch { /* ignore */ }
  }, []);

  const save = () => {
    localStorage.setItem("graphgenie.vizDefaults", JSON.stringify({
      chart_type: chartType, error_bar: errorBar, palette, legend_label: legend,
    }));
    pushToast("success", "Visualization defaults saved", "Applied as Figure Studio recompute defaults.");
  };

  return (
    <div className="space-y-2.5 text-xs">
      <Field label="Default chart type">
        <Select value={chartType} onChange={setChartType} options={[["line", "Line"], ["grouped_bar", "Grouped bar"]]} />
      </Field>
      <Field label="Default error bars">
        <Select value={errorBar} onChange={setErrorBar} options={[["SD", "SD"], ["SE", "SE"], ["none", "None"]]} />
      </Field>
      <Field label="Default palette">
        <div className="space-y-1">
          {PRESET_PALETTES.map((p) => (
            <button key={p.name} type="button" onClick={() => setPalette(p.colors)}
              className={`flex w-full items-center gap-2 rounded border px-2 py-1 text-left ${JSON.stringify(palette) === JSON.stringify(p.colors) ? "border-brand-500 bg-brand-50" : "border-ink-200 hover:bg-ink-50"}`}>
              <span className="flex">{p.colors.slice(0, 6).map((c) => <span key={c} className="h-3 w-3" style={{ background: c }} />)}</span>
              <span className="text-ink-700">{p.name}</span>
            </button>
          ))}
        </div>
      </Field>
      <Field label="Default legend label"><input className="input-field" value={legend} onChange={(e) => setLegend(e.target.value)} /></Field>
      <p className="text-[10px] text-ink-400">Stored locally in your browser; sent as the initial Figure Studio values. Backend is not changed.</p>
      <SaveButton saving={false} onClick={save} />
    </div>
  );
}

// ─── Policy ──────────────────────────────────────────────────────────────────

export function PolicyForm({ policy }: { policy: Policy }) {
  const { patchPolicy, policySaving, pushToast } = useApp();
  const [block, setBlock] = useState<string[]>(policy.block_approval_on_severity);
  const [autoFix, setAutoFix] = useState(policy.auto_fix_enabled);
  const [smeCats, setSmeCats] = useState<string[]>(policy.require_sme_review_categories);
  const [minSev, setMinSev] = useState(policy.min_severity_to_report);
  const [reval, setReval] = useState(policy.revalidation_mode);

  useEffect(() => {
    setBlock(policy.block_approval_on_severity); setAutoFix(policy.auto_fix_enabled);
    setSmeCats(policy.require_sme_review_categories); setMinSev(policy.min_severity_to_report);
    setReval(policy.revalidation_mode);
  }, [policy]);

  const toggle = (arr: string[], v: string) => arr.includes(v) ? arr.filter((x) => x !== v) : [...arr, v];

  const save = () => {
    if (!block.length) { pushToast("error", "Select at least one blocking severity", "Approval must be gated."); return; }
    patchPolicy({
      block_approval_on_severity: block, auto_fix_enabled: autoFix,
      require_sme_review_categories: smeCats, min_severity_to_report: minSev, revalidation_mode: reval,
    }).then((ok) => ok && pushToast("success", "Policy saved", "Approval gate updated."));
  };

  return (
    <div className="space-y-2.5 text-xs">
      <Field label="Severities that block approval" hint="Open findings at these severities block the human approval gate until resolved.">
        <MultiCheck options={SEVERITIES} selected={block} onToggle={(v) => setBlock((a) => toggle(a, v))} />
      </Field>
      <div className="rounded-lg border border-ink-100 bg-ink-50/50 px-2.5 py-2">
        <Toggle checked={autoFix} onChange={setAutoFix} label="Enable safe auto-fixable corrections" />
      </div>
      <Field label="Categories requiring SME review" hint="Findings in these categories need subject-matter-expert sign-off (UI hint).">
        <MultiCheck options={CATEGORIES} selected={smeCats} onToggle={(v) => setSmeCats((a) => toggle(a, v))} />
      </Field>
      <Field label="Minimum severity to report" hint="Findings below this are filtered out of the ranked list.">
        <Select value={minSev} onChange={setMinSev} options={SEVERITIES.map((s) => [s, s])} />
      </Field>
      <Field label="Revalidation mode" hint="reconcile carries forward accepted fixes; rerun starts fresh.">
        <Select value={reval} onChange={(v) => setReval(v as "reconcile" | "rerun")} options={[["reconcile", "Reconcile (carry forward)"], ["rerun", "Rerun (fresh)"]]} />
      </Field>
      <div className="flex items-center gap-2 rounded-lg bg-emerald-50 px-2.5 py-2 text-[11px] text-emerald-800">
        <Lock size={12} /> Publication requires human approval — this invariant is always on and cannot be disabled.
      </div>
      <SaveButton saving={policySaving} onClick={save} />
    </div>
  );
}