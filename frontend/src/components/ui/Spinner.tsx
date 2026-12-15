import { Loader2 } from "lucide-react";

import { cn } from "@/lib/utils";

export function Spinner({ className }: { className?: string }) {
  return <Loader2 className={cn("h-4 w-4 animate-spin", className)} aria-hidden="true" />;
}

export function FullPageSpinner({ label = "Loading your workspace…" }: { label?: string }) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-background">
      <div className="flex flex-col items-center gap-3 text-ink-muted">
        <Spinner className="h-6 w-6 text-brand-400" />
        <p className="text-sm">{label}</p>
      </div>
    </div>
  );
}
