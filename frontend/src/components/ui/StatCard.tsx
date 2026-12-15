import type { LucideIcon } from "lucide-react";

import { cn } from "@/lib/utils";

export function StatCard({
  label,
  value,
  hint,
  icon: Icon,
  tone = "brand",
}: {
  label: string;
  value: string;
  hint?: string;
  icon: LucideIcon;
  tone?: "brand" | "accent" | "emerald" | "amber";
}) {
  const toneClasses = {
    brand: "bg-brand-500/10 text-brand-500 dark:text-brand-300",
    accent: "bg-accent-500/10 text-accent-500 dark:text-accent-300",
    emerald: "bg-emerald-500/10 text-emerald-500 dark:text-emerald-300",
    amber: "bg-amber-500/10 text-amber-500 dark:text-amber-300",
  }[tone];

  return (
    <div className="card p-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-ink-faint">{label}</p>
          <p className="mt-2 text-2xl font-bold text-ink">{value}</p>
          {hint ? <p className="mt-1 text-xs text-ink-muted">{hint}</p> : null}
        </div>
        <span className={cn("flex h-10 w-10 items-center justify-center rounded-xl", toneClasses)}>
          <Icon className="h-5 w-5" />
        </span>
      </div>
    </div>
  );
}
