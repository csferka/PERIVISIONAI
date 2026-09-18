import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import exists, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ConflictError, NotFoundError, UnauthorizedError
from app.core.rate_limit import check_login_rate
from app.core.security import (
    burn_password_check,
    create_access_token,
    hash_password,
    hash_refresh_token,
    new_refresh_token,
    verify_password,
)
from app.models import Clinic, Doctor, Patient, Pregnancy, RefreshToken
from app.models.enums import PregnancyStatus, UserType
from app.schemas.auth import (
    DoctorMeOut,
    DoctorRegisterIn,
    LoginIn,
    PatientMeOut,
    PatientOnboarding,
    PatientRegisterIn,
    TokenOut,
)

_ACCOUNT_MODEL: dict[UserType, type[Patient] | type[Doctor]] = {
    UserType.PATIENT: Patient,
    UserType.DOCTOR: Doctor,
}


def issue_tokens(session: Session, user_id: uuid.UUID, role: UserType) -> TokenOut:
    """Mint an access JWT and a stored (hashed) refresh token. Commits."""
    access, lifetime = create_access_token(user_id, role)
    refresh = new_refresh_token()
    session.add(
        RefreshToken(
            user_id=user_id,
            user_type=role,
            token_hash=hash_refresh_token(refresh),
            expires_at=datetime.now(UTC) + timedelta(days=get_settings().refresh_token_days),
        )
    )
    session.commit()
    return TokenOut(access_token=access, refresh_token=refresh, expires_in=lifetime, role=role)


def _email_taken(session: Session, model: type[Patient] | type[Doctor], email: str) -> bool:
    return bool(session.scalar(select(exists().where(model.email == email))))


def _insert_account(session: Session, account: Patient | Doctor) -> None:
    session.add(account)
    try:
        session.flush()
    except IntegrityError as exc:  # lost a race with a concurrent registration
        session.rollback()
        raise ConflictError("Email already registered.", code="email_taken") from exc


def register_patient(session: Session, data: PatientRegisterIn) -> TokenOut:
    if _email_taken(session, Patient, data.email):
        raise ConflictError("Email already registered.", code="email_taken")
    patient = Patient(email=data.email, password_hash=hash_password(data.password))
    _insert_account(session, patient)
    return issue_tokens(session, patient.id, UserType.PATIENT)


def register_doctor(session: Session, data: DoctorRegisterIn) -> TokenOut:
    if session.get(Clinic, data.clinic_id) is None:
        raise NotFoundError("Clinic not found.", code="clinic_not_found")
    if _email_taken(session, Doctor, data.email):
        raise ConflictError("Email already registered.", code="email_taken")
    doctor = Doctor(
        clinic_id=data.clinic_id,
        email=data.email,
        password_hash=hash_password(data.password),
        full_name=data.full_name,
        phone=data.phone,
        specialization=data.specialization,
    )
    _insert_account(session, doctor)
    return issue_tokens(session, doctor.id, UserType.DOCTOR)


def login(session: Session, role: UserType, data: LoginIn) -> TokenOut:
    check_login_rate(role.value, data.email)
    model = _ACCOUNT_MODEL[role]
    account = session.scalars(select(model).where(model.email == data.email)).one_or_none()
    if account is None:
        burn_password_check()
        raise UnauthorizedError("Invalid email or password.", code="invalid_credentials")
    if not verify_password(data.password, account.password_hash):
        raise UnauthorizedError("Invalid email or password.", code="invalid_credentials")
    return issue_tokens(session, account.id, role)


def refresh(session: Session, raw_token: str) -> TokenOut:
    """Rotate: the presented refresh token is revoked and a new pair is issued."""
    row = session.scalars(
        select(RefreshToken)
        .where(RefreshToken.token_hash == hash_refresh_token(raw_token))
        .with_for_update()
    ).one_or_none()
    now = datetime.now(UTC)
    if row is None or row.revoked_at is not None or row.expires_at <= now:
        raise UnauthorizedError("Invalid refresh token.", code="invalid_refresh_token")
    if session.get(_ACCOUNT_MODEL[row.user_type], row.user_id) is None:
        raise UnauthorizedError("Account not found.", code="invalid_refresh_token")
    row.revoked_at = now
    return issue_tokens(session, row.user_id, row.user_type)


def patient_me(session: Session, patient: Patient) -> PatientMeOut:
    has_pregnancy = session.scalar(
        select(
            exists().where(
                Pregnancy.patient_id == patient.id, Pregnancy.status == PregnancyStatus.ACTIVE
            )
        )
    )
    return PatientMeOut(
        id=patient.id,
        email=patient.email,
        full_name=patient.full_name,
        onboarding=PatientOnboarding(
            doctor_bound=patient.doctor_id is not None,
            pregnancy_created=bool(has_pregnancy),
            consent_given=patient.consent_at is not None,
        ),
    )


def doctor_me(doctor: Doctor) -> DoctorMeOut:
    return DoctorMeOut(
        id=doctor.id,
        email=doctor.email,
        full_name=doctor.full_name,
        phone=doctor.phone,
        specialization=doctor.specialization,
        clinic_id=doctor.clinic_id,
    )
