"""Mother's inbox and appointments (design M6, M7, flow D). Identity from the token only."""

import uuid

from fastapi import APIRouter, Depends, status

from app.core.deps import CurrentPatient, DbSession, require_patient
from app.core.envelope import Envelope
from app.schemas.patient import MotherAppointmentOut, NotificationOut
from app.services import care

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
