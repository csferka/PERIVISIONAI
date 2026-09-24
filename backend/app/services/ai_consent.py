"""Explicit patient opt-in for external processing of audio and document content."""

from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import ConflictError, ForbiddenError
from app.models import Patient
from app.schemas.patient import AiConsentOut


def allowed(patient: Patient) -> bool:
    return patient.ai_processing_consent_at is not None and patient.ai_processing_revoked_at is None


def require(patient: Patient) -> None:
    if not allowed(patient):
        raise ForbiddenError(
            "Bemor tashqi AI qayta ishloviga rozilik bermagan.", code="ai_consent_required"
        )


def current(patient: Patient) -> AiConsentOut:
    return AiConsentOut(
        enabled=allowed(patient),
        consent_at=patient.ai_processing_consent_at,
        revoked_at=patient.ai_processing_revoked_at,
    )


def set_enabled(session: Session, patient: Patient, enabled: bool) -> AiConsentOut:
    if enabled and patient.consent_at is None:
        raise ConflictError(
            "Avval tibbiy maʼlumotlarni qayta ishlash roziligini bering.",
            code="medical_consent_required",
        )
    if enabled and not allowed(patient):
        patient.ai_processing_consent_at = clock.now()
        patient.ai_processing_revoked_at = None
    elif not enabled and allowed(patient):
        patient.ai_processing_revoked_at = clock.now()
    session.commit()
    return current(patient)
