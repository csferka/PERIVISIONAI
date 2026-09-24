import { Chip, EmptyState } from "@/components/ui";
import { formatDateTime } from "@/lib/format";
import type { TimelineEntry } from "@/lib/types";
import { ZoneBadge } from "./ZoneBadge";

export function SymptomTimeline({ entries }: { entries: TimelineEntry[] }) {
  if (entries.length === 0) {
    return <EmptyState title="Hali shikoyat yoʻq" />;
  }
  return (
    <ol className="space-y-3">
      {entries.map((e) => (
        <li key={e.id} className="flex gap-3 border-b border-border pb-3 last:border-0 last:pb-0">
          <div className="w-28 shrink-0 text-xs text-ink-muted">
            <p>{formatDateTime(e.submitted_at)}</p>
            <p>{e.week}-hafta</p>
          </div>
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap gap-1.5">
              {e.symptoms.map((s) => (
                <Chip key={s}>{s}</Chip>
              ))}
            </div>
            {e.red_flag && <p className="mt-1 text-xs font-medium text-ink">Shoshilinch belgi</p>}
            {e.patient_note && (
              <p className="mt-2 whitespace-pre-wrap rounded-lg bg-surface-2 p-2 text-sm text-ink-2">
                Bemor izohi: {e.patient_note}
              </p>
            )}
          </div>
          <div className="shrink-0 text-right">
            {e.zone ? <ZoneBadge zone={e.zone} size="sm" /> : <span className="text-xs text-ink-muted">Hisoblanmadi</span>}
            {e.score !== null && <p className="mt-1 text-xs text-ink-muted">ball {e.score}</p>}
          </div>
        </li>
      ))}
    </ol>
  );
}
