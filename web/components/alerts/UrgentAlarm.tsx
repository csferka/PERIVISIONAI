"use client";

import { useRouter } from "next/navigation";

import { useMarkAlert } from "@/hooks/queries";
import { enableAlarm } from "@/hooks/useUrgentAlarm";
import { ring } from "@/lib/alarm";
import type { Alert } from "@/lib/types";

/** Red banner over every dashboard page while an urgent alert is unopened. It rings until
 *  the doctor opens the alert or presses "Qabul qildim" (both mark it seen on the server). */
export function UrgentAlarmBanner({
  urgent,
  audioReady,
  rings,
}: {
  urgent: Alert[];
  audioReady: boolean;
  rings: number;
}) {
  const router = useRouter();
  const mark = useMarkAlert();

  if (urgent.length === 0) return null;
  const first = urgent[0];

  function open() {
    mark.mutate({ id: first.id, action: "seen" });
    router.push(`/patients/${first.patient.id}`);
  }
  function acknowledgeAll() {
    for (const a of urgent) mark.mutate({ id: a.id, action: "seen" });
  }

  return (
    <div
      role="alert"
      data-alarm="ringing"
      data-rings={rings}
      className="sticky top-0 z-40 flex flex-wrap items-center gap-x-4 gap-y-2 bg-zone-red px-6 py-3 text-white shadow-md"
    >
      <span aria-hidden className="pulse-dot h-3 w-3 rounded-full bg-white" />
      <div className="min-w-0 flex-1">
        <p className="font-semibold">
          SHOSHILINCH: {urgent.length} ta yangi ogohlantirish
        </p>
        <p className="truncate text-sm opacity-95">
          {urgent
            .slice(0, 3)
            .map((a) => `${a.patient.full_name ?? "Bemor"}${a.symptoms.length ? ` — ${a.symptoms.join(", ")}` : ""}`)
            .join(" · ")}
        </p>
        {!audioReady && (
          <p className="mt-1 text-sm font-medium underline">Ovoz bloklangan — yoqish uchun sahifaning istalgan joyini bosing</p>
        )}
      </div>
      <button onClick={open} className="rounded-lg bg-white px-4 py-2 text-sm font-semibold text-ink">
        Koʻrish
      </button>
      <button
        onClick={acknowledgeAll}
        disabled={mark.isPending}
        className="rounded-lg border border-white/70 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
      >
        Qabul qildim
      </button>
    </div>
  );
}

/** Sidebar control: shows whether the alarm can sound; the click itself unlocks audio
 *  (global listener), asks for system notifications, and plays a test ring. */
export function AlarmStatus({ audioReady }: { audioReady: boolean }) {
  async function enable() {
    if (await enableAlarm()) ring();
  }
  return (
    <div className="mx-3 mb-2 rounded-lg border border-border px-3 py-2 text-xs">
      {audioReady ? (
        <div className="flex items-center justify-between gap-2">
          <span className="text-ink-2">🔔 Ovozli signal yoqilgan</span>
          <button onClick={enable} className="text-accent hover:underline">
            Sinab koʻrish
          </button>
        </div>
      ) : (
        <button onClick={enable} className="w-full text-left font-medium text-zone-red">
          🔕 Signalni yoqish
        </button>
      )}
    </div>
  );
}
