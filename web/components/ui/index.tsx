import type { AnchorHTMLAttributes, ButtonHTMLAttributes, InputHTMLAttributes, ReactNode } from "react";

import { ApiError, errorMessage } from "@/lib/api";

function cx(...classes: (string | false | null | undefined)[]): string {
  return classes.filter(Boolean).join(" ");
}

type Variant = "primary" | "secondary" | "ghost" | "danger";

const VARIANT: Record<Variant, string> = {
  primary: "bg-accent text-white shadow-sm hover:-translate-y-px hover:brightness-105 hover:shadow-md",
  secondary: "border border-border bg-surface text-ink shadow-sm hover:border-ink-muted hover:bg-surface-2",
  ghost: "text-ink-2 hover:bg-surface-2",
  danger: "bg-zone-red text-white hover:brightness-110",
};

export function Button({
  variant = "primary",
  loading = false,
  className,
  children,
  disabled,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; loading?: boolean }) {
  return (
    <button
      className={cx(
        "inline-flex min-h-10 items-center justify-center gap-2 rounded-lg px-3.5 py-2 text-sm font-semibold",
        "transition disabled:cursor-not-allowed disabled:opacity-50",
        "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent",
        VARIANT[variant],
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

/** A Link that looks like a Button — for navigation that is a primary action, not a hint. */
export function LinkButton({
  variant = "secondary",
  className,
  children,
  ...props
}: AnchorHTMLAttributes<HTMLAnchorElement> & { variant?: Variant }) {
  return (
    <a
      className={cx(
        "inline-flex min-h-10 items-center justify-center gap-2 rounded-lg px-3.5 py-2 text-sm font-semibold",
        "transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent",
        VARIANT[variant],
        className,
      )}
      {...props}
    >
      {children}
    </a>
  );
}

export function Card({ title, action, children, className }: {
  title?: ReactNode;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={cx("rounded-2xl border border-border bg-surface shadow-[0_1px_2px_rgb(16_32_51_/_0.04)]", className)}>
      {(title || action) && (
        <header className="flex items-center justify-between gap-3 border-b border-border px-4 py-3">
          <h2 className="text-sm font-bold text-ink">{title}</h2>
          {action}
        </header>
      )}
      <div className="p-4">{children}</div>
    </section>
  );
}

export function Spinner({ small = false }: { small?: boolean }) {
  return (
    <span
      role="status"
      aria-label="Yuklanmoqda"
      className={cx(
        "inline-block animate-spin rounded-full border-2 border-current border-t-transparent",
        small ? "h-3.5 w-3.5" : "h-6 w-6 text-ink-muted",
      )}
    />
  );
}

export function Loading({ label = "Yuklanmoqda…" }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-3 py-12 text-sm text-ink-muted">
      <Spinner />
      {label}
    </div>
  );
}

export function EmptyState({ title, hint }: { title: string; hint?: string }) {
  return (
    <div className="py-12 text-center">
      <p className="text-sm font-medium text-ink-2">{title}</p>
      {hint && <p className="mt-1 text-sm text-ink-muted">{hint}</p>}
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const notFound = error instanceof ApiError && error.status === 404;
  return (
    <div role="alert" className="rounded-lg border border-border bg-surface p-6 text-center">
      <p className="text-sm font-medium text-ink">
        {notFound ? "Topilmadi" : "Maʼlumotni yuklab boʻlmadi"}
      </p>
      <p className="mt-1 text-sm text-ink-2">{errorMessage(error)}</p>
      {onRetry && !notFound && (
        <Button variant="secondary" className="mt-4" onClick={onRetry}>
          Qayta urinish
        </Button>
      )}
    </div>
  );
}

export function Field({ label, error, hint, ...props }: InputHTMLAttributes<HTMLInputElement> & {
  label: string;
  error?: string;
  hint?: string;
}) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-sm font-semibold text-ink-2">{label}</span>
      <input
        className={cx(
          "min-h-11 w-full rounded-xl border bg-surface px-3.5 py-2 text-sm text-ink outline-none placeholder:text-ink-muted/70",
          "focus:border-accent focus:ring-2 focus:ring-accent/20",
          error ? "border-zone-red" : "border-border",
        )}
        {...props}
      />
      {hint && !error && <span className="mt-1 block text-xs text-ink-muted">{hint}</span>}
      {error && <span className="mt-1 block text-xs text-zone-red">{error}</span>}
    </label>
  );
}

export function Chip({ children }: { children: ReactNode }) {
  return (
    <span className="inline-flex items-center rounded-full border border-border bg-surface-2 px-2 py-0.5 text-xs text-ink-2">
      {children}
    </span>
  );
}

export { cx };
