import uuid
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.engine import Zone
from app.models import Alert, Checkup, Doctor, Pregnancy, ZoneEvent
from app.models.enums import AlertKind, AlertStatus, ZoneSource
from app.seed import run as run_seed
from app.seed.demo import DEMO_DOCTOR_EMAIL
from app.services import checkup as checkup_service
from app.services import jobs
from tests.factories import (
    bearer,
    load_symptom_catalogue,
    make_doctor,
    make_patient,
    make_pregnancy,
)

API = "/api/v1"


@pytest.fixture(autouse=True)
def enqueued(monkeypatch) -> list[tuple[str, dict]]:
    calls: list[tuple[str, dict]] = []
    monkeypatch.setattr(jobs, "enqueue", lambda job, **ids: calls.append((job, ids)))
    return calls


@pytest.fixture
def catalogue(session: Session):
    return load_symptom_catalogue(session)


def _patient(session: Session, doctor, name: str, *, zone: Zone = Zone.GREEN, week: int = 29):
    patient = make_patient(session, doctor)
    patient.full_name = name
    make_pregnancy(session, patient, week=week, zone=zone)
    return patient


def _report(client: TestClient, patient, catalogue, *codes: str) -> None:
    ids = [str(catalogue[c].id) for c in codes]
    assert client.post(
        f"{API}/symptom-reports", headers=bearer(patient), json={"symptom_ids": ids}
    ).is_success


def _checkup(client: TestClient, doctor, patient, **values):
    return client.post(
        f"{API}/doctor/patients/{patient.id}/checkups", headers=bearer(doctor), json=values
    )


# --------------------------------------------------------------------------- ownership + roles


def test_another_doctors_patient_is_invisible(client: TestClient, session: Session) -> None:
    me, other = make_doctor(session), make_doctor(session)
    theirs = _patient(session, other, "Begona")
    h = bearer(me)

    for path in ("", "/timeline", "/zone-history"):
        res = client.get(f"{API}/doctor/patients/{theirs.id}{path}", headers=h)
        assert res.status_code == 404, path
        assert res.json()["error"]["code"] == "patient_not_found"
    assert _checkup(client, me, theirs, bp_systolic=150, bp_diastolic=95).status_code == 404
    listed = client.get(f"{API}/doctor/patients", headers=h).json()["data"]
    assert str(theirs.id) not in [row["id"] for row in listed]
    # ...and nothing was written through the refused checkup.
    assert (
        session.scalars(
            select(Checkup).join(Pregnancy).where(Pregnancy.patient_id == theirs.id)
        ).all()
        == []
    )


def test_another_doctors_alert_cannot_be_touched(
    client: TestClient, session: Session, catalogue
) -> None:
    me, other = make_doctor(session), make_doctor(session)
    _report(client, _patient(session, other, "Begona"), catalogue, "qon_ketishi")
    alert = session.scalars(select(Alert).where(Alert.doctor_id == other.id)).one()

    assert client.get(f"{API}/doctor/alerts", headers=bearer(me)).json()["data"] == []
    res = client.post(f"{API}/doctor/alerts/{alert.id}/handle", headers=bearer(me))
    assert res.status_code == 404
    session.refresh(alert)
    assert alert.status is AlertStatus.NEW


def test_patient_tokens_are_refused(client: TestClient, session: Session) -> None:
    patient = _patient(session, make_doctor(session), "Mother")
    for path in ("/alerts", "/patients", f"/patients/{patient.id}"):
        assert client.get(f"{API}/doctor{path}", headers=bearer(patient)).status_code == 403


# --------------------------------------------------------------------------- alert inbox


def test_inbox_shows_red_alert_with_chips_and_rules(
    client: TestClient, session: Session, catalogue
) -> None:
    doctor = make_doctor(session)
    zulfiya = _patient(session, doctor, "Zulfiya Rashidova", week=29)
    _report(client, zulfiya, catalogue, "qon_ketishi", "charchash")

    res = client.get(f"{API}/doctor/alerts", headers=bearer(doctor)).json()

    [alert] = res["data"]
    assert alert["kind"] == "zone_red" and alert["status"] == "new"
    assert alert["patient"] == {"id": str(zulfiya.id), "full_name": "Zulfiya Rashidova"}
    assert alert["week"] == 29
    assert alert["zone"] == alert["current_zone"] == "red"
    assert alert["symptoms"] == ["Qon ketishi", "Charchash"]
    assert [r["code"] for r in alert["rules"]] == ["red_flag_qon_ketishi"]
    assert res["meta"]["unhandled"] == 1


