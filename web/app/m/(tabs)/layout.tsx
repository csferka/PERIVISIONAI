"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { EmergencyButton } from "@/components/mother/EmergencyContacts";
import { cx, Loading } from "@/components/ui";
import { Brand } from "@/components/ui/Brand";
import { useMotherMe } from "@/hooks/mother";
import { isLoggedIn } from "@/lib/auth";
import { firstPendingStep } from "@/lib/onboarding";

// Design §4: four tabs after onboarding. No colour or zone indicator anywhere (design §6).
const TABS = [
  { href: "/m/home", label: "Bosh sahifa", icon: "M3 11 12 4l9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z" },
  { href: "/m/shikoyat", label: "Shikoyat", icon: "M12 21s-7-4.5-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 11c0 5.5-7 10-7 10z" },
  { href: "/m/hujjatlar", label: "Hujjatlar", icon: "M6 3h8l4 4v14H6zM14 3v4h4" },
  { href: "/m/profil", label: "Profil", icon: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zm-7 9a7 7 0 0 1 14 0" },
];

export default function TabsLayout({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const me = useMotherMe();

  useEffect(() => {
    if (!isLoggedIn("mother")) router.replace("/m/login");
    else if (me.data && firstPendingStep(me.data)) router.replace("/m/onboarding");
  }, [me.data, router]);

  // The header (with the emergency contacts) renders before anything else loads, so it
  // stays reachable even when the server cannot be reached.
  const header = (
    <header className="sticky top-0 z-30 flex items-center justify-between border-b border-border bg-surface/95 px-5 py-2 backdrop-blur">
      <div className="flex items-center gap-2.5">
        <Brand compact href="/m/home" />
        <span className="leading-tight">
          <span className="block text-sm font-bold text-ink">PeriVision</span>
          <span className="block text-[10px] font-semibold tracking-wide text-ink-muted uppercase">Bemor portali</span>
        </span>
      </div>
      <EmergencyButton />
    </header>
  );

  if (!me.data || firstPendingStep(me.data)) {
    return (
      <div className="flex min-h-dvh flex-col">
        {header}
        {me.isError ? (
          <div className="px-5 py-10 text-center text-sm text-ink-2">
            <p>Server bilan aloqa yoʻq.</p>
            <button onClick={() => me.refetch()} className="mt-3 font-semibold text-accent">
              Qayta urinish
            </button>
          </div>
        ) : (
          <Loading />
        )}
      </div>
    );
  }

  return (
    <div className="flex min-h-dvh flex-col">
      {header}
      <main className="flex-1 pb-24">{children}</main>
      <nav
        aria-label="Asosiy menyu"
        className="fixed inset-x-0 bottom-0 mx-auto flex max-w-md border-t border-border bg-surface pb-[env(safe-area-inset-bottom)]"
      >
        {TABS.map((tab) => {
          const active = pathname === tab.href;
          return (
            <Link
              key={tab.href}
              href={tab.href}
              aria-current={active ? "page" : undefined}
              className={cx(
                "flex min-h-16 flex-1 flex-col items-center justify-center gap-1 text-xs",
                active ? "font-semibold text-accent" : "text-ink-muted",
              )}
            >
              <svg viewBox="0 0 24 24" className="h-6 w-6" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinejoin="round" aria-hidden>
                <path d={tab.icon} />
              </svg>
              {tab.label}
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
