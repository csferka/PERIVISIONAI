"""Document upload and access (design M8, §13 sequence C).

The mother uploads a photo; it is stored as-is and an OCR job is queued after commit.
Reading a file is scoped to its owner (the mother herself, or her own doctor).
"""

import uuid

from fastapi import UploadFile
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import get_settings
from app.core.errors import AppError, NotFoundError
from app.models import Alert, Doctor, Document, Patient, Pregnancy
from app.models.enums import AlertKind, AlertStatus, DocumentType, OcrStatus
from app.schemas.doctor import DocumentComparisonOut, ReviewDocumentOut, VisitDocumentsOut
from app.schemas.patient import MotherDocumentOut
from app.services import doctor_views, jobs, onboarding, storage

MAX_BYTES = 8 * 1024 * 1024
ALLOWED = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}


def _out(d: Document) -> MotherDocumentOut:
    return MotherDocumentOut(
        id=d.id,
        doc_type=d.doc_type,
        uploaded_at=d.uploaded_at,
        reviewed_at=d.reviewed_at,
        is_handwritten=d.is_handwritten,
        ocr_status=d.ocr_status,
        extracted_values=d.extracted_values,
    )


async def upload(
    session: Session, patient: Patient, file: UploadFile, doc_type: DocumentType
) -> MotherDocumentOut:
    pregnancy = onboarding.active_pregnancy(session, patient)
    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED:
        raise AppError("Faqat JPEG, PNG yoki WebP rasm yuklang.", code="unsupported_file_type")
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise AppError("Fayl 8 MB dan katta.", code="file_too_large", status_code=413)
    if not data:
        raise AppError("Fayl boʻsh.", code="empty_file")

    document_id = uuid.uuid4()
    key = f"{pregnancy.id}/{document_id}.{ALLOWED[content_type]}"
    storage.put(key, data, content_type)
    ocr = get_settings().ocr_enabled
    document = Document(
        id=document_id,
        pregnancy_id=pregnancy.id,
        file_url=key,
        doc_type=doc_type,
        uploaded_at=clock.now(),
        ocr_status=OcrStatus.PENDING if ocr else OcrStatus.STORED,
    )
    session.add(document)
    alert = _review_alert(session, pregnancy)
    session.commit()
    if ocr:
        jobs.enqueue("ocr_document", document_id=document.id)
    if alert is not None:
        jobs.enqueue("push_doctor", alert_id=alert.id)
    return _out(document)


def _review_alert(session: Session, pregnancy: Pregnancy) -> Alert | None:
    """One open "new documents — compare" entry per visit, however many photos she sends.

    Returns the alert only when a new one was created (so the doctor is notified once).
    """
    open_alert = session.scalar(
        select(Alert.id).where(
            Alert.pregnancy_id == pregnancy.id,
            Alert.kind == AlertKind.DOCUMENTS_UPLOADED,
            Alert.status != AlertStatus.HANDLED,
        )
    )
    if open_alert is not None:
        return None
    alert = Alert(
        kind=AlertKind.DOCUMENTS_UPLOADED, pregnancy_id=pregnancy.id, doctor_id=pregnancy.doctor_id
    )
    session.add(alert)
    return alert


def list_for_patient(session: Session, patient: Patient) -> list[MotherDocumentOut]:
    pregnancy = onboarding.active_pregnancy(session, patient)
    docs = session.scalars(
        select(Document)
        .where(Document.pregnancy_id == pregnancy.id)
        .order_by(Document.uploaded_at.desc())
    )
    return [_out(d) for d in docs]


def _read(document: Document) -> tuple[bytes, str]:
    ext = document.file_url.rsplit(".", 1)[-1]
    content_type = next((ct for ct, e in ALLOWED.items() if e == ext), "application/octet-stream")
    return storage.get(document.file_url), content_type


def file_for_patient(
    session: Session, patient: Patient, document_id: uuid.UUID
) -> tuple[bytes, str]:
    document = session.scalars(
        select(Document)
        .join(Pregnancy, Pregnancy.id == Document.pregnancy_id)
        .where(Document.id == document_id, Pregnancy.patient_id == patient.id)
    ).one_or_none()
    if document is None:
        raise NotFoundError("Document not found.", code="document_not_found")
    return _read(document)


def file_for_doctor(
    session: Session, doctor: Doctor, patient_id: uuid.UUID, document_id: uuid.UUID
) -> tuple[bytes, str]:
    doctor_views.owned_patient(session, doctor, patient_id)  # 404 if not his patient
    document = session.scalars(
        select(Document)
        .join(Pregnancy, Pregnancy.id == Document.pregnancy_id)
        .where(Document.id == document_id, Pregnancy.patient_id == patient_id)
    ).one_or_none()
    if document is None:
        raise NotFoundError("Document not found.", code="document_not_found")
    return _read(document)


# --------------------------------------------------------------------------- doctor review

VISIT_GAP_DAYS = 10  # uploads further apart than this belong to different visits


def _visits(documents: list[Document]) -> list[list[Document]]:
    """Group uploads into visits (newest first). Robust to month boundaries: two uploads a
    few days apart stay together even if they fall in different calendar months."""
    ordered = sorted(documents, key=lambda d: d.uploaded_at)
    visits: list[list[Document]] = []
    for d in ordered:
        if visits and (d.uploaded_at - visits[-1][-1].uploaded_at).days <= VISIT_GAP_DAYS:
            visits[-1].append(d)
        else:
            visits.append([d])
    return list(reversed(visits))


def _visit_out(visit: list[Document]) -> VisitDocumentsOut:
    return VisitDocumentsOut(
        started_at=visit[0].uploaded_at,
        documents=[
            ReviewDocumentOut(
                id=d.id, doc_type=d.doc_type, uploaded_at=d.uploaded_at, reviewed_at=d.reviewed_at
            )
            for d in sorted(visit, key=lambda d: (d.doc_type.value, d.uploaded_at))
        ],
    )


def comparison(session: Session, doctor: Doctor, patient_id: uuid.UUID) -> DocumentComparisonOut:
    """The newest visit's uploads next to the previous visit's, for the doctor to compare."""
    pregnancy = doctor_views.owned_active_pregnancy(session, doctor, patient_id)
    docs = list(session.scalars(select(Document).where(Document.pregnancy_id == pregnancy.id)))
    visits = _visits(docs)
    return DocumentComparisonOut(
        current=_visit_out(visits[0]) if visits else None,
        previous=_visit_out(visits[1]) if len(visits) > 1 else None,
        unreviewed=sum(1 for d in docs if d.reviewed_at is None),
    )


def mark_reviewed(session: Session, doctor: Doctor, patient_id: uuid.UUID) -> int:
    """ "Koʻrib chiqdim": every unreviewed document is reviewed; the inbox entry is handled."""
    pregnancy = doctor_views.owned_active_pregnancy(session, doctor, patient_id)
    now = clock.now()
    count = session.execute(
        update(Document)
        .where(Document.pregnancy_id == pregnancy.id, Document.reviewed_at.is_(None))
        .values(reviewed_at=now)
    ).rowcount
    session.execute(
        update(Alert)
        .where(
            Alert.pregnancy_id == pregnancy.id,
            Alert.doctor_id == doctor.id,
            Alert.kind == AlertKind.DOCUMENTS_UPLOADED,
            Alert.status != AlertStatus.HANDLED,
        )
        .values(
            status=AlertStatus.HANDLED,
            handled_at=now,
            seen_at=func.coalesce(Alert.seen_at, now),
        )
    )
    session.commit()
    return count
