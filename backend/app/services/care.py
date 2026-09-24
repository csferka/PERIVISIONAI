"""Doctor ↔ mother follow-up (design D7–D9, M6–M7, flow D).

Doctor side: structured actions and appointment proposals, each landing in the mother's
inbox. Mother side: her inbox and appointment answers; a decline goes back to the doctor's
alert inbox. Every lookup is scoped by the caller's identity from the token.
"""

import uuid
from datetime import timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import AppError, ConflictError, NotFoundError
from app.models import (
    Alert,
    Appointment,
    Clinic,
    Doctor,
    DoctorAction,
    Notification,
    Patient,
    Pregnancy,
)
from app.models.enums import (
    AlertKind,
    AlertStatus,
    AppointmentStatus,
    NotificationKind,
    PregnancyStatus,
)
from app.schemas.doctor import ActionIn, ActionOut, AppointmentIn, AppointmentOut
from app.schemas.patient import MotherAppointmentOut, NotificationOut
from app.services import doctor_views, jobs, patient_messages

MAX_BOOKING_AHEAD = timedelta(days=120)


def _notify(
    session: Session, patient_id: uuid.UUID, kind, title: str, body: str, ref_id
) -> Notification:
    note = Notification(
        patient_id=patient_id, kind=kind, title_uz=title, body_uz=body, ref_id=ref_id
    )
    session.add(note)
    return note


# --------------------------------------------------------------------------- doctor: actions


def _send_action(
    session: Session, doctor: Doctor, pregnancy: Pregnancy, alert: Alert | None, data: ActionIn
) -> ActionOut:
    kind = data.action_type.value
    message = data.message_uz or patient_messages.ACTION_DEFAULTS[kind]
    action = DoctorAction(
        alert_id=alert.id if alert else None,
        pregnancy_id=pregnancy.id,
        doctor_id=doctor.id,
        action_type=data.action_type,
        message_uz=message,
    )
    session.add(action)
    session.flush()
    if alert is not None and alert.status is AlertStatus.NEW:
        # Acting on an alert means he has seen it; "handled" stays an explicit click (D9).
        alert.status, alert.seen_at = AlertStatus.SEEN, clock.now()
    note = _notify(
        session,
        pregnancy.patient_id,
        NotificationKind.DOCTOR_ACTION,
        patient_messages.ACTION_TITLES[kind],
        message,
        action.id,
    )
    session.commit()
    jobs.enqueue("push_mother_notification", notification_id=note.id)
    return doctor_views.action_out(action)


def action_for_patient(
    session: Session, doctor: Doctor, patient_id: uuid.UUID, data: ActionIn
) -> ActionOut:
    """From the patient page: answers her newest open alert, if there is one."""
    pregnancy = doctor_views.owned_active_pregnancy(session, doctor, patient_id)
    alert = session.scalars(
        select(Alert)
        .where(
            Alert.pregnancy_id == pregnancy.id,
            Alert.doctor_id == doctor.id,
            Alert.status != AlertStatus.HANDLED,
        )
        .order_by(Alert.created_at.desc())
        .limit(1)
    ).first()
    return _send_action(session, doctor, pregnancy, alert, data)


def action_for_alert(
    session: Session, doctor: Doctor, alert_id: uuid.UUID, data: ActionIn
) -> ActionOut:
    alert = doctor_views.owned_alert(session, doctor, alert_id)
    pregnancy = session.get_one(Pregnancy, alert.pregnancy_id)
    return _send_action(session, doctor, pregnancy, alert, data)


# --------------------------------------------------------------------------- doctor: appointments


def propose_appointment(
    session: Session, doctor: Doctor, patient_id: uuid.UUID, data: AppointmentIn
) -> AppointmentOut:
    pregnancy = doctor_views.owned_active_pregnancy(session, doctor, patient_id)
    if data.scheduled_for.tzinfo is None:
        raise AppError("Time must include a timezone offset.", code="naive_datetime")
    now = clock.now()
    if not now < data.scheduled_for <= now + MAX_BOOKING_AHEAD:
        raise AppError(
            "Qabul vaqti kelajakda va 120 kun ichida boʻlishi kerak.", code="invalid_schedule"
        )
    appointment = Appointment(
        pregnancy_id=pregnancy.id,
        doctor_id=doctor.id,
        proposed_at=now,
        scheduled_for=data.scheduled_for,
    )
    session.add(appointment)
    session.flush()
    local = data.scheduled_for.astimezone(now.tzinfo)
    note = _notify(
        session,
        pregnancy.patient_id,
        NotificationKind.APPOINTMENT_PROPOSAL,
        patient_messages.APPOINTMENT_TITLE,
        patient_messages.appointment_body(local),
        appointment.id,
    )
    session.commit()
    jobs.enqueue("push_mother_notification", notification_id=note.id)
    return doctor_views.appointment_out(appointment)


# --------------------------------------------------------------------------- mother: inbox


