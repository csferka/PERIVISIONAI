"""RQ job functions. Each takes string ids (JSON-safe) and an optional session for tests.

Run the worker with: rq worker --with-scheduler --url $REDIS_URL perinatal
"""

import logging
import uuid
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import SessionLocal
from app.engine.scoring import age_on
from app.models import (
    Alert,
    Document,
    HealthCondition,
    Notification,
    Patient,
    Pregnancy,
    ReportSymptom,
    Symptom,
    ZoneEvent,
)
from app.models.enums import (
    AlertKind,
    AlertStatus,
    DocumentType,
    NotificationKind,
    OcrStatus,
    UserType,
    ZoneSource,
)
from app.services import llm, ocr, patient_messages, push, storage

# The rq CLI only configures its own logger; without this the jobs' own log lines
# (e.g. "llm_explain_skipped_no_api_key", "push_skipped_not_configured") vanish.
configure_logging(get_settings().log_level)
logger = logging.getLogger(__name__)


@contextmanager
def _session(session: Session | None) -> Iterator[Session]:
    if session is not None:
        yield session
    else:
        with SessionLocal() as s:
            yield s


# --------------------------------------------------------------------------- LLM explanation


def _explanation_context(session: Session, event: ZoneEvent) -> llm.ExplanationContext:
    pregnancy = session.get_one(Pregnancy, event.pregnancy_id)
    patient = session.get_one(Patient, pregnancy.patient_id)
    on = event.created_at.astimezone(clock.now().tzinfo).date()
    conditions = session.scalars(
        select(HealthCondition.code).where(HealthCondition.patient_id == patient.id)
    ).all()
    symptoms: list[str] = []
    if event.source is ZoneSource.SYMPTOM_REPORT and event.source_id:
        symptoms = list(
            session.scalars(
                select(Symptom.label_uz)
                .join(ReportSymptom, ReportSymptom.symptom_id == Symptom.id)
                .where(ReportSymptom.symptom_report_id == event.source_id)
                .order_by(Symptom.sort_order)
            )
        )
    return llm.ExplanationContext(
        zone=event.to_zone.value,
        source=event.source.value,
        gestational_week=clock.gestational_age(pregnancy.lmp_date, on)[0],
        pregnancy_number=pregnancy.pregnancy_number,
        age=age_on(patient.birth_date, on) if patient.birth_date else None,
        condition_codes=sorted(conditions),
        rules=event.triggered_rules,
        symptom_labels=symptoms,
    )


def llm_explain(zone_event_id: str, session: Session | None = None, client=None) -> str | None:
    """Write zone_event.explanation_uz. Idempotent; never touches the zone."""
    with _session(session) as s:
        event = s.get(ZoneEvent, uuid.UUID(zone_event_id))
        if event is None:
            logger.warning("llm_explain_missing_event", extra={"zone_event_id": zone_event_id})
            return None
        if event.explanation_uz:
            return event.explanation_uz
        if not get_settings().openai_api_key and client is None:
            logger.info("llm_explain_skipped_no_api_key", extra={"zone_event_id": zone_event_id})
            return None
        try:
            text = llm.explain(_explanation_context(s, event), client=client)
        except llm.ExplanationUnavailable as exc:
            logger.warning("llm_explain_unavailable", extra={"reason": str(exc)})
            return None
        # OpenAI API errors propagate so RQ retries them (see jobs.enqueue Retry).
        event.explanation_uz = text
        s.commit()
        return text


# --------------------------------------------------------------------------- push + reminders


def push_doctor(alert_id: str, session: Session | None = None) -> bool:
    with _session(session) as s:
        alert = s.get(Alert, uuid.UUID(alert_id))
        if alert is None:
            return False
        pregnancy = s.get_one(Pregnancy, alert.pregnancy_id)
        name = s.get_one(Patient, pregnancy.patient_id).full_name or "Bemor"
        title = {
            AlertKind.SCORING_FAILED: "Hisoblash xatosi",
            AlertKind.REPORT_NOTE: "Yangi bemor izohi",
        }.get(alert.kind, "Shoshilinch holat")
        return push.send(UserType.DOCTOR, alert.doctor_id, title, f"{name}: yangi ogohlantirish")


