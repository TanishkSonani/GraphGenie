import { http, HttpResponse, delay } from "msw";
import type { WorkflowRun } from "../types/contracts";

/**
 * Stateful MSW handlers that replay recorded fixtures (src/test/fixtures/).
 *
 * A per-runId cursor advances through the recorded journey snapshots as the
 * frontend issues the same request sequence as demo_e2e.py. The approve
 * handler mirrors the real backend: approving while open Critical/High remain
 * returns the blocked "Needs Revision" snapshot; after remediation resolves
 * them, approve returns "Approved". This lets specs drive both paths through
 * the UI naturally.
 *
 * All fixture content is synthetic / illustrative.
 */

// eager-load every fixture JSON
const modules = import.meta.glob("./fixtures/**/*.json", { eager: true }) as Record<string, { default: unknown }>;
const fix = (rel: string): any => modules[`./fixtures/${rel}.json`]?.default;

const authorCreate = fix("author/00_create") as WorkflowRun;
const reviewCreate = fix("review/00_create") as WorkflowRun;

const AUTHOR_STEPS = ["00_create", "01_load_demo", "02_clarifications", "03_sops", "04_run", "05_approve"];
const REVIEW_STEPS = ["00_create", "01_load_demo", "02_sops", "03_run", "04_approve_blocked", "05_remediation", "06_approve_approved"];

interface RunMock {
  journey: "author" | "review";
  current: any;       // current snapshot
  step: number;       // index into the journey's step list
}
const runs = new Map<string, RunMock>();

function snapshot(journey: "author" | "review", step: number): any {
  const steps = journey === "author" ? AUTHOR_STEPS : REVIEW_STEPS;
  return fix(`${journey}/${steps[step]}`);
}

function hasOpenCritHigh(run: any): boolean {
  return (run?.findings ?? []).some(
    (f: any) => (f.severity === "Critical" || f.severity === "High") && f.status !== "Resolved",
  );
}

/** Reset all per-run state (called between tests). */
export function resetMockState() {
  runs.clear();
}

const STUDIES_LIST = [
  { run_id: authorCreate.run_id, task_id: authorCreate.task_id, journey: "author", title: "Authoring Study", state: "Approved" },
  { run_id: reviewCreate.run_id, task_id: reviewCreate.task_id, journey: "review", title: "Review workspace", state: "Approved" },
];

