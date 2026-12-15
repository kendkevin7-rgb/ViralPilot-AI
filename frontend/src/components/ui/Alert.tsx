import type { ReactNode } from "react";
import { AlertCircle, CheckCircle2, Info } from "lucide-react";

import { cn } from "@/lib/utils";

type AlertKind = "error" | "success" | "info";

const styles: Record<AlertKind, string> = {
  error: "border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-rose-200",
  success: "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-200",
  info: "border-brand-500/30 bg-brand-500/10 text-brand-700 dark:text-brand-100",
};

export function Alert({
  kind = "info",
  title,
  children,
  className,
}: {
  kind?: AlertKind;
  title?: string;
  children: ReactNode;
  className?: string;
}) {
  const Icon = kind === "error" ? AlertCircle : kind === "success" ? CheckCircle2 : Info;
  return (
    <div className={cn("flex items-start gap-3 rounded-xl border p-3.5 text-sm", styles[kind], className)}>
      <Icon className="mt-0.5 h-4 w-4 shrink-0" />
      <div className="min-w-0">
        {title ? <p className="font-semibold">{title}</p> : null}
        <div className={cn(title && "mt-0.5")}>{children}</div>
      </div>
    </div>
  );
}
