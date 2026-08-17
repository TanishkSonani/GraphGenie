import React, { createContext, useContext, useCallback, useState, useRef } from "react";
import type { WorkflowRun, KBDocumentMeta, Citation, AuditEvent } from "../types/contracts";
import type { SettingsView, SettingsPatch, Policy, PolicyPatch } from "../types/settings";
import { api } from "../api/client";
import type { ToastItem, ToastKind } from "../components/primitives/Toast";

export interface HealthInfo {
  status: string;
  llm_provider?: string;
  vector_store?: string;
  embedding_provider?: string;
}

interface AppState {
  run: WorkflowRun | null;
  studies: Array<Record<string, string>>;
  kbDocs: KBDocumentMeta[];
  loading: boolean;
  error: string | null;

  // health
  health: HealthInfo | null;
  refreshHealth: () => Promise<void>;

  // kb search
  kbResults: Citation[];
  kbSearching: boolean;
  searchKb: (params: { q: string; top_k?: number; document_type?: string; tags?: string; score_threshold?: number; document_ids?: string }) => Promise<void>;
  clearKbSearch: () => void;

  // audit (cached per run — stops discarding the full audit endpoint)
  auditByRun: Record<string, AuditEvent[]>;
  loadAudit: (runId: string) => Promise<AuditEvent[]>;

  // settings (Phase E customization)
  settings: SettingsView | null;
  settingsSaving: boolean;
  refreshSettings: () => Promise<void>;
  patchSettings: (patch: SettingsPatch) => Promise<boolean>;

  // policy (Phase E customization)
  policy: Policy | null;
  policySaving: boolean;
  refreshPolicy: () => Promise<void>;
  patchPolicy: (patch: PolicyPatch) => Promise<boolean>;

  // KB reseed
  reseedKb: () => Promise<boolean>;

  // toasts
  toasts: ToastItem[];
  pushToast: (kind: ToastKind, title: string, message?: string) => void;
  dismissToast: (id: string) => void;

  setRun: (r: WorkflowRun | null) => void;
  refreshStudies: () => Promise<void>;
  refreshKb: () => Promise<void>;
  loadRun: (runId: string) => Promise<void>;
  newStudy: (journey: "author" | "review") => Promise<WorkflowRun | null>;
  call: <T>(fn: () => Promise<WorkflowRun>) => Promise<WorkflowRun | null>;
  clearError: () => void;
}

const Ctx = createContext<AppState | null>(null);

