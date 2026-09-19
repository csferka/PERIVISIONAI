import { Card, Chip } from "@/components/ui";
import { AuthImage } from "@/components/ui/AuthImage";
import { api } from "@/lib/api";
import { formatDate, formatDateTime } from "@/lib/format";
import type { CheckupView, PatientDetail } from "@/lib/types";

const PROTEIN: Record<string, string> = { negative: "manfiy", trace: "iz", "1+": "1+", "2+": "2+", "3+": "3+" };
const POSITION: Record<string, string> = {
  cephalic: "boshi bilan",
  breech: "dumbasi bilan",
  transverse: "koʻndalang",
  unknown: "aniqlanmagan",
};

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex justify-between gap-4 py-1 text-sm">
      <dt className="text-ink-muted">{label}</dt>
      <dd className="text-right text-ink">{value ?? "—"}</dd>
    </div>
  );
}

export function ProfilePanel({ patient }: { patient: PatientDetail }) {
  const p = patient.pregnancy;
  const location = [patient.region, patient.district, patient.mahalla].filter(Boolean).join(", ");
  return (
    <Card title="Profil">
      <dl>
        <Row label="Homiladorlik" value={p ? `${p.pregnancy_number}-homiladorlik` : "—"} />
        <Row label="Tugʻish sanasi" value={p ? formatDate(p.due_date) : "—"} />
        <Row label="Keyingi qabul" value={formatDate(patient.next_appointment_at)} />
        <Row label="Manzil" value={location || "—"} />
        <Row label="Rozilik" value={patient.consent_at ? formatDate(patient.consent_at) : "berilmagan"} />
      </dl>
      <p className="mt-3 mb-1.5 text-xs font-medium text-ink-2">Kasalliklar va asoratlar</p>
      {patient.health_conditions.length === 0 ? (
        <p className="text-sm text-ink-muted">Qayd etilmagan</p>
      ) : (
        <div className="flex flex-wrap gap-1.5">
          {patient.health_conditions.map((c) => (
            <Chip key={`${c.kind}-${c.code}`}>{c.label_uz}</Chip>
          ))}
        </div>
      )}
    </Card>
  );
}

export function LatestCheckup({ checkup }: { checkup: CheckupView | null }) {
  return (
    <Card title={checkup ? `Oxirgi koʻrik · ${formatDateTime(checkup.performed_at)}` : "Oxirgi koʻrik"}>
      {!checkup ? (
        <p className="text-sm text-ink-muted">Koʻrik hali oʻtkazilmagan</p>
      ) : (
        <dl className="grid grid-cols-2 gap-x-6">
          <Row
            label="Qon bosimi"
            value={checkup.bp_systolic ? `${checkup.bp_systolic}/${checkup.bp_diastolic}` : null}
          />
          <Row label="Puls" value={checkup.pulse} />
          <Row label="Vazn, kg" value={checkup.weight_kg} />
          <Row label="Bachadon tubi, sm" value={checkup.fundal_height_cm} />
          <Row label="Homila YUU" value={checkup.fetal_heart_rate} />
          <Row label="Holati" value={checkup.fetal_position ? POSITION[checkup.fetal_position] : null} />
          <Row label="Gemoglobin, g/L" value={checkup.hemoglobin} />
          <Row label="Siydikda oqsil" value={checkup.urine_protein ? PROTEIN[checkup.urine_protein] : null} />
          <Row label="Qand, mmol/L" value={checkup.blood_glucose} />
        </dl>
      )}
      {checkup?.notes && <p className="mt-2 text-sm text-ink-2">{checkup.notes}</p>}
    </Card>
  );
}

const DOC_TYPE: Record<string, string> = { booklet: "Daftarcha", lab: "Tahlil", utt: "UTT" };
const VALUE_LABEL: Record<string, string> = {
  hemoglobin: "Gemoglobin",
  blood_glucose: "Qand",
  urine_protein: "Siydikda oqsil",
};

function docNote(d: PatientDetail["documents"][number]): string {
  switch (d.ocr_status) {
    case "skipped_handwritten":
      return "Qoʻlyozma — faqat rasm, raqamlar oʻqilmagan";
    case "done":
      return "Bosma — OCR qiymatlari (tekshirilmagan)";
    case "failed":
      return "OCR bajarilmadi — rasmni koʻring";
    default:
      return "Oʻqilmoqda…";
  }
}

/** Design D5 documents strip. OCR values are shown as unverified reference only; they
 *  never change the zone, and handwriting is never read. */
export function DocumentStrip({ patientId, documents }: { patientId: string; documents: PatientDetail["documents"] }) {
  const open = (url: string) => window.open(url, "_blank", "noopener");
  return (
    <Card title="Hujjatlar">
      {documents.length === 0 ? (
        <p className="text-sm text-ink-muted">Bemor hali hujjat yuklamagan</p>
      ) : (
        <ul className="space-y-3">
          {documents.map((d) => (
            <li key={d.id} className="flex gap-3">
              <AuthImage
                load={() => api.blob(`/doctor/patients/${patientId}/documents/${d.id}/file`)}
                alt={DOC_TYPE[d.doc_type] ?? d.doc_type}
                className="h-20 w-16 shrink-0 rounded-md border border-border"
                onOpen={open}
              />
              <div className="min-w-0 text-sm">
                <p className="font-medium text-ink">
                  {DOC_TYPE[d.doc_type] ?? d.doc_type} · <span className="font-normal text-ink-muted">{formatDate(d.uploaded_at)}</span>
                </p>
                <p className="text-xs text-ink-muted">{docNote(d)}</p>
                {d.ocr_status === "done" && d.extracted_values && (
                  <ul className="mt-1 text-xs text-ink-2">
                    {Object.entries(d.extracted_values).map(([k, v]) => {
                      const val = v as { value: number; unit: string };
                      return (
                        <li key={k}>
                          {VALUE_LABEL[k] ?? k}: {val.value} {val.unit}
                        </li>
                      );
                    })}
                  </ul>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
