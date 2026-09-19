import Link from "next/link";

import { cx } from "@/components/ui";

export function Brand({
  compact = false,
  href = "/",
  inverse = false,
}: {
  compact?: boolean;
  href?: string;
  inverse?: boolean;
}) {
  return (
    <Link href={href} className="inline-flex items-center gap-3 rounded-lg focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-accent">
      <span
        aria-hidden
        className={cx(
          "grid h-10 w-10 shrink-0 place-items-center rounded-xl",
          inverse ? "bg-white/12 text-white" : "bg-accent text-white shadow-[0_8px_24px_rgb(31_111_235_/_0.2)]",
        )}
      >
        <svg viewBox="0 0 24 24" className="h-6 w-6" fill="none" stroke="currentColor" strokeWidth={1.8}>
          <path d="M12 21s-7-4.4-7-10a4 4 0 0 1 7-2.7A4 4 0 0 1 19 11c0 5.6-7 10-7 10Z" />
          <path d="M9 13h2l1-3 1.5 6 1-3H17" />
        </svg>
      </span>
      {!compact && (
        <span className="leading-tight">
          <span className={cx("block text-base font-bold tracking-[-0.02em]", inverse ? "text-white" : "text-ink")}>PeriVision</span>
          <span className={cx("block text-[11px] font-medium", inverse ? "text-white/65" : "text-ink-muted")}>Perinatal monitoring</span>
        </span>
      )}
    </Link>
  );
}

export function PortalLabel({ role, inverse = false }: { role: "doctor" | "patient"; inverse?: boolean }) {
  return (
    <span
      className={cx(
        "inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-semibold tracking-wide uppercase",
        inverse ? "bg-white/10 text-white/85" : "border border-border bg-surface-2 text-ink-2",
      )}
    >
      <span className={cx("h-1.5 w-1.5 rounded-full", inverse ? "bg-cyan-300" : "bg-accent")} />
      {role === "doctor" ? "Shifokor portali" : "Bemor portali"}
    </span>
  );
}
