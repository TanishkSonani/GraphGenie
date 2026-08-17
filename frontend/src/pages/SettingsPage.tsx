import { useEffect } from "react";
import { BarChart3, Cpu, Database, ShieldCheck, Settings as SettingsIcon } from "lucide-react";
import { useApp } from "../store/app";
import { PageTransition } from "../components/primitives/PageTransition";
import { Card } from "../components/primitives/Card";
import { SkeletonCard } from "../components/primitives/Skeleton";
import { LlmSettingsForm, RagSettingsForm, VizDefaultsForm, PolicyForm } from "../components/SettingsForms";

export function SettingsPage() {
  const { settings, policy, refreshSettings, refreshPolicy } = useApp();

  useEffect(() => {
    refreshSettings();
    refreshPolicy();
  }, [refreshSettings, refreshPolicy]);

  return (
    <PageTransition>
      <main className="flex-1 overflow-y-auto p-6">
        <div className="mx-auto max-w-4xl">
          <div className="mb-3 flex items-center gap-2">
            <SettingsIcon size={18} className="text-brand-600" />
            <h2 className="text-base font-bold">Settings & Policy</h2>
            <span className="chip bg-amber-100 text-amber-800">Synthetic / Illustrative PoC</span>
          </div>
          <p className="mb-4 text-xs text-ink-500">
            Customize each backend service. Provider credentials are write-only (never echoed) and read from{" "}
            <code className="font-mono bg-ink-100 px-1 rounded">.env</code> by default. Changes apply at runtime;
            the LLM/embedding adapter is rebuilt on save. The publication-approval invariant is always enforced.
          </p>

          <div className="grid gap-3 md:grid-cols-2">
            <SettingsCard icon={<Cpu size={16} />} title="LLM Provider" desc="Provider, model, API base, credentials, timeout.">
              {settings ? <LlmSettingsForm settings={settings} /> : <SkeletonCard />}
            </SettingsCard>

            <SettingsCard icon={<Database size={16} />} title="RAG / Knowledge Base" desc="Embedding provider, vector store, reseed, retrieval test.">
              {settings ? <RagSettingsForm settings={settings} /> : <SkeletonCard />}
            </SettingsCard>

            <SettingsCard icon={<BarChart3 size={16} />} title="Analytics & Visualization" desc="Default chart type, error bars, palette, legend (local prefs).">
              <VizDefaultsForm />
            </SettingsCard>

            <SettingsCard icon={<ShieldCheck size={16} />} title="Assurance & Approval Policy" desc="Blocking severities, SME categories, revalidation mode.">
              {policy ? <PolicyForm policy={policy} /> : <SkeletonCard />}
            </SettingsCard>
          </div>
        </div>
      </main>
    </PageTransition>
  );
}

function SettingsCard({ icon, title, desc, children }: { icon: React.ReactNode; title: string; desc: string; children: React.ReactNode }) {
  return (
    <Card className="p-4">
      <div className="mb-3 flex items-center gap-2">
        <span className="grid h-8 w-8 place-items-center rounded-lg bg-brand-50 text-brand-600">{icon}</span>
        <div>
          <div className="text-sm font-semibold text-ink-900">{title}</div>
          <div className="text-xs text-ink-500">{desc}</div>
        </div>
      </div>
      {children}
    </Card>
  );
}