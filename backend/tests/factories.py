import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.security import create_access_token, hash_password
from app.engine import EngineResult, Zone
from app.models import Clinic, Doctor, Patient, Pregnancy, Symptom
from app.models.enums import UserType, ZoneSource
from app.seed.symptoms import SYMPTOMS
from app.services import risk

PASSWORD = "Passw0rd!"
_HASH = hash_password(PASSWORD)  # hash once; bcrypt cost 12 is deliberately slow


def unique_email(prefix: str = "user") -> str:
    # Unique per test so the Redis login counter never carries over between tests.
    return f"{prefix}-{uuid.uuid4().hex[:10]}@test.uz"


def make_clinic(session: Session, name: str = "Test Klinika") -> Clinic:
    clinic = Clinic(name=name, region="Xorazm viloyati", district="Urganch shahri")
    session.add(clinic)
    session.flush()
    return clinic


def make_doctor(session: Session, clinic: Clinic | None = None) -> Doctor:
    doctor = Doctor(
        clinic_id=(clinic or make_clinic(session)).id,
        full_name="Test Shifokor",
        email=unique_email("doctor"),
        password_hash=_HASH,
        phone="+998901112233",
    )
    session.add(doctor)
    session.flush()
    return doctor


def make_patient(session: Session, doctor: Doctor | None = None) -> Patient:
    patient = Patient(
        email=unique_email("patient"),
        password_hash=_HASH,
        doctor_id=doctor.id if doctor else None,
    )
    session.add(patient)
    session.flush()
    return patient


def bearer(user: Patient | Doctor) -> dict[str, str]:
    role = UserType.PATIENT if isinstance(user, Patient) else UserType.DOCTOR
    token, _ = create_access_token(user.id, role)
    return {"Authorization": f"Bearer {token}"}


def load_symptom_catalogue(session: Session) -> dict[str, Symptom]:
    """Insert the seeded symptom catalogue if missing; returns code -> row."""
    existing = {s.code: s for s in session.scalars(select(Symptom))}
    for order, row in enumerate(SYMPTOMS, start=1):
        if row["code"] not in existing:
            existing[row["code"]] = Symptom(sort_order=order, **row)
            session.add(existing[row["code"]])
    session.flush()
    return existing


def make_pregnancy(
    session: Session,
    patient: Patient,
    *,
    week: int = 29,
    pregnancy_number: int = 1,
    zone: Zone = Zone.GREEN,
) -> Pregnancy:
    """Active pregnancy at `week` weeks + 1 day today (clinic time), with its baseline event.

    A non-Green `zone` is set through a checkup-sourced event, as if a doctor had set it.
    """
    lmp = clock.today() - timedelta(weeks=week, days=1)
    pregnancy = Pregnancy(
        patient_id=patient.id,
        doctor_id=patient.doctor_id,
        pregnancy_number=pregnancy_number,
        lmp_date=lmp,
        due_date=lmp + timedelta(days=280),
    )
    session.add(pregnancy)
    session.flush()
    risk.record_zone_event(session, pregnancy, source=ZoneSource.INITIAL, source_id=None)
    if zone is not Zone.GREEN:
        risk.record_zone_event(
            session,
            pregnancy,
            source=ZoneSource.CHECKUP,
            source_id=None,
            result=EngineResult(zone=zone, score=None, rules=()),
        )
    session.flush()
    return pregnancy