def test_inbox_is_newest_first_and_filters_by_status(
    client: TestClient, session: Session, catalogue
) -> None:
    doctor = make_doctor(session)
    first = _patient(session, doctor, "Birinchi")
    second = _patient(session, doctor, "Ikkinchi")
    _report(client, first, catalogue, "oyoq_shishi", "bosh_ogrigi")  # yellow
    _report(client, second, catalogue, "suv_ketishi")  # red
    h = bearer(doctor)

    inbox = client.get(f"{API}/doctor/alerts", headers=h).json()["data"]
    assert [a["patient"]["full_name"] for a in inbox] == ["Ikkinchi", "Birinchi"]

    handled_id = inbox[0]["id"]
    assert client.post(f"{API}/doctor/alerts/{handled_id}/handle", headers=h).is_success
    unhandled = client.get(f"{API}/doctor/alerts", headers=h).json()
    assert [a["patient"]["full_name"] for a in unhandled["data"]] == ["Birinchi"]
    assert unhandled["meta"]["unhandled"] == 1
    done = client.get(f"{API}/doctor/alerts", headers=h, params={"status": "handled"}).json()
    assert [a["id"] for a in done["data"]] == [handled_id]


def test_seen_then_handled_records_both_times(
    client: TestClient, session: Session, catalogue
) -> None:
    doctor = make_doctor(session)
    _report(client, _patient(session, doctor, "M"), catalogue, "qon_ketishi")
    alert_id = client.get(f"{API}/doctor/alerts", headers=bearer(doctor)).json()["data"][0]["id"]

    seen = client.post(f"{API}/doctor/alerts/{alert_id}/seen", headers=bearer(doctor)).json()
    assert seen["data"]["status"] == "seen" and seen["data"]["seen_at"]
    handled = client.post(f"{API}/doctor/alerts/{alert_id}/handle", headers=bearer(doctor)).json()
    assert handled["data"]["status"] == "handled"
    assert handled["data"]["seen_at"] == seen["data"]["seen_at"]  # first sight is kept
    # "seen" after "handled" must not reopen it
    again = client.post(f"{API}/doctor/alerts/{alert_id}/seen", headers=bearer(doctor)).json()
    assert again["data"]["status"] == "handled"


# --------------------------------------------------------------------------- patient list


def test_patient_list_sorted_red_yellow_green_then_recency(
    client: TestClient, session: Session
) -> None:
    doctor = make_doctor(session)
    _patient(session, doctor, "Green A")
    _patient(session, doctor, "Red", zone=Zone.RED)
    _patient(session, doctor, "Yellow", zone=Zone.YELLOW)
    _patient(session, doctor, "Green B")
    unbound = make_patient(session, doctor)  # redeemed a code but has no pregnancy yet
    unbound.full_name = "Onboarding"
    session.flush()

    res = client.get(f"{API}/doctor/patients", headers=bearer(doctor)).json()

    assert [r["full_name"] for r in res["data"]] == [
        "Red", "Yellow", "Green B", "Green A", "Onboarding",
    ]  # fmt: skip
    assert res["meta"]["counts"] == {"green": 2, "yellow": 1, "red": 1}
    assert res["data"][-1]["zone"] is None and res["data"][-1]["week"] is None


def test_patient_list_zone_filter(client: TestClient, session: Session) -> None:
    doctor = make_doctor(session)
    _patient(session, doctor, "Green")
    _patient(session, doctor, "Red", zone=Zone.RED)

    res = client.get(f"{API}/doctor/patients", headers=bearer(doctor), params={"zone": "red"})
    assert [r["full_name"] for r in res.json()["data"]] == ["Red"]


# --------------------------------------------------------------------------- patient page


def test_timeline_and_zone_history(client: TestClient, session: Session, catalogue) -> None:
    doctor = make_doctor(session)
    patient = _patient(session, doctor, "M", week=29)
    _report(client, patient, catalogue, "charchash")
    _report(client, patient, catalogue, "qon_ketishi")
    h = bearer(doctor)

    timeline = client.get(f"{API}/doctor/patients/{patient.id}/timeline", headers=h).json()
    assert [(e["symptoms"], e["zone"], e["red_flag"]) for e in timeline["data"]] == [
        (["Qon ketishi"], "red", True),
        (["Charchash"], "green", False),
    ]
    assert timeline["meta"]["total"] == 2

    history = client.get(f"{API}/doctor/patients/{patient.id}/zone-history", headers=h).json()
    points = history["data"]
    assert [(p["source"], p["zone"]) for p in points] == [
        ("initial", "green"),
        ("symptom_report", "green"),
        ("symptom_report", "red"),
    ]
    assert 29 <= points[-1]["week"] < 30
    assert points[-1]["rules"] == ["red_flag_qon_ketishi"]


