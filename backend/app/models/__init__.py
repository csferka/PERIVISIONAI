"""Importing this package registers every table on Base.metadata (Alembic relies on it)."""

from app.db.base import Base
from app.models.auth import RefreshToken
from app.models.clinical import Checkup, ZoneEvent
from app.models.content import DeviceToken, Document, WeekContent
from app.models.organization import Clinic, Doctor, InviteCode
from app.models.patient import HealthCondition, Patient, Pregnancy
from app.models.symptom import ReportSymptom, Symptom, SymptomReport
from app.models.workflow import Alert, Appointment, DoctorAction, Notification

__all__ = [
    "Alert",
    "Appointment",
    "Base",
    "Checkup",
    "Clinic",
    "DeviceToken",
    "Doctor",
    "DoctorAction",
    "Document",
    "HealthCondition",
    "InviteCode",
    "Notification",
    "Patient",
    "Pregnancy",
    "RefreshToken",
    "ReportSymptom",
    "Symptom",
    "SymptomReport",
    "WeekContent",
    "ZoneEvent",
]
