// Phone-sized building blocks: large touch targets (>= 48px), one column, high contrast.

import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode } from "react";

import { cx, Spinner } from "@/components/ui";
import { Brand, PortalLabel } from "@/components/ui/Brand";

export function PatientPortalHeader({ compact = false }: { compact?: boolean }) {
  return (
    <div className={cx("flex items-center justify-between gap-3", compact ? "px-5 py-4" : "mb-9")}>
      <Brand href="/" />
      <PortalLabel role="patient" />
    </div>
  );
}

export function BigButton({
  variant = "primary",
  loading = false,
  className,
  children,
  disabled,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "urgent";
  loading?: boolean;
}) {
  return (
    <button
      className={cx(
        "flex min-h-13 w-full items-center justify-center gap-2 rounded-2xl px-5 text-base font-semibold shadow-sm",
        "transition hover:-translate-y-px active:translate-y-0 disabled:opacity-50 disabled:hover:translate-y-0",
        variant === "primary" && "bg-accent text-white hover:shadow-md",
        variant === "secondary" && "border border-border bg-surface text-ink hover:border-ink-muted hover:bg-surface-2",
        variant === "urgent" && "bg-zone-red text-white",
        className,
      )}
      disabled={disabled || loading}
      {...props}
    >
      {loading && <Spinner small />}
      {children}
    </button>
  );
}

export function MField({
  label,
  hint,
  ...props
}: InputHTMLAttributes<HTMLInputElement> & { label: string; hint?: string }) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-sm font-semibold text-ink-2">{label}</span>
      <input
        className="min-h-12 w-full rounded-xl border border-border bg-surface px-4 text-base text-ink outline-none placeholder:text-ink-muted/70 focus:border-accent focus:ring-2 focus:ring-accent/20"
        {...props}
      />
      {hint && <span className="mt-1 block text-xs text-ink-muted">{hint}</span>}
    </label>
  );
}

export function Screen({ title, subtitle, children }: { title?: string; subtitle?: string; children: ReactNode }) {
  return (
    <div className="px-5 pt-6 pb-8 sm:px-6">
      {title && <h1 className="text-2xl font-bold tracking-[-0.025em] text-ink">{title}</h1>}
      {subtitle && <p className="mt-1.5 text-sm leading-relaxed text-ink-2">{subtitle}</p>}
      <div className={title ? "mt-6" : ""}>{children}</div>
    </div>
  );
}

export function FormError({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <p role="alert" className="rounded-xl bg-[var(--zone-red-bg)] px-4 py-3 text-sm text-ink">
      {message}
    </p>
  );
}
