import { defineConfig, devices } from "@playwright/test";

/**
 * Playwright smoke suite — drives the real GraphGenie UI through both demo
 * journeys against a live backend (mirrors tests/demo_e2e.py).
 *
 * The Vite dev server proxies /api to the backend. The proxy target is
 * env-configurable (GRAPHGENIE_API_BASE, default :8000); for this suite we
 * point it at a backend on :8001 so a stale socket on :8000 can't block the
 * run. Both the backend and the frontend are started as webServers with
 * reuseExistingServer, so `npm run test:e2e` is self-contained but also reuses
 * any already-running instances.
 */
export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1, // both journeys hit the same backend; run sequentially
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? "line" : "list",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  use: {
    baseURL: "http://127.0.0.1:5173",
    trace: "on-first-retry",
    actionTimeout: 15_000,
    navigationTimeout: 15_000,
  },
  projects: [
    { name: "chromium", use: { ...devices["Desktop Chrome"] } },
  ],
  webServer: [
    {
      command: "python -m uvicorn app.main:app --port 8001 --host 127.0.0.1",
      cwd: "../backend",
      url: "http://127.0.0.1:8001/api/health",
      reuseExistingServer: true,
      timeout: 30_000,
      stdout: "pipe",
      stderr: "pipe",
      name: "backend",
    },
    {
      command: "npm run dev",
      url: "http://127.0.0.1:5173",
      reuseExistingServer: true,
      timeout: 30_000,
      stdout: "pipe",
      stderr: "pipe",
      env: { GRAPHGENIE_API_BASE: "http://127.0.0.1:8001" },
      name: "frontend",
    },
  ],
});