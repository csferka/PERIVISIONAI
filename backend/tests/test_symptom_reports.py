from datetime import timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.engine import Zone
from app.models import (
    Alert,
    Checkup,
    Clinic,
    Doctor,
    Notification,
    Pregnancy,
    ReportSymptom,
    SymptomReport,
    ZoneEvent,
)
from app.models.enums import AlertKind, AlertStatus, NotificationKind
from app.services import jobs
from app.services import symptom_report as report_service
from tests.factories import (
    bearer,
    load_symptom_catalogue,
    make_doctor,
    make_patient,
    make_pregnancy,
)

URL = "/api/v1/symptom-reports"


@pytest.fixture
def catalogue(session: Session):
    return load_symptom_catalogue(session)


@pytest.fixture
def enqueued(monkeypatch) -> list[tuple[str, dict]]:
    calls: list[tuple[str, dict]] = []
    monkeypatch.setattr(jobs, "enqueue", lambda job, **ids: calls.append((job, ids)))
    return calls


def _mother(session: Session, *, week: int = 29, zone: Zone = Zone.GREEN):
    patient = make_patient(session, make_doctor(session))
    return patient, make_pregnancy(session, patient, week=week, zone=zone)


def _submit(client: TestClient, patient, catalogue, *codes: str):
    ids = [str(catalogue[c].id) for c in codes]
    return client.post(URL, headers=bearer(patient), json={"symptom_ids": ids})


def _events(session: Session, pregnancy: Pregnancy) -> list[ZoneEvent]:
    return list(
        session.scalars(
            select(ZoneEvent)
            .where(ZoneEvent.pregnancy_id == pregnancy.id)
            .order_by(ZoneEvent.created_at, ZoneEvent.id)
        )
    )


def _alerts(session: Session, pregnancy: Pregnancy) -> list[Alert]:
    return list(session.scalars(select(Alert).where(Alert.pregnancy_id == pregnancy.id)))


def _walk(value):
    """Every key and string value in a JSON payload."""
    if isinstance(value, dict):
        for k, v in value.items():
            yield k
            yield from _walk(v)
    elif isinstance(value, list):
        for v in value:
            yield from _walk(v)
    elif isinstance(value, str):
        yield value


# --------------------------------------------------------------------------- the demo moment


def test_zulfiya_bleeding_goes_red_and_alerts_the_doctor(
    client: TestClient, session: Session, catalogue, enqueued
) -> None:
    """Design §14 demo steps 2–4."""
    patient, pregnancy = _mother(session, week=29)

    res = _submit(client, patient, catalogue, "qon_ketishi")

    assert res.status_code == 201
    data = res.json()["data"]
    # Her screen stays neutral even for bleeding (team decision): no urgency, no danger wording.
    assert set(data) == {"report_id", "title_uz", "message_uz", "instructions_uz"}
    assert data["title_uz"] == "Shikoyatingiz yuborildi"

    session.refresh(pregnancy)
    assert pregnancy.current_zone is Zone.RED
    event = _events(session, pregnancy)[-1]
    assert (event.from_zone, event.to_zone, event.score) == (Zone.GREEN, Zone.RED, None)
    assert [r["code"] for r in event.triggered_rules] == ["red_flag_qon_ketishi"]
    report = session.get_one(SymptomReport, data["report_id"])
    assert (report.resulting_zone, report.computed_score) == (Zone.RED, None)
    [alert] = _alerts(session, pregnancy)
    assert (alert.kind, alert.status, alert.zone_event_id) == (
        AlertKind.ZONE_RED,
        AlertStatus.NEW,
        event.id,
    )
    assert alert.doctor_id == patient.doctor_id
    assert [job for job, _ in enqueued] == ["llm_explain", "push_doctor", "red_alert_reminder"]


@pytest.mark.parametrize(
    "codes", [("qon_ketishi",), ("oyoq_shishi", "bosh_ogrigi"), ("charchash",)]
)
def test_mother_never_sees_zone_or_score(
    client: TestClient, session: Session, catalogue, enqueued, codes
) -> None:
    patient, _ = _mother(session)
    body = _submit(client, patient, catalogue, *codes).json()

    words = " ".join(str(x).lower() for x in _walk(body))
    for forbidden in ("zone", "score", "rule", "green", "yellow", "red", "qizil", "sariq"):
        assert forbidden not in words, forbidden


# --------------------------------------------------------------------------- zones and alerts


def test_mild_report_is_logged_green_without_alert(
    client: TestClient, session: Session, catalogue, enqueued
) -> None:
    patient, pregnancy = _mother(session)
    data = _submit(client, patient, catalogue, "charchash").json()["data"]

    assert data["title_uz"] == "Shikoyatingiz yuborildi"
    assert _events(session, pregnancy)[-1].to_zone is Zone.GREEN
    assert _alerts(session, pregnancy) == []
    assert enqueued == []  # green: logged, nothing loud (flow B)


