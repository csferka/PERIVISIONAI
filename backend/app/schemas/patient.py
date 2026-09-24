"""Mother-facing shapes. None of these carries a zone, score or rule (design §3, §9)."""

import uuid
from datetime import date, datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models.enums import (
    AppointmentStatus,
    DocumentType,
    HealthConditionKind,
    NotificationKind,
    OcrStatus,
)
from app.schemas.auth import Name, Phone
from app.schemas.directory import ClinicOut, DoctorPublicOut

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]


class ProfileIn(BaseModel):
    full_name: Name
    phone: Phone
    birth_date: date
    region: Text
    district: Text
    mahalla: Text
    address: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class ProfileOut(ProfileIn):
    model_config = ConfigDict(from_attributes=True)

    email: str


class HealthConditionIn(BaseModel):
    kind: HealthConditionKind
    code: str = Field(max_length=80)
    note: str | None = Field(default=None, max_length=500)


class HealthConditionsIn(BaseModel):
    """The complete list; replaces whatever was stored. Empty means "none"."""

    conditions: list[HealthConditionIn] = Field(max_length=40)


class HealthConditionOut(HealthConditionIn):
    model_config = ConfigDict(from_attributes=True)

    label_uz: str


class HealthOptionOut(BaseModel):
    kind: HealthConditionKind
    code: str
    label_uz: str


class ConsentOut(BaseModel):
    consent_at: str


class PregnancyIn(BaseModel):
    lmp_date: date
    due_date: date | None = None  # computed as LMP + 280 days when omitted
    pregnancy_number: int = Field(ge=1, le=20)


class PregnancyOut(BaseModel):
    """Home screen header: "24-hafta, 3-kun" and progress to the due date."""

    id: uuid.UUID
    lmp_date: date
    due_date: date
    pregnancy_number: int
    week: int
    day: int
    progress: float  # 0..1 from LMP to due date
    doctor: DoctorPublicOut
    clinic: ClinicOut


class SymptomOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    label_uz: str
    emoji: str | None
    urgent_section: bool  # render under "Shoshilinch belgilar"


class SymptomReportIn(BaseModel):
    symptom_ids: list[uuid.UUID] = Field(min_length=1, max_length=40)
    patient_note: str | None = Field(default=None, max_length=1000)


class AiConsentIn(BaseModel):
    enabled: bool


class AiConsentOut(BaseModel):
    enabled: bool
    consent_at: datetime | None
    revoked_at: datetime | None


class SymptomReportOut(BaseModel):
    """Identical for every report — no zone, score, urgency or danger wording, even for a
    red-flag symptom (team decision 2026-09-19, superseding design §9's `urgent` flag).
    Emergency contacts are always available separately: GET /patient/emergency-contacts."""

    report_id: uuid.UUID
    title_uz: str
    message_uz: str
    instructions_uz: list[str]


class EmergencyContactsOut(BaseModel):
    """Numbers she can call any time, from any screen, without filing a report."""

    clinic_name: str
    clinic_phone: str | None  # the clinic's 24/7 line
    doctor_name: str
    doctor_phone: str
    ambulance: str


class MotherAppointmentOut(BaseModel):
    id: uuid.UUID
    scheduled_for: datetime
    status: AppointmentStatus
    doctor_name: str
    clinic_name: str


class NotificationOut(BaseModel):
    id: uuid.UUID
    kind: NotificationKind
    title_uz: str
    body_uz: str
    created_at: datetime
    read_at: datetime | None
    # Present on appointment proposals, so the card can offer Tasdiqlash / Rad etish.
    appointment: MotherAppointmentOut | None


class MotherDocumentOut(BaseModel):
    """What the mother sees about her upload. Values appear only for printed pages."""

    id: uuid.UUID
    doc_type: DocumentType
    uploaded_at: datetime
    reviewed_at: datetime | None  # "Shifokoringiz koʻrib chiqdi"
    is_handwritten: bool | None
    ocr_status: OcrStatus
    extracted_values: dict[str, Any] | None
