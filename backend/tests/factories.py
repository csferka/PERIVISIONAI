import uuid

from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.models import Clinic, Doctor, Patient
from app.models.enums import UserType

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
