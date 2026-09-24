"""Doctor-facing shapes. Zones ARE visible here (design §3)."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Self

from pydantic import BaseModel, Field, model_validator

from app.engine import Zone
from app.models.enums import (
    AlertKind,
    AlertStatus,
    AppointmentStatus,
    DoctorActionType,
    FetalPosition,
    HealthConditionKind,
    UrineProtein,
    ZoneSource,
)


class PatientRef(BaseModel):
    id: uuid.UUID
    full_name: str | None


class AlertOut(BaseModel):
    id: uuid.UUID
    kind: AlertKind
    status: AlertStatus
    created_at: datetime
    seen_at: datetime | None
    handled_at: datetime | None
    patient: PatientRef
    week: int | None
    current_zone: Zone | None
    zone: Zone | None  # the zone this alert was raised for
    symptoms: list[str]  # Uzbek labels, rendered as chips
    rules: list[dict[str, Any]]
    explanation_uz: str | None
    patient_note: str | None = None
    appointment_at: datetime | None = None  # for appointment_declined alerts
    new_documents: int | None = None  # for documents_uploaded alerts: unreviewed uploads


class PatientRow(BaseModel):
    id: uuid.UUID
    full_name: str | None
    phone: str | None
    week: int | None
    day: int | None
    zone: Zone | None  # None until she has created her pregnancy
    zone_updated_at: datetime | None
    last_report_at: datetime | None
    last_checkup_at: datetime | None
    next_appointment_at: datetime | None


class HealthConditionView(BaseModel):
    kind: HealthConditionKind
    code: str
    label_uz: str
    note: str | None


class CheckupView(BaseModel):
    id: uuid.UUID
    performed_at: datetime
    week: int
    bp_systolic: int | None
    bp_diastolic: int | None
    pulse: int | None
    weight_kg: float | None
    fundal_height_cm: float | None
    fetal_heart_rate: int | None
    fetal_position: FetalPosition | None
    hemoglobin: int | None
    urine_protein: UrineProtein | None
    blood_glucose: float | None
    notes: str | None


class PregnancyView(BaseModel):
    id: uuid.UUID
    pregnancy_number: int
    lmp_date: date
    due_date: date
    week: int
    day: int
    zone: Zone
    zone_updated_at: datetime


class DocumentView(BaseModel):
    id: uuid.UUID
    doc_type: str
    uploaded_at: datetime
    reviewed_at: datetime | None = None
    is_handwritten: bool | None
    ocr_status: str
    extracted_values: dict[str, Any] | None


class ActionIn(BaseModel):
    """Design D7. `message_uz` defaults to the template for the chosen type."""

    action_type: DoctorActionType
    message_uz: str | None = Field(default=None, min_length=1, max_length=1000)


class ActionOut(BaseModel):
    id: uuid.UUID
    action_type: DoctorActionType
    message_uz: str
    alert_id: uuid.UUID | None
    created_at: datetime


class AppointmentIn(BaseModel):
    """Design D8. Must carry a timezone offset (the dashboard sends ISO 8601 with offset)."""

    scheduled_for: datetime


class AppointmentOut(BaseModel):
    id: uuid.UUID
    scheduled_for: datetime
    status: AppointmentStatus
    proposed_at: datetime
    responded_at: datetime | None


class PatientDetail(BaseModel):
    id: uuid.UUID
    full_name: str | None
    email: str
    phone: str | None
    birth_date: date | None
    age: int | None
    region: str | None
    district: str | None
    mahalla: str | None
    address: str | None
    consent_at: datetime | None
    ai_processing_allowed: bool
    clinic_name: str
    health_conditions: list[HealthConditionView]
    pregnancy: PregnancyView | None
    latest_checkup: CheckupView | None
    next_appointment_at: datetime | None
    open_alerts: int
    documents: list[DocumentView]
    appointments: list[AppointmentOut]
    recent_actions: list[ActionOut]


class TimelineEntry(BaseModel):
    id: uuid.UUID
    submitted_at: datetime
    week: int
    symptoms: list[str]
    symptom_codes: list[str]
    zone: Zone | None  # None when scoring failed
    score: float | None
    red_flag: bool
    patient_note: str | None = None


class ZonePoint(BaseModel):
    at: datetime
    week: float  # gestational age in weeks, for the x axis
    zone: Zone
    from_zone: Zone | None
    source: ZoneSource
    score: float | None
    rules: list[str]
    explanation_uz: str | None


class CheckupIn(BaseModel):
    """Design D6: ten clinical fields + notes. Ranges reject typos, not clinical outliers.

    Messages are Uzbek: the dashboard shows them to the doctor as-is.
    """

    bp_systolic: int | None = Field(default=None, ge=50, le=260)
    bp_diastolic: int | None = Field(default=None, ge=30, le=180)
    pulse: int | None = Field(default=None, ge=30, le=220)
    weight_kg: Decimal | None = Field(default=None, ge=25, le=250, decimal_places=2)
    fundal_height_cm: Decimal | None = Field(default=None, ge=0, le=60, decimal_places=1)
    fetal_heart_rate: int | None = Field(default=None, ge=40, le=250)
    fetal_position: FetalPosition | None = None
    hemoglobin: int | None = Field(default=None, ge=30, le=220)  # g/L
    urine_protein: UrineProtein | None = None
    blood_glucose: Decimal | None = Field(default=None, ge=1, le=40, decimal_places=1)
    notes: str | None = Field(default=None, max_length=4000)
    performed_at: datetime | None = None  # defaults to now

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        measured = self.model_dump(exclude={"notes", "performed_at"}, exclude_none=True)
        if not measured:
            raise ValueError("Kamida bitta koʻrsatkich kiriting")
        if (self.bp_systolic is None) != (self.bp_diastolic is None):
            raise ValueError("Sistolik va diastolik bosimni birga kiriting")
        if self.bp_systolic is not None and self.bp_systolic <= self.bp_diastolic:
            raise ValueError("Sistolik bosim diastolikdan yuqori boʻlishi kerak")
        return self


class CheckupResult(BaseModel):
    checkup_id: uuid.UUID
    previous_zone: Zone
    zone: Zone
    changed: bool
    scoring_failed: bool
    zone_event_id: uuid.UUID | None
    rules: list[dict[str, Any]]


class MeasuredPointOut(BaseModel):
    week: float
    value: float


class ProjectedPointOut(BaseModel):
    week: float
    value: float
    low: float
    high: float
    zone: Zone | None


class CrossingOut(BaseModel):
    zone: Zone
    threshold: float
    threshold_label: str
    week: float


class ThresholdLineOut(BaseModel):
    zone: Zone
    value: float
    label: str


class SeriesProjectionOut(BaseModel):
    metric: str
    label_uz: str
    unit: str
    measured: list[MeasuredPointOut]
    projectable: bool
    reason: str | None
    slope_per_week: float | None
    projection: list[ProjectedPointOut]
    crossings: list[CrossingOut]
    thresholds: list[ThresholdLineOut]


class ProjectionOut(BaseModel):
    """Design D10. Informational: a projection never changes the zone."""

    current_week: float
    horizon_weeks: int
    series: list[SeriesProjectionOut]
    # Earliest projected entry into Red across metrics (the dashboard headline), if any.
    headline: CrossingOut | None
    headline_metric: str | None


class ReviewDocumentOut(BaseModel):
    id: uuid.UUID
    doc_type: str
    uploaded_at: datetime
    reviewed_at: datetime | None


class VisitDocumentsOut(BaseModel):
    started_at: datetime
    documents: list[ReviewDocumentOut]


class DocumentComparisonOut(BaseModel):
    """Newest visit's uploads next to the previous visit's (the doctor compares; no OCR)."""

    current: VisitDocumentsOut | None
    previous: VisitDocumentsOut | None
    unreviewed: int