def test_patient_detail(client: TestClient, session: Session) -> None:
    doctor = make_doctor(session)
    patient = _patient(session, doctor, "Nilufar", zone=Zone.YELLOW, week=31)
    patient.birth_date = clock.today().replace(year=clock.today().year - 37)
    session.flush()
    _checkup(client, doctor, patient, bp_systolic=134, bp_diastolic=84, weight_kg="68.4")

    data = client.get(f"{API}/doctor/patients/{patient.id}", headers=bearer(doctor)).json()["data"]

    assert data["age"] == 37
    assert data["pregnancy"]["week"] == 31 and data["pregnancy"]["zone"] == "yellow"
    assert data["latest_checkup"]["bp_systolic"] == 134
    assert data["latest_checkup"]["weight_kg"] == 68.4
    assert data["clinic_name"] == "Test Klinika"


# --------------------------------------------------------------------------- checkups


def test_demo_step_6_nilufar_142_over_94_turns_red(client: TestClient, session: Session) -> None:
    doctor = make_doctor(session)
    nilufar = _patient(session, doctor, "Nilufar", zone=Zone.YELLOW, week=31)

    res = _checkup(client, doctor, nilufar, bp_systolic=142, bp_diastolic=94)

    assert res.status_code == 201
    data = res.json()["data"]
    assert (data["previous_zone"], data["zone"], data["changed"]) == ("yellow", "red", True)
    assert [r["code"] for r in data["rules"]] == ["bp_systolic", "bp_diastolic"]
    assert data["rules"][0]["threshold"] == "≥ 140"
    event = session.get_one(ZoneEvent, data["zone_event_id"])
    assert (event.source, event.from_zone, event.to_zone) == (
        ZoneSource.CHECKUP,
        Zone.YELLOW,
        Zone.RED,
    )
    rows = client.get(f"{API}/doctor/patients", headers=bearer(doctor)).json()["data"]
    assert rows[0]["full_name"] == "Nilufar" and rows[0]["zone"] == "red"


def test_normal_checkup_moves_a_patient_out_of_red(
    client: TestClient, session: Session, enqueued
) -> None:
    doctor = make_doctor(session)
    patient = _patient(session, doctor, "M", zone=Zone.RED)

    data = _checkup(
        client, doctor, patient, bp_systolic=118, bp_diastolic=76, hemoglobin=120
    ).json()["data"]

    assert (data["previous_zone"], data["zone"]) == ("red", "green")
    assert session.scalars(select(Alert).where(Alert.doctor_id == doctor.id)).all() == []
    assert enqueued == []  # green: nothing to explain or push


def test_weight_gain_is_measured_against_the_previous_checkup(
    client: TestClient, session: Session
) -> None:
    doctor = make_doctor(session)
    patient = _patient(session, doctor, "M")
    week_ago = (clock.now() - timedelta(days=7)).isoformat()
    _checkup(client, doctor, patient, weight_kg="60.0", performed_at=week_ago)

    data = _checkup(client, doctor, patient, weight_kg="63.5").json()["data"]

    assert data["zone"] == "red"
    assert data["rules"][0]["code"] == "weight_gain_per_week"


@pytest.mark.parametrize(
    ("body", "fragment"),
    [
        ({}, "Kamida bitta"),
        ({"notes": "only notes"}, "Kamida bitta"),
        ({"bp_systolic": 140}, "birga kiriting"),
        ({"bp_systolic": 80, "bp_diastolic": 90}, "diastolikdan yuqori"),
        ({"bp_systolic": 1400, "bp_diastolic": 90}, "less than or equal"),
        ({"urine_protein": "lots"}, "Input should be"),
    ],
)
def test_checkup_validation(
    client: TestClient, session: Session, body: dict, fragment: str
) -> None:
    doctor = make_doctor(session)
    res = _checkup(client, doctor, _patient(session, doctor, "M"), **body)

    assert res.status_code == 422
    assert fragment in str(res.json()["error"]["details"])


def test_checkup_in_the_future_is_rejected(client: TestClient, session: Session) -> None:
    doctor = make_doctor(session)
    future = (clock.now() + timedelta(hours=2)).isoformat()
    res = _checkup(
        client, doctor, _patient(session, doctor, "M"), hemoglobin=120, performed_at=future
    )
    assert res.status_code == 400


