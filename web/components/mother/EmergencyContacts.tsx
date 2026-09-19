"use client";

import { useState } from "react";
import { createPortal } from "react-dom";

import { useEmergencyContacts } from "@/hooks/mother";

function tel(n: string): string {
  return `tel:${n.replace(/[^\d+]/g, "")}`;
}

/** The three numbers, as large tap-to-call rows. Neutral wording: always available,
 *  never a statement about her condition. */
export function ContactList() {
  const contacts = useEmergencyContacts();
  const c = contacts.data;
  if (!c) {
    return (
      <a href="tel:103" className="flex min-h-14 items-center justify-between rounded-2xl border border-border px-4">
        <span className="font-semibold text-ink">Tez yordam</span>
        <span className="text-lg font-semibold text-accent">103</span>
      </a>
    );
  }
  const rows = [
    c.clinic_phone && { label: `${c.clinic_name} (24/7)`, number: c.clinic_phone },
    { label: `Shifokoringiz — ${c.doctor_name}`, number: c.doctor_phone },
    { label: "Tez yordam", number: c.ambulance },
  ].filter(Boolean) as { label: string; number: string }[];

  return (
    <ul className="space-y-2">
      {rows.map((r) => (
        <li key={r.label}>
          <a href={tel(r.number)} className="flex min-h-14 items-center justify-between gap-3 rounded-2xl border border-border px-4 py-2">
            <span className="min-w-0 text-sm font-medium text-ink">{r.label}</span>
            <span className="shrink-0 font-semibold text-accent">{r.number}</span>
          </a>
        </li>
      ))}
    </ul>
  );
}

/** Header button available on every tab; opens the contacts as a bottom sheet. */
export function EmergencyButton() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="flex min-h-10 items-center gap-1.5 rounded-full border border-border px-3.5 text-sm font-medium text-ink"
      >
        <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth={2} aria-hidden>
          <path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2" />
        </svg>
        Aloqa
      </button>
      {open && <EmergencySheet onClose={() => setOpen(false)} />}
    </>
  );
}

/** Rendered into <body>: an ancestor with backdrop-filter (the sticky header) would
 *  otherwise trap this "fixed" overlay inside itself and clip the numbers. */
export function EmergencySheet({ onClose }: { onClose: () => void }) {
  return createPortal(
    <div className="fixed inset-0 z-50 mx-auto flex max-w-md flex-col justify-end bg-black/40" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Shoshilinch aloqa"
        className="space-y-4 rounded-t-3xl bg-surface p-5 pb-8"
        onClick={(e) => e.stopPropagation()}
      >
        <div>
          <p className="text-lg font-semibold text-ink">Shoshilinch aloqa</p>
          <p className="text-sm text-ink-2">Istalgan vaqtda qoʻngʻiroq qilishingiz mumkin.</p>
        </div>
        <ContactList />
        <button type="button" onClick={onClose} className="min-h-12 w-full text-sm font-medium text-ink-2 hover:text-ink">
          Yopish
        </button>
      </div>
    </div>,
    document.body,
  );
}
