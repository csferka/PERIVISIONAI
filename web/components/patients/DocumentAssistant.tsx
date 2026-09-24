"use client";

import { useState } from "react";

import { AuthImage } from "@/components/ui/AuthImage";
import { api, errorMessage } from "@/lib/api";
import { formatDate } from "@/lib/format";
import type { DocumentAnswer, DocumentTurn, PatientDetail } from "@/lib/types";

type Doc = PatientDetail["documents"][number];
type Exchange = { question: string; result: DocumentAnswer };

export function DocumentAssistant({ patientId, documents, aiAllowed }: { patientId: string; documents: Doc[]; aiAllowed: boolean }) {
  const [selected, setSelected] = useState<string[]>([]);
  const [question, setQuestion] = useState("");
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function toggle(id: string) {
    setSelected((old) => {
      if (old.includes(id)) return old.filter((item) => item !== id);
      return old.length < 2 ? [...old, id] : old;
    });
    setExchanges([]);
    setError(null);
  }

  async function ask() {
    const message = question.trim();
    if (selected.length === 0 || message.length < 3 || busy) return;
    setBusy(true);
    setError(null);
    const history: DocumentTurn[] = exchanges.slice(-3).flatMap((item) => [
      { role: "user", content: item.question },
      { role: "assistant", content: item.result.answer.slice(0, 1500) },
    ]);
    try {
      const { data } = await api.post<DocumentAnswer>(`/doctor/patients/${patientId}/documents/ask`, {
        question: message,
        document_ids: selected,
        history,
      });
      setExchanges((old) => [...old, { question: message, result: data }]);
      setQuestion("");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="mt-6 rounded-xl border border-border bg-surface p-5" aria-labelledby="document-chat-title">
      <h2 id="document-chat-title" className="text-lg font-semibold text-ink">Hujjatlar bo‘yicha AI yordamchi</h2>
      <p className="mt-1 text-sm text-ink-2">
        Savol uchun 1 yoki 2 ta hujjat tanlang. Tanlangan rasmlar OpenAIʼga yuboriladi.
        Javob tibbiy tashxis emas — ko‘rinmaydigan qiymatlarni asl rasmda tekshiring.
      </p>
      {!aiAllowed && (
        <p role="status" className="mt-3 rounded-lg bg-surface-2 p-3 text-sm text-ink-2">
          Hujjatlarni tanlashingiz mumkin, lekin savol yuborish uchun bemor tashqi AI ishloviga rozilik berishi kerak.
          Bemor buni o‘z kabinetining “Hujjatlar” bo‘limida yoqishi mumkin.
        </p>
      )}

      <div className="mt-4 grid gap-2 sm:grid-cols-2">
        {documents.map((doc) => {
          const checked = selected.includes(doc.id);
          return (
            <label key={doc.id} className="flex cursor-pointer items-center gap-3 rounded-lg border border-border p-3 text-sm text-ink">
              <input
                type="checkbox"
                checked={checked}
                disabled={!checked && selected.length >= 2}
                onChange={() => toggle(doc.id)}
              />
              <span>{doc.doc_type === "utt" ? "UTT" : doc.doc_type === "lab" ? "Tahlil" : "Daftarcha"} · {formatDate(doc.uploaded_at)}</span>
            </label>
          );
        })}
      </div>
      <p className="mt-2 text-xs text-ink-muted" aria-live="polite">
        {selected.length} / 2 ta hujjat tanlandi{selected.length === 2 ? ". Boshqasini tanlash uchun bittasini olib tashlang." : "."}
      </p>

      {exchanges.length > 0 && (
        <ol className="mt-5 space-y-4" aria-label="Hujjatlar haqidagi suhbat">
          {exchanges.map((item, index) => (
            <li key={index} className="space-y-2">
              <p className="rounded-xl bg-surface-2 p-3 text-sm font-medium text-ink">Siz: {item.question}</p>
              <div className="rounded-xl border border-border p-3">
                <p className="whitespace-pre-wrap text-sm text-ink">{item.result.answer}</p>
                <div className="mt-3 grid gap-3 sm:grid-cols-2">
                  {item.result.sources.map((source) => (
                    <div key={source.id} className="rounded-lg border border-border p-2 text-xs text-ink-2">
                      <p className="mb-2 font-medium">[{source.number}] {source.doc_type} · {formatDate(source.uploaded_at)}</p>
                      <AuthImage
                        load={() => api.blob(`/doctor/patients/${patientId}/documents/${source.id}/file`)}
                        alt={`Manba ${source.number}`}
                        className="h-36 w-full rounded-md"
                        fit="contain"
                        onOpen={(url) => window.open(url, "_blank", "noopener")}
                      />
                    </div>
                  ))}
                </div>
              </div>
            </li>
          ))}
        </ol>
      )}

      <div className="mt-4 flex flex-col gap-2 sm:flex-row">
        <input
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          onKeyDown={(event) => { if (event.key === "Enter") void ask(); }}
          maxLength={600}
          placeholder="Masalan: mart va iyun UTT natijalarida nima oʻzgargan?"
          aria-label="Hujjatlar haqida savol"
          className="min-w-0 flex-1 rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink"
        />
        <button
          type="button"
          onClick={() => void ask()}
          disabled={!aiAllowed || busy || selected.length === 0 || question.trim().length < 3}
          className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
        >
          {busy ? "Javob olinmoqda…" : "Savol berish"}
        </button>
      </div>
      {error && <p role="alert" className="mt-2 text-sm text-zone-red">{error}</p>}
    </section>
  );
}
