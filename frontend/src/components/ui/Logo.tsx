import { cn } from "@/lib/utils";

export function Logo({ className, showWordmark = true }: { className?: string; showWordmark?: boolean }) {
  return (
    <span className={cn("inline-flex items-center gap-2.5", className)}>
      <span className="relative flex h-9 w-9 items-center justify-center overflow-hidden rounded-xl bg-gradient-to-br from-brand-500 via-brand-600 to-accent-500 shadow-lg shadow-brand-600/30">
        <svg viewBox="0 0 24 24" fill="none" className="h-5 w-5 text-white" aria-hidden="true">
          <path
            d="M5 18.5 11.2 5.5c.3-.65 1.2-.65 1.5 0L19 18.5h-3.1l-1.6-3.4H9.6L8 18.5H5Z"
            fill="currentColor"
            opacity="0.95"
          />
          <circle cx="17.4" cy="7" r="2.1" fill="currentColor" opacity="0.8" />
        </svg>
      </span>
      {showWordmark ? (
        <span className="text-[17px] font-bold tracking-tight text-ink">
          Viral<span className="text-gradient">Pilot</span>
          <span className="ml-1 rounded-md border border-brand-500/30 bg-brand-500/10 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-widest text-brand-500 dark:text-brand-300">
            AI
          </span>
        </span>
      ) : null}
    </span>
  );
}
