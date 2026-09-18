"""Invariants the database itself enforces, independent of API code."""

import uuid
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.orm import Session

from app.models import Alert, Clinic, Doctor, Patient, Pregnancy
from app.models.enums import AlertKind, PregnancyStatus


@pytest.fixture
def pregnancy(session: Session) -> Pregnancy:
    clinic = Clinic(name="Test", region="Xorazm")
    session.add(clinic)
    session.flush()
    doctor = Doctor(
        clinic_id=clinic.id,
        full_name="D",
        email=f"{uuid.uuid4()}@t.uz",
        password_hash="x",
        phone="1",
    )
    session.add(doctor)
    session.flush()
    patient = Patient(doctor_id=doctor.id, email=f"{uuid.uuid4()}@t.uz", password_hash="x")
    session.add(patient)
    session.flush()
    p = Pregnancy(
        patient_id=patient.id,
        doctor_id=doctor.id,
        pregnancy_number=1,
        lmp_date=date(2026, 3, 1),
        due_date=date(2026, 12, 6),
    )
    session.add(p)
    session.flush()
    return p


def _second_pregnancy(p: Pregnancy, status: PregnancyStatus) -> Pregnancy:
    return Pregnancy(
        patient_id=p.patient_id,
        doctor_id=p.doctor_id,
        pregnancy_number=2,
        lmp_date=date(2026, 4, 1),
        due_date=date(2027, 1, 6),
        status=status,
    )


def test_only_one_active_pregnancy_per_patient(session: Session, pregnancy: Pregnancy) -> None:
    session.add(_second_pregnancy(pregnancy, PregnancyStatus.ACTIVE))
    with pytest.raises(IntegrityError, match="uq_pregnancy_one_active_per_patient"):
        session.flush()


def test_closed_pregnancies_do_not_block_a_new_one(session: Session, pregnancy: Pregnancy) -> None:
    pregnancy.status = PregnancyStatus.CLOSED
    pregnancy.closed_at = datetime.now(UTC)
    session.flush()
    session.add(_second_pregnancy(pregnancy, PregnancyStatus.ACTIVE))
    session.flush()


def test_new_pregnancy_defaults_to_green_and_active(session: Session, pregnancy: Pregnancy) -> None:
    session.refresh(pregnancy)
    assert pregnancy.current_zone == "green"
    assert pregnancy.status == "active"


def test_zone_alert_requires_a_zone_event(session: Session, pregnancy: Pregnancy) -> None:
    session.add(
        Alert(kind=AlertKind.ZONE_RED, pregnancy_id=pregnancy.id, doctor_id=pregnancy.doctor_id)
    )
    with pytest.raises(IntegrityError, match="ck_alert_zone_alert_has_event"):
        session.flush()


def test_scoring_failed_alert_needs_no_zone_event(session: Session, pregnancy: Pregnancy) -> None:
    session.add(
        Alert(
            kind=AlertKind.SCORING_FAILED, pregnancy_id=pregnancy.id, doctor_id=pregnancy.doctor_id
        )
    )
    session.flush()


def test_database_rejects_unknown_zone(session: Session, pregnancy: Pregnancy) -> None:
    with pytest.raises(IntegrityError, match="ck_pregnancy_zone"):
        session.execute(
            text("UPDATE pregnancy SET current_zone = 'purple' WHERE id = :id"),
            {"id": pregnancy.id},
        )


def test_orm_rejects_unknown_zone_before_sql(session: Session, pregnancy: Pregnancy) -> None:
    pregnancy.current_zone = "purple"  # type: ignore[assignment]
    with pytest.raises(StatementError):
        session.flush()
