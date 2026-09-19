"use client";

import Link from "next/link";

import { Screen } from "@/components/mother/ui";
import { ErrorState, Loading } from "@/components/ui";
import { useInbox, useMotherMe, usePregnancy } from "@/hooks/mother";
import { useNow } from "@/hooks/useNow";
import { formatDate } from "@/lib/format";

/** Design §6 Bosh sahifa: greeting, week + progress, and the always-reachable button.
 *  Deliberately no colour/zone indicator anywhere. */
export default function Home() {
  const me = useMotherMe();
  const pregnancy = usePregnancy();
  const inbox = useInbox();
  const now = useNow(60_000);

  if (pregnancy.isPending) return <Loading />;
  if (pregnancy.isError) return <ErrorState error={pregnancy.error} onRetry={() => pregnancy.refetch()} />;
  const p = pregnancy.data;
  const firstName = me.data?.full_name?.split(" ")[0];
  const weeksLeft = Math.max(0, Math.ceil((new Date(p.due_date).getTime() - now) / (7 * 86_400_000)));

  return (
    <Screen>
      <div className="flex items-start justify-between gap-3">
        <p className="text-base text-ink-2">Assalomu alaykum{firstName ? `, ${firstName}` : ""}!</p>
        <Link
          href="/m/xabarlar"
          className="relative -mt-1 flex min-h-11 items-center gap-2 rounded-full border border-border px-4 text-sm font-medium text-ink"
        >
          Xabarlar
          {(inbox.data?.unread ?? 0) > 0 && (
            <span className="min-w-6 rounded-full bg-accent px-1.5 text-center text-xs font-semibold text-white">
              {inbox.data?.unread}
            </span>
          )}
        </Link>
      </div>
      <h1 className="mt-1 text-3xl font-semibold text-ink">
        {p.week}-hafta, {p.day}-kun
      </h1>
      <div className="mt-4">
        <div
          className="h-2 w-full overflow-hidden rounded-full bg-surface-2"
          role="progressbar"
          aria-valuenow={Math.round(p.progress * 100)}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label="Tugʻish sanasigacha"
        >
          <div className="h-full rounded-full bg-accent" style={{ width: `${p.progress * 100}%` }} />
        </div>
        <p className="mt-2 text-sm text-ink-muted">
          Taxminiy tugʻish: {formatDate(p.due_date)} · yana {weeksLeft} hafta
        </p>
      </div>

      <section className="mt-6 rounded-2xl border border-border p-5">
        <p className="text-sm font-semibold text-ink">Bu hafta bolangiz</p>
        <p className="mt-2 text-sm leading-relaxed text-ink-2">
          Har kuni bola harakatlarini kuzatib boring, yetarlicha suv iching va dam oling. Biror narsa
          sizni bezovta qilsa, pastdagi tugma orqali shifokoringizga xabar bering.
        </p>
      </section>

      <Link
        href="/m/shikoyat"
        className="mt-6 flex min-h-16 w-full items-center justify-center rounded-2xl bg-accent px-5 text-lg font-semibold text-white"
      >
        Oʻzimni yomon his qilyapman
      </Link>

      <section className="mt-6 rounded-2xl bg-surface-2 p-5">
        <p className="text-xs font-medium text-ink-muted">Shifokoringiz</p>
        <p className="mt-1 font-semibold text-ink">{p.doctor.full_name}</p>
        <p className="text-sm text-ink-2">{p.clinic.name}</p>
        <a href={`tel:${p.doctor.phone.replace(/\s/g, "")}`} className="mt-2 inline-block text-sm font-semibold text-accent">
          {p.doctor.phone}
        </a>
      </section>
    </Screen>
  );
}
