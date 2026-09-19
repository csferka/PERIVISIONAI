"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useSyncExternalStore, type ReactNode } from "react";

import { AlarmStatus, UrgentAlarmBanner } from "@/components/alerts/UrgentAlarm";
import { cx, Loading } from "@/components/ui";
import { Brand, PortalLabel } from "@/components/ui/Brand";
import { useAlerts, useMe } from "@/hooks/queries";
import { urgentAlerts, useUrgentAlarm } from "@/hooks/useUrgentAlarm";
import { clearTokens, isLoggedIn } from "@/lib/auth";

const NAV = [
  { href: "/alerts", label: "Ogohlantirishlar", icon: "M12 3a6 6 0 0 0-6 6v4l-2 3h16l-2-3V9a6 6 0 0 0-6-6M10 20h4" },
  { href: "/patients", label: "Bemorlar", icon: "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8M17 11l2 2 4-5" },
  { href: "/invite-codes", label: "Taklif kodlari", icon: "M10 13a5 5 0 0 0 7.5.5l3-3a3 3 0 0 0-4.2-4.2l-1.7 1.7M14 11a5 5 0 0 0-7.5-.5l-3 3a3 3 0 0 0 4.2 4.2L9.4 16" },
];

const subscribe = () => () => {};

export default function DashboardLayout({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  // Tokens live in localStorage, so read them only on the client.
  const loggedIn = useSyncExternalStore(subscribe, isLoggedIn, () => false);
  const hydrated = useSyncExternalStore(subscribe, () => true, () => false);

  useEffect(() => {
    if (hydrated && !loggedIn) router.replace("/login");
  }, [hydrated, loggedIn, router]);

  if (!hydrated || !loggedIn) return <Loading />;
  return <Shell pathname={pathname}>{children}</Shell>;
}

function Shell({ pathname, children }: { pathname: string; children: ReactNode }) {
  const router = useRouter();
  const me = useMe();
  const alerts = useAlerts("open");
  const unhandled = alerts.data?.meta.unhandled ?? 0;
  const urgent = urgentAlerts(alerts.data?.alerts);
  const alarm = useUrgentAlarm(urgent);

  function logout() {
    clearTokens();
    router.replace("/login");
  }

  return (
    <div className="min-h-dvh lg:flex">
      <aside className="sticky top-0 hidden h-dvh w-64 shrink-0 flex-col border-r border-border bg-surface lg:flex">
        <div className="border-b border-border px-5 py-5">
          <Brand href="/alerts" />
          <div className="mt-5">
            <PortalLabel role="doctor" />
            <p className="mt-3 truncate text-sm font-bold text-ink">{me.data?.full_name ?? "Yuklanmoqda…"}</p>
            <p className="mt-0.5 truncate text-xs text-ink-muted">{me.data?.specialization ?? "Tibbiyot mutaxassisi"}</p>
          </div>
        </div>
        <nav className="flex-1 space-y-1 px-3 py-4" aria-label="Shifokor portali menyusi">
          {NAV.map((item) => {
            const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={cx(
                  "flex min-h-11 items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium",
                  active ? "bg-accent/10 font-bold text-accent" : "text-ink-2 hover:bg-surface-2 hover:text-ink",
                )}
              >
                <svg viewBox="0 0 24 24" className="h-5 w-5 shrink-0" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                  <path d={item.icon} />
                </svg>
                <span className="flex-1">{item.label}</span>
                {item.href === "/alerts" && unhandled > 0 && (
                  <span
                    className="min-w-6 rounded-full bg-zone-red px-1.5 py-0.5 text-center text-xs font-semibold text-white"
                    aria-label={`${unhandled} ta koʻrib chiqilmagan`}
                  >
                    {unhandled}
                  </span>
                )}
              </Link>
            );
          })}
        </nav>
        <AlarmStatus audioReady={alarm.audioReady} />
        <button type="button" onClick={logout} className="m-3 min-h-11 rounded-xl px-3 py-2 text-left text-sm font-medium text-ink-2 hover:bg-surface-2 hover:text-ink">
          Chiqish
        </button>
      </aside>
      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-30 border-b border-border bg-surface/95 backdrop-blur lg:hidden">
          <div className="flex items-center justify-between gap-3 px-4 py-3">
            <Brand compact href="/alerts" />
            <div className="ml-auto min-w-0 text-right">
              <PortalLabel role="doctor" />
              <p className="mt-1 max-w-36 truncate text-xs font-semibold text-ink">{me.data?.full_name ?? "…"}</p>
            </div>
            <button
              type="button"
              onClick={logout}
              aria-label="Tizimdan chiqish"
              className="grid h-10 w-10 shrink-0 place-items-center rounded-xl border border-border text-ink-2 hover:bg-surface-2 hover:text-ink"
            >
              <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                <path d="M10 17l5-5-5-5M15 12H3M14 3h5a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-5" />
              </svg>
            </button>
          </div>
          <nav className="flex overflow-x-auto px-2 pb-2" aria-label="Shifokor portali menyusi">
            {NAV.map((item) => {
              const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  className={cx(
                    "flex min-h-10 flex-1 items-center justify-center gap-2 whitespace-nowrap rounded-lg px-3 text-xs font-semibold",
                    active ? "bg-accent/10 text-accent" : "text-ink-2",
                  )}
                >
                  <span>{item.label}</span>
                  {item.href === "/alerts" && unhandled > 0 && (
                    <span className="min-w-5 rounded-full bg-zone-red px-1 text-center text-[10px] text-white">{unhandled}</span>
                  )}
                </Link>
              );
            })}
          </nav>
        </header>
        <UrgentAlarmBanner urgent={urgent} audioReady={alarm.audioReady} rings={alarm.rings} />
        <main className="px-4 py-5 sm:px-6 lg:px-8 lg:py-7">{children}</main>
      </div>
    </div>
  );
}