def _active_pregnancy_id(session: Session, patient: Patient) -> uuid.UUID | None:
    return session.scalar(
        select(Pregnancy.id).where(
            Pregnancy.patient_id == patient.id, Pregnancy.status == PregnancyStatus.ACTIVE
        )
    )


def _mother_appointments(
    session: Session, ids: list[uuid.UUID]
) -> dict[uuid.UUID, MotherAppointmentOut]:
    if not ids:
        return {}
    rows = session.execute(
        select(Appointment, Doctor.full_name, Clinic.name)
        .join(Doctor, Doctor.id == Appointment.doctor_id)
        .join(Clinic, Clinic.id == Doctor.clinic_id)
        .where(Appointment.id.in_(ids))
    ).all()
    return {
        a.id: MotherAppointmentOut(
            id=a.id,
            scheduled_for=a.scheduled_for,
            status=a.status,
            doctor_name=doctor_name,
            clinic_name=clinic_name,
        )
        for a, doctor_name, clinic_name in rows
    }


def inbox(
    session: Session, patient: Patient, limit: int = 50
) -> tuple[list[NotificationOut], dict]:
    notes = session.scalars(
        select(Notification)
        .where(Notification.patient_id == patient.id)
        .order_by(Notification.created_at.desc())
        .limit(limit)
    ).all()
    appointments = _mother_appointments(
        session,
        [n.ref_id for n in notes if n.kind is NotificationKind.APPOINTMENT_PROPOSAL and n.ref_id],
    )
    unread = session.scalar(
        select(func.count())
        .select_from(Notification)
        .where(Notification.patient_id == patient.id, Notification.read_at.is_(None))
    )
    out = [
        NotificationOut(
            id=n.id,
            kind=n.kind,
            title_uz=n.title_uz,
            body_uz=n.body_uz,
            created_at=n.created_at,
            read_at=n.read_at,
            appointment=appointments.get(n.ref_id) if n.ref_id else None,
        )
        for n in notes
    ]
    return out, {"unread": unread}


def message_text(session: Session, patient: Patient, notification_id: uuid.UUID) -> str:
    """The inbox entry as one spoken line. Scoped to the caller, like every other lookup."""
    note = session.scalar(
        select(Notification).where(
            Notification.id == notification_id, Notification.patient_id == patient.id
        )
    )
    if note is None:
        raise NotFoundError("Notification not found.", code="notification_not_found")
    return f"{note.title_uz}. {note.body_uz}"


def mark_read(session: Session, patient: Patient, notification_id: uuid.UUID) -> None:
    updated = session.execute(
        update(Notification)
        .where(Notification.id == notification_id, Notification.patient_id == patient.id)
        .values(read_at=func.coalesce(Notification.read_at, clock.now()))
    ).rowcount
    if updated != 1:
        raise NotFoundError("Notification not found.", code="notification_not_found")
    session.commit()


def my_appointments(session: Session, patient: Patient) -> list[MotherAppointmentOut]:
    pregnancy_id = _active_pregnancy_id(session, patient)
    if pregnancy_id is None:
        return []
    ids = list(
        session.scalars(
            select(Appointment.id)
            .where(Appointment.pregnancy_id == pregnancy_id)
            .order_by(Appointment.scheduled_for)
        )
    )
    found = _mother_appointments(session, ids)
    return [found[i] for i in ids]


def answer_appointment(
    session: Session, patient: Patient, appointment_id: uuid.UUID, confirm: bool
) -> MotherAppointmentOut:
    """Flow D: confirm or decline. A decline re-enters the doctor's alert inbox."""
    appointment = session.scalars(
        select(Appointment)
        .join(Pregnancy, Pregnancy.id == Appointment.pregnancy_id)
        .where(Appointment.id == appointment_id, Pregnancy.patient_id == patient.id)
        .with_for_update(of=Appointment)
    ).one_or_none()
    if appointment is None:
        raise NotFoundError("Appointment not found.", code="appointment_not_found")
    if appointment.status is not AppointmentStatus.PROPOSED:
        raise ConflictError("Bu taklifga allaqachon javob berilgan.", code="appointment_answered")

    appointment.status = AppointmentStatus.CONFIRMED if confirm else AppointmentStatus.DECLINED
    appointment.responded_at = clock.now()
    alert = None
    if not confirm:
        alert = Alert(
            kind=AlertKind.APPOINTMENT_DECLINED,
            appointment_id=appointment.id,
            pregnancy_id=appointment.pregnancy_id,
            doctor_id=appointment.doctor_id,
        )
        session.add(alert)
    # Answering also marks the proposal message read.
    session.execute(
        update(Notification)
        .where(
            Notification.patient_id == patient.id,
            Notification.ref_id == appointment.id,
            Notification.read_at.is_(None),
        )
        .values(read_at=clock.now())
    )
    session.commit()
    if alert is not None:
        jobs.enqueue("push_doctor", alert_id=alert.id)
    return _mother_appointments(session, [appointment.id])[appointment.id]
