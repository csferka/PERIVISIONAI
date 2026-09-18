from fastapi import APIRouter, status
from sqlalchemy.orm import Session

from app.core.deps import CurrentPrincipal, DbSession
from app.core.envelope import Envelope
from app.core.errors import UnauthorizedError
from app.models import Doctor, Patient
from app.models.enums import UserType
from app.schemas.auth import (
    DoctorMeOut,
    DoctorRegisterIn,
    LoginIn,
    PatientMeOut,
    PatientRegisterIn,
    RefreshIn,
    TokenOut,
)
from app.services import auth as service

router = APIRouter()


@router.post(
    "/patient/register", status_code=status.HTTP_201_CREATED, response_model=Envelope[TokenOut]
)
def register_patient(body: PatientRegisterIn, session: DbSession) -> Envelope[TokenOut]:
    return Envelope(data=service.register_patient(session, body))


@router.post("/patient/login", response_model=Envelope[TokenOut])
def login_patient(body: LoginIn, session: DbSession) -> Envelope[TokenOut]:
    return Envelope(data=service.login(session, UserType.PATIENT, body))


@router.post(
    "/doctor/register", status_code=status.HTTP_201_CREATED, response_model=Envelope[TokenOut]
)
def register_doctor(body: DoctorRegisterIn, session: DbSession) -> Envelope[TokenOut]:
    return Envelope(data=service.register_doctor(session, body))


@router.post("/doctor/login", response_model=Envelope[TokenOut])
def login_doctor(body: LoginIn, session: DbSession) -> Envelope[TokenOut]:
    return Envelope(data=service.login(session, UserType.DOCTOR, body))


@router.post("/refresh", response_model=Envelope[TokenOut])
def refresh(body: RefreshIn, session: DbSession) -> Envelope[TokenOut]:
    return Envelope(data=service.refresh(session, body.refresh_token))


@router.get("/me", response_model=Envelope[PatientMeOut | DoctorMeOut])
def me(principal: CurrentPrincipal, session: DbSession) -> Envelope[PatientMeOut | DoctorMeOut]:
    return Envelope(data=_me(principal.role, principal.id, session))


def _me(role: UserType, user_id, session: Session) -> PatientMeOut | DoctorMeOut:
    if role is UserType.PATIENT:
        patient = session.get(Patient, user_id)
        if patient is not None:
            return service.patient_me(session, patient)
    else:
        doctor = session.get(Doctor, user_id)
        if doctor is not None:
            return service.doctor_me(doctor)
    raise UnauthorizedError("Account not found.", code="invalid_token")
