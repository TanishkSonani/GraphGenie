import { TopBar } from "../TopBar";
import { LeftNav } from "../LeftNav";

/**
 * App chrome — TopBar + LeftNav + a flex content slot. The routed content and
 * its AnimatePresence page transitions live in the router (see App.tsx), which
 * renders page elements wrapped in <PageTransition/> keyed by location.pathname.
 */
export function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex h-screen w-screen flex-col bg-ink-50 text-ink-900">
      <TopBar />
      <div className="flex min-h-0 flex-1">{children}</div>
    </div>
  );
}