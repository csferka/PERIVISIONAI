import uuid
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, EmailStr, Field, StringConstraints


def _bcrypt_safe(password: str) -> str:
    # bcrypt only reads the first 72 bytes; refuse longer input rather than silently truncating.
    if len(password.encode()) > 72:
        raise ValueError("password must be at most 72 bytes")
    return password


Email = Annotated[EmailStr, AfterValidator(lambda e: e.strip().lower())]
NewPassword = Annotated[str, Field(min_length=8), AfterValidator(_bcrypt_safe)]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+?[0-9 ()-]{7,20}$")]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=255)]


class PatientRegisterIn(BaseModel):
    email: Email
    password: NewPassword


class DoctorRegisterIn(BaseModel):
    email: Email
    password: NewPassword
    clinic_id: uuid.UUID
    full_name: Name
    # The mother's emergency screen dials this number (design §6).
    phone: Phone
    specialization: str | None = Field(default=None, max_length=120)


class LoginIn(BaseModel):
    email: Email
    password: str = Field(max_length=256)


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=20, max_length=256)


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    role: Literal["patient", "doctor"]


class PatientOnboarding(BaseModel):
    """Where the app should resume onboarding (design §4 splash → token? branch)."""

    doctor_bound: bool
    pregnancy_created: bool
    consent_given: bool


class PatientMeOut(BaseModel):
    role: Literal["patient"] = "patient"
    id: uuid.UUID
    email: str
    full_name: str | None
    onboarding: PatientOnboarding


class DoctorMeOut(BaseModel):
    role: Literal["doctor"] = "doctor"
    id: uuid.UUID
    email: str
    full_name: str
    phone: str
    specialization: str | None
    clinic_id: uuid.UUID
