import { useMemo } from "react";
import type { FigureSpec } from "../../types/contracts";

const PALETTE = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#56B4E9", "#E69F00"];
const DASH: Record<string, string | undefined> = { solid: undefined, dash: "4 3", dot: "1 3", dashdot: "5 2 1 2", longdash: "8 3" };

interface Trace {
  type?: string;
  name?: string;
  x?: (string | number)[];
  y?: (number | null)[];
  error_y?: { array?: (number | null)[]; visible?: boolean };
  marker?: { color?: string; symbol?: string };
  line?: { color?: string; dash?: string; width?: number };
}

/**
 * Deterministic SVG renderer for the Plotly-format figure spec produced by the
 * backend. No external chart dependency — the spec is the single source of
 * truth, so rendering is reproducible.
 */
export function FigureChart({ figure }: { figure: FigureSpec }) {
  const spec = figure.render_spec as { data?: Trace[]; layout?: Record<string, unknown> };
  const traces = spec.data ?? [];
  const layout = spec.layout ?? {};
  const title = (layout.title as { text?: string })?.text ?? figure.title;
  const xTitle = (layout.xaxis as { title?: { text?: string } })?.title?.text ?? "";
  const yTitle = (layout.yaxis as { title?: { text?: string } })?.title?.text ?? "";

  const W = 640, H = 360, M = { l: 56, r: 16, t: 40, b: 48 };
  const plotW = W - M.l - M.r, plotH = H - M.t - M.b;

  const { xScale, yScale, xTicks, yTicks, xCat } = useMemo(() => {
    const allY: number[] = [];
    traces.forEach((t) => (t.y ?? []).forEach((v) => v != null && allY.push(v as number)));
    (traces[0]?.error_y?.array ?? []).forEach((e) => e != null && allY.push((traces[0]?.y?.[0] ?? 0) as number));
    // include error bars in range
    traces.forEach((t) => {
      const ys = t.y ?? [];
      const errs = t.error_y?.array ?? [];
      ys.forEach((v, i) => {
        if (v == null) return;
        const e = (errs[i] as number) ?? 0;
        allY.push((v as number) - e, (v as number) + e);
      });
    });
    let yMin = Math.min(0, ...allY), yMax = Math.max(...allY, 0.1);
    const pad = (yMax - yMin) * 0.1 || 1;
    yMin -= pad; yMax += pad;

    const xs = (traces[0]?.x ?? []).map(String);
    const xCat = xs.length ? xs : [];
    const xScale = (x: string | number) => {
      const idx = xCat.indexOf(String(x));
      return idx < 0 ? 0 : M.l + (idx / Math.max(1, xCat.length - 1)) * plotW;
    };
    const yScale = (y: number) => M.t + plotH - ((y - yMin) / (yMax - yMin || 1)) * plotH;
    const yTicks = makeTicks(yMin, yMax, 5);
    return { xScale, yScale, xTicks: xCat, yTicks, xCat };
  }, [traces, plotW, plotH, M.l, M.t]);

  const isBar = traces.some((t) => t.type === "bar");

  return (
    <div className="w-full overflow-hidden">
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-auto" role="img" aria-label={title}>
        {/* title */}
        <text x={W / 2} y={20} textAnchor="middle" className="fill-ink-800" style={{ fontSize: 14, fontWeight: 600 }}>{title}</text>

        {/* axes */}
        <line x1={M.l} y1={M.t} x2={M.l} y2={M.t + plotH} stroke="#9CA3AF" />
        <line x1={M.l} y1={M.t + plotH} x2={M.l + plotW} y2={M.t + plotH} stroke="#9CA3AF" />

        {/* y grid + ticks */}
        {yTicks.map((t, i) => (
          <g key={i}>
            <line x1={M.l} y1={yScale(t)} x2={M.l + plotW} y2={yScale(t)} stroke="#E5E7EB" />
            <text x={M.l - 8} y={yScale(t) + 4} textAnchor="end" className="fill-ink-500" style={{ fontSize: 10 }}>{fmt(t)}</text>
          </g>
        ))}
        {/* x ticks */}
        {xTicks.map((t, i) => (
          <text key={i} x={xScale(t)} y={M.t + plotH + 16} textAnchor="middle" className="fill-ink-500" style={{ fontSize: 10 }}>{t}</text>
        ))}

        {/* zero line */}
        {yScale(0) > M.t && yScale(0) < M.t + plotH && (
          <line x1={M.l} y1={yScale(0)} x2={M.l + plotW} y2={yScale(0)} stroke="#9CA3AF" strokeDasharray="2 2" />
        )}

        {/* traces */}
        {traces.map((t, ti) => {
          const color = t.line?.color ?? t.marker?.color ?? PALETTE[ti % PALETTE.length];
          const ys = t.y ?? []; const xs = t.x ?? [];
          if (isBar) {
            const bw = plotW / Math.max(1, xs.length) * 0.6;
            return (
              <g key={ti}>
                {ys.map((v, i) => v == null ? null : (
                  <rect key={i} x={xScale(xs[i]) - bw / 2} y={yScale(v as number)}
                    width={bw} height={Math.max(0, yScale(0) - yScale(v as number))} fill={color} opacity={0.85} rx={3} />
                ))}
              </g>
            );
          }
          const pts = xs.map((x, i) => ({ x: xScale(x), y: ys[i] == null ? null : yScale(ys[i] as number) }));
          const path = pts.filter((p) => p.y != null).map((p, i) => `${i === 0 ? "M" : "L"}${p.x},${p.y}`).join(" ");
          return (
            <g key={ti}>
              {path && <path d={path} fill="none" stroke={color} strokeWidth={t.line?.width ?? 2.5}
                strokeDasharray={DASH[t.line?.dash ?? "solid"]} strokeLinejoin="round" strokeLinecap="round" />}
              {/* error bars */}
              {(t.error_y?.array ?? []).map((e, i) => {
                if (e == null || ys[i] == null) return null;
                const cx = xScale(xs[i]); const cy = yScale(ys[i] as number);
                const top = yScale((ys[i] as number) + (e as number)); const bot = yScale((ys[i] as number) - (e as number));
                return <g key={i} stroke={color} strokeWidth={1.2}>
                  <line x1={cx} y1={top} x2={cx} y2={bot} />
                  <line x1={cx - 4} y1={top} x2={cx + 4} y2={top} />
                  <line x1={cx - 4} y1={bot} x2={cx + 4} y2={bot} />
                </g>;
              })}
              {/* markers */}
              {pts.map((p, i) => p.y == null ? null : (
                <circle key={i} cx={p.x} cy={p.y} r={4} fill={color} stroke="#fff" strokeWidth={1} />
              ))}
            </g>
          );
        })}

        {/* axis labels */}
        {xTitle && <text x={M.l + plotW / 2} y={H - 6} textAnchor="middle" className="fill-ink-600" style={{ fontSize: 11 }}>{xTitle}</text>}
        {yTitle && <text x={14} y={M.t + plotH / 2} textAnchor="middle" transform={`rotate(-90 14 ${M.t + plotH / 2})`} className="fill-ink-600" style={{ fontSize: 11 }}>{yTitle}</text>}
      </svg>

      {/* legend */}
      <div className="flex flex-wrap gap-x-4 gap-y-1 px-2 pt-1">
        {traces.map((t, i) => (
          <span key={i} className="inline-flex items-center gap-1.5 text-xs text-ink-600">
            <span className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: t.line?.color ?? t.marker?.color ?? PALETTE[i % PALETTE.length] }} />
            {t.name ?? `Series ${i + 1}`}
          </span>
        ))}
      </div>
    </div>
  );
}

function makeTicks(min: number, max: number, n: number): number[] {
  const step = niceStep((max - min) / n);
  const start = Math.ceil(min / step) * step;
  const out: number[] = [];
  for (let v = start; v <= max; v += step) out.push(Math.round(v * 100) / 100);
  return out.length ? out : [min, max];
}
function niceStep(x: number): number {
  const pow = Math.pow(10, Math.floor(Math.log10(x)));
  const n = x / pow;
  const f = n < 1.5 ? 1 : n < 3 ? 2 : n < 7 ? 5 : 10;
  return f * pow;
}
function fmt(v: number): string {
  if (Math.abs(v) >= 10) return v.toFixed(0);
  if (Math.abs(v) >= 1) return v.toFixed(1);
  return v.toFixed(2);
}