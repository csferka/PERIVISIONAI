import { Card, Chip, LinkButton } from "@/components/ui";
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
        <Row label="Hudud" value={location || "—"} />
        <Row label="Aniq manzil" value={patient.address || "—"} />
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

/** Design D5 documents strip. OCR is off: the doctor reads the photos, and compares the
 *  newest visit with the previous one on the "Solishtirish" page. */
export function DocumentStrip({ patientId, documents }: { patientId: string; documents: PatientDetail["documents"] }) {
  const open = (url: string) => window.open(url, "_blank", "noopener");
  const unreviewed = documents.filter((d) => !d.reviewed_at).length;
  return (
    <Card
      title="Hujjatlar"
      action={
        documents.length > 0 ? (
          <div className="flex items-center gap-2">
            <LinkButton href={`/patients/${patientId}/documents`} className="min-h-8 px-2.5 py-1">
              Solishtirish{unreviewed ? ` (${unreviewed} yangi)` : ""}
            </LinkButton>
            <LinkButton href={`/patients/${patientId}/documents#ai`} className="min-h-8 px-2.5 py-1">
              AI savol
            </LinkButton>
          </div>
        ) : null
      }
    >
      {documents.length === 0 ? (
        <p className="text-sm text-ink-muted">Bemor hali hujjat yuklamagan</p>
      ) : (
        <ul className="grid grid-cols-3 gap-3">
          {documents.slice(0, 6).map((d) => (
            <li key={d.id} className="space-y-1">
              <AuthImage
                load={() => api.blob(`/doctor/patients/${patientId}/documents/${d.id}/file`)}
                alt={DOC_TYPE[d.doc_type] ?? d.doc_type}
                className="aspect-[3/4] w-full rounded-md border border-border"
                onOpen={open}
              />
              <p className="flex items-center gap-1 text-xs text-ink-2">
                {DOC_TYPE[d.doc_type] ?? d.doc_type} · {formatDate(d.uploaded_at)}
                {!d.reviewed_at && <span className="rounded-full bg-accent px-1.5 text-[10px] font-medium text-white">yangi</span>}
              </p>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
