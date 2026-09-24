"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { ReportResult, type ResultView } from "@/components/mother/ReportResult";
import { SpeakButton } from "@/components/mother/SpeakButton";
import { BigButton, FormError } from "@/components/mother/ui";
import { cx, ErrorState, Loading } from "@/components/ui";
import { useAiConsent, useSetAiConsent, useSubmitReport, useSymptomList, useTranscribeSymptoms } from "@/hooks/mother";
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
  const transcribe = useTranscribeSymptoms();
  const aiConsent = useAiConsent();
  const setAiConsent = useSetAiConsent();
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [patientNote, setPatientNote] = useState("");
  const [suggestedCount, setSuggestedCount] = useState<number | null>(null);
  const [recording, setRecording] = useState(false);
  const [recordError, setRecordError] = useState<string | null>(null);
  const recorder = useRef<MediaRecorder | null>(null);
  const audioInput = useRef<HTMLInputElement | null>(null);
  const stream = useRef<MediaStream | null>(null);
  const recordTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [result, setResult] = useState<ResultView | null>(null);

  useEffect(() => () => {
    if (recordTimer.current) clearTimeout(recordTimer.current);
    if (recorder.current) {
      recorder.current.onstop = null; // leaving the page must not upload a partial recording
      if (recorder.current.state === "recording") recorder.current.stop();
    }
    stream.current?.getTracks().forEach((track) => track.stop());
  }, []);

  function uploadAudio(audio: Blob) {
    if (!audio.size || audio.size > 4 * 1024 * 1024) {
      setRecordError("Ovoz yozuvi boʻsh yoki 4 MB dan katta. Qayta yozing.");
      return;
    }
    setRecordError(null);
    transcribe.mutate(audio, {
      onSuccess: (response) => {
        setPatientNote(response.text);
        setSuggestedCount(response.suggested_symptom_ids.length);
        setPicked((old) => new Set([...old, ...response.suggested_symptom_ids]));
      },
    });
  }

  async function startRecording() {
    setRecordError(null);
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      setRecordError("Bu brauzer ovoz yozishni qoʻllab-quvvatlamaydi. Belgilarni qoʻlda tanlang.");
      return;
    }
    try {
      const media = await navigator.mediaDevices.getUserMedia({ audio: true });
      stream.current = media;
      const mime = ["audio/webm", "audio/mp4"].find((type) => MediaRecorder.isTypeSupported(type));
      if (!mime) {
        media.getTracks().forEach((track) => track.stop());
        setRecordError("Bu brauzer audio formatini qoʻllab-quvvatlamaydi.");
        return;
      }
      const chunks: Blob[] = [];
      const device = new MediaRecorder(media, { mimeType: mime });
      recorder.current = device;
      device.ondataavailable = (event) => { if (event.data.size) chunks.push(event.data); };
      device.onstop = () => {
        media.getTracks().forEach((track) => track.stop());
        stream.current = null;
        recorder.current = null;
        setRecording(false);
        if (recordTimer.current) clearTimeout(recordTimer.current);
        const audio = new Blob(chunks, { type: mime });
        uploadAudio(audio);
      };
      device.start();
      setRecording(true);
      recordTimer.current = setTimeout(() => device.state === "recording" && device.stop(), 30_000);
    } catch {
      stream.current?.getTracks().forEach((track) => track.stop());
      setRecordError("Mikrofonga ruxsat berilmadi yoki ovoz yozib boʻlmadi.");
    }
  }

  function stopRecording() {
    if (recorder.current?.state === "recording") recorder.current.stop();
  }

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
    submit.mutate({ symptomIds: [...picked], patientNote }, {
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
    setPatientNote("");
    setSuggestedCount(null);
    submit.reset();
    router.push("/m/home");
  }

  return (
    <div>
      <div className="px-5 pt-6">
        <h1 className="text-2xl font-semibold text-ink">Shikoyat</h1>
        <p className="mt-1 text-sm text-ink-2">Belgilarni tanlang yoki ovoz bilan ayting. Yuborishdan oldin tekshiring.</p>
      </div>

      <section className="mt-5 px-5" aria-label="Ovoz bilan kiritish">
        <div className="rounded-2xl border border-border bg-surface p-4">
          <h2 className="text-sm font-semibold text-ink">🎙 Ovoz bilan kiritish</h2>
          <p className="mt-1 text-xs text-ink-2">
            30 soniyagacha ayting. Audio matnga aylantirish uchun VoiceLab (voicelab.uz)
            xizmatiga yuboriladi. Biz audio faylni bazaga saqlamaymiz; VoiceLab oʻz saqlash
            qoidalariga ega. Taklif qilingan belgilarni albatta tekshiring.
          </p>
          {!aiConsent.data?.enabled ? (
            <button
              type="button"
              onClick={() => setAiConsent.mutate(true)}
              disabled={aiConsent.isPending || setAiConsent.isPending}
              className="mt-3 rounded-xl bg-accent px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
            >
              Tashqi AI ishloviga rozilik berish
            </button>
          ) : (
            <button
              type="button"
              onClick={recording ? stopRecording : startRecording}
              disabled={transcribe.isPending}
              className="mt-3 rounded-xl bg-accent px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
            >
              {recording ? "■ Toʻxtatish" : transcribe.isPending ? "Matnga aylantirilmoqda…" : "🎙 Yozishni boshlash"}
            </button>
          )}
          {aiConsent.data?.enabled && (
            <button
              type="button"
              onClick={() => setAiConsent.mutate(false)}
              disabled={recording || transcribe.isPending || setAiConsent.isPending}
              className="ml-3 text-xs text-ink-2 underline disabled:opacity-50"
            >
              AI roziligini bekor qilish
            </button>
          )}
          <input
            ref={audioInput}
            type="file"
            accept="audio/*"
            className="hidden"
            onChange={(event) => {
              const file = event.target.files?.[0];
              if (file) uploadAudio(file);
              event.target.value = "";
            }}
          />
          {aiConsent.data?.enabled && (
            <button
              type="button"
              onClick={() => audioInput.current?.click()}
              disabled={recording || transcribe.isPending}
              className="ml-3 text-xs font-medium text-accent underline disabled:opacity-50"
            >
              Tayyor audio faylni tanlash
            </button>
          )}
          {setAiConsent.isError && <p role="alert" className="mt-2 text-sm text-zone-red">{errorMessage(setAiConsent.error)}</p>}
          {recordError && <p role="alert" className="mt-2 text-sm text-zone-red">{recordError}</p>}
          {transcribe.isError && <p role="alert" className="mt-2 text-sm text-zone-red">{errorMessage(transcribe.error)}</p>}
          {patientNote && (
            <p role="status" className="mt-2 text-sm font-medium text-ink">
              {suggestedCount === 0
                ? "AI mos belgi topmadi. Iltimos, roʻyxatdan oʻzingiz tanlang."
                : `AI ${suggestedCount} ta belgi taklif qildi. Tanlangan belgilarni tekshiring.`}
            </p>
          )}
          {patientNote && (
            <label className="mt-3 block text-sm text-ink">
              Matnni tekshiring va kerak boʻlsa tuzating
              <textarea
                value={patientNote}
                onChange={(event) => setPatientNote(event.target.value)}
                maxLength={1000}
                rows={4}
                className="mt-2 w-full rounded-xl border border-border bg-surface p-3 text-sm text-ink"
              />
            </label>
          )}
          {patientNote && (
            <p className="mt-2 text-xs text-ink-2">
              Xavf zonasi faqat pastda tanlangan belgilar bo‘yicha hisoblanadi. Matndagi qoʻshimcha maʼlumot shifokorga izoh sifatida yuboriladi.
            </p>
          )}
        </div>
      </section>

      {/* Emergency symptoms are not offered here (team decision): the API leaves them out of
          her catalogue, so this section only appears if it ever starts sending them again. */}
      {urgent.length > 0 && (
        <section className="mt-5 px-5" aria-labelledby="urgent-heading">
          <h2 id="urgent-heading" className="mb-2 text-sm font-semibold text-ink-2">
            Asosiy belgilar
          </h2>
          <SymptomList items={urgent} picked={picked} onToggle={toggle} />
        </section>
      )}

      <section className="mt-6 px-5" aria-labelledby="other-heading">
        <h2 id="other-heading" className="mb-2 text-sm font-semibold text-ink-2">
          {urgent.length > 0 ? "Boshqa belgilar" : "Belgilar"}
        </h2>
        <SymptomList items={other} picked={picked} onToggle={toggle} />
      </section>

      <div className="sticky bottom-16 mt-6 border-t border-border bg-surface px-5 pt-3 pb-4">
        <FormError message={submit.isError && !result ? errorMessage(submit.error) : null} />
        <BigButton className="mt-2" disabled={picked.size === 0 || recording || transcribe.isPending} loading={submit.isPending} onClick={send}>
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
          <li key={s.id} className="flex items-center gap-1 pr-3">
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
            <SpeakButton path={`/symptoms/${s.id}/speech`} label={s.label_uz} />
          </li>
        );
      })}
    </ul>
  );
}
