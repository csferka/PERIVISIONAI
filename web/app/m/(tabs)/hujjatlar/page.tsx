"use client";

import { useRef, useState } from "react";

import { BigButton, FormError, Screen } from "@/components/mother/ui";
import { AuthImage } from "@/components/ui/AuthImage";
import { ErrorState, Loading } from "@/components/ui";
import { useAiConsent, useDocuments, useSetAiConsent, useUploadDocument } from "@/hooks/mother";
import { errorMessage, motherApi } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { shrinkImage } from "@/lib/image";
import type { DocType, MotherDocument } from "@/lib/types";

const TYPE_LABEL: Record<DocType, string> = {
  booklet: "Daftarcha sahifasi",
  lab: "Tahlil natijasi",
  utt: "UTT xulosasi",
};

const VALUE_LABEL: Record<string, string> = {
  hemoglobin: "Gemoglobin",
  blood_glucose: "Qand",
  urine_protein: "Siydikda oqsil",
};

function Status({ doc }: { doc: MotherDocument }) {
  if (doc.reviewed_at) return <p className="text-xs text-ink-2">Shifokoringiz koʻrib chiqdi</p>;
  switch (doc.ocr_status) {
    case "stored":
      return <p className="text-xs text-ink-2">Shifokoringizga yuborildi</p>;
    case "pending":
    case "processing":
      return <p className="text-xs text-ink-muted">Oʻqilmoqda…</p>;
    case "skipped_handwritten":
      return <p className="text-xs text-ink-2">Shifokoringiz koʻrishi uchun saqlandi</p>;
    case "failed":
      return <p className="text-xs text-ink-2">Saqlandi. Shifokoringiz rasmni koʻradi.</p>;
    case "done": {
      const values = Object.entries(doc.extracted_values ?? {});
      if (values.length === 0) return <p className="text-xs text-ink-2">Saqlandi</p>;
      return (
        <ul className="text-xs text-ink-2">
          {values.map(([k, v]) => (
            <li key={k}>
              {VALUE_LABEL[k] ?? k}: {v.value} {v.unit}
            </li>
          ))}
        </ul>
      );
    }
  }
}

/** Design §6 Hujjatlar: thumbnails with date + type, camera button, type picker. */
export default function Hujjatlar() {
  const docs = useDocuments();
  const upload = useUploadDocument();
  const aiConsent = useAiConsent();
  const setAiConsent = useSetAiConsent();
  const input = useRef<HTMLInputElement>(null);
  const [picked, setPicked] = useState<File | null>(null);
  const [prepError, setPrepError] = useState<string | null>(null);

  async function send(docType: DocType) {
    if (!picked) return;
    setPrepError(null);
    let blob: Blob;
    try {
      blob = await shrinkImage(picked);
    } catch {
      setPrepError("Rasmni ochib boʻlmadi. Boshqa rasm tanlang.");
      return;
    }
    upload.mutate({ file: blob, docType }, { onSuccess: () => setPicked(null) });
  }

  return (
    <Screen title="Hujjatlar" subtitle="Tahlil, UTT va daftarcha sahifalarini shifokoringizga yuboring.">
      <div className="mb-4 rounded-2xl border border-border bg-surface p-4 text-sm text-ink-2">
        <p>Shifokoringiz AI yordamida hujjatlaringiz haqida savol berishi uchun tanlangan rasmlar Oʻzbekistondan tashqaridagi OpenAI xizmatiga yuborilishi mumkin. Bu ixtiyoriy; rozilikni istalgan vaqtda bekor qilishingiz mumkin.</p>
        <button
          type="button"
          disabled={aiConsent.isPending || setAiConsent.isPending}
          onClick={() => setAiConsent.mutate(!aiConsent.data?.enabled)}
          className="mt-2 font-medium text-accent underline disabled:opacity-50"
        >
          {aiConsent.data?.enabled ? "AI roziligini bekor qilish" : "AI ishloviga rozilik berish"}
        </button>
        {setAiConsent.isError && <p role="alert" className="mt-2 text-zone-red">{errorMessage(setAiConsent.error)}</p>}
      </div>
      {docs.isPending ? (
        <Loading />
      ) : docs.isError ? (
        <ErrorState error={docs.error} onRetry={() => docs.refetch()} />
      ) : docs.data.length === 0 ? (
        <p className="rounded-2xl bg-surface-2 p-5 text-center text-sm text-ink-2">
          Hali hujjat yuklanmagan. Pastdagi tugma bilan rasmga oling.
        </p>
      ) : (
        <ul className="grid grid-cols-2 gap-3">
          {docs.data.map((d) => (
            <li key={d.id} className="overflow-hidden rounded-2xl border border-border">
              <AuthImage
                load={() => motherApi.blob(`/documents/${d.id}/file`)}
                alt={TYPE_LABEL[d.doc_type]}
                className="aspect-[3/4] w-full"
              />
              <div className="space-y-1 p-2.5">
                <span className="inline-block rounded-full bg-surface-2 px-2 py-0.5 text-xs text-ink-2">
                  {TYPE_LABEL[d.doc_type]}
                </span>
                <p className="text-xs text-ink-muted">{formatDate(d.uploaded_at)}</p>
                <Status doc={d} />
              </div>
            </li>
          ))}
        </ul>
      )}

      <input
        ref={input}
        type="file"
        accept="image/*"
        capture="environment"
        className="hidden"
        onChange={(e) => {
          setPicked(e.target.files?.[0] ?? null);
          e.target.value = "";
        }}
      />
      <button
        onClick={() => input.current?.click()}
        aria-label="Hujjatni rasmga olish"
        className="fixed right-5 bottom-24 flex h-16 w-16 items-center justify-center rounded-full bg-accent text-white shadow-lg"
      >
        <svg viewBox="0 0 24 24" className="h-7 w-7" fill="none" stroke="currentColor" strokeWidth={2} aria-hidden>
          <path d="M4 8h3l2-3h6l2 3h3v11H4z" />
          <circle cx="12" cy="13" r="3.5" />
        </svg>
      </button>

      {picked && (
        <div className="fixed inset-0 z-50 mx-auto flex max-w-md flex-col justify-end bg-black/40" onClick={() => setPicked(null)}>
          <div role="dialog" aria-label="Hujjat turi" className="space-y-3 rounded-t-3xl bg-surface p-5 pb-8" onClick={(e) => e.stopPropagation()}>
            <p className="text-lg font-semibold text-ink">Bu qanday hujjat?</p>
            {(Object.keys(TYPE_LABEL) as DocType[]).map((t) => (
              <BigButton key={t} variant="secondary" loading={upload.isPending && upload.variables?.docType === t} onClick={() => send(t)}>
                {TYPE_LABEL[t]}
              </BigButton>
            ))}
            <FormError message={prepError ?? (upload.isError ? errorMessage(upload.error) : null)} />
          </div>
        </div>
      )}
    </Screen>
  );
}