export const handlers = [
  // ── static ───────────────────────────────────────────────────────────────
  http.get("/api/health", () => HttpResponse.json(fix("health"))),
  http.get("/api/studies", () => HttpResponse.json(STUDIES_LIST)),

  http.get("/api/kb/documents", () => HttpResponse.json(fix("kb_documents"))),
  http.get("/api/kb/documents/:documentId", ({ params }) => {
    const sop = fix("kb_document_sop001");
    if (params.documentId === "SOP-001") return HttpResponse.json(sop);
    const meta = (fix("kb_documents") as any[]).find((d) => d.document_id === params.documentId);
    if (!meta) return HttpResponse.json({ detail: "Document not found" }, { status: 404 });
    return HttpResponse.json({ ...meta, sections: [], is_synthetic: true });
  }),
  http.get("/api/kb/search", () => HttpResponse.json(fix("kb_search"))),
  http.post("/api/kb/reseed", () => HttpResponse.json({ reseeded: true, chunks: 47 })),

  http.get("/api/settings", () => HttpResponse.json(fix("settings"))),
  http.patch("/api/settings", async ({ request }) => {
    const patch = await request.json().catch(() => ({})) as Record<string, unknown>;
    const base = JSON.parse(JSON.stringify(fix("settings")));
    for (const k of ["llm_provider", "llm_model", "llm_api_base", "llm_timeout",
      "embedding_provider", "embedding_model", "embedding_api_base", "vector_store"]) {
      if (patch[k] != null) base.fields[k] = patch[k];
    }
    if (patch.llm_api_key != null) base.llm_api_key_set = true;
    if (patch.embedding_api_key != null) base.embedding_api_key_set = true;
    base.runtime.llm_provider = base.fields.llm_provider;
    base.runtime.embedding_provider = base.fields.embedding_provider;
    base.runtime.vector_store = base.fields.vector_store;
    return HttpResponse.json(base);
  }),

  http.get("/api/policy", () => HttpResponse.json(fix("policy"))),
  http.patch("/api/policy", async ({ request }) => {
    const patch = await request.json().catch(() => ({})) as Record<string, unknown>;
    const base = { ...fix("policy"), ...patch };
    delete (base as any).persist;
    return HttpResponse.json(base);
  }),

  // ── create study ──────────────────────────────────────────────────────────
  http.post("/api/studies", async ({ request }) => {
    const body = await request.json().catch(() => ({})) as { journey?: string };
    const journey = body.journey === "review" ? "review" : "author";
    const snap = JSON.parse(JSON.stringify(journey === "author" ? authorCreate : reviewCreate));
    runs.set(snap.run_id, { journey, current: snap, step: 0 });
    return HttpResponse.json(snap);
  }),

  // ── get current snapshot ──────────────────────────────────────────────────
  http.get("/api/studies/:runId", ({ params }) => {
    const r = runs.get(params.runId as string);
    if (!r) return HttpResponse.json({ detail: "Run not found" }, { status: 404 });
    return HttpResponse.json(r.current);
  }),

  // ── authoring mutating steps ──────────────────────────────────────────────
  http.post("/api/studies/:runId/load-authoring-demo", ({ params }) => {
    const r = runs.get(params.runId as string);
    if (!r || r.journey !== "author") return HttpResponse.json({ detail: "not authoring" }, { status: 400 });
    r.step = 1; r.current = snapshot("author", 1);
    return HttpResponse.json(r.current);
  }),
  http.post("/api/studies/:runId/clarifications", ({ params }) => {
    const r = runs.get(params.runId as string);
    if (!r) return HttpResponse.json({ detail: "not found" }, { status: 404 });
    r.step = 2; r.current = snapshot("author", 2);
    return HttpResponse.json(r.current);
  }),

  // ── shared: SOP selection ─────────────────────────────────────────────────
  http.post("/api/studies/:runId/sops", ({ params }) => {
    const r = runs.get(params.runId as string);
    if (!r) return HttpResponse.json({ detail: "not found" }, { status: 404 });
    r.step = r.journey === "author" ? 3 : 2;
    r.current = snapshot(r.journey, r.step);
    return HttpResponse.json(r.current);
  }),

  // ── run (author figure / review assurance) ────────────────────────────────
  http.post("/api/studies/:runId/run", ({ params }) => {
    const r = runs.get(params.runId as string);
    if (!r) return HttpResponse.json({ detail: "not found" }, { status: 404 });
    r.step = r.journey === "author" ? 4 : 3;
    r.current = snapshot(r.journey, r.step);
    return HttpResponse.json(r.current);
  }),

  // ── review: load review demo + remediation ────────────────────────────────
  http.post("/api/studies/:runId/load-review-demo", ({ params }) => {
    const r = runs.get(params.runId as string);
    if (!r || r.journey !== "review") return HttpResponse.json({ detail: "not review" }, { status: 400 });
    r.step = 1; r.current = snapshot("review", 1);
    return HttpResponse.json(r.current);
  }),
  http.post("/api/studies/:runId/remediation", ({ params }) => {
    const r = runs.get(params.runId as string);
    if (!r) return HttpResponse.json({ detail: "not found" }, { status: 404 });
    r.step = 5; r.current = snapshot("review", 5); // all resolved
    return HttpResponse.json(r.current);
  }),

  // ── approve (mirrors backend gate) ─────────────────────────────────────────
  http.post("/api/studies/:runId/approve", async ({ params, request }) => {
    const r = runs.get(params.runId as string);
    if (!r) return HttpResponse.json({ detail: "not found" }, { status: 404 });
    const body = await request.json().catch(() => ({})) as { decision?: string };
    if (r.journey === "review" && body.decision === "approved" && hasOpenCritHigh(r.current)) {
      r.step = 4; r.current = snapshot("review", 4); // blocked → Needs Revision
      return HttpResponse.json(r.current);
    }
    r.step = r.journey === "author" ? 5 : 6;
    r.current = snapshot(r.journey, r.step); // Approved
    return HttpResponse.json(r.current);
  }),

  // ── audit + export + recompute ────────────────────────────────────────────
  http.get("/api/studies/:runId/audit", ({ params }) => {
    const r = runs.get(params.runId as string);
    const journey = r?.journey ?? "author";
    return HttpResponse.json(fix(`${journey}/audit`));
  }),
  http.get("/api/studies/:runId/export/corrected-report", ({ params }) => {
    const r = runs.get(params.runId as string);
    if (!r || r.journey !== "review") return HttpResponse.json({ detail: "No corrected report" }, { status: 404 });
    return HttpResponse.json(fix("review/export"));
  }),
  http.post("/api/studies/:runId/recompute-figure", async ({ params, request }) => {
    const r = runs.get(params.runId as string);
    if (!r) return HttpResponse.json({ detail: "not found" }, { status: 404 });
    // default: return current snapshot (specs override to assert bodies)
    await request.json().catch(() => ({}));
    return HttpResponse.json(r.current);
  }),

  // ── upload (no-op success returning current) ──────────────────────────────
  http.post("/api/studies/:runId/upload", ({ params }) => {
    const r = runs.get(params.runId as string);
    if (!r) return HttpResponse.json({ detail: "not found" }, { status: 404 });
    return HttpResponse.json(r.current);
  }),
];

// tiny artificial delay so skeletons/AnimatePresence exercise realistically
export const withDelay = (ms = 0) => delay(ms);