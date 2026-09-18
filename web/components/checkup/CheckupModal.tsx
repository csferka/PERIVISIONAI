"use client";

import { useEffect, useState, type FormEvent } from "react";

import { Button, Field } from "@/components/ui";
import { useRecordCheckup } from "@/hooks/queries";
import { errorMessage } from "@/lib/api";
import type { CheckupInput, CheckupResult, FetalPosition, UrineProtein } from "@/lib/types";

type NumberKey =
  | "bp_systolic"
  | "bp_diastolic"
  | "pulse"
  | "weight_kg"
  | "fundal_height_cm"
  | "fetal_heart_rate"
  | "hemoglobin"
  | "blood_glucose";

const GROUPS: { title: string; fields: { key: NumberKey; label: string; step?: string }[] }[] = [
  {
    title: "Hayotiy koʻrsatkichlar",
    fields: [
      { key: "bp_systolic", label: "Sistolik bosim, mmHg" },
      { key: "bp_diastolic", label: "Diastolik bosim, mmHg" },
      { key: "pulse", label: "Puls, zarba/daq" },
      { key: "weight_kg", label: "Vazn, kg", step: "0.1" },
    ],
  },
  {
    title: "Akusherlik",
    fields: [
      { key: "fundal_height_cm", label: "Bachadon tubi balandligi, sm", step: "0.5" },
      { key: "fetal_heart_rate", label: "Homila yurak urishi, zarba/daq" },
    ],
  },
  {
    title: "Tahlillar",
    fields: [
      { key: "hemoglobin", label: "Gemoglobin, g/L" },
      { key: "blood_glucose", label: "Nahorgi qon shakari, mmol/L", step: "0.1" },
    ],
  },
];

const SELECT_CLASS = "w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink";

export function CheckupModal({
  patientId,
  onClose,
  onSaved,
}: {
  patientId: string;
  onClose: () => void;
  onSaved: (result: CheckupResult) => void;
}) {
  const [values, setValues] = useState<Partial<Record<NumberKey, string>>>({});
  const [position, setPosition] = useState<FetalPosition | "">("");
  const [protein, setProtein] = useState<UrineProtein | "">("");
  const [notes, setNotes] = useState("");
  const save = useRecordCheckup(patientId);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  function submit(e: FormEvent) {
    e.preventDefault();
    const input: CheckupInput = {};
    for (const [key, raw] of Object.entries(values) as [NumberKey, string][]) {
      if (raw.trim() !== "") input[key] = Number(raw);
    }
    if (position) input.fetal_position = position;
    if (protein) input.urine_protein = protein;
    if (notes.trim()) input.notes = notes.trim();
    save.mutate(input, { onSuccess: onSaved });
  }

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/40 px-4 py-10" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="checkup-title"
        className="w-full max-w-2xl rounded-2xl bg-surface shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <form onSubmit={submit}>
          <header className="flex items-center justify-between border-b border-border px-6 py-4">
            <h2 id="checkup-title" className="text-lg font-semibold text-ink">
              Yangi koʻrik
            </h2>
            <button type="button" onClick={onClose} className="text-sm text-ink-2 hover:text-ink" aria-label="Yopish">
              ✕
            </button>
          </header>

          <div className="space-y-5 px-6 py-5">
            {GROUPS.map((group) => (
              <fieldset key={group.title}>
                <legend className="mb-2 text-xs font-semibold tracking-wide text-ink-muted uppercase">
                  {group.title}
                </legend>
                <div className="grid grid-cols-2 gap-3">
                  {group.fields.map((f) => (
                    <Field
                      key={f.key}
                      label={f.label}
                      type="number"
                      inputMode="decimal"
                      step={f.step ?? "1"}
                      value={values[f.key] ?? ""}
                      onChange={(e) => setValues((v) => ({ ...v, [f.key]: e.target.value }))}
                    />
                  ))}
                  {group.title === "Akusherlik" && (
                    <label className="block">
                      <span className="mb-1 block text-xs font-medium text-ink-2">Homila holati</span>
                      <select value={position} onChange={(e) => setPosition(e.target.value as FetalPosition | "")} className={SELECT_CLASS}>
                        <option value="">—</option>
                        <option value="cephalic">Boshi bilan</option>
                        <option value="breech">Dumbasi bilan</option>
                        <option value="transverse">Koʻndalang</option>
                        <option value="unknown">Aniqlanmagan</option>
                      </select>
                    </label>
                  )}
                  {group.title === "Tahlillar" && (
                    <label className="block">
                      <span className="mb-1 block text-xs font-medium text-ink-2">Siydikda oqsil</span>
                      <select value={protein} onChange={(e) => setProtein(e.target.value as UrineProtein | "")} className={SELECT_CLASS}>
                        <option value="">—</option>
                        <option value="negative">Manfiy</option>
                        <option value="trace">Iz (trace)</option>
                        <option value="1+">1+</option>
                        <option value="2+">2+</option>
                        <option value="3+">3+</option>
                      </select>
                    </label>
                  )}
                </div>
              </fieldset>
            ))}

            <label className="block">
              <span className="mb-1 block text-xs font-medium text-ink-2">Izoh</span>
              <textarea
                rows={3}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                className="w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink"
              />
            </label>

            {save.isError && (
              <p role="alert" className="text-sm text-zone-red">
                {errorMessage(save.error)}
              </p>
            )}
          </div>

          <footer className="flex justify-end gap-2 border-t border-border px-6 py-4">
            <Button type="button" variant="secondary" onClick={onClose}>
              Bekor qilish
            </Button>
            <Button type="submit" loading={save.isPending}>
              Saqlash
            </Button>
          </footer>
        </form>
      </div>
    </div>
  );
}
