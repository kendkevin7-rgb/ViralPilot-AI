import type { InputHTMLAttributes, SelectHTMLAttributes, TextareaHTMLAttributes } from "react";
import { useId } from "react";

import { cn } from "@/lib/utils";

interface FieldExtras {
  label?: string;
  error?: string;
  hint?: string;
}

export function Input({
  label,
  error,
  hint,
  className,
  id,
  ...props
}: FieldExtras & InputHTMLAttributes<HTMLInputElement>) {
  const generatedId = useId();
  const inputId = id ?? generatedId;
  return (
    <div>
      {label ? (
        <label htmlFor={inputId} className="label-base">
          {label}
        </label>
      ) : null}
      <input
        id={inputId}
        className={cn("input-base", error && "border-rose-500/60 focus:border-rose-400 focus:ring-rose-500/20", className)}
        aria-invalid={Boolean(error)}
        {...props}
      />
      {error ? <p className="mt-1.5 text-xs text-rose-500">{error}</p> : null}
      {!error && hint ? <p className="mt-1.5 text-xs text-ink-faint">{hint}</p> : null}
    </div>
  );
}

export function Textarea({
  label,
  error,
  hint,
  className,
  id,
  ...props
}: FieldExtras & TextareaHTMLAttributes<HTMLTextAreaElement>) {
  const generatedId = useId();
  const inputId = id ?? generatedId;
  return (
    <div>
      {label ? (
        <label htmlFor={inputId} className="label-base">
          {label}
        </label>
      ) : null}
      <textarea
        id={inputId}
        className={cn("input-base min-h-[100px] resize-y", error && "border-rose-500/60", className)}
        aria-invalid={Boolean(error)}
        {...props}
      />
      {error ? <p className="mt-1.5 text-xs text-rose-500">{error}</p> : null}
      {!error && hint ? <p className="mt-1.5 text-xs text-ink-faint">{hint}</p> : null}
    </div>
  );
}

export function Select({
  label,
  error,
  hint,
  className,
  id,
  children,
  ...props
}: FieldExtras & SelectHTMLAttributes<HTMLSelectElement>) {
  const generatedId = useId();
  const inputId = id ?? generatedId;
  return (
    <div>
      {label ? (
        <label htmlFor={inputId} className="label-base">
          {label}
        </label>
      ) : null}
      <select
        id={inputId}
        className={cn("input-base appearance-none", error && "border-rose-500/60", className)}
        aria-invalid={Boolean(error)}
        {...props}
      >
        {children}
      </select>
      {error ? <p className="mt-1.5 text-xs text-rose-500">{error}</p> : null}
      {!error && hint ? <p className="mt-1.5 text-xs text-ink-faint">{hint}</p> : null}
    </div>
  );
}
