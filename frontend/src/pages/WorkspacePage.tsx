import { useEffect } from "react";
import { useParams } from "react-router-dom";
import { useApp } from "../store/app";
import { CenterPanel } from "../components/panels/CenterPanel";
import { RightPanel } from "../components/panels/RightPanel";
import { PageTransition } from "../components/primitives/PageTransition";

export function WorkspacePage() {
  const { runId } = useParams<{ runId: string }>();
  const { run, loadRun } = useApp();

  useEffect(() => {
    if (runId && run?.run_id !== runId) loadRun(runId);
  }, [runId, run?.run_id, loadRun]);

  return (
    <PageTransition className="flex min-h-0 flex-1">
      <CenterPanel />
      <RightPanel />
    </PageTransition>
  );
}