"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { ZoneBadge } from "@/components/patients/ZoneBadge";
import { cx, EmptyState, ErrorState, Loading } from "@/components/ui";
import { usePatients } from "@/hooks/queries";
import { useNow } from "@/hooks/useNow";
import { formatDate, formatWeek, timeAgo } from "@/lib/format";
import type { Zone } from "@/lib/types";
import { ZONE_COLOR, ZONE_LABEL } from "@/lib/zones";

const FILTERS: (Zone | "all")[] = ["all", "red", "yellow", "green"];

export default function PatientsPage() {
  const router = useRouter();
  const [zone, setZone] = useState<Zone | "all">("all");
  const patients = usePatients(zone);
  const all = usePatients("all"); // counts for the chips stay stable across filters
  const now = useNow();
  const counts = all.data?.meta.counts;

  return (
    <div className="mx-auto max-w-6xl">
      <header className="mb-5">
        <h1 className="text-xl font-semibold text-ink">Bemorlar</h1>
        <p className="mt-1 text-sm text-ink-muted">Qizil → Sariq → Yashil, soʻng oxirgi oʻzgarish boʻyicha</p>
      </header>

      <div className="mb-4 flex flex-wrap gap-2" role="group" aria-label="Zona boʻyicha filtr">
        {FILTERS.map((f) => (
          <button
            key={f}
            onClick={() => setZone(f)}
            aria-pressed={zone === f}
            className={cx(
              "inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-sm",
              zone === f ? "border-ink bg-surface font-semibold text-ink" : "border-border bg-surface text-ink-2",
            )}
          >
            {f !== "all" && <span aria-hidden className="h-2 w-2 rounded-full" style={{ background: ZONE_COLOR[f] }} />}
            {f === "all" ? "Hammasi" : ZONE_LABEL[f]}
            {counts && (
              <span className="text-ink-muted">
                {f === "all" ? all.data?.meta.total : counts[f]}
              </span>
            )}
          </button>
        ))}
      </div>

      {patients.isPending ? (
        <Loading />
      ) : patients.isError ? (
        <ErrorState error={patients.error} onRetry={() => patients.refetch()} />
      ) : patients.data.patients.length === 0 ? (
        <EmptyState
          title="Bemor topilmadi"
          hint={zone === "all" ? "Taklif kodi yarating va bemorga yuboring." : "Bu zonada bemor yoʻq."}
        />
      ) : (
        <div className="overflow-x-auto rounded-xl border border-border bg-surface">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border text-xs text-ink-muted">
              <tr>
                {["Bemor", "Muddat", "Zona", "Oxirgi shikoyat", "Oxirgi koʻrik", "Keyingi qabul"].map((h) => (
                  <th key={h} scope="col" className="px-4 py-3 font-medium">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {patients.data.patients.map((p) => (
                <tr
                  key={p.id}
                  onClick={() => router.push(`/patients/${p.id}`)}
                  className="cursor-pointer border-b border-border last:border-0 hover:bg-surface-2"
                >
                  <td className="px-4 py-3">
                    <a href={`/patients/${p.id}`} className="font-medium text-ink" onClick={(e) => e.stopPropagation()}>
                      {p.full_name ?? "Ismsiz bemor"}
                    </a>
                    {p.phone && <p className="text-xs text-ink-muted">{p.phone}</p>}
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap text-ink-2">{formatWeek(p.week, p.day)}</td>
                  <td className="px-4 py-3">
                    <ZoneBadge zone={p.zone} size="sm" />
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap text-ink-2">
                    {p.last_report_at ? timeAgo(p.last_report_at, now) : "—"}
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap text-ink-2">{formatDate(p.last_checkup_at)}</td>
                  <td className="px-4 py-3 whitespace-nowrap text-ink-2">{formatDate(p.next_appointment_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
