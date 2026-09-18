from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Base, Checkup, Patient, Pregnancy, Symptom, ZoneEvent
from app.models.enums import Zone, ZoneSource
from app.seed import run

TZ = ZoneInfo("Asia/Tashkent")
DEMO_DAY = date(2026, 9, 20)
DEMO_NOW = datetime(2026, 9, 20, 8, 0, tzinfo=TZ)


def _counts(session: Session) -> dict[str, int]:
    return {
        name: session.scalar(select(func.count()).select_from(table))
        for name, table in Base.metadata.tables.items()
    }


@pytest.fixture
def seeded(session: Session) -> Session:
    run(session, DEMO_DAY, DEMO_NOW)
    return session


def _pregnancy(session: Session, email: str) -> Pregnancy:
    return session.scalars(
        select(Pregnancy)
        .join(Patient, Patient.id == Pregnancy.patient_id)
        .where(Patient.email == email)
    ).one()


def test_seed_is_idempotent(seeded: Session) -> None:
    first = _counts(seeded)
    returned = run(seeded, DEMO_DAY, DEMO_NOW)

    assert _counts(seeded) == first
    for table, n in returned.items():
        assert first[table] == n, table


def test_reset_removes_rehearsal_rows(seeded: Session) -> None:
    baseline = _counts(seeded)
    zulfiya = _pregnancy(seeded, "zulfiya@demo.uz")
    seeded.add(
        ZoneEvent(
            pregnancy_id=zulfiya.id,
            from_zone=Zone.GREEN,
            to_zone=Zone.RED,
            source=ZoneSource.SYMPTOM_REPORT,
            triggered_rules=[],
        )
    )
    seeded.flush()

    run(seeded, DEMO_DAY, DEMO_NOW, wipe=True)

    assert _counts(seeded) == baseline


def test_catalogue_has_twenty_symptoms_four_red_flags(seeded: Session) -> None:
    symptoms = seeded.scalars(select(Symptom).order_by(Symptom.sort_order)).all()

    assert len(symptoms) == 20
    assert [s.code for s in symptoms if s.is_red_flag] == [
        "qon_ketishi",
        "tolgoq_tutishi",
        "suv_ketishi",
        "harakat_yoqligi",
    ]
    # Red flags come first so the Shoshilinch belgilar section is a simple prefix.
    assert all(s.is_red_flag for s in symptoms[:4])


@pytest.mark.parametrize(
    ("email", "week", "zone"),
    [
        ("madina@demo.uz", 24, Zone.GREEN),
        ("nilufar@demo.uz", 31, Zone.YELLOW),
        ("zulfiya@demo.uz", 29, Zone.GREEN),
    ],
)
def test_demo_patients_are_at_scripted_week_and_zone(
    seeded: Session, email: str, week: int, zone: Zone
) -> None:
    p = _pregnancy(seeded, email)

    assert (DEMO_DAY - p.lmp_date).days // 7 == week
    assert p.current_zone is zone


def test_zone_history_is_a_consistent_audit_chain(seeded: Session) -> None:
    for p in seeded.scalars(select(Pregnancy)):
        events = seeded.scalars(
            select(ZoneEvent).where(ZoneEvent.pregnancy_id == p.id).order_by(ZoneEvent.created_at)
        ).all()

        assert len(events) >= 5, "chart needs history"
        assert events[0].source is ZoneSource.INITIAL and events[0].from_zone is None
        for prev, cur in zip(events, events[1:], strict=False):
            assert cur.from_zone is prev.to_zone
            if cur.source is ZoneSource.SYMPTOM_REPORT:  # mother's input never lowers a zone
                assert cur.to_zone.rank >= prev.to_zone.rank
            if cur.to_zone is not Zone.GREEN:  # every elevated zone is explained
                assert cur.triggered_rules
        # current_zone is only a cache of the newest event.
        assert p.current_zone is events[-1].to_zone
        assert p.zone_updated_at == events[-1].created_at


def test_madina_yellow_blip_is_cleared_by_a_checkup(seeded: Session) -> None:
    p = _pregnancy(seeded, "madina@demo.uz")
    events = seeded.scalars(
        select(ZoneEvent).where(ZoneEvent.pregnancy_id == p.id).order_by(ZoneEvent.created_at)
    ).all()

    lowered = [e for e in events if e.from_zone and e.to_zone.rank < e.from_zone.rank]
    assert [(e.source, e.from_zone, e.to_zone) for e in lowered] == [
        (ZoneSource.CHECKUP, Zone.YELLOW, Zone.GREEN)
    ]


def test_nilufar_bp_trend_crosses_red_threshold_at_week_34(seeded: Session) -> None:
    p = _pregnancy(seeded, "nilufar@demo.uz")
    checkups = seeded.scalars(
        select(Checkup).where(Checkup.pregnancy_id == p.id).order_by(Checkup.performed_at)
    ).all()
    points = [((c.performed_at.date() - p.lmp_date).days / 7, c.bp_systolic) for c in checkups]

    assert points == [(23, 118), (27, 126), (31, 134)]
    (w0, s0), (w1, s1) = points[0], points[-1]
    slope = (s1 - s0) / (w1 - w0)
    crossing_week = w1 + (140 - s1) / slope
    assert crossing_week == pytest.approx(34)
