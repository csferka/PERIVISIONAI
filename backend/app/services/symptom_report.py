"""POST /symptom-reports — the demo's spine (design §5 flow B, §13 sequence A).

One transaction, with the pregnancy row locked so concurrent reports serialise and every
zone_event.from_zone is the true previous zone:

  report rows → engine → zone_event + cached zone → alert → commit → enqueue jobs

If the engine raises, the previous zone is kept, the report is saved without a zone and
the doctor gets a `scoring_failed` alert. Never a silent Green (design §7).
"""

import logging
import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import AppError, ConflictError
from app.engine import EngineResult, SymptomReportInput, Zone, evaluate_symptom_report
from app.models import (
    Alert,
    Notification,
    Patient,
    Pregnancy,
    ReportSymptom,
    Symptom,
    SymptomReport,
    ZoneEvent,
)
from app.models.enums import AlertKind, NotificationKind, ZoneSource
from app.schemas.patient import SymptomReportOut
from app.services import jobs, onboarding, patient_messages, risk

logger = logging.getLogger(__name__)


@dataclass
class _Outcome:
    report: SymptomReport
    zone: Zone | None  # None when scoring failed
    event: ZoneEvent | None = None
    alert: Alert | None = None


def submit(
    session: Session,
    patient: Patient,
    symptom_ids: list[uuid.UUID],
    patient_note: str | None = None,
) -> SymptomReportOut:
    if patient.doctor_id is None:
        raise ConflictError("Enter your doctor's invite code first.", code="doctor_not_bound")
    pregnancy = onboarding.active_pregnancy(session, patient, lock=True)
    symptoms = _load_symptoms(session, symptom_ids)

    report = SymptomReport(
        pregnancy_id=pregnancy.id,
        submitted_at=clock.now(),
        patient_note=patient_note.strip() or None if patient_note else None,
    )
    session.add(report)
    session.flush()
    session.add_all(ReportSymptom(symptom_report_id=report.id, symptom_id=s.id) for s in symptoms)

    try:
        result = evaluate_symptom_report(_engine_input(session, patient, pregnancy, symptoms))
    except Exception:
        logger.exception(
            "scoring_failed", extra={"pregnancy_id": str(pregnancy.id), "report_id": str(report.id)}
        )
        outcome = _record_failure(session, pregnancy, report, symptoms)
    else:
        outcome = _record_result(session, patient, pregnancy, report, result)

    session.commit()
    _enqueue_jobs(outcome)
    return _patient_response(outcome)


# --------------------------------------------------------------------------- steps


def _load_symptoms(session: Session, ids: list[uuid.UUID]) -> list[Symptom]:
    if len(set(ids)) != len(ids):
        raise AppError("Each symptom may be reported once.", code="duplicate_symptoms")
    symptoms = session.scalars(select(Symptom).where(Symptom.id.in_(ids))).all()
    if len(symptoms) != len(ids):
        raise AppError("Unknown symptom id.", code="unknown_symptom")
    if any(s.is_red_flag for s in symptoms):
        # Not offered on her screen any more, so this can only be a stale or crafted
        # request. Her emergency route is the contacts screen, not a report.
        raise AppError(
            "Bu belgi boʻyicha darhol shifokorga yoki 103 ga qoʻngʻiroq qiling.",
            code="emergency_symptom",
        )
    return sorted(symptoms, key=lambda s: s.sort_order)


def _engine_input(
    session: Session, patient: Patient, pregnancy: Pregnancy, symptoms: list[Symptom]
) -> SymptomReportInput:
    today = clock.today()
    checkups = risk.latest_checkups(session, pregnancy.id)
    return SymptomReportInput(
        on=today,
        gestational_week=risk.gestational_week(pregnancy, today),
        symptoms=tuple(risk.symptom_input(s) for s in symptoms),
        profile=risk.profile_for(session, patient, pregnancy),
        previous_zone=pregnancy.current_zone,
        latest_checkup=risk.clinical_values(checkups[0]) if checkups else None,
        checkup_before_latest=risk.clinical_values(checkups[1]) if len(checkups) > 1 else None,
    )


def _record_result(
    session: Session,
    patient: Patient,
    pregnancy: Pregnancy,
    report: SymptomReport,
    result: EngineResult,
) -> _Outcome:
    previous = pregnancy.current_zone
    report.computed_score = result.score
    report.resulting_zone = result.zone
    event = risk.record_zone_event(
        session, pregnancy, source=ZoneSource.SYMPTOM_REPORT, source_id=report.id, result=result
    )
    outcome = _Outcome(report, zone=result.zone, event=event)

    kind = _alert_kind(previous, result)
    if kind is None and report.patient_note:
        kind = AlertKind.REPORT_NOTE
    if kind is not None:
        outcome.alert = Alert(
            kind=kind,
            zone_event_id=event.id,
            pregnancy_id=pregnancy.id,
            doctor_id=pregnancy.doctor_id,
        )
        session.add(outcome.alert)
    if result.zone is Zone.YELLOW and not risk.held_previous_zone(result):
        # Flow B: Yellow → advice to her (rule-based text now; the LLM refines it later).
        session.add(
            Notification(
                patient_id=patient.id,
                kind=NotificationKind.ADVICE,
                title_uz=patient_messages.ADVICE_NOTIFICATION_TITLE,
                body_uz=patient_messages.ADVICE_BODY,
                ref_id=event.id,
            )
        )
    session.flush()
    return outcome


def _alert_kind(previous: Zone, result: EngineResult) -> AlertKind | None:
    """Alert on what THIS report says, not on a zone merely held from before.

    Red: her report itself points to Red (red flag, score, or latest measurements) — even if
    she was already Red, because new bleeding in a Red patient is news. Yellow: only when she
    rises into it from Green; a Yellow patient reporting again is already in his list.
    """
    if risk.held_previous_zone(result):
        return None
    if result.zone is Zone.RED:
        return AlertKind.ZONE_RED
    if result.zone is Zone.YELLOW and previous is Zone.GREEN:
        return AlertKind.ZONE_YELLOW
    return None


def _record_failure(
    session: Session, pregnancy: Pregnancy, report: SymptomReport, symptoms: list[Symptom]
) -> _Outcome:
    alert = Alert(
        kind=AlertKind.SCORING_FAILED, pregnancy_id=pregnancy.id, doctor_id=pregnancy.doctor_id
    )
    session.add(alert)
    session.flush()
    return _Outcome(report, zone=None, alert=alert)


def _enqueue_jobs(outcome: _Outcome) -> None:
    if outcome.event is not None and outcome.zone in (Zone.RED, Zone.YELLOW):
        jobs.enqueue("llm_explain", zone_event_id=outcome.event.id)
    if outcome.alert is not None and outcome.alert.kind in (
        AlertKind.ZONE_RED,
        AlertKind.SCORING_FAILED,
        AlertKind.REPORT_NOTE,
    ):
        jobs.enqueue("push_doctor", alert_id=outcome.alert.id)
        if outcome.alert.kind in (AlertKind.ZONE_RED, AlertKind.SCORING_FAILED):
            jobs.enqueue("red_alert_reminder", alert_id=outcome.alert.id)


def _patient_response(outcome: _Outcome) -> SymptomReportOut:
    """The same neutral text for every report (team decision 2026-09-19): her screen never
    signals danger. She can reach the clinic / 103 any time via emergency contacts."""
    message = patient_messages.RECEIVED
    return SymptomReportOut(
        report_id=outcome.report.id,
        title_uz=message.title_uz,
        message_uz=message.message_uz,
        instructions_uz=list(message.instructions_uz),
    )
