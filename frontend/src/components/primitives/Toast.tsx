import { AnimatePresence, motion } from "framer-motion";
import { CheckCircle2, AlertCircle, Info, X } from "lucide-react";

export type ToastKind = "success" | "error" | "info";

export interface ToastItem {
  id: string;
  kind: ToastKind;
  title: string;
  message?: string;
}

const ICON: Record<ToastKind, React.ReactNode> = {
  success: <CheckCircle2 size={16} className="text-emerald-600" />,
  error: <AlertCircle size={16} className="text-sev-critical" />,
  info: <Info size={16} className="text-brand-600" />,
};

/** Toast stack — bottom-right, animated enter/exit. Driven by the app store. */
export function ToastStack({
  toasts,
  onDismiss,
}: {
  toasts: ToastItem[];
  onDismiss: (id: string) => void;
}) {
  return (
    <div className="pointer-events-none fixed bottom-4 right-4 z-50 flex w-80 flex-col gap-2">
      <AnimatePresence>
        {toasts.map((t) => (
          <motion.div
            key={t.id}
            layout
            initial={{ opacity: 0, y: 16, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1, transition: { type: "spring", stiffness: 320, damping: 26 } }}
            exit={{ opacity: 0, x: 40, transition: { duration: 0.18 } }}
            className="pointer-events-auto flex items-start gap-2 rounded-xl border border-ink-200 bg-white p-3 shadow-pop"
          >
            <span className="mt-0.5 shrink-0">{ICON[t.kind]}</span>
            <div className="min-w-0 flex-1">
              <div className="text-sm font-semibold text-ink-900">{t.title}</div>
              {t.message && <div className="text-xs text-ink-500">{t.message}</div>}
            </div>
            <button className="btn-ghost -mr-1 -mt-1 p-1" onClick={() => onDismiss(t.id)} aria-label="Dismiss">
              <X size={14} />
            </button>
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  );
}