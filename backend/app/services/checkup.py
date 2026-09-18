"""POST /doctor/patients/{id}/checkups (design §5 flow C, §13 sequence B).

A checkup is the most trusted input: its evaluation can move a patient DOWN, including out
of Red. It raises no alert (the doctor is the one entering it); Yellow/Red results queue
advice for the mother and an LLM explanation.
"""

import logging
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import AppError
from app.engine import CheckupInput, Zone, evaluate_checkup
from app.models import Alert, Checkup, Doctor
from app.models.enums import AlertKind, ZoneSource
from app.schemas.doctor import CheckupIn, CheckupResult
from app.services import doctor_views, jobs, risk

logger = logging.getLogger(__name__)


def record(
    session: Session, doctor: Doctor, patient_id: uuid.UUID, data: CheckupIn
) -> CheckupResult:
    pregnancy = doctor_views.owned_active_pregnancy(session, doctor, patient_id, lock=True)
    performed_at = data.performed_at or clock.now()
    if performed_at > clock.now():
        raise AppError("Checkup time cannot be in the future.", code="invalid_performed_at")
    if performed_at.astimezone(clock.now().tzinfo).date() < pregnancy.lmp_date:
        raise AppError("Checkup time is before the pregnancy began.", code="invalid_performed_at")

    previous = session.scalars(
        select(Checkup)
        .where(Checkup.pregnancy_id == pregnancy.id, Checkup.performed_at <= performed_at)
        .order_by(Checkup.performed_at.desc())
        .limit(1)
    ).first()
    checkup = Checkup(
        pregnancy_id=pregnancy.id,
        doctor_id=doctor.id,
        performed_at=performed_at,
        **data.model_dump(exclude={"performed_at"}),
    )
    session.add(checkup)
    session.flush()

    previous_zone = pregnancy.current_zone
    try:
        result = evaluate_checkup(
            CheckupInput(
                checkup=risk.clinical_values(checkup),
                previous_checkup=risk.clinical_values(previous) if previous else None,
            )
        )
    except Exception:
        logger.exception("scoring_failed", extra={"checkup_id": str(checkup.id)})
        alert = Alert(kind=AlertKind.SCORING_FAILED, pregnancy_id=pregnancy.id, doctor_id=doctor.id)
        session.add(alert)
        session.commit()
        jobs.enqueue("push_doctor", alert_id=alert.id)
        return CheckupResult(
            checkup_id=checkup.id,
            previous_zone=previous_zone,
            zone=previous_zone,
            changed=False,
            scoring_failed=True,
            zone_event_id=None,
            rules=[],
        )

    event = risk.record_zone_event(
        session, pregnancy, source=ZoneSource.CHECKUP, source_id=checkup.id, result=result
    )
    session.commit()
    if result.zone in (Zone.YELLOW, Zone.RED):
        jobs.enqueue("llm_explain", zone_event_id=event.id)
        jobs.enqueue("push_mother_advice", zone_event_id=event.id)
    return CheckupResult(
        checkup_id=checkup.id,
        previous_zone=previous_zone,
        zone=result.zone,
        changed=result.zone is not previous_zone,
        scoring_failed=False,
        zone_event_id=event.id,
        rules=result.rules_json(),
    )