def test_rising_to_yellow_alerts_and_advises(
    client: TestClient, session: Session, catalogue, enqueued
) -> None:
    patient, pregnancy = _mother(session)
    data = _submit(client, patient, catalogue, "oyoq_shishi", "bosh_ogrigi").json()["data"]

    assert data["title_uz"] == "Shikoyatingiz yuborildi"
    event = _events(session, pregnancy)[-1]
    assert (event.to_zone, event.score) == (Zone.YELLOW, Decimal("5.50"))  # 5 x 1.1 first preg.
    assert [a.kind for a in _alerts(session, pregnancy)] == [AlertKind.ZONE_YELLOW]
    advice = session.scalars(select(Notification).where(Notification.patient_id == patient.id))
    assert [n.kind for n in advice] == [NotificationKind.ADVICE]
    assert [job for job, _ in enqueued] == ["llm_explain"]  # no push/reminder for yellow


def test_yellow_patient_reporting_again_gets_no_duplicate_alert(
    client: TestClient, session: Session, catalogue, enqueued
) -> None:
    patient, pregnancy = _mother(session, zone=Zone.YELLOW)
    _submit(client, patient, catalogue, "oyoq_shishi", "bosh_ogrigi")

    assert _alerts(session, pregnancy) == []


def test_red_patient_is_not_lowered_by_a_mild_report(
    client: TestClient, session: Session, catalogue, enqueued
) -> None:
    patient, pregnancy = _mother(session, zone=Zone.RED)
    data = _submit(client, patient, catalogue, "charchash").json()["data"]

    session.refresh(pregnancy)
    assert pregnancy.current_zone is Zone.RED
    event = _events(session, pregnancy)[-1]
    assert event.to_zone is Zone.RED
    assert "previous_zone_held" in [r["code"] for r in event.triggered_rules]
    assert _alerts(session, pregnancy) == []  # nothing new to tell the doctor
    # Her screen must not reveal that she is Red.
    assert data["title_uz"] == "Shikoyatingiz yuborildi"


def test_new_red_flag_in_a_red_patient_raises_a_fresh_alert(
    client: TestClient, session: Session, catalogue, enqueued
) -> None:
    patient, pregnancy = _mother(session, zone=Zone.RED)
    _submit(client, patient, catalogue, "suv_ketishi")

    assert [a.kind for a in _alerts(session, pregnancy)] == [AlertKind.ZONE_RED]


def test_latest_checkup_counts_in_the_report(
    client: TestClient, session: Session, catalogue, enqueued
) -> None:
    patient, pregnancy = _mother(session)
    session.add(
        Checkup(
            pregnancy_id=pregnancy.id,
            doctor_id=patient.doctor_id,
            bp_systolic=134,
            performed_at=clock.now() - timedelta(days=2),
        )
    )
    session.flush()

    _submit(client, patient, catalogue, "charchash")

    rules = [r["code"] for r in _events(session, pregnancy)[-1].triggered_rules]
    assert _events(session, pregnancy)[-1].to_zone is Zone.YELLOW
    assert rules == ["symptom_score", "bp_systolic"]


def test_week_window_uses_current_gestational_age(
    client: TestClient, session: Session, catalogue, enqueued
) -> None:
    early, early_preg = _mother(session, week=22)
    late, late_preg = _mother(session, week=26)

    _submit(client, early, catalogue, "harakat_yoqligi")
    _submit(client, late, catalogue, "harakat_yoqligi")

    assert _events(session, early_preg)[-1].to_zone is Zone.GREEN  # movement not expected yet
    assert _events(session, late_preg)[-1].to_zone is Zone.RED


# --------------------------------------------------------------------------- engine failure


@pytest.mark.parametrize("codes", [("qon_ketishi",), ("charchash",)])
def test_engine_failure_keeps_zone_and_alerts_doctor(
    client: TestClient, session: Session, catalogue, enqueued, monkeypatch, codes
) -> None:
    def boom(*_args, **_kwargs):
        raise RuntimeError("engine exploded")

    monkeypatch.setattr(report_service, "evaluate_symptom_report", boom)
    patient, pregnancy = _mother(session, zone=Zone.YELLOW)
    events_before = len(_events(session, pregnancy))

    res = _submit(client, patient, catalogue, *codes)

    assert res.status_code == 201
    assert res.json()["data"]["title_uz"] == "Shikoyatingiz yuborildi"
    session.refresh(pregnancy)
    assert pregnancy.current_zone is Zone.YELLOW  # never a silent Green
    assert len(_events(session, pregnancy)) == events_before
    [alert] = _alerts(session, pregnancy)
    assert alert.kind is AlertKind.SCORING_FAILED and alert.zone_event_id is None
    report = session.get_one(SymptomReport, res.json()["data"]["report_id"])
    assert report.resulting_zone is None
    assert len(
        session.scalars(select(ReportSymptom).filter_by(symptom_report_id=report.id)).all()
    ) == len(codes)
    assert ("push_doctor", {"alert_id": alert.id}) in enqueued


