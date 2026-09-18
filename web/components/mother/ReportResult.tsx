import type { DoctorPublic } from "@/lib/types";

import { BigButton } from "./ui";

const AMBULANCE = "103";

export interface ResultView {
  urgent: boolean;
  title: string;
  message: string;
  instructions: string[];
  doctor: DoctorPublic | null;
}

/** Full-screen result (design §6). Urgent: tap-to-call doctor + ambulance, two lines of
 *  instruction. Never names a zone or colour — urgency is conveyed by the words. */
export function ReportResult({ view, onClose }: { view: ResultView; onClose: () => void }) {
  if (view.urgent) {
    return (
      <div role="alertdialog" aria-labelledby="result-title" className="fixed inset-0 z-50 mx-auto flex max-w-md flex-col bg-surface px-5 pt-10 pb-8">
        <div className="flex-1">
          <p className="text-sm font-semibold tracking-wide text-zone-red uppercase">Shoshilinch</p>
          <h1 id="result-title" className="mt-2 text-3xl font-semibold text-ink">
            {view.title}
          </h1>
          <p className="mt-3 text-base text-ink-2">{view.message}</p>
          <ol className="mt-6 space-y-3">
            {view.instructions.map((line, i) => (
              <li key={line} className="flex gap-3 text-base text-ink">
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-surface-2 text-sm font-semibold">
                  {i + 1}
                </span>
                {line}
              </li>
            ))}
          </ol>
        </div>
        <div className="space-y-3">
          {view.doctor && (
            <a
              href={`tel:${view.doctor.phone.replace(/\s/g, "")}`}
              className="flex min-h-16 w-full flex-col items-center justify-center rounded-2xl bg-zone-red px-5 text-white"
            >
              <span className="text-lg font-semibold">Shifokorga qoʻngʻiroq</span>
              <span className="text-sm opacity-90">
                {view.doctor.full_name} · {view.doctor.phone}
              </span>
            </a>
          )}
          <a
            href={`tel:${AMBULANCE}`}
            className="flex min-h-14 w-full items-center justify-center rounded-2xl border-2 border-zone-red text-lg font-semibold text-ink"
          >
            Tez yordam — {AMBULANCE}
          </a>
          <button onClick={onClose} className="min-h-12 w-full text-sm text-ink-2">
            Yopish
          </button>
        </div>
      </div>
    );
  }

  return (
    <div role="dialog" aria-labelledby="result-title" className="fixed inset-0 z-50 mx-auto flex max-w-md flex-col bg-surface px-5 pt-14 pb-8">
      <div className="flex-1">
        <h1 id="result-title" className="text-2xl font-semibold text-ink">
          {view.title}
        </h1>
        <p className="mt-3 text-base leading-relaxed text-ink-2">{view.message}</p>
        {view.instructions.map((line) => (
          <p key={line} className="mt-4 rounded-2xl bg-surface-2 p-4 text-base text-ink">
            {line}
          </p>
        ))}
      </div>
      <BigButton onClick={onClose}>Bosh sahifaga qaytish</BigButton>
    </div>
  );
}