def test_checkup_engine_failure_keeps_zone(
    client: TestClient, session: Session, monkeypatch
) -> None:
    def boom(*_a, **_k):
        raise RuntimeError("engine exploded")

    monkeypatch.setattr(checkup_service, "evaluate_checkup", boom)
    doctor = make_doctor(session)
    patient = _patient(session, doctor, "M", zone=Zone.RED)

    data = _checkup(client, doctor, patient, bp_systolic=110, bp_diastolic=70).json()["data"]

    assert data["scoring_failed"] is True and data["zone"] == "red"
    pregnancy = session.scalars(select(Pregnancy).where(Pregnancy.patient_id == patient.id)).one()
    assert pregnancy.current_zone is Zone.RED  # a normal-looking checkup did NOT clear her
    alert = session.scalars(select(Alert).where(Alert.pregnancy_id == pregnancy.id)).one()
    assert alert.kind is AlertKind.SCORING_FAILED


# --------------------------------------------------------------------------- seeded demo state


def test_seeded_demo_dashboard(client: TestClient, session: Session) -> None:
    """What the projector shows at demo step 1: calm list, Nilufar first (Yellow)."""
    run_seed(session)
    h = bearer(session.scalars(select(Doctor).where(Doctor.email == DEMO_DOCTOR_EMAIL)).one())

    rows = client.get(f"{API}/doctor/patients", headers=h).json()["data"]
    assert [(r["full_name"], r["zone"], r["week"]) for r in rows] == [
        ("Nilufar Yusupova", "yellow", 31),
        ("Zulfiya Rashidova", "green", 29),
        ("Madina Karimova", "green", 24),
    ]
    assert (
        client.get(f"{API}/doctor/alerts", headers=h).json()["meta"]["unhandled"] == 0
    )  # demo starts calm

    nilufar = rows[0]["id"]
    history = client.get(f"{API}/doctor/patients/{nilufar}/zone-history", headers=h).json()["data"]
    assert [p["zone"] for p in history][-1] == "yellow" and len(history) == 6
    assert rows[0]["next_appointment_at"] is not None


def test_unknown_ids_are_404(client: TestClient, session: Session) -> None:
    doctor = make_doctor(session)
    h = bearer(doctor)
    assert client.get(f"{API}/doctor/patients/{uuid.uuid4()}", headers=h).status_code == 404
    assert client.post(f"{API}/doctor/alerts/{uuid.uuid4()}/seen", headers=h).status_code == 404


# --------------------------------------------------------------------------- projection


def test_seeded_nilufar_projection_headline(client: TestClient, session: Session) -> None:
    """The money slide, through the API: Red projected at week 34."""
    run_seed(session)
    h = bearer(session.scalars(select(Doctor).where(Doctor.email == DEMO_DOCTOR_EMAIL)).one())
    rows = client.get(f"{API}/doctor/patients", headers=h).json()["data"]
    nilufar = next(r for r in rows if r["full_name"] == "Nilufar Yusupova")

    data = client.get(f"{API}/doctor/patients/{nilufar['id']}/projection", headers=h).json()["data"]

    assert data["headline_metric"] == "bp_systolic"
    assert data["headline"]["zone"] == "red" and data["headline"]["week"] == pytest.approx(
        34, abs=0.2
    )
    systolic = next(s for s in data["series"] if s["metric"] == "bp_systolic")
    assert [(round(p["week"]), p["value"]) for p in systolic["measured"]] == [
        (23, 118.0), (27, 126.0), (31, 134.0),
    ]  # fmt: skip
    assert systolic["projection"][-1]["high"] > systolic["projection"][-1]["value"]
    # The projection is informational: the stored zone is untouched.
    detail = client.get(f"{API}/doctor/patients/{nilufar['id']}", headers=h).json()["data"]
    assert detail["pregnancy"]["zone"] == "yellow"


def test_projection_is_owner_only(client: TestClient, session: Session) -> None:
    other = _patient(session, make_doctor(session), "Begona")
    res = client.get(
        f"{API}/doctor/patients/{other.id}/projection", headers=bearer(make_doctor(session))
    )
    assert res.status_code == 404


def test_projection_without_checkups_says_why(client: TestClient, session: Session) -> None:
    doctor = make_doctor(session)
    patient = _patient(session, doctor, "Yangi")
    data = client.get(
        f"{API}/doctor/patients/{patient.id}/projection", headers=bearer(doctor)
    ).json()["data"]

    assert data["headline"] is None
    assert {s["reason"] for s in data["series"]} == {"not_enough_measurements"}
