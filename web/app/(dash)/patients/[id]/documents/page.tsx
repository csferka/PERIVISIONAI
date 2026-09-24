"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";

import { AuthImage } from "@/components/ui/AuthImage";
import { DocumentAssistant } from "@/components/patients/DocumentAssistant";
import { Button, EmptyState, ErrorState, LinkButton, Loading } from "@/components/ui";
import { useDocumentComparison, usePatient, useReviewDocuments } from "@/hooks/queries";
import { api, errorMessage } from "@/lib/api";
import { formatDate } from "@/lib/format";
import type { DocType, ReviewDocument, VisitDocuments } from "@/lib/types";

const TYPES: { key: DocType; label: string }[] = [
  { key: "lab", label: "Tahlil natijasi" },
  { key: "utt", label: "UTT xulosasi" },
  { key: "booklet", label: "Daftarcha sahifasi" },
];

function DocImage({ patientId, doc }: { patientId: string; doc: ReviewDocument }) {
  return (
    <figure className="space-y-1">
      <AuthImage
        load={() => api.blob(`/doctor/patients/${patientId}/documents/${doc.id}/file`)}
        alt={`${doc.doc_type} ${formatDate(doc.uploaded_at)}`}
        className="aspect-[3/4] w-full rounded-lg border border-border"
        fit="contain"
        onOpen={(url) => window.open(url, "_blank", "noopener")}
      />
      <figcaption className="flex items-center gap-2 text-xs text-ink-muted">
        {formatDate(doc.uploaded_at)}
        {!doc.reviewed_at && <span className="rounded-full bg-accent px-2 py-0.5 font-medium text-white">yangi</span>}
      </figcaption>
    </figure>
  );
}

function Column({ patientId, visit, type }: { patientId: string; visit: VisitDocuments | null; type: DocType }) {
  const docs = visit?.documents.filter((d) => d.doc_type === type) ?? [];
  if (docs.length === 0) {
    return (
      <div className="flex aspect-[3/4] items-center justify-center rounded-lg border border-dashed border-border text-sm text-ink-muted">
        Yoʻq
      </div>
    );
  }
  return (
    <div className="grid gap-3">
      {docs.map((d) => (
        <DocImage key={d.id} patientId={patientId} doc={d} />
      ))}
    </div>
  );
}

/** Side-by-side review (OCR is off): the doctor reads and compares the photos himself. */
export default function CompareDocumentsPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const patient = usePatient(id);
  const compare = useDocumentComparison(id);
  const review = useReviewDocuments(id);

  if (compare.isPending) return <Loading />;
  if (compare.isError) return <ErrorState error={compare.error} onRetry={() => compare.refetch()} />;
  const { current, previous, unreviewed } = compare.data;
  const types = TYPES.filter((t) => [current, previous].some((v) => v?.documents.some((d) => d.doc_type === t.key)));

  return (
    <div className="mx-auto max-w-6xl">
      <Link href={`/patients/${id}`} className="text-sm text-ink-2 hover:underline">
        ← {patient.data?.full_name ?? "Bemor"}
      </Link>
      <header className="mt-3 mb-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-ink">Hujjatlar</h1>
          <p className="mt-1 text-sm text-ink-muted">
            Oldingi tashrif va yangi yuklanganlar yonma-yon. Rasm ustiga bosing — toʻliq ochiladi.
          </p>
        </div>
        {patient.data && patient.data.documents.length > 0 && (
          <LinkButton href="#ai" className="ml-auto">
            AI yordamchi — hujjat boʻyicha savol
          </LinkButton>
        )}
        {unreviewed > 0 && (
          <Button
            loading={review.isPending}
            onClick={() => review.mutate(undefined, { onSuccess: () => router.push(`/patients/${id}`) })}
          >
            Koʻrib chiqdim ({unreviewed})
          </Button>
        )}
      </header>
      {review.isError && (
        <p role="alert" className="mb-3 text-sm text-zone-red">
          {errorMessage(review.error)}
        </p>
      )}

      {!current ? (
        <EmptyState title="Bemor hali hujjat yuklamagan" />
      ) : (
        <div className="overflow-hidden rounded-xl border border-border bg-surface">
          <div className="grid grid-cols-[10rem_1fr_1fr] border-b border-border bg-surface-2 text-sm font-semibold text-ink">
            <div className="px-4 py-3" />
            <div className="px-4 py-3">
              Oldingi tashrif{previous ? ` · ${formatDate(previous.started_at)}` : ""}
            </div>
            <div className="px-4 py-3">Yangi · {formatDate(current.started_at)}</div>
          </div>
          {types.map((t) => (
            <div key={t.key} className="grid grid-cols-[10rem_1fr_1fr] gap-4 border-b border-border px-4 py-4 last:border-0">
              <div className="pt-1 text-sm font-medium text-ink-2">{t.label}</div>
              {previous ? (
                <Column patientId={id} visit={previous} type={t.key} />
              ) : (
                <div className="flex aspect-[3/4] items-center justify-center rounded-lg border border-dashed border-border px-3 text-center text-sm text-ink-muted">
                  Birinchi tashrif — solishtirish uchun oldingi hujjat yoʻq
                </div>
              )}
              <Column patientId={id} visit={current} type={t.key} />
            </div>
          ))}
        </div>
      )}
      {patient.data && patient.data.documents.length > 0 && (
        <div id="ai" className="mt-6 scroll-mt-6">
          <DocumentAssistant patientId={id} documents={patient.data.documents} aiAllowed={patient.data.ai_processing_allowed} />
        </div>
      )}
    </div>
  );
}
