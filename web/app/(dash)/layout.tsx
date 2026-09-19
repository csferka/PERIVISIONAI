"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useSyncExternalStore, type ReactNode } from "react";

import { AlarmStatus, UrgentAlarmBanner } from "@/components/alerts/UrgentAlarm";
import { cx, Loading } from "@/components/ui";
import { useAlerts, useMe } from "@/hooks/queries";
import { urgentAlerts, useUrgentAlarm } from "@/hooks/useUrgentAlarm";
import { clearTokens, isLoggedIn } from "@/lib/auth";

const NAV = [
  { href: "/alerts", label: "Ogohlantirishlar" },
  { href: "/patients", label: "Bemorlar" },
  { href: "/invite-codes", label: "Taklif kodlari" },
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
    <div className="flex min-h-screen">
      <aside className="sticky top-0 flex h-screen w-60 shrink-0 flex-col border-r border-border bg-surface">
        <div className="px-5 py-5">
          <p className="text-[11px] font-semibold tracking-wide text-ink-muted uppercase">Perinatal monitoring</p>
          <p className="mt-1 truncate text-sm font-semibold text-ink">{me.data?.full_name ?? "…"}</p>
        </div>
        <nav className="flex-1 space-y-1 px-3" aria-label="Asosiy menyu">
          {NAV.map((item) => {
            const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={cx(
                  "flex items-center justify-between rounded-lg px-3 py-2 text-sm",
                  active ? "bg-surface-2 font-semibold text-ink" : "text-ink-2 hover:bg-surface-2",
                )}
              >
                {item.label}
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
        <button onClick={logout} className="m-3 rounded-lg px-3 py-2 text-left text-sm text-ink-2 hover:bg-surface-2">
          Chiqish
        </button>
      </aside>
      <div className="min-w-0 flex-1">
        <UrgentAlarmBanner urgent={urgent} audioReady={alarm.audioReady} rings={alarm.rings} />
        <main className="px-8 py-6">{children}</main>
      </div>
    </div>
  );
}
