import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, ConflictError
from app.models import Clinic, Doctor, InviteCode, Patient
from app.schemas.directory import (
    ClinicOut,
    DoctorPublicOut,
    InviteCodeOut,
    InviteUsedBy,
    RedeemCodeOut,
)

# No 0/O, 1/I/L: codes are read aloud and typed on a phone.
ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 6
_MAX_ATTEMPTS = 5


def _new_code() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))


def _status(code: InviteCode, now: datetime) -> str:
    if code.used_at is not None:
        return "used"
    return "expired" if code.expires_at <= now else "unused"


def _to_out(code: InviteCode, used_by_name: str | None, now: datetime) -> InviteCodeOut:
    return InviteCodeOut(
        id=code.id,
        code=code.code,
        created_at=code.created_at,
        expires_at=code.expires_at,
        used_at=code.used_at,
        status=_status(code, now),
        used_by=(
            InviteUsedBy(id=code.used_by_patient_id, full_name=used_by_name)
            if code.used_by_patient_id
            else None
        ),
    )


def generate(session: Session, doctor: Doctor) -> InviteCodeOut:
    expires_at = datetime.now(UTC) + timedelta(days=get_settings().invite_code_days)
    for _ in range(_MAX_ATTEMPTS):
        invite = InviteCode(code=_new_code(), doctor_id=doctor.id, expires_at=expires_at)
        try:
            with session.begin_nested():
                session.add(invite)
        except IntegrityError:  # code collision (~1 in 900M per existing code); draw again
            continue
        session.commit()
        session.refresh(invite)
        return _to_out(invite, None, datetime.now(UTC))
    raise AppError("Could not allocate an invite code.", code="invite_code_exhausted")


def list_for_doctor(session: Session, doctor: Doctor) -> list[InviteCodeOut]:
    # Scoped in the query itself (design §11 ownership gate).
    rows = session.execute(
        select(InviteCode, Patient.full_name)
        .outerjoin(Patient, Patient.id == InviteCode.used_by_patient_id)
        .where(InviteCode.doctor_id == doctor.id)
        .order_by(InviteCode.created_at.desc())
    ).all()
    now = datetime.now(UTC)
    return [_to_out(code, name, now) for code, name in rows]


def redeem(session: Session, patient: Patient, code: str) -> RedeemCodeOut:
    """Bind the patient to the code's doctor. Single-use, enforced atomically."""
    if patient.doctor_id is not None:
        raise ConflictError("You are already linked to a doctor.", code="already_bound")

    # One conditional UPDATE: two patients racing for the same code cannot both win.
    doctor_id = session.execute(
        update(InviteCode)
        .where(
            InviteCode.code == code,
            InviteCode.used_at.is_(None),
            InviteCode.used_by_patient_id.is_(None),
            InviteCode.expires_at > func.now(),
        )
        .values(used_by_patient_id=patient.id, used_at=func.now())
        .returning(InviteCode.doctor_id)
    ).scalar_one_or_none()
    if doctor_id is None:
        # Deliberately one message for unknown / used / expired: no probing for valid codes.
        raise AppError("Code is invalid, expired or already used.", code="invalid_invite_code")

    bound = session.execute(
        update(Patient)
        .where(Patient.id == patient.id, Patient.doctor_id.is_(None))
        .values(doctor_id=doctor_id)
    ).rowcount
    if bound != 1:  # a concurrent redeem by the same patient got there first
        session.rollback()
        raise ConflictError("You are already linked to a doctor.", code="already_bound")
    session.commit()

    doctor = session.get_one(Doctor, doctor_id)
    clinic = session.get_one(Clinic, doctor.clinic_id)
    return RedeemCodeOut(
        doctor=DoctorPublicOut.model_validate(doctor), clinic=ClinicOut.model_validate(clinic)
    )
