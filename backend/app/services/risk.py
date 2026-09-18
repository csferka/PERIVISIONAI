"""Adapter between the database and the pure engine: rows in, engine dataclasses out."""

import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.engine import ClinicalValues, EngineResult, Profile, SymptomInput, Zone
from app.models import Checkup, HealthCondition, Patient, Pregnancy, Symptom, ZoneEvent
from app.models.enums import ZoneSource


def profile_for(session: Session, patient: Patient, pregnancy: Pregnancy) -> Profile:
    codes = session.scalars(
        select(HealthCondition.code).where(HealthCondition.patient_id == patient.id)
    ).all()
    return Profile(
        birth_date=patient.birth_date,
        pregnancy_number=pregnancy.pregnancy_number,
        condition_codes=frozenset(codes),
    )


def symptom_input(symptom: Symptom) -> SymptomInput:
    return SymptomInput(
        code=symptom.code,
        weight=symptom.weight,
        is_red_flag=symptom.is_red_flag,
        min_week=symptom.min_week,
        max_week=symptom.max_week,
    )


def clinical_values(checkup: Checkup) -> ClinicalValues:
    return ClinicalValues(
        performed_on=checkup.performed_at.astimezone(clock.now().tzinfo).date(),
        bp_systolic=checkup.bp_systolic,
        bp_diastolic=checkup.bp_diastolic,
        pulse=checkup.pulse,
        weight_kg=checkup.weight_kg,
        fetal_heart_rate=checkup.fetal_heart_rate,
        hemoglobin=checkup.hemoglobin,
        urine_protein=checkup.urine_protein.value if checkup.urine_protein else None,
        blood_glucose=checkup.blood_glucose,
    )


def latest_checkups(session: Session, pregnancy_id: uuid.UUID, limit: int = 2) -> list[Checkup]:
    """Newest first."""
    return list(
        session.scalars(
            select(Checkup)
            .where(Checkup.pregnancy_id == pregnancy_id)
            .order_by(Checkup.performed_at.desc())
            .limit(limit)
        )
    )


def gestational_week(pregnancy: Pregnancy, on: date) -> int:
    return clock.gestational_age(pregnancy.lmp_date, on)[0]


def held_previous_zone(result: EngineResult) -> bool:
    return any(r.code == "previous_zone_held" for r in result.rules)


def record_zone_event(
    session: Session,
    pregnancy: Pregnancy,
    *,
    source: ZoneSource,
    source_id: uuid.UUID | None,
    result: EngineResult | None = None,
) -> ZoneEvent:
    """Append the audit row and refresh the cached zone on the pregnancy.

    `result=None` records the pregnancy's initial Green baseline.
    """
    to_zone = result.zone if result else Zone.GREEN
    event = ZoneEvent(
        pregnancy_id=pregnancy.id,
        from_zone=None if source is ZoneSource.INITIAL else pregnancy.current_zone,
        to_zone=to_zone,
        source=source,
        source_id=source_id,
        triggered_rules=result.rules_json() if result else [],
        score=result.score if result else None,
        # Wall-clock time, not the DB's now() (= transaction start), so events written in
        # one transaction still order correctly in the history and chart.
        created_at=clock.now(),
    )
    session.add(event)
    session.flush()
    pregnancy.current_zone = to_zone
    pregnancy.zone_updated_at = event.created_at
    return event
