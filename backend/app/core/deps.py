"""Auth dependencies — the role gate from design §11 lives here, not in handlers."""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.security import Principal, decode_access_token
from app.db.session import get_session
from app.models import Doctor, Patient
from app.models.enums import UserType

DbSession = Annotated[Session, Depends(get_session)]

_bearer = HTTPBearer(auto_error=False)


def get_principal(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Principal:
    if credentials is None:
        raise UnauthorizedError("Authentication required.")
    return decode_access_token(credentials.credentials)


CurrentPrincipal = Annotated[Principal, Depends(get_principal)]


def require_patient(principal: CurrentPrincipal, session: DbSession) -> Patient:
    if principal.role is not UserType.PATIENT:
        raise ForbiddenError("This endpoint is for patients.")
    patient = session.get(Patient, principal.id)
    if patient is None:  # valid signature but the account no longer exists
        raise UnauthorizedError("Account not found.", code="invalid_token")
    return patient


def require_doctor(principal: CurrentPrincipal, session: DbSession) -> Doctor:
    if principal.role is not UserType.DOCTOR:
        raise ForbiddenError("This endpoint is for doctors.")
    doctor = session.get(Doctor, principal.id)
    if doctor is None:
        raise UnauthorizedError("Account not found.", code="invalid_token")
    return doctor


# FastAPI caches a dependency within one request, so a router-level gate plus a handler
# parameter of the same type costs one query.
CurrentPatient = Annotated[Patient, Depends(require_patient)]
CurrentDoctor = Annotated[Doctor, Depends(require_doctor)]
