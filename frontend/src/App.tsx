import { lazy, Suspense, useEffect } from "react";
import { Routes, Route, useLocation, Navigate } from "react-router-dom";
import { AnimatePresence } from "framer-motion";
import { useApp } from "./store/app";
import { AppShell } from "./components/primitives/AnimatedShell";
import { ToastStack } from "./components/primitives/Toast";
import { DashboardPage } from "./pages/DashboardPage";
import { StudiesPage } from "./pages/StudiesPage";
import { WorkspacePage } from "./pages/WorkspacePage";
import { KbPage } from "./pages/KbPage";
import { KbDocPage } from "./pages/KbDocPage";
import { AuditPage } from "./pages/AuditPage";

// Code-split the heavier, less-frequently-visited pages.
const FigureStudioPage = lazy(() => import("./pages/FigureStudioPage").then((m) => ({ default: m.FigureStudioPage })));
const SettingsPage = lazy(() => import("./pages/SettingsPage").then((m) => ({ default: m.SettingsPage })));

export default function App() {
  const { toasts, dismissToast, refreshHealth, refreshStudies } = useApp();

  useEffect(() => {
    refreshHealth();
    refreshStudies();
  }, [refreshHealth, refreshStudies]);

  return (
    <AppShell>
      <AnimatedRoutes />
      <ToastStack toasts={toasts} onDismiss={dismissToast} />
    </AppShell>
  );
}

function AnimatedRoutes() {
  const location = useLocation();
  return (
    <AnimatePresence mode="wait">
      <Routes location={location} key={location.pathname}>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/studies" element={<StudiesPage />} />
        <Route path="/studies/:runId" element={<WorkspacePage />} />
        <Route path="/studies/:runId/audit" element={<AuditPage />} />
        <Route
          path="/studies/:runId/figure/:figureId"
          element={
            <Suspense fallback={<LoadingMain />}>
              <FigureStudioPage />
            </Suspense>
          }
        />
        <Route path="/kb" element={<KbPage />} />
        <Route path="/kb/:docId" element={<KbDocPage />} />
        <Route
          path="/settings"
          element={
            <Suspense fallback={<LoadingMain />}>
              <SettingsPage />
            </Suspense>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AnimatePresence>
  );
}

function LoadingMain() {
  return <main className="flex flex-1 items-center justify-center text-sm text-ink-400">Loading…</main>;
}