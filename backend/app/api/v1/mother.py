"""Mother's inbox and appointments (design M6, M7, flow D). Identity from the token only."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status

from app.core.deps import CurrentPatient, DbSession, require_patient
from app.core.envelope import Envelope
from app.core.rate_limit import check_ai_rate
from app.models.enums import DocumentType
from app.schemas.patient import MotherAppointmentOut, MotherDocumentOut, NotificationOut
from app.services import ai_consent, care, documents, speech

router = APIRouter(dependencies=[Depends(require_patient)])


@router.get("/notifications", response_model=Envelope[list[NotificationOut]])
def notifications(patient: CurrentPatient, session: DbSession) -> Envelope[list[NotificationOut]]:
    items, meta = care.inbox(session, patient)
    return Envelope(data=items, meta=meta)


@router.post("/notifications/{notification_id}/read", status_code=status.HTTP_204_NO_CONTENT)
def mark_notification_read(
    notification_id: uuid.UUID, patient: CurrentPatient, session: DbSession
) -> None:
    care.mark_read(session, patient, notification_id)


@router.get("/notifications/{notification_id}/speech", response_class=Response)
def notification_speech(
    notification_id: uuid.UUID, patient: CurrentPatient, session: DbSession
) -> Response:
    """Design M6: she can listen to a message instead of reading it (VoiceLab, Uzbek).

    Her text leaves the server, so it sits behind the same AI consent as voice input.
    """
    ai_consent.require(patient)
    check_ai_rate("patient_tts", str(patient.id), 30)
    audio = speech.synthesize(care.message_text(session, patient, notification_id))
    return Response(
        audio, media_type="audio/wav", headers={"Cache-Control": "private, max-age=3600"}
    )


@router.get("/appointments", response_model=Envelope[list[MotherAppointmentOut]])
def appointments(
    patient: CurrentPatient, session: DbSession
) -> Envelope[list[MotherAppointmentOut]]:
    return Envelope(data=care.my_appointments(session, patient))


@router.post(
    "/appointments/{appointment_id}/confirm", response_model=Envelope[MotherAppointmentOut]
)
def confirm_appointment(
    appointment_id: uuid.UUID, patient: CurrentPatient, session: DbSession
) -> Envelope[MotherAppointmentOut]:
    return Envelope(data=care.answer_appointment(session, patient, appointment_id, confirm=True))


@router.post(
    "/appointments/{appointment_id}/decline", response_model=Envelope[MotherAppointmentOut]
)
def decline_appointment(
    appointment_id: uuid.UUID, patient: CurrentPatient, session: DbSession
) -> Envelope[MotherAppointmentOut]:
    return Envelope(data=care.answer_appointment(session, patient, appointment_id, confirm=False))


@router.post(
    "/documents", status_code=status.HTTP_201_CREATED, response_model=Envelope[MotherDocumentOut]
)
async def upload_document(
    patient: CurrentPatient,
    session: DbSession,
    file: Annotated[UploadFile, File()],
    doc_type: Annotated[DocumentType, Form()],
) -> Envelope[MotherDocumentOut]:
    """Design M8: photo of a booklet page, lab slip or UTT. OCR runs in the worker."""
    return Envelope(data=await documents.upload(session, patient, file, doc_type))


@router.get("/documents", response_model=Envelope[list[MotherDocumentOut]])
def list_documents(
    patient: CurrentPatient, session: DbSession
) -> Envelope[list[MotherDocumentOut]]:
    return Envelope(data=documents.list_for_patient(session, patient))


@router.get("/documents/{document_id}/file", response_class=Response)
def document_file(document_id: uuid.UUID, patient: CurrentPatient, session: DbSession) -> Response:
    data, content_type = documents.file_for_patient(session, patient, document_id)
    return Response(
        data, media_type=content_type, headers={"Cache-Control": "private, max-age=300"}
    )
