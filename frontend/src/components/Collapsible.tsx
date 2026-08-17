import { useState } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";

export function Collapsible({
  title, icon, defaultOpen, children,
}: { title: string; icon?: React.ReactNode; defaultOpen?: boolean; children: React.ReactNode }) {
  const [open, setOpen] = useState(!!defaultOpen);
  return (
    <div className="card p-2.5">
      <button className="flex w-full items-center gap-2" onClick={() => setOpen(!open)}>
        {open ? <ChevronDown size={14} className="text-ink-400" /> : <ChevronRight size={14} className="text-ink-400" />}
        {icon}
        <span className="text-xs font-semibold text-ink-800">{title}</span>
      </button>
      {open && <div className="mt-2">{children}</div>}
    </div>
  );
}