/**
 * Record MSW fixtures from the live backend on :8000.
 *
 * Drives both journeys with the exact demo_e2e.py request sequence and dumps
 * each response to src/test/fixtures/. Re-run after a contract change:
 *   1) start the backend:  cd backend && python -m uvicorn app.main:app --port 8000
 *   2) npm run record-fixtures
 *
 * Fixtures carry the recorded run_id; MSW handlers replay them keyed by that id.
 * All content is synthetic / illustrative.
 */
import { mkdir, writeFile } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const BASE = process.env.GRAPHGENIE_API_BASE ?? "http://127.0.0.1:8000";
const __dirname = dirname(fileURLToPath(import.meta.url));
const FIX = resolve(__dirname, "fixtures");

const AUTHOR_ANSWERS = {
  q_population: "Month-18 analysis set (N=117)",
  q_endpoint: "Synthetic Functional Change Endpoint",
  q_method: "Descriptive (mean ± SD, no inferential claim)",
};

async function jfetch(path: string, init?: RequestInit): Promise<any> {
  const res = await fetch(`${BASE}/api${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    ...init,
  });
  const text = await res.text();
  if (!res.ok) throw new Error(`${res.status} ${path}: ${text}`);
  return text ? JSON.parse(text) : null;
}

async function dump(name: string, data: unknown) {
  const p = resolve(FIX, `${name}.json`);
  await mkdir(dirname(p), { recursive: true });
  await writeFile(p, JSON.stringify(data, null, 2), "utf-8");
  console.log(`  ✓ ${name}.json`);
}

async function recordStatic() {
  console.log("Static fixtures:");
  await dump("health", await jfetch("/health"));
  await dump("kb_documents", await jfetch("/kb/documents"));
  await dump("kb_document_sop001", await jfetch("/kb/documents/SOP-001"));
  await dump("kb_search", await jfetch("/kb/search?q=endpoint&top_k=3"));
  await dump("settings", await jfetch("/settings"));
  await dump("policy", await jfetch("/policy"));
}

async function recordAuthoring() {
  console.log("Authoring journey:");
  const c = await jfetch("/studies", { method: "POST", body: JSON.stringify({ journey: "author" }) });
  const rid = c.run_id;
  await dump("author/00_create", c);
  const s1 = await jfetch(`/studies/${rid}/load-authoring-demo`, { method: "POST", body: "{}" });
  await dump("author/01_load_demo", s1);
  // clarifications need the actual question ids emitted after demo load
  const pending = s1.task_context.pending_clarifications.map((q: any) => q.question_id);
  const answers: Record<string, string> = {};
  for (const qid of pending) {
    const key = qid as keyof typeof AUTHOR_ANSWERS;
    if (AUTHOR_ANSWERS[key]) answers[qid] = AUTHOR_ANSWERS[key];
  }
  const s2 = await jfetch(`/studies/${rid}/clarifications`, { method: "POST", body: JSON.stringify({ answers }) });
  await dump("author/02_clarifications", s2);
  const s3 = await jfetch(`/studies/${rid}/sops`, { method: "POST", body: JSON.stringify({ sop_ids: ["SOP-001", "STD-005", "GUIDE-006"] }) });
  await dump("author/03_sops", s3);
  const s4 = await jfetch(`/studies/${rid}/run`, { method: "POST", body: JSON.stringify({}) });
  await dump("author/04_run", s4);
  const s5 = await jfetch(`/studies/${rid}/approve`, { method: "POST", body: JSON.stringify({ decision: "approved", reviewer: "sme@demo" }) });
  await dump("author/05_approve", s5);
  await dump("author/audit", await jfetch(`/studies/${rid}/audit`));
  return rid;
}

async function recordReview() {
  console.log("Review journey:");
  const c = await jfetch("/studies", { method: "POST", body: JSON.stringify({ journey: "review" }) });
  const rid = c.run_id;
  await dump("review/00_create", c);
  const s1 = await jfetch(`/studies/${rid}/load-review-demo`, { method: "POST", body: "{}" });
  await dump("review/01_load_demo", s1);
  const s2 = await jfetch(`/studies/${rid}/sops`, { method: "POST", body: JSON.stringify({ sop_ids: ["SOP-001", "SOP-002", "SOP-003", "STD-005", "GUIDE-006"] }) });
  await dump("review/02_sops", s2);
  const s3 = await jfetch(`/studies/${rid}/run`, { method: "POST", body: JSON.stringify({}) });
  await dump("review/03_run", s3);
  // approve while open Critical/High → blocked (Needs Revision)
  const s4 = await jfetch(`/studies/${rid}/approve`, { method: "POST", body: JSON.stringify({ decision: "approved", reviewer: "sme@demo" }) });
  await dump("review/04_approve_blocked", s4);
  // remediate all findings (auto-fix 4 + SME F-003)
  const findingIds = s3.findings.map((f: any) => f.finding_id);
  const s5 = await jfetch(`/studies/${rid}/remediation`, { method: "POST", body: JSON.stringify({ finding_ids: findingIds }) });
  await dump("review/05_remediation", s5);
  const s6 = await jfetch(`/studies/${rid}/approve`, { method: "POST", body: JSON.stringify({ decision: "approved", reviewer: "sme@demo" }) });
  await dump("review/06_approve_approved", s6);
  await dump("review/audit", await jfetch(`/studies/${rid}/audit`));
  await dump("review/export", await jfetch(`/studies/${rid}/export/corrected-report`));
  return rid;
}

async function main() {
  console.log(`Recording fixtures from ${BASE} → ${FIX}`);
  await recordStatic();
  await recordAuthoring();
  await recordReview();
  console.log("Done. Commit fixtures/ and re-record on contract change.");
}

main().catch((e) => { console.error(e); process.exit(1); });