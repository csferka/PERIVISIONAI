"""Doctor-only endpoints. The router-level dependency is the role gate (design §11 rule 1);
every query below is additionally scoped by the doctor id from the token (rule 2)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.core.deps import CurrentDoctor, DbSession, require_doctor
from app.core.envelope import Envelope
from app.core.rate_limit import check_ai_rate
from app.engine import Zone
from app.models.enums import AlertStatus
from app.schemas.clinical_ai import DocumentAnswerOut, DocumentQuestionIn
from app.schemas.directory import InviteCodeOut
from app.schemas.doctor import (
    ActionIn,
    ActionOut,
    AlertOut,
    AppointmentIn,
    AppointmentOut,
    CheckupIn,
    CheckupResult,
    DocumentComparisonOut,
    PatientDetail,
    PatientRow,
    ProjectionOut,
    TimelineEntry,
    ZonePoint,
)
from app.services import ai_consent, care, clinical_ai, doctor_views, documents
from app.services import checkup as checkup_service
from app.services import invite as invite_service

router = APIRouter(dependencies=[Depends(require_doctor)])


# --------------------------------------------------------------------------- invite codes


@router.post(
    "/invite-codes", status_code=status.HTTP_201_CREATED, response_model=Envelope[InviteCodeOut]
)
def create_invite_code(doctor: CurrentDoctor, session: DbSession) -> Envelope[InviteCodeOut]:
    return Envelope(data=invite_service.generate(session, doctor))


@router.get("/invite-codes", response_model=Envelope[list[InviteCodeOut]])
def list_invite_codes(doctor: CurrentDoctor, session: DbSession) -> Envelope[list[InviteCodeOut]]:
    return Envelope(data=invite_service.list_for_doctor(session, doctor))


# --------------------------------------------------------------------------- alerts


@router.get("/alerts", response_model=Envelope[list[AlertOut]])
def list_alerts(
    doctor: CurrentDoctor,
    session: DbSession,
    status: AlertStatus | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> Envelope[list[AlertOut]]:
    """Newest first. Without `status`: everything not yet handled (new + seen)."""
    alerts, meta = doctor_views.list_alerts(session, doctor, status, limit)
    return Envelope(data=alerts, meta=meta)


@router.post("/alerts/{alert_id}/seen", response_model=Envelope[AlertOut])
def mark_alert_seen(
    alert_id: uuid.UUID, doctor: CurrentDoctor, session: DbSession
) -> Envelope[AlertOut]:
    return Envelope(data=doctor_views.mark_alert(session, doctor, alert_id, handled=False))


@router.post("/alerts/{alert_id}/handle", response_model=Envelope[AlertOut])
def mark_alert_handled(
    alert_id: uuid.UUID, doctor: CurrentDoctor, session: DbSession
) -> Envelope[AlertOut]:
    return Envelope(data=doctor_views.mark_alert(session, doctor, alert_id, handled=True))


@router.post(
    "/alerts/{alert_id}/actions",
    status_code=status.HTTP_201_CREATED,
    response_model=Envelope[ActionOut],
)
def act_on_alert(
    alert_id: uuid.UUID, body: ActionIn, doctor: CurrentDoctor, session: DbSession
) -> Envelope[ActionOut]:
    """Design D7: come_in / repeat_test / rest, answering this alert."""
    return Envelope(data=care.action_for_alert(session, doctor, alert_id, body))


# --------------------------------------------------------------------------- patients


@router.get("/patients", response_model=Envelope[list[PatientRow]])
def list_patients(
    doctor: CurrentDoctor, session: DbSession, zone: Zone | None = None
) -> Envelope[list[PatientRow]]:
    """Red → Yellow → Green, then most recently changed (design D4)."""
    rows, meta = doctor_views.list_patients(session, doctor, zone)
    return Envelope(data=rows, meta=meta)


@router.get("/patients/{patient_id}", response_model=Envelope[PatientDetail])
def patient_detail(
    patient_id: uuid.UUID, doctor: CurrentDoctor, session: DbSession
) -> Envelope[PatientDetail]:
    return Envelope(data=doctor_views.patient_detail(session, doctor, patient_id))


@router.get("/patients/{patient_id}/timeline", response_model=Envelope[list[TimelineEntry]])
def patient_timeline(
    patient_id: uuid.UUID,
    doctor: CurrentDoctor,
    session: DbSession,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Envelope[list[TimelineEntry]]:
    entries, meta = doctor_views.timeline(session, doctor, patient_id, limit, offset)
    return Envelope(data=entries, meta=meta)


@router.get("/patients/{patient_id}/zone-history", response_model=Envelope[list[ZonePoint]])
def patient_zone_history(
    patient_id: uuid.UUID, doctor: CurrentDoctor, session: DbSession
) -> Envelope[list[ZonePoint]]:
    return Envelope(data=doctor_views.zone_history(session, doctor, patient_id))


@router.get("/patients/{patient_id}/projection", response_model=Envelope[ProjectionOut])
def patient_projection(
    patient_id: uuid.UUID, doctor: CurrentDoctor, session: DbSession
) -> Envelope[ProjectionOut]:
    """Design D10: 4-week linear trend with a widening band. Never changes the zone."""
    return Envelope(data=doctor_views.projection(session, doctor, patient_id))


@router.post(
    "/patients/{patient_id}/checkups",
    status_code=status.HTTP_201_CREATED,
    response_model=Envelope[CheckupResult],
)
def record_checkup(
    patient_id: uuid.UUID, body: CheckupIn, doctor: CurrentDoctor, session: DbSession
) -> Envelope[CheckupResult]:
    return Envelope(data=checkup_service.record(session, doctor, patient_id, body))


@router.post(
    "/patients/{patient_id}/actions",
    status_code=status.HTTP_201_CREATED,
    response_model=Envelope[ActionOut],
)
def act_on_patient(
    patient_id: uuid.UUID, body: ActionIn, doctor: CurrentDoctor, session: DbSession
) -> Envelope[ActionOut]:
    """ "Chora yuborish" from the patient page; answers her newest open alert if any."""
    return Envelope(data=care.action_for_patient(session, doctor, patient_id, body))


@router.post(
    "/patients/{patient_id}/appointments",
    status_code=status.HTTP_201_CREATED,
    response_model=Envelope[AppointmentOut],
)
def propose_appointment(
    patient_id: uuid.UUID, body: AppointmentIn, doctor: CurrentDoctor, session: DbSession
) -> Envelope[AppointmentOut]:
    """Design D8 / flow D."""
    return Envelope(data=care.propose_appointment(session, doctor, patient_id, body))


@router.get("/patients/{patient_id}/documents/{document_id}/file", response_class=Response)
def document_file(
    patient_id: uuid.UUID, document_id: uuid.UUID, doctor: CurrentDoctor, session: DbSession
) -> Response:
    """The original image, for the doctor to read (handwritten pages are never OCR'd)."""
    data, content_type = documents.file_for_doctor(session, doctor, patient_id, document_id)
    return Response(
        data, media_type=content_type, headers={"Cache-Control": "private, max-age=300"}
    )


@router.post("/patients/{patient_id}/documents/ask", response_model=Envelope[DocumentAnswerOut])
def ask_about_documents(
    patient_id: uuid.UUID,
    body: DocumentQuestionIn,
    doctor: CurrentDoctor,
    session: DbSession,
) -> Envelope[DocumentAnswerOut]:
    # Scope the patient before charging/rate-limiting any model request.
    ai_consent.require(doctor_views.owned_patient(session, doctor, patient_id))
    doctor_views.owned_active_pregnancy(session, doctor, patient_id)
    check_ai_rate("doctor_documents", str(doctor.id), 10)
    return Envelope(
        data=clinical_ai.answer_documents(
            session, doctor, patient_id, body.document_ids, body.question.strip(), body.history
        )
    )


@router.get(
    "/patients/{patient_id}/documents/compare", response_model=Envelope[DocumentComparisonOut]
)
def compare_documents(
    patient_id: uuid.UUID, doctor: CurrentDoctor, session: DbSession
) -> Envelope[DocumentComparisonOut]:
    """Newest visit's uploads next to the previous visit's, for side-by-side review."""
    return Envelope(data=documents.comparison(session, doctor, patient_id))


@router.post("/patients/{patient_id}/documents/review", response_model=Envelope[dict])
def review_documents(
    patient_id: uuid.UUID, doctor: CurrentDoctor, session: DbSession
) -> Envelope[dict]:
    """ "Koʻrib chiqdim": marks her new uploads reviewed and closes the inbox entry."""
    return Envelope(data={"reviewed": documents.mark_reviewed(session, doctor, patient_id)})
