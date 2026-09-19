"""Mother onboarding (design §5 flow A): profile, health profile, consent, pregnancy."""

from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import AppError, ConflictError, NotFoundError
from app.models import Clinic, Doctor, HealthCondition, Patient, Pregnancy
from app.models.enums import PregnancyStatus, ZoneSource
from app.schemas.directory import ClinicOut, DoctorPublicOut
from app.schemas.patient import (
    EmergencyContactsOut,
    HealthConditionOut,
    HealthConditionsIn,
    HealthOptionOut,
    PregnancyIn,
    PregnancyOut,
    ProfileIn,
    ProfileOut,
)
from app.services import health_catalog, patient_messages, risk

FULL_TERM_DAYS = 280
MAX_GESTATION_DAYS = 42 * 7


def active_pregnancy(session: Session, patient: Patient, *, lock: bool = False) -> Pregnancy:
    """Her active pregnancy — found from the token's patient, never a client-sent id."""
    stmt = select(Pregnancy).where(
        Pregnancy.patient_id == patient.id, Pregnancy.status == PregnancyStatus.ACTIVE
    )
    if lock:
        stmt = stmt.with_for_update()
    pregnancy = session.scalars(stmt).one_or_none()
    if pregnancy is None:
        raise NotFoundError("No active pregnancy.", code="no_active_pregnancy")
    return pregnancy


def update_profile(session: Session, patient: Patient, data: ProfileIn) -> ProfileOut:
    if data.birth_date >= clock.today():
        raise AppError("Birth date must be in the past.", code="invalid_birth_date")
    for field, value in data.model_dump().items():
        setattr(patient, field, value)
    session.commit()
    return ProfileOut.model_validate(patient)


def replace_health_conditions(
    session: Session, patient: Patient, data: HealthConditionsIn
) -> list[HealthConditionOut]:
    unknown = [
        f"{c.kind.value}:{c.code}"
        for c in data.conditions
        if not health_catalog.is_known(c.kind, c.code)
    ]
    if unknown:
        raise AppError(f"Unknown condition codes: {unknown}", code="unknown_condition")
    unique = {(c.kind, c.code): c for c in data.conditions}.values()

    session.execute(delete(HealthCondition).where(HealthCondition.patient_id == patient.id))
    session.add_all(
        HealthCondition(patient_id=patient.id, kind=c.kind, code=c.code, note=c.note)
        for c in unique
    )
    session.commit()
    return list_health_conditions(session, patient)


def list_health_conditions(session: Session, patient: Patient) -> list[HealthConditionOut]:
    rows = session.scalars(
        select(HealthCondition)
        .where(HealthCondition.patient_id == patient.id)
        .order_by(HealthCondition.kind, HealthCondition.code)
    )
    return [
        HealthConditionOut(
            kind=r.kind, code=r.code, note=r.note, label_uz=health_catalog.CATALOG[r.kind][r.code]
        )
        for r in rows
    ]


def health_options() -> list[HealthOptionOut]:
    return [
        HealthOptionOut(kind=kind, code=code, label_uz=label)
        for kind, options in health_catalog.CATALOG.items()
        for code, label in options.items()
    ]


def give_consent(session: Session, patient: Patient) -> str:
    """Idempotent: the first agreement time is the one that counts."""
    if patient.consent_at is None:
        patient.consent_at = clock.now()
        session.commit()
    return patient.consent_at.isoformat()


def create_pregnancy(session: Session, patient: Patient, data: PregnancyIn) -> PregnancyOut:
    if patient.doctor_id is None:
        raise ConflictError("Enter your doctor's invite code first.", code="doctor_not_bound")
    today = clock.today()
    age_days = (today - data.lmp_date).days
    if not 0 <= age_days <= MAX_GESTATION_DAYS:
        raise AppError("LMP date must be within the last 42 weeks.", code="invalid_lmp_date")
    due = data.due_date or data.lmp_date + timedelta(days=FULL_TERM_DAYS)
    if due <= data.lmp_date:
        raise AppError("Due date must be after the LMP date.", code="invalid_due_date")

    pregnancy = Pregnancy(
        patient_id=patient.id,
        doctor_id=patient.doctor_id,
        pregnancy_number=data.pregnancy_number,
        lmp_date=data.lmp_date,
        due_date=due,
    )
    session.add(pregnancy)
    try:
        session.flush()
    except IntegrityError as exc:  # partial unique index: one active pregnancy per patient
        session.rollback()
        raise ConflictError("A pregnancy is already active.", code="pregnancy_exists") from exc
    # Baseline event so the very first zone is auditable, not an unexplained default.
    risk.record_zone_event(session, pregnancy, source=ZoneSource.INITIAL, source_id=None)
    session.commit()
    return pregnancy_out(session, pregnancy)


def pregnancy_out(session: Session, pregnancy: Pregnancy) -> PregnancyOut:
    today = clock.today()
    week, day = clock.gestational_age(pregnancy.lmp_date, today)
    span = (pregnancy.due_date - pregnancy.lmp_date).days
    doctor = session.get_one(Doctor, pregnancy.doctor_id)
    clinic = session.get_one(Clinic, doctor.clinic_id)
    return PregnancyOut(
        id=pregnancy.id,
        lmp_date=pregnancy.lmp_date,
        due_date=pregnancy.due_date,
        pregnancy_number=pregnancy.pregnancy_number,
        week=week,
        day=day,
        progress=round(min(max((today - pregnancy.lmp_date).days / span, 0), 1), 3),
        doctor=DoctorPublicOut.model_validate(doctor),
        clinic=ClinicOut.model_validate(clinic),
    )


def emergency_contacts(session: Session, patient: Patient) -> EmergencyContactsOut:
    if patient.doctor_id is None:
        raise ConflictError("Enter your doctor's invite code first.", code="doctor_not_bound")
    doctor = session.get_one(Doctor, patient.doctor_id)
    clinic = session.get_one(Clinic, doctor.clinic_id)
    return EmergencyContactsOut(
        clinic_name=clinic.name,
        clinic_phone=clinic.emergency_phone,
        doctor_name=doctor.full_name,
        doctor_phone=doctor.phone,
        ambulance=patient_messages.AMBULANCE_NUMBER,
    )
