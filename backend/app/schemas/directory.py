"""Clinic, doctor and invite-code shapes."""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints


class ClinicOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    region: str
    district: str | None
    address: str | None
    emergency_phone: str | None = None


class DoctorPublicOut(BaseModel):
    """What a mother learns about her doctor after binding."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    phone: str
    specialization: str | None


class RedeemCodeIn(BaseModel):
    code: Annotated[
        str, StringConstraints(strip_whitespace=True, to_upper=True, min_length=4, max_length=16)
    ]


class RedeemCodeOut(BaseModel):
    doctor: DoctorPublicOut
    clinic: ClinicOut


class InviteUsedBy(BaseModel):
    id: uuid.UUID
    full_name: str | None


class InviteCodeOut(BaseModel):
    id: uuid.UUID
    code: str
    created_at: datetime
    expires_at: datetime
    used_at: datetime | None
    status: str  # "unused" | "used" | "expired"
    used_by: InviteUsedBy | None
