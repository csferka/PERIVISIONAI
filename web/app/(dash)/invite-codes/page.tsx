"use client";

import { useState } from "react";

import { Button, EmptyState, ErrorState, Loading } from "@/components/ui";
import { useCreateInviteCode, useInviteCodes } from "@/hooks/queries";
import { errorMessage } from "@/lib/api";
import { formatDate } from "@/lib/format";
import type { InviteCode } from "@/lib/types";

const STATUS: Record<InviteCode["status"], string> = {
  unused: "Foydalanilmagan",
  used: "Foydalanilgan",
  expired: "Muddati oʻtgan",
};

export default function InviteCodesPage() {
  const codes = useInviteCodes();
  const create = useCreateInviteCode();
  const [copied, setCopied] = useState<string | null>(null);

  async function copy(code: string) {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(code);
      setTimeout(() => setCopied(null), 1500);
    } catch {
      // clipboard blocked; the code is on screen to read out
    }
  }

  return (
    <div className="mx-auto max-w-4xl">
      <header className="mb-5 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-ink">Taklif kodlari</h1>
          <p className="mt-1 text-sm text-ink-muted">
            Bemor ilovada shu kodni kiritib sizga biriktiriladi. Har bir kod bir marta, 7 kun amal qiladi.
          </p>
        </div>
        <Button onClick={() => create.mutate()} loading={create.isPending}>
          Yangi kod yaratish
        </Button>
      </header>
      {create.isError && (
        <p role="alert" className="mb-3 text-sm text-zone-red">
          {errorMessage(create.error)}
        </p>
      )}

      {codes.isPending ? (
        <Loading />
      ) : codes.isError ? (
        <ErrorState error={codes.error} onRetry={() => codes.refetch()} />
      ) : codes.data.length === 0 ? (
        <EmptyState title="Hali kod yaratilmagan" hint="Birinchi bemoringiz uchun kod yarating." />
      ) : (
        <ul className="divide-y divide-border rounded-xl border border-border bg-surface">
          {codes.data.map((c) => (
            <li key={c.id} className="flex flex-wrap items-center gap-4 px-5 py-3.5">
              <code className="font-mono text-lg font-semibold tracking-widest text-ink">{c.code}</code>
              <span className="text-sm text-ink-2">{STATUS[c.status]}</span>
              <span className="text-sm text-ink-muted">
                {c.used_by ? `→ ${c.used_by.full_name ?? "bemor"}` : `amal qiladi: ${formatDate(c.expires_at)}`}
              </span>
              {c.status === "unused" && (
                <Button variant="ghost" className="ml-auto" onClick={() => copy(c.code)}>
                  {copied === c.code ? "Nusxalandi ✓" : "Nusxalash"}
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
