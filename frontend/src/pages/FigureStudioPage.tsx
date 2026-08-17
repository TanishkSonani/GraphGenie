import { useEffect, useMemo, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { motion } from "framer-motion";
import { ArrowLeft, Loader2, Play, RefreshCw, Sliders, TriangleAlert } from "lucide-react";
import { useApp } from "../store/app";
import { api } from "../api/client";
import { PageTransition } from "../components/primitives/PageTransition";
import { FigureChart } from "../components/charts/FigureChart";
import type { FigureSpec } from "../types/contracts";
import type { RecomputeFigureParams, VizDefaults } from "../types/settings";

const PRESET_PALETTES: { name: string; colors: string[] }[] = [
  { name: "Okabe-Ito", colors: ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#56B4E9", "#E69F00"] },
  { name: "Graphite", colors: ["#111827", "#374151", "#6B7280", "#9CA3AF", "#D1D5DB"] },
  { name: "Clinical", colors: ["#1D4ED8", "#DB2777", "#059669", "#D97706", "#7C3AED"] },
  { name: "Muted", colors: ["#475569", "#0F766E", "#B45309", "#7E22CE", "#0369A1"] },
];

const DEFAULT_VIZ: VizDefaults = {
  chart_type: "line", error_bar: "SD",
  palette: PRESET_PALETTES[0].colors, legend_label: "Cohort",
};

function loadVizDefaults(): VizDefaults {
  try {
    const raw = localStorage.getItem("graphgenie.vizDefaults");
    if (raw) return { ...DEFAULT_VIZ, ...JSON.parse(raw) };
  } catch { /* ignore */ }
  return DEFAULT_VIZ;
}

function saveVizDefaults(v: VizDefaults) {
  try { localStorage.setItem("graphgenie.vizDefaults", JSON.stringify(v)); } catch { /* ignore */ }
}

export function FigureStudioPage() {
  const { runId, figureId } = useParams<{ runId: string; figureId: string }>();
  const { run, loadRun, setRun, call, pushToast, loading } = useApp();

  useEffect(() => {
    if (runId && run?.run_id !== runId) loadRun(runId);
  }, [runId, run?.run_id, loadRun]);

  const figure = useMemo(() => run?.figures.find((f) => f.figure_id === figureId), [run, figureId]);

  // derive cohort / timepoint options from the deterministic source rows
  const options = useMemo(() => {
    const rows = (figure?.data ?? []) as Record<string, unknown>[];
    const cohorts = Array.from(new Set(rows.map((r) => String(r["cohort"])).filter(Boolean)));
    const timepoints = Array.from(new Set(rows.map((r) => String(r["timepoint"])).filter(Boolean)));
    return { cohorts, timepoints };
  }, [figure]);

  const defaults = loadVizDefaults();
  const [chartType, setChartType] = useState<"line" | "grouped_bar">(defaults.chart_type);
  const [errorBar, setErrorBar] = useState<"SD" | "SE" | "none">(defaults.error_bar);
  const [palette, setPalette] = useState<string[]>(defaults.palette);
  const [title, setTitle] = useState("");
  const [xLabel, setXLabel] = useState("");
  const [yLabel, setYLabel] = useState("");
  const [yUnit, setYUnit] = useState("");
  const [legendLabel, setLegendLabel] = useState(defaults.legend_label);
  const [annotations, setAnnotations] = useState("");
  const [selectedCohorts, setSelectedCohorts] = useState<string[]>([]);
  const [selectedTimepoints, setSelectedTimepoints] = useState<string[]>([]);
  const [recomputing, setRecomputing] = useState(false);

  // sync local form from the figure whenever it changes (e.g. after recompute)
  useEffect(() => {
    if (!figure) return;
    setTitle(figure.title);
    setXLabel(figure.x_label ?? "");
    setYLabel(figure.y_label ?? "");
    setYUnit(figure.y_unit ?? "");
    setLegendLabel(figure.legend_label ?? defaults.legend_label);
    setAnnotations(figure.annotations.join("\n"));
    setChartType((figure.chart_type as "line" | "grouped_bar") === "grouped_bar" ? "grouped_bar" : "line");
    setErrorBar((["SD", "SE", "none"].includes(figure.error_bar ?? "") ? figure.error_bar : "SD") as "SD" | "SE" | "none");
    setSelectedCohorts([]);
    setSelectedTimepoints([]);
  }, [figure?.figure_id]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!runId || !figureId) return null;

  // warn if user picks SE while the source rows define no SE (honest error bars)
  const seUndefined = errorBar === "SE" && !!figure && !hasSe(figure);

  const buildParams = (): RecomputeFigureParams => ({
    figure_id: figureId,
    chart_type: chartType,
    error_bar: errorBar,
    palette,
    title: title.trim() || undefined,
    x_label: xLabel.trim() || undefined,
    y_label: yLabel.trim() || undefined,
    y_unit: yUnit.trim() || undefined,
    legend_label: legendLabel.trim() || undefined,
    annotations: annotations.split("\n").map((s) => s.trim()).filter(Boolean),
    cohorts: selectedCohorts.length ? selectedCohorts : undefined,
    timepoints: selectedTimepoints.length ? selectedTimepoints : undefined,
  });

  const recompute = async () => {
    if (!runId) return;
    // persist viz defaults for next time
    saveVizDefaults({ chart_type: chartType, error_bar: errorBar, palette, legend_label: legendLabel });
    if (seUndefined) {
      pushToast("info", "SE not defined in source", "Recompute will mark error bars undefined; re-run assurance to re-flag AF-001.");
    }
    setRecomputing(true);
    try {
      const r = await api.recomputeFigure(runId, buildParams());
      setRun(r);
      pushToast("success", "Figure recomputed", "Render rebuilt from deterministic source rows.");
    } catch (e) {
      pushToast("error", "Recompute failed", String(e));
    } finally {
      setRecomputing(false);
    }
  };

  const rerunAssurance = async () => {
    if (!runId) return;
    await call(() => api.run(runId));
    pushToast("info", "Assurance re-run", "AF-001/AF-002 re-evaluated against the new render.");
  };

  return (
    <PageTransition>
      <main className="flex-1 overflow-y-auto p-6">
        <div className="mx-auto max-w-5xl">
          <Link to={`/studies/${runId}`} className="btn-ghost mb-3 -ml-2 text-xs">
            <ArrowLeft size={14} /> Back to workspace
          </Link>
          <div className="mb-3 flex items-center gap-2">
            <Sliders size={18} className="text-brand-600" />
            <h2 className="text-base font-bold">Figure Studio</h2>
            <span className="chip bg-ink-100 text-ink-600">{figureId}</span>
            <span className="chip bg-amber-100 text-amber-800">Synthetic / illustrative</span>
          </div>

          {!figure ? (
            <div className="card p-6 text-center text-sm text-ink-400">Figure not found.</div>
          ) : (
            <div className="grid gap-3 md:grid-cols-3">
              {/* preview */}
              <motion.div
                key={figure.figure_id + (figure as FigureSpec).title}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0, transition: { type: "spring", stiffness: 320, damping: 26 } }}
                className="card p-3 md:col-span-2"
              >
                <FigureChart figure={figure} />
                <div className="mt-2 flex flex-wrap gap-1 text-[10px] text-ink-400">
                  <span className="chip bg-ink-100 text-ink-600">{figure.chart_type}</span>
                  <span className="chip bg-ink-100 text-ink-600">error bars: {figure.error_bar ?? "none"}</span>
                  <span className={`chip ${figure.error_bar_defined ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-800"}`}>
                    {figure.error_bar_defined ? "error bars defined" : "error bars undefined"}
                  </span>
                  {!hasSe(figure) && figure.error_bar === "SE" && (
                    <span className="chip bg-sev-critical/20 text-sev-critical">AF-001 risk</span>
                  )}
                </div>
                <p className="mt-2 text-[10px] text-ink-400">
                  Recompute rebuilds the render from the deterministic source rows only — no recalculation, no LLM.
                  Approval gate is preserved; re-run assurance to re-evaluate findings.
                </p>
              </motion.div>

              {/* controls */}
              <div className="card p-3">
                <div className="section-title mb-2">Customize</div>
                <div className="space-y-3 text-xs">
                  <Field label="Chart type">
                    <Seg options={[["line", "Line"], ["grouped_bar", "Grouped bar"]]} value={chartType} onChange={(v) => setChartType(v as "line" | "grouped_bar")} />
                  </Field>

                  <Field label="Error bars">
                    <Seg options={[["SD", "SD"], ["SE", "SE"], ["none", "None"]]} value={errorBar} onChange={(v) => setErrorBar(v as "SD" | "SE" | "none")} />
                    {seUndefined && (
                      <div className="mt-1 flex items-start gap-1 rounded bg-amber-50 px-1.5 py-1 text-[10px] text-amber-800">
                        <TriangleAlert size={12} className="mt-0.5 shrink-0" />
                        SE is not defined in the source data — recompute will mark error bars undefined (honest).
                      </div>
                    )}
                  </Field>

                  {options.cohorts.length > 0 && (
                    <Field label={`Cohorts (${selectedCohorts.length || "all"})`}>
                      <MultiChips options={options.cohorts} selected={selectedCohorts} onToggle={(c) =>
                        setSelectedCohorts((s) => s.includes(c) ? s.filter((x) => x !== c) : [...s, c])} />
                    </Field>
                  )}

                  {options.timepoints.length > 0 && (
                    <Field label={`Timepoints (${selectedTimepoints.length || "all"})`}>
                      <MultiChips options={options.timepoints} selected={selectedTimepoints} onToggle={(t) =>
                        setSelectedTimepoints((s) => s.includes(t) ? s.filter((x) => x !== t) : [...s, t])} />
                    </Field>
                  )}

                  <Field label="Palette">
                    <div className="space-y-1">
                      {PRESET_PALETTES.map((p) => (
                        <button key={p.name} onClick={() => setPalette(p.colors)}
                          className={`flex w-full items-center gap-2 rounded border px-2 py-1 text-left ${palette === p.colors ? "border-brand-500 bg-brand-50" : "border-ink-200 hover:bg-ink-50"}`}>
                          <span className="flex">
                            {p.colors.slice(0, 6).map((c) => <span key={c} className="h-3 w-3" style={{ background: c }} />)}
                          </span>
                          <span className="text-ink-700">{p.name}</span>
                        </button>
                      ))}
                    </div>
                  </Field>

                  <Field label="Title"><input className="input-field" value={title} onChange={(e) => setTitle(e.target.value)} /></Field>
                  <div className="grid grid-cols-2 gap-2">
                    <Field label="X label"><input className="input-field" value={xLabel} onChange={(e) => setXLabel(e.target.value)} /></Field>
                    <Field label="Y label"><input className="input-field" value={yLabel} onChange={(e) => setYLabel(e.target.value)} /></Field>
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    <Field label="Y unit"><input className="input-field" value={yUnit} onChange={(e) => setYUnit(e.target.value)} /></Field>
                    <Field label="Legend"><input className="input-field" value={legendLabel} onChange={(e) => setLegendLabel(e.target.value)} /></Field>
                  </div>
                  <Field label="Annotations (one per line)">
                    <textarea className="input-field min-h-[60px] font-mono" value={annotations} onChange={(e) => setAnnotations(e.target.value)} />
                  </Field>

                  <div className="flex gap-2 pt-1">
                    <button className="btn-primary flex-1" onClick={recompute} disabled={recomputing || loading}>
                      {recomputing ? <Loader2 size={14} className="animate-spin" /> : <RefreshCw size={14} />} Recompute
                    </button>
                    <button className="btn-outline" onClick={rerunAssurance} disabled={loading} title="Re-run assurance against the new render">
                      <Play size={14} /> Re-run assurance
                    </button>
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      </main>
    </PageTransition>
  );
}

function hasSe(figure: FigureSpec): boolean {
  const rows = (figure.data ?? []) as Record<string, unknown>[];
  return rows.some((r) => r["se"] != null);
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1 block text-[10px] font-semibold uppercase tracking-wide text-ink-500">{label}</span>
      {children}
    </label>
  );
}

function Seg({ options, value, onChange }: { options: [string, string][]; value: string; onChange: (v: string) => void }) {
  return (
    <div className="flex rounded-lg border border-ink-200 p-0.5">
      {options.map(([v, label]) => (
        <button key={v} onClick={() => onChange(v)}
          className={`flex-1 rounded-md px-2 py-1 text-[11px] ${value === v ? "bg-brand-600 text-white" : "text-ink-600 hover:bg-ink-100"}`}>
          {label}
        </button>
      ))}
    </div>
  );
}

function MultiChips({ options, selected, onToggle }: { options: string[]; selected: string[]; onToggle: (v: string) => void }) {
  return (
    <div className="flex flex-wrap gap-1">
      {options.map((o) => (
        <button key={o} onClick={() => onToggle(o)}
          className={`chip ${selected.includes(o) || selected.length === 0 ? "bg-brand-50 text-brand-700 ring-1 ring-brand-300" : "bg-ink-100 text-ink-500"}`}>
          {o}
        </button>
      ))}
    </div>
  );
}