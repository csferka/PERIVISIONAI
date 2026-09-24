"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";

import { ActionBox } from "@/components/actions/ActionForms";
import { CheckupModal } from "@/components/checkup/CheckupModal";
import { DocumentStrip, LatestCheckup, ProfilePanel } from "@/components/patients/ProfilePanel";
import { ProjectionPanel } from "@/components/patients/ProjectionChart";
import { SymptomTimeline } from "@/components/patients/SymptomTimeline";
import { ZoneBadge } from "@/components/patients/ZoneBadge";
import { ZoneChart } from "@/components/patients/ZoneChart";
import { Button, Card, EmptyState, ErrorState, LinkButton, Loading } from "@/components/ui";
import { usePatient, useProjection, useSymptomLabels, useTimeline, useZoneHistory } from "@/hooks/queries";
import { formatWeek } from "@/lib/format";
import type { CheckupResult } from "@/lib/types";
import { describeRule, ZONE_LABEL } from "@/lib/zones";

export default function PatientPage() {
  const { id } = useParams<{ id: string }>();
  const patient = usePatient(id);
  const hasPregnancy = Boolean(patient.data?.pregnancy);
  const timeline = useTimeline(id, hasPregnancy);
  const history = useZoneHistory(id, hasPregnancy);
  const projection = useProjection(id, hasPregnancy);
  const labels = useSymptomLabels();
  const [checkupOpen, setCheckupOpen] = useState(false);
  const [lastResult, setLastResult] = useState<CheckupResult | null>(null);

  if (patient.isPending) return <Loading />;
  if (patient.isError) return <ErrorState error={patient.error} onRetry={() => patient.refetch()} />;
  const p = patient.data;
  const pregnancy = p.pregnancy;
  const unreviewedDocuments = p.documents.filter((d) => !d.reviewed_at).length;

  return (
    <div className="mx-auto max-w-7xl">
      <Link href="/patients" className="text-sm text-ink-2 hover:underline">
        ← Bemorlar
      </Link>

      <header className="mt-3 mb-5 flex flex-wrap items-center gap-x-6 gap-y-3 rounded-xl border border-border bg-surface px-5 py-4">
        <div className="min-w-0">
          <h1 className="text-xl font-semibold text-ink">{p.full_name ?? "Ismsiz bemor"}</h1>
          <p className="mt-0.5 text-sm text-ink-2">
            {p.age !== null ? `${p.age} yosh · ` : ""}
            {pregnancy ? formatWeek(pregnancy.week, pregnancy.day) : "homiladorlik kiritilmagan"} · {p.clinic_name}
          </p>
        </div>
        {pregnancy && <ZoneBadge zone={pregnancy.zone} size="lg" />}
        <div className="ml-auto flex items-center gap-3">
          {p.phone && (
            <a href={`tel:${p.phone.replace(/\s/g, "")}`} className="text-sm font-medium text-accent hover:underline">
              {p.phone}
            </a>
          )}
          {p.documents.length > 0 && (
            <LinkButton href={`/patients/${id}/documents`}>
              Hujjatlar · solishtirish va savol
              {unreviewedDocuments > 0 && (
                <span className="rounded-full bg-accent px-1.5 text-xs font-medium text-white">
                  {unreviewedDocuments} yangi
                </span>
              )}
            </LinkButton>
          )}
          {pregnancy && <Button onClick={() => setCheckupOpen(true)}>Yangi koʻrik</Button>}
        </div>
      </header>

      {lastResult && (
        <div role="status" className="mb-5 rounded-xl border border-border bg-surface px-5 py-3 text-sm">
          {lastResult.scoring_failed ? (
            <p className="text-ink">Koʻrik saqlandi, lekin xavf darajasini hisoblab boʻlmadi — zona oʻzgarmadi.</p>
          ) : (
            <>
              <p className="font-medium text-ink">
                Koʻrik saqlandi: {ZONE_LABEL[lastResult.previous_zone]} → {ZONE_LABEL[lastResult.zone]}
              </p>
              {lastResult.rules.length > 0 && (
                <ul className="mt-1 text-ink-2">
                  {lastResult.rules.map((r, i) => (
                    <li key={`${r.code}-${i}`}>{describeRule(r, labels.data)}</li>
                  ))}
                </ul>
              )}
            </>
          )}
        </div>
      )}

      {!pregnancy ? (
        <EmptyState title="Bemor hali homiladorlik maʼlumotlarini kiritmagan" />
      ) : (
        <div className="grid gap-5 lg:grid-cols-5">
          <div className="space-y-5 lg:col-span-3">
            <Card title="Zona tarixi">
              {history.isPending ? (
                <Loading />
              ) : history.isError ? (
                <ErrorState error={history.error} onRetry={() => history.refetch()} />
              ) : (
                <ZoneChart points={history.data} />
              )}
            </Card>
            <Card title="Prognoz · 4 hafta">
              {projection.isPending ? (
                <Loading />
              ) : projection.isError ? (
                <ErrorState error={projection.error} onRetry={() => projection.refetch()} />
              ) : (
                <ProjectionPanel projection={projection.data} />
              )}
            </Card>
            <Card title="Shikoyatlar">
              {timeline.isPending ? (
                <Loading />
              ) : timeline.isError ? (
                <ErrorState error={timeline.error} onRetry={() => timeline.refetch()} />
              ) : (
                <SymptomTimeline entries={timeline.data} />
              )}
            </Card>
          </div>
          <div className="space-y-5 lg:col-span-2">
            <LatestCheckup checkup={p.latest_checkup} />
            <ProfilePanel patient={p} />
            <DocumentStrip patientId={id} documents={p.documents} />
            <ActionBox
              patientId={id}
              onNewCheckup={() => setCheckupOpen(true)}
              appointments={p.appointments}
              actions={p.recent_actions}
            />
          </div>
        </div>
      )}

      {checkupOpen && (
        <CheckupModal
          patientId={id}
          onClose={() => setCheckupOpen(false)}
          onSaved={(result) => {
            setLastResult(result);
            setCheckupOpen(false);
          }}
        />
      )}
    </div>
  );
}
