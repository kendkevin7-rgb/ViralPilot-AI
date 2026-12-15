import type { HTMLAttributes } from "react";

import { cn } from "@/lib/utils";

export function Card({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("card", className)} {...props} />;
}

type BadgeTone = "brand" | "accent" | "success" | "warning" | "danger" | "neutral";

const tones: Record<BadgeTone, string> = {
  brand: "bg-brand-500/15 text-brand-700 dark:text-brand-200 border-brand-500/25",
  accent: "bg-accent-500/15 text-accent-700 dark:text-accent-300 border-accent-500/25",
  success: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/25",
  warning: "bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/25",
  danger: "bg-rose-500/15 text-rose-700 dark:text-rose-300 border-rose-500/25",
  neutral: "bg-surface-muted text-ink-muted border-line",
};

export function Badge({
  tone = "neutral",
  className,
  ...props
}: HTMLAttributes<HTMLSpanElement> & { tone?: BadgeTone }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium",
        tones[tone],
        className,
      )}
      {...props}
    />
  );
}