let toastSeq = 0;

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [run, setRun] = useState<WorkflowRun | null>(null);
  const [studies, setStudies] = useState<Array<Record<string, string>>>([]);
  const [kbDocs, setKbDocs] = useState<KBDocumentMeta[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [kbResults, setKbResults] = useState<Citation[]>([]);
  const [kbSearching, setKbSearching] = useState(false);
  const [auditByRun, setAuditByRun] = useState<Record<string, AuditEvent[]>>({});
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const [settings, setSettings] = useState<SettingsView | null>(null);
  const [settingsSaving, setSettingsSaving] = useState(false);
  const [policy, setPolicy] = useState<Policy | null>(null);
  const [policySaving, setPolicySaving] = useState(false);

  const kbSearchTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const pushToast = useCallback((kind: ToastKind, title: string, message?: string) => {
    const id = `t${++toastSeq}`;
    setToasts((t) => [...t, { id, kind, title, message }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 4200);
  }, []);
  const dismissToast = useCallback((id: string) => setToasts((t) => t.filter((x) => x.id !== id)), []);

  const refreshHealth = useCallback(async () => {
    try {
      setHealth(await api.health());
    } catch (e) {
      console.warn("health", e);
    }
  }, []);

  const refreshStudies = useCallback(async () => {
    try {
      setStudies(await api.listStudies());
    } catch (e) {
      console.warn(e);
    }
  }, []);

  const refreshKb = useCallback(async () => {
    try {
      setKbDocs(await api.kbDocuments());
    } catch (e) {
      console.warn(e);
    }
  }, []);

  const loadRun = useCallback(async (runId: string) => {
    setLoading(true);
    setError(null);
    try {
      const r = await api.getStudy(runId);
      setRun(r);
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  }, []);

  const newStudy = useCallback(async (journey: "author" | "review") => {
    setLoading(true);
    setError(null);
    try {
      const r = await api.createStudy({
        journey,
        study_title: journey === "author" ? "New Authoring Study" : undefined,
      });
      setRun(r);
      refreshStudies();
      return r;
    } catch (e) {
      setError(String(e));
      return null;
    } finally {
      setLoading(false);
    }
  }, [refreshStudies]);

  const call = useCallback(async <T,>(fn: () => Promise<WorkflowRun>): Promise<WorkflowRun | null> => {
    setLoading(true);
    setError(null);
    try {
      const r = await fn();
      setRun(r);
      refreshStudies();
      return r;
    } catch (e) {
      setError(String(e));
      return null;
    } finally {
      setLoading(false);
    }
  }, [refreshStudies]);

  const searchKb = useCallback(async (params: { q: string; top_k?: number; document_type?: string; tags?: string; score_threshold?: number; document_ids?: string }) => {
    if (kbSearchTimer.current) clearTimeout(kbSearchTimer.current);
    if (!params.q.trim()) {
      setKbResults([]);
      setKbSearching(false);
      return;
    }
    setKbSearching(true);
    // debounce 250ms
    await new Promise<void>((resolve) => {
      kbSearchTimer.current = setTimeout(() => resolve(), 250);
    });
    try {
      const res = await api.kbSearch(params);
      setKbResults(res);
    } catch (e) {
      console.warn(e);
      setKbResults([]);
    } finally {
      setKbSearching(false);
    }
  }, []);

  const clearKbSearch = useCallback(() => {
    setKbResults([]);
    setKbSearching(false);
  }, []);

  const loadAudit = useCallback(async (runId: string) => {
    if (auditByRun[runId]) return auditByRun[runId];
    try {
      const rows = await api.audit(runId);
      setAuditByRun((m) => ({ ...m, [runId]: rows }));
      return rows;
    } catch (e) {
      console.warn(e);
      return [];
    }
  }, [auditByRun]);

  const clearError = useCallback(() => setError(null), []);

  const refreshSettings = useCallback(async () => {
    try {
      setSettings(await api.getSettings());
    } catch (e) {
      console.warn("settings", e);
    }
  }, []);

  const patchSettings = useCallback(async (patch: SettingsPatch): Promise<boolean> => {
    setSettingsSaving(true);
    try {
      const v = await api.patchSettings(patch);
      setSettings(v);
      // provider changes surface in health too
      refreshHealth();
      return true;
    } catch (e) {
      pushToast("error", "Settings save failed", String(e));
      return false;
    } finally {
      setSettingsSaving(false);
    }
  }, [pushToast, refreshHealth]);

  const refreshPolicy = useCallback(async () => {
    try {
      setPolicy(await api.getPolicy());
    } catch (e) {
      console.warn("policy", e);
    }
  }, []);

  const patchPolicy = useCallback(async (patch: PolicyPatch): Promise<boolean> => {
    setPolicySaving(true);
    try {
      setPolicy(await api.patchPolicy(patch));
      return true;
    } catch (e) {
      pushToast("error", "Policy save failed", String(e));
      return false;
    } finally {
      setPolicySaving(false);
    }
  }, [pushToast]);

  const reseedKb = useCallback(async (): Promise<boolean> => {
    try {
      const res = await api.reseedKb();
      pushToast("success", "Knowledge base reseeded", `${res.chunks} chunks indexed`);
      refreshKb();
      return true;
    } catch (e) {
      pushToast("error", "Reseed failed", String(e));
      return false;
    }
  }, [pushToast, refreshKb]);

  return (
    <Ctx.Provider
      value={{
        run, studies, kbDocs, loading, error,
        health, refreshHealth,
        kbResults, kbSearching, searchKb, clearKbSearch,
        auditByRun, loadAudit,
        settings, settingsSaving, refreshSettings, patchSettings,
        policy, policySaving, refreshPolicy, patchPolicy,
        reseedKb,
        toasts, pushToast, dismissToast,
        setRun, refreshStudies, refreshKb, loadRun, newStudy, call, clearError,
      }}
    >
      {children}
    </Ctx.Provider>
  );
}

export function useApp() {
  const c = useContext(Ctx);
  if (!c) throw new Error("useApp must be used within AppProvider");
  return c;
}