def red_alert_reminder(alert_id: str, session: Session | None = None) -> bool:
    """Design E7: remind the doctor if a Red alert is still unopened after 30 minutes."""
    with _session(session) as s:
        alert = s.get(Alert, uuid.UUID(alert_id))
        if alert is None or alert.status is not AlertStatus.NEW or alert.seen_at is not None:
            return False
        alert.reminder_sent_at = clock.now()
        s.commit()
        pregnancy = s.get_one(Pregnancy, alert.pregnancy_id)
        name = s.get_one(Patient, pregnancy.patient_id).full_name or "Bemor"
        push.send(UserType.DOCTOR, alert.doctor_id, "Eslatma: ochilmagan ogohlantirish", f"{name}")
        logger.info("red_alert_reminder_sent", extra={"alert_id": alert_id})
        return True


def push_mother_advice(zone_event_id: str, session: Session | None = None) -> bool:
    """After a Yellow/Red checkup: advice in her Xabarlar inbox (+ push when configured)."""
    with _session(session) as s:
        event = s.get(ZoneEvent, uuid.UUID(zone_event_id))
        if event is None:
            return False
        patient_id = s.get_one(Pregnancy, event.pregnancy_id).patient_id
        exists = s.scalar(
            select(Notification.id).where(
                Notification.patient_id == patient_id, Notification.ref_id == event.id
            )
        )
        if exists is None:  # idempotent under retries
            s.add(
                Notification(
                    patient_id=patient_id,
                    kind=NotificationKind.ADVICE,
                    title_uz=patient_messages.CHECKUP_ADVICE_TITLE,
                    body_uz=patient_messages.CHECKUP_ADVICE,
                    ref_id=event.id,
                )
            )
            s.commit()
        push.send(
            UserType.PATIENT,
            patient_id,
            patient_messages.CHECKUP_ADVICE_TITLE,
            patient_messages.CHECKUP_ADVICE,
        )
        return True


def push_mother_notification(notification_id: str, session: Session | None = None) -> bool:
    """Push an inbox message (doctor's action, appointment proposal) to her phone."""
    with _session(session) as s:
        note = s.get(Notification, uuid.UUID(notification_id))
        if note is None:
            return False
        return push.send(UserType.PATIENT, note.patient_id, note.title_uz, note.body_uz)


# --------------------------------------------------------------------------- OCR


def ocr_document(document_id: str, session: Session | None = None, reader=None) -> str | None:
    """Design §13 sequence C. Printed → extract known values; handwritten → store only.

    Extracted values are reference data for the doctor and never move a zone.
    """
    reader = reader or ocr.read_image
    with _session(session) as s:
        document = s.get(Document, uuid.UUID(document_id))
        if document is None or document.ocr_status is not OcrStatus.PENDING:
            return document.ocr_status.value if document else None
        if document.doc_type is DocumentType.BOOKLET:
            # Booklet pages are handwritten by the doctor: stored as an image, never read.
            document.is_handwritten, document.ocr_status = True, OcrStatus.SKIPPED_HANDWRITTEN
            s.commit()
            return document.ocr_status.value
        document.ocr_status = OcrStatus.PROCESSING
        s.commit()
        try:
            words, text = reader(storage.get(document.file_url))
        except Exception:
            logger.exception("ocr_failed", extra={"document_id": document_id})
            document.ocr_status = OcrStatus.FAILED
            s.commit()
            return document.ocr_status.value
        if ocr.looks_printed(words):
            document.is_handwritten = False
            document.extracted_values = ocr.parse_values(text)
            document.ocr_status = OcrStatus.DONE
        else:
            document.is_handwritten = True
            document.ocr_status = OcrStatus.SKIPPED_HANDWRITTEN
        s.commit()
        logger.info(
            "ocr_finished", extra={"document_id": document_id, "status": document.ocr_status.value}
        )
        return document.ocr_status.value
