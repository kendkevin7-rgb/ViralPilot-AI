import type { ButtonHTMLAttributes } from "react";

import { Spinner } from "@/components/ui/Spinner";
import { cn } from "@/lib/utils";

type Variant = "primary" | "secondary" | "ghost" | "danger" | "outline";
type Size = "sm" | "md" | "lg";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
  loading?: boolean;
}

const variantClasses: Record<Variant, string> = {
  primary:
    "bg-gradient-to-r from-brand-500 to-accent-500 text-white shadow-lg shadow-brand-500/25 hover:from-brand-400 hover:to-accent-400 focus-visible:ring-brand-400",
  secondary:
    "bg-surface-muted text-ink hover:bg-surface-elevated border border-line focus-visible:ring-brand-400",
  ghost: "text-ink-muted hover:bg-surface-muted hover:text-ink focus-visible:ring-brand-400",
  danger:
    "bg-rose-600 text-white hover:bg-rose-500 focus-visible:ring-rose-400 shadow-lg shadow-rose-600/20",
  outline:
    "border border-brand-400/40 bg-brand-500/5 text-brand-600 hover:bg-brand-500/10 dark:text-brand-200 focus-visible:ring-brand-400",
};

const sizeClasses: Record<Size, string> = {
  sm: "h-9 px-3 text-sm gap-1.5",
  md: "h-11 px-4 text-sm gap-2",
  lg: "h-12 px-6 text-base gap-2",
};

export function Button({
  variant = "primary",
  size = "md",
  loading = false,
  className,
  children,
  disabled,
  ...props
}: ButtonProps) {
  return (
    <button
      className={cn(
        "inline-flex items-center justify-center rounded-xl font-semibold transition focus:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:ring-offset-background disabled:cursor-not-allowed disabled:opacity-60",
        variantClasses[variant],
        sizeClasses[size],
        className,
      )}
      disabled={disabled || loading}
      {...props}
    >
      {loading ? <Spinner className="h-4 w-4" /> : null}
      {children}
    </button>
  );
}
