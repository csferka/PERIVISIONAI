"""Document upload and access (design M8, §13 sequence C).

The mother uploads a photo; it is stored as-is and an OCR job is queued after commit.
Reading a file is scoped to its owner (the mother herself, or her own doctor).
"""

import uuid

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import AppError, NotFoundError
from app.models import Doctor, Document, Patient, Pregnancy
from app.models.enums import DocumentType
from app.schemas.patient import MotherDocumentOut
from app.services import doctor_views, jobs, onboarding, storage

MAX_BYTES = 8 * 1024 * 1024
ALLOWED = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}


def _out(d: Document) -> MotherDocumentOut:
    return MotherDocumentOut(
        id=d.id,
        doc_type=d.doc_type,
        uploaded_at=d.uploaded_at,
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
    document = Document(
        id=document_id,
        pregnancy_id=pregnancy.id,
        file_url=key,
        doc_type=doc_type,
        uploaded_at=clock.now(),
    )
    session.add(document)
    session.commit()
    jobs.enqueue("ocr_document", document_id=document.id)
    return _out(document)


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
