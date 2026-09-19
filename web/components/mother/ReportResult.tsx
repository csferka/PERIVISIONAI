"use client";

import { useState } from "react";

import { EmergencySheet } from "./EmergencyContacts";
import { BigButton } from "./ui";

export interface ResultView {
  title: string;
  message: string;
  instructions: string[];
}

/** After a report: the same calm screen for every report (team decision 2026-09-19) —
 *  it never tells her she is in danger. The emergency contacts button is identical for
 *  everyone, so its presence reveals nothing either. */
export function ReportResult({ view, onClose }: { view: ResultView; onClose: () => void }) {
  const [contacts, setContacts] = useState(false);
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
      <div className="space-y-3">
        <BigButton variant="secondary" onClick={() => setContacts(true)}>
          Shoshilinch aloqa
        </BigButton>
        <BigButton onClick={onClose}>Bosh sahifaga qaytish</BigButton>
      </div>
      {contacts && <EmergencySheet onClose={() => setContacts(false)} />}
    </div>
  );
}
