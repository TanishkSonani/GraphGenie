import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The /api proxy target is env-configurable so the Playwright e2e suite can
// point the dev server at a backend on any port (GRAPHGENIE_API_BASE). Defaults
// to :8000 for normal `npm run dev` use.
const apiBase = process.env.GRAPHGENIE_API_BASE || "http://127.0.0.1:8000";

export default defineConfig(({ command }) => ({
  plugins: [react()],
  // Build with a RELATIVE base so the production bundle (dist/index.html) loads
  // its assets via ./assets/... instead of /assets/... . An absolute base only
  // works when dist is served from the web root; opening dist/index.html via
  // file:// or serving it from a subpath makes /assets/... resolve to the wrong
  // place, the entry module never loads, and #root stays empty (you see only the
  // HTML shell). Keep dev on "/" so the dev server, HMR and the /api proxy work
  // unchanged.
  base: command === "build" ? "./" : "/",
  server: {
    host: "127.0.0.1",
    port: 5173,
    proxy: {
      "/api": apiBase,
    },
  },
}));