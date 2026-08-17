import { Activity } from "lucide-react";
import type { HealthInfo } from "../store/app";

/** Compact health badge for the TopBar — dot + provider. */
export function HealthIndicator({ health, loading }: { health: HealthInfo | null; loading?: boolean }) {
  if (!health) {
    return (
      <span className="chip bg-ink-100 text-ink-500" title="Backend health unavailable">
        <span className="h-1.5 w-1.5 rounded-full bg-ink-300" /> {loading ? "checking" : "offline"}
      </span>
    );
  }
  const ok = health.status === "ok";
  return (
    <span
      className="chip bg-ink-100 text-ink-600"
      title={`status: ${health.status} · llm: ${health.llm_provider ?? "?"} · store: ${health.vector_store ?? "?"} · embed: ${health.embedding_provider ?? "?"}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${ok ? "bg-emerald-500" : "bg-sev-critical"}`} />
      <Activity size={11} /> {health.llm_provider ?? "offline"}
    </span>
  );
}