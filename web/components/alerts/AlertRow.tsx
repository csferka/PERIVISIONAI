"use client";

import Link from "next/link";

import { Button, Chip } from "@/components/ui";
import { ZoneBadge } from "@/components/patients/ZoneBadge";
import { formatDateTime, timeAgo } from "@/lib/format";
import type { Alert } from "@/lib/types";
import { describeRule, ZONE_COLOR } from "@/lib/zones";

const KIND_TITLE: Record<Alert["kind"], string | null> = {
  zone_red: null,
  zone_yellow: null,
  scoring_failed: "Xavf darajasini hisoblab boʻlmadi — bemorni oʻzingiz baholang",
  appointment_declined: "Bemor qabul vaqtini rad etdi",
  documents_uploaded: "Yangi hujjatlar yuklandi — oʻtgan tashrif bilan solishtiring",
  report_note: "Bemor qoʻshimcha izoh yubordi — matnni tekshiring",
};

export function AlertRow({
  alert,
  symptomLabels,
  now,
  onView,
  onHandle,
  busy,
}: {
  alert: Alert;
  symptomLabels: Record<string, string>;
  now: number;
  onView: () => void;
  onHandle: () => void;
  busy: boolean;
}) {
  const zone = alert.zone ?? (alert.kind === "zone_red" ? "red" : null);
  const unhandledRed = alert.kind === "zone_red" && alert.status === "new";
  const barColor = zone ? ZONE_COLOR[zone] : "var(--zone-none)";
  const specialTitle = KIND_TITLE[alert.kind];

  return (
    <li className="flex overflow-hidden rounded-xl border border-border bg-surface">
      <span aria-hidden className="w-1.5 shrink-0" style={{ background: barColor }} />
      <div className="flex min-w-0 flex-1 flex-wrap items-start gap-x-6 gap-y-3 px-4 py-3.5">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            {unhandledRed && (
              <span className="pulse-dot h-2.5 w-2.5 rounded-full bg-zone-red" aria-label="Yangi shoshilinch" />
            )}
            <Link href={`/patients/${alert.patient.id}`} onClick={onView} className="font-semibold text-ink hover:underline">
              {alert.patient.full_name ?? "Ismsiz bemor"}
            </Link>
            {alert.week !== null && <span className="text-sm text-ink-muted">{alert.week}-hafta</span>}
            {zone && <ZoneBadge zone={zone} size="sm" />}
            {alert.status === "seen" && <span className="text-xs text-ink-muted">· koʻrilgan</span>}
          </div>

          {specialTitle && (
            <p className="mt-1.5 text-sm font-medium text-ink">
              {specialTitle}
              {alert.appointment_at && <span className="font-normal text-ink-2"> · {formatDateTime(alert.appointment_at)}</span>}
              {alert.new_documents ? <span className="font-normal text-ink-2"> · {alert.new_documents} ta</span> : null}
            </p>
          )}

          {alert.symptoms.length > 0 && (
            <div className="mt-2 flex flex-wrap gap-1.5">
              {alert.symptoms.map((s) => (
                <Chip key={s}>{s}</Chip>
              ))}
            </div>
          )}

          {alert.rules.length > 0 && (
            <ul className="mt-2 space-y-0.5 text-sm text-ink-2">
              {alert.rules
                .filter((r) => r.zone === zone || r.stage === "red_flag" || r.stage === "clinical")
                .map((r, i) => (
                  <li key={`${r.code}-${i}`}>{describeRule(r, symptomLabels)}</li>
                ))}
            </ul>
          )}

          {alert.explanation_uz && (
            <p className="mt-2 rounded-lg bg-surface-2 px-3 py-2 text-sm text-ink-2">
              <span className="font-medium text-ink">Izoh (AI): </span>
              {alert.explanation_uz}
            </p>
          )}
          {alert.patient_note && (
            <p className="mt-2 whitespace-pre-wrap rounded-lg bg-surface-2 px-3 py-2 text-sm text-ink-2">
              <span className="font-medium text-ink">Bemor izohi: </span>{alert.patient_note}
            </p>
          )}
        </div>

        <div className="flex shrink-0 items-center gap-2">
          <time dateTime={alert.created_at} className="mr-2 text-xs whitespace-nowrap text-ink-muted">
            {timeAgo(alert.created_at, now)}
          </time>
          <Link
            href={
              alert.kind === "documents_uploaded"
                ? `/patients/${alert.patient.id}/documents`
                : `/patients/${alert.patient.id}`
            }
            onClick={onView}
            className="rounded-lg bg-accent px-3.5 py-2 text-sm font-medium text-white hover:brightness-110"
          >
            {alert.kind === "documents_uploaded" ? "Solishtirish" : "Koʻrish"}
          </Link>
          {alert.status !== "handled" && (
            <Button variant="secondary" onClick={onHandle} loading={busy}>
              Hal qilindi
            </Button>
          )}
        </div>
      </div>
    </li>
  );
}
