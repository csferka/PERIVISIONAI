"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { ReportResult, type ResultView } from "@/components/mother/ReportResult";
import { BigButton, FormError } from "@/components/mother/ui";
import { cx, ErrorState, Loading } from "@/components/ui";
import { useSubmitReport, useSymptomList } from "@/hooks/mother";
import { ApiError, errorMessage } from "@/lib/api";
import type { SymptomOption } from "@/lib/types";

/** Shown when the report could not be delivered — identical whatever she ticked, so it
 *  reveals nothing; it points to the always-available emergency contacts. */
const NOT_SENT = {
  title: "Xabar yuborilmadi",
  message: "Internet aloqasi yoʻq, shikoyatingiz shifokorga yetib bormadi.",
  instructions: [
    "Aloqa tiklangach qayta yuboring. Kerak boʻlsa, pastdagi tugma orqali qoʻngʻiroq qiling.",
  ],
};

export default function Shikoyat() {
  const router = useRouter();
  const symptoms = useSymptomList();
  const submit = useSubmitReport();
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [result, setResult] = useState<ResultView | null>(null);

  if (symptoms.isPending) return <Loading />;
  if (symptoms.isError) return <ErrorState error={symptoms.error} onRetry={() => symptoms.refetch()} />;

  const urgent = symptoms.data.filter((s) => s.urgent_section);
  const other = symptoms.data.filter((s) => !s.urgent_section);
  const toggle = (id: string) =>
    setPicked((s) => {
      const n = new Set(s);
      if (n.has(id)) n.delete(id);
      else n.add(id);
      return n;
    });

  function send() {
    submit.mutate([...picked], {
      onSuccess: (r) => setResult({ title: r.title_uz, message: r.message_uz, instructions: r.instructions_uz }),
      onError: (err) => {
        const unreachable = !(err instanceof ApiError) || err.status === 0 || err.status >= 500;
        if (unreachable) setResult(NOT_SENT);
      },
    });
  }

  function close() {
    setResult(null);
    setPicked(new Set());
    submit.reset();
    router.push("/m/home");
  }

  return (
    <div>
      <div className="px-5 pt-6">
        <h1 className="text-2xl font-semibold text-ink">Shikoyat</h1>
        <p className="mt-1 text-sm text-ink-2">Sizda bor belgilarni tanlang va yuboring.</p>
      </div>

      {/* Red-flag symptoms stay first (design order) but are labelled and styled neutrally:
          filling in the form must not tell her that a symptom means danger. */}
      <section className="mt-5 px-5" aria-labelledby="urgent-heading">
        <h2 id="urgent-heading" className="mb-2 text-sm font-semibold text-ink-2">
          Asosiy belgilar
        </h2>
        <SymptomList items={urgent} picked={picked} onToggle={toggle} />
      </section>

      <section className="mt-6 px-5" aria-labelledby="other-heading">
        <h2 id="other-heading" className="mb-2 text-sm font-semibold text-ink-2">
          Boshqa belgilar
        </h2>
        <SymptomList items={other} picked={picked} onToggle={toggle} />
      </section>

      <div className="sticky bottom-16 mt-6 border-t border-border bg-surface px-5 pt-3 pb-4">
        <FormError message={submit.isError && !result ? errorMessage(submit.error) : null} />
        <BigButton className="mt-2" disabled={picked.size === 0} loading={submit.isPending} onClick={send}>
          Yuborish{picked.size ? ` (${picked.size})` : ""}
        </BigButton>
      </div>

      {result && <ReportResult view={result} onClose={close} />}
    </div>
  );
}

function SymptomList({
  items,
  picked,
  onToggle,
}: {
  items: SymptomOption[];
  picked: Set<string>;
  onToggle: (id: string) => void;
}) {
  return (
    <ul className="divide-y divide-border rounded-2xl border border-border">
      {items.map((s) => {
        const on = picked.has(s.id);
        return (
          <li key={s.id}>
            <button
              role="switch"
              aria-checked={on}
              onClick={() => onToggle(s.id)}
              className="flex min-h-14 w-full items-center gap-3 px-4 text-left"
            >
              <span aria-hidden className="text-xl">
                {s.emoji}
              </span>
              <span className="flex-1 text-base text-ink">{s.label_uz}</span>
              <span
                aria-hidden
                className={cx("relative h-7 w-12 rounded-full transition", on ? "bg-accent" : "bg-surface-2")}
              >
                <span className={cx("absolute top-1 h-5 w-5 rounded-full bg-white shadow transition", on ? "left-6" : "left-1")} />
              </span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}
