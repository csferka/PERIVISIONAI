"use client";

import { useState } from "react";

import { AlertRow } from "@/components/alerts/AlertRow";
import { cx, EmptyState, ErrorState, Loading } from "@/components/ui";
import { useAlerts, useMarkAlert, useSymptomLabels } from "@/hooks/queries";
import { useNow } from "@/hooks/useNow";

const TABS = [
  { key: "open", label: "Koʻrib chiqilmagan" },
  { key: "handled", label: "Hal qilingan" },
] as const;

export default function AlertsPage() {
  const [tab, setTab] = useState<(typeof TABS)[number]["key"]>("open");
  const alerts = useAlerts(tab);
  const labels = useSymptomLabels();
  const mark = useMarkAlert();
  const now = useNow();

  return (
    <div className="mx-auto max-w-5xl">
      <header className="mb-5 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-ink">Ogohlantirishlar</h1>
          <p className="mt-1 text-sm text-ink-muted">Har 15 soniyada yangilanadi · eng yangisi yuqorida</p>
        </div>
        <div role="tablist" className="flex rounded-lg border border-border bg-surface p-1">
          {TABS.map((t) => (
            <button
              key={t.key}
              role="tab"
              aria-selected={tab === t.key}
              onClick={() => setTab(t.key)}
              className={cx(
                "rounded-md px-3 py-1.5 text-sm",
                tab === t.key ? "bg-surface-2 font-semibold text-ink" : "text-ink-2",
              )}
            >
              {t.label}
            </button>
          ))}
        </div>
      </header>

      {alerts.isPending ? (
        <Loading />
      ) : alerts.isError ? (
        <ErrorState error={alerts.error} onRetry={() => alerts.refetch()} />
      ) : alerts.data.alerts.length === 0 ? (
        <EmptyState
          title={tab === "open" ? "Yangi ogohlantirish yoʻq" : "Hal qilingan ogohlantirish yoʻq"}
          hint={tab === "open" ? "Bemorlaringizdan shoshilinch xabar kelsa, shu yerda paydo boʻladi." : undefined}
        />
      ) : (
        <ul className="space-y-2.5">
          {alerts.data.alerts.map((alert) => (
            <AlertRow
              key={alert.id}
              alert={alert}
              symptomLabels={labels.data ?? {}}
              now={now}
              busy={mark.isPending && mark.variables?.id === alert.id}
              onView={() => alert.status === "new" && mark.mutate({ id: alert.id, action: "seen" })}
              onHandle={() => mark.mutate({ id: alert.id, action: "handle" })}
            />
          ))}
        </ul>
      )}
    </div>
  );
}
