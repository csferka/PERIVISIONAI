"use client";

import { useEffect, useState, type FormEvent, type ReactNode } from "react";

import { Button, Card, cx } from "@/components/ui";
import { useProposeAppointment, useSendAction } from "@/hooks/queries";
import { errorMessage } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import type { ActionType, ActionView, AppointmentStatus, AppointmentView } from "@/lib/types";

// Mirrors backend patient_messages.ACTION_DEFAULTS; the doctor may edit before sending.
const ACTIONS: Record<ActionType, { label: string; text: string }> = {
  come_in: { label: "Klinikaga kelsin", text: "Iltimos, bugun klinikaga keling — sizni koʻrishim kerak." },
  repeat_test: {
    label: "Tahlilni qayta topshirsin",
    text: "Iltimos, tahlilni qayta topshiring va natijasini menga yuboring.",
  },
  rest: {
    label: "Dam olsin, kuzatsin",
    text: "Dam oling va holatingizni kuzatib boring. Belgilar kuchaysa, darhol xabar bering.",
  },
};

const STATUS: Record<AppointmentStatus, string> = {
  proposed: "javob kutilmoqda",
  confirmed: "tasdiqlandi",
  declined: "rad etildi",
  done: "boʻlib oʻtdi",
};

function Dialog({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/40 px-4 py-16" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className="w-full max-w-lg rounded-2xl bg-surface shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <header className="flex items-center justify-between border-b border-border px-6 py-4">
          <h2 className="text-lg font-semibold text-ink">{title}</h2>
          <button onClick={onClose} className="text-sm text-ink-2" aria-label="Yopish">
            ✕
          </button>
        </header>
        <div className="px-6 py-5">{children}</div>
      </div>
    </div>
  );
}

function ActionDialog({ patientId, onClose, onSent }: { patientId: string; onClose: () => void; onSent: (msg: string) => void }) {
  const [type, setType] = useState<ActionType>("come_in");
  const [text, setText] = useState(ACTIONS.come_in.text);
  const send = useSendAction(patientId);

  function choose(t: ActionType) {
    setType(t);
    setText(ACTIONS[t].text);
  }
  function submit(e: FormEvent) {
    e.preventDefault();
    send.mutate({ action_type: type, message_uz: text.trim() }, { onSuccess: () => onSent("Chora bemorga yuborildi.") });
  }

  return (
    <Dialog title="Chora yuborish" onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <div role="radiogroup" aria-label="Chora turi" className="grid gap-2">
          {(Object.keys(ACTIONS) as ActionType[]).map((t) => (
            <label
              key={t}
              className={cx(
                "flex cursor-pointer items-center gap-3 rounded-lg border px-3 py-2.5 text-sm",
                type === t ? "border-accent bg-surface-2 font-medium text-ink" : "border-border text-ink-2",
              )}
            >
              <input type="radio" name="action" checked={type === t} onChange={() => choose(t)} />
              {ACTIONS[t].label}
            </label>
          ))}
        </div>
        <label className="block">
          <span className="mb-1 block text-xs font-medium text-ink-2">Bemorga xabar</span>
          <textarea
            rows={3}
            required
            maxLength={1000}
            value={text}
            onChange={(e) => setText(e.target.value)}
            className="w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink"
          />
        </label>
        {send.isError && (
          <p role="alert" className="text-sm text-zone-red">
            {errorMessage(send.error)}
          </p>
        )}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose}>
            Bekor qilish
          </Button>
          <Button type="submit" loading={send.isPending}>
            Yuborish
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

function tomorrowAt10(): string {
  const d = new Date(Date.now() + 86_400_000);
  d.setHours(10, 0, 0, 0);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T10:00`;
}

function AppointmentDialog({ patientId, onClose, onSent }: { patientId: string; onClose: () => void; onSent: (msg: string) => void }) {
  const [value, setValue] = useState(tomorrowAt10);
  const propose = useProposeAppointment(patientId);

  function submit(e: FormEvent) {
    e.preventDefault();
    // datetime-local is the doctor's local time; toISOString carries it as an exact instant.
    propose.mutate(new Date(value).toISOString(), {
      onSuccess: (a) => onSent(`Qabul taklif qilindi: ${formatDateTime(a.scheduled_for)}. Bemor javobini kuting.`),
    });
  }

  return (
    <Dialog title="Qabulga yozish" onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <label className="block">
          <span className="mb-1 block text-xs font-medium text-ink-2">Sana va vaqt</span>
          <input
            type="datetime-local"
            required
            value={value}
            onChange={(e) => setValue(e.target.value)}
            className="w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink"
          />
        </label>
        <p className="text-xs text-ink-muted">Bemor ilovada tasdiqlaydi yoki rad etadi. Rad etsa, ogohlantirishlarda koʻrasiz.</p>
        {propose.isError && (
          <p role="alert" className="text-sm text-zone-red">
            {errorMessage(propose.error)}
          </p>
        )}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose}>
            Bekor qilish
          </Button>
          <Button type="submit" loading={propose.isPending}>
            Taklif qilish
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

/** Design §6 action box: Yangi koʻrik · Chora yuborish · Qabulga yozish, plus history. */
export function ActionBox({
  patientId,
  onNewCheckup,
  appointments,
  actions,
}: {
  patientId: string;
  onNewCheckup: () => void;
  appointments: AppointmentView[];
  actions: ActionView[];
}) {
  const [open, setOpen] = useState<"action" | "appointment" | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const done = (msg: string) => {
    setOpen(null);
    setNotice(msg);
  };

  return (
    <Card title="Harakatlar">
      <div className="flex flex-wrap gap-2">
        <Button onClick={onNewCheckup}>Yangi koʻrik</Button>
        <Button variant="secondary" onClick={() => setOpen("action")}>
          Chora yuborish
        </Button>
        <Button variant="secondary" onClick={() => setOpen("appointment")}>
          Qabulga yozish
        </Button>
      </div>
      {notice && (
        <p role="status" className="mt-3 text-sm text-ink-2">
          {notice}
        </p>
      )}

      {(appointments.length > 0 || actions.length > 0) && (
        <div className="mt-4 space-y-3 border-t border-border pt-3 text-sm">
          {appointments.length > 0 && (
            <div>
              <p className="mb-1 text-xs font-medium text-ink-muted">Qabullar</p>
              <ul className="space-y-1">
                {appointments.map((a) => (
                  <li key={a.id} className="flex justify-between gap-3">
                    <span className="text-ink">{formatDateTime(a.scheduled_for)}</span>
                    <span className={cx(a.status === "declined" ? "font-medium text-zone-red" : "text-ink-2")}>
                      {STATUS[a.status]}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {actions.length > 0 && (
            <div>
              <p className="mb-1 text-xs font-medium text-ink-muted">Yuborilgan choralar</p>
              <ul className="space-y-1">
                {actions.map((a) => (
                  <li key={a.id} className="text-ink-2">
                    <span className="text-ink">{ACTIONS[a.action_type].label}</span> · {formatDateTime(a.created_at)}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {open === "action" && <ActionDialog patientId={patientId} onClose={() => setOpen(null)} onSent={done} />}
      {open === "appointment" && <AppointmentDialog patientId={patientId} onClose={() => setOpen(null)} onSent={done} />}
    </Card>
  );
}
