"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";

import { BigButton, Screen } from "@/components/mother/ui";
import { Loading } from "@/components/ui";
import { useMotherMe, usePregnancy } from "@/hooks/mother";
import { clearTokens } from "@/lib/auth";
import { formatDate } from "@/lib/format";

export default function Profil() {
  const router = useRouter();
  const qc = useQueryClient();
  const me = useMotherMe();
  const pregnancy = usePregnancy();

  if (me.isPending || pregnancy.isPending) return <Loading />;

  function logout() {
    clearTokens("mother");
    qc.removeQueries({ queryKey: ["m"] });
    router.replace("/m/login");
  }

  const rows: [string, string | undefined | null][] = [
    ["Ism", me.data?.full_name],
    ["Elektron pochta", me.data?.email],
    ["Homiladorlik", pregnancy.data ? `${pregnancy.data.pregnancy_number}-homiladorlik` : null],
    ["Taxminiy tugʻish", pregnancy.data ? formatDate(pregnancy.data.due_date) : null],
    ["Shifokor", pregnancy.data?.doctor.full_name],
    ["Klinika", pregnancy.data?.clinic.name],
  ];

  return (
    <Screen title="Profil">
      <dl className="divide-y divide-border rounded-2xl border border-border">
        {rows.map(([label, value]) => (
          <div key={label} className="flex justify-between gap-4 px-4 py-3.5 text-base">
            <dt className="text-ink-muted">{label}</dt>
            <dd className="text-right text-ink">{value ?? "—"}</dd>
          </div>
        ))}
      </dl>
      <BigButton variant="secondary" className="mt-6" onClick={logout}>
        Chiqish
      </BigButton>
    </Screen>
  );
}
