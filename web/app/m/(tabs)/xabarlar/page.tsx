"use client";

import Link from "next/link";
import { useEffect } from "react";

import { SpeakButton } from "@/components/mother/SpeakButton";
import { Screen } from "@/components/mother/ui";
import { cx, ErrorState, Loading } from "@/components/ui";
import { useAnswerAppointment, useInbox, useMarkRead } from "@/hooks/mother";
import { errorMessage } from "@/lib/api";
import { formatDateTime, timeAgo } from "@/lib/format";
import type { InboxItem } from "@/lib/types";

const STATUS_TEXT = {
  confirmed: "Siz tasdiqladingiz",
  declined: "Siz rad etdingiz",
  done: "Qabul boʻlib oʻtdi",
} as const;

/** Design §6 Xabarlar: messages from the doctor; proposals offer Tasdiqlash / Rad etish. */
export default function Xabarlar() {
  const inbox = useInbox();
  const markRead = useMarkRead();

  // Opening the inbox marks plain messages read; proposals stay unread until answered.
  const unreadPlain = inbox.data?.items.filter((n) => !n.read_at && n.kind !== "appointment_proposal") ?? [];
  const toMark = unreadPlain.map((n) => n.id).join(",");
  useEffect(() => {
    if (toMark) toMark.split(",").forEach((id) => markRead.mutate(id));
    // markRead is stable enough for this fire-once-per-set effect
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [toMark]);

  return (
    <Screen title="Xabarlar" subtitle="Shifokoringizdan kelgan xabarlar">
      <Link href="/m/home" className="-mt-4 mb-4 block text-sm text-ink-2">
        ← Bosh sahifa
      </Link>
      {inbox.isPending ? (
        <Loading />
      ) : inbox.isError ? (
        <ErrorState error={inbox.error} onRetry={() => inbox.refetch()} />
      ) : inbox.data.items.length === 0 ? (
        <p className="rounded-2xl bg-surface-2 p-5 text-center text-sm text-ink-2">Hozircha xabar yoʻq.</p>
      ) : (
        <ul className="space-y-3">
          {inbox.data.items.map((item) => (
            <li key={item.id}>
              {item.kind === "appointment_proposal" && item.appointment ? (
                <AppointmentCard item={item} />
              ) : (
                <div className={cx("rounded-2xl border p-4", item.read_at ? "border-border" : "border-accent")}>
                  <div className="flex items-baseline justify-between gap-3">
                    <p className="font-semibold text-ink">{item.title_uz}</p>
                    <time className="shrink-0 text-xs text-ink-muted">{timeAgo(item.created_at)}</time>
                  </div>
                  <div className="mt-1.5 flex items-start gap-3">
                    <p className="flex-1 text-base leading-relaxed text-ink-2">{item.body_uz}</p>
                    <SpeakButton path={`/notifications/${item.id}/speech`} label={item.title_uz} />
                  </div>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </Screen>
  );
}

function AppointmentCard({ item }: { item: InboxItem }) {
  const answer = useAnswerAppointment();
  const a = item.appointment!;
  const open = a.status === "proposed";

  return (
    <div className={cx("rounded-2xl border p-4", open ? "border-accent" : "border-border")}>
      <p className="font-semibold text-ink">{item.title_uz}</p>
      <p className="mt-2 text-2xl font-semibold text-ink">{formatDateTime(a.scheduled_for)}</p>
      <p className="mt-1 text-sm text-ink-2">
        {a.doctor_name} · {a.clinic_name}
      </p>
      {open ? (
        <div className="mt-4 grid grid-cols-2 gap-3">
          <button
            onClick={() => answer.mutate({ id: a.id, confirm: true })}
            disabled={answer.isPending}
            className="min-h-12 rounded-xl bg-accent font-semibold text-white disabled:opacity-50"
          >
            Tasdiqlash
          </button>
          <button
            onClick={() => answer.mutate({ id: a.id, confirm: false })}
            disabled={answer.isPending}
            className="min-h-12 rounded-xl border border-border font-semibold text-ink disabled:opacity-50"
          >
            Rad etish
          </button>
        </div>
      ) : (
        <p className="mt-3 text-sm font-medium text-ink-2">{STATUS_TEXT[a.status as keyof typeof STATUS_TEXT]}</p>
      )}
      {answer.isError && (
        <p role="alert" className="mt-2 text-sm text-zone-red">
          {errorMessage(answer.error)}
        </p>
      )}
    </div>
  );
}
