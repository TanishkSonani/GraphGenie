/** Tiny inline sparkline — deterministic SVG, no chart dep. */

export function Sparkline({
  values,
  width = 64,
  height = 20,
  color = "#1a5fe0",
}: {
  values: number[];
  width?: number;
  height?: number;
  color?: string;
}) {
  if (!values.length) return <svg width={width} height={height} aria-hidden />;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const pts = values.map((v, i) => {
    const x = (i / Math.max(1, values.length - 1)) * (width - 2) + 1;
    const y = height - 2 - ((v - min) / span) * (height - 4);
    return `${x},${y}`;
  });
  const d = `M${pts.join(" L")}`;
  return (
    <svg width={width} height={height} aria-hidden className="overflow-visible">
      <path d={d} fill="none" stroke={color} strokeWidth={1.5} strokeLinejoin="round" strokeLinecap="round" />
      <circle cx={width - 1} cy={pts.length ? height - 2 - ((values[values.length - 1] - min) / span) * (height - 4) : 0} r={2} fill={color} />
    </svg>
  );
}