# --------------------------------------------------------------------------- validation


def test_request_validation(client: TestClient, session: Session, catalogue, enqueued) -> None:
    patient, _ = _mother(session)
    h = bearer(patient)
    one = str(catalogue["charchash"].id)

    assert client.post(URL, headers=h, json={"symptom_ids": []}).status_code == 422
    dup = client.post(URL, headers=h, json={"symptom_ids": [one, one]})
    assert dup.json()["error"]["code"] == "duplicate_symptoms"
    unknown = client.post(
        URL, headers=h, json={"symptom_ids": [one, "00000000-0000-0000-0000-000000000000"]}
    )
    assert unknown.json()["error"]["code"] == "unknown_symptom"


def test_needs_a_bound_doctor_and_an_active_pregnancy(
    client: TestClient, session: Session, catalogue, enqueued
) -> None:
    unbound = make_patient(session)
    no_pregnancy = make_patient(session, make_doctor(session))

    assert _submit(client, unbound, catalogue, "charchash").status_code == 409
    res = _submit(client, no_pregnancy, catalogue, "charchash")
    assert res.status_code == 404 and res.json()["error"]["code"] == "no_active_pregnancy"


def test_doctors_cannot_submit_reports(client: TestClient, session: Session, catalogue) -> None:
    assert _submit(client, make_doctor(session), catalogue, "charchash").status_code == 403


def test_symptom_list_puts_urgent_section_first(
    client: TestClient, session: Session, catalogue
) -> None:
    patient, _ = _mother(session)
    rows = client.get("/api/v1/symptoms", headers=bearer(patient)).json()["data"]

    assert len(rows) == 20
    assert [r["urgent_section"] for r in rows[:5]] == [True, True, True, True, False]
    assert "weight" not in rows[0]


def test_screen_is_identical_whatever_the_zone_even_for_danger_signs(
    client: TestClient, session: Session, catalogue, enqueued
) -> None:
    """The result screen must not leak the zone: Green, Yellow, score-Red, BP-Red and
    held-Red — and even a danger sign she tapped — all get byte-identical text."""

    def screen(zone: Zone, *codes: str, bp: int | None = None) -> dict:
        patient, pregnancy = _mother(session, zone=zone)
        if bp is not None:
            session.add(
                Checkup(
                    pregnancy_id=pregnancy.id,
                    doctor_id=patient.doctor_id,
                    bp_systolic=bp,
                    bp_diastolic=80,
                    performed_at=clock.now() - timedelta(days=1),
                )
            )
            session.flush()
        data = _submit(client, patient, catalogue, *codes).json()["data"]
        data.pop("report_id")
        return data

    green = screen(Zone.GREEN, "charchash")
    yellow = screen(Zone.GREEN, "oyoq_shishi", "bosh_ogrigi")  # score 5.5 → Yellow
    score_red = screen(Zone.GREEN, "oyoq_shishi", "nafas_qisishi", "bosh_aylanishi")  # ≥ 8
    bp_red = screen(Zone.GREEN, "charchash", bp=150)  # latest checkup ≥ 140 → Red
    held_red = screen(Zone.RED, "charchash")

    danger = screen(Zone.GREEN, "suv_ketishi")  # instant Red flag
    assert green == yellow == score_red == bp_red == held_red == danger
    assert set(green) == {"title_uz", "message_uz", "instructions_uz"}


# --------------------------------------------------------------------------- emergency contacts


def test_emergency_contacts_are_always_available(client: TestClient, session: Session) -> None:
    """Independent of any report: clinic 24/7 line, her doctor, and 103."""
    patient, _ = _mother(session)
    clinic = session.get_one(Clinic, session.get_one(Doctor, patient.doctor_id).clinic_id)
    clinic.emergency_phone = "+998622240303"
    session.flush()

    data = client.get("/api/v1/patient/emergency-contacts", headers=bearer(patient)).json()["data"]

    assert data == {
        "clinic_name": clinic.name,
        "clinic_phone": "+998622240303",
        "doctor_name": "Test Shifokor",
        "doctor_phone": "+998901112233",
        "ambulance": "103",
    }


def test_emergency_contacts_need_a_bound_doctor_and_a_patient_token(
    client: TestClient, session: Session
) -> None:
    url = "/api/v1/patient/emergency-contacts"
    assert client.get(url, headers=bearer(make_patient(session))).status_code == 409
    assert client.get(url, headers=bearer(make_doctor(session))).status_code == 403
