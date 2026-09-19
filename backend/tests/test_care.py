"""Doctor actions, appointment flow D, and the mother's inbox."""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.engine import Zone
from app.models import Alert, Appointment, DoctorAction
from app.models.enums import AlertKind, AlertStatus, AppointmentStatus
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


def _pair(session: Session, zone: Zone = Zone.GREEN):
    doctor = make_doctor(session)
    patient = make_patient(session, doctor)
    make_pregnancy(session, patient, week=30, zone=zone)
    return doctor, patient


def _inbox(client: TestClient, patient) -> dict:
    return client.get(f"{API}/notifications", headers=bearer(patient)).json()


def _propose(client: TestClient, doctor, patient, days: int = 3):
    when = (clock.now() + timedelta(days=days)).replace(hour=10, minute=0, second=0, microsecond=0)
    return client.post(
        f"{API}/doctor/patients/{patient.id}/appointments",
        headers=bearer(doctor),
        json={"scheduled_for": when.isoformat()},
    )


# --------------------------------------------------------------------------- actions


def test_action_reaches_mother_inbox_with_default_text(
    client: TestClient, session: Session, enqueued
) -> None:
    doctor, patient = _pair(session)

    res = client.post(
        f"{API}/doctor/patients/{patient.id}/actions",
        headers=bearer(doctor),
        json={"action_type": "come_in"},
    )

    assert res.status_code == 201
    assert res.json()["data"]["message_uz"].startswith("Iltimos, bugun klinikaga keling")
    inbox = _inbox(client, patient)
    assert inbox["meta"]["unread"] == 1
    assert inbox["data"][0]["kind"] == "doctor_action"
    assert inbox["data"][0]["title_uz"] == "Klinikaga keling"
    assert [job for job, _ in enqueued] == ["push_mother_notification"]


def test_action_from_patient_page_answers_the_open_alert(
    client: TestClient, session: Session
) -> None:
    doctor, patient = _pair(session)
    catalogue = load_symptom_catalogue(session)
    ids = [str(catalogue["qon_ketishi"].id)]
    client.post(f"{API}/symptom-reports", headers=bearer(patient), json={"symptom_ids": ids})
    alert = session.scalars(select(Alert).where(Alert.doctor_id == doctor.id)).one()

    body = {"action_type": "come_in", "message_uz": "Hoziroq keling, men kutyapman."}
    data = client.post(
        f"{API}/doctor/patients/{patient.id}/actions", headers=bearer(doctor), json=body
    ).json()["data"]

    session.refresh(alert)
    assert data["alert_id"] == str(alert.id)
    assert alert.status is AlertStatus.SEEN  # seen, not handled: that stays his click
    assert _inbox(client, patient)["data"][0]["body_uz"] == "Hoziroq keling, men kutyapman."


def test_action_on_alert_endpoint(client: TestClient, session: Session) -> None:
    doctor, patient = _pair(session)
    catalogue = load_symptom_catalogue(session)
    client.post(
        f"{API}/symptom-reports",
        headers=bearer(patient),
        json={"symptom_ids": [str(catalogue["suv_ketishi"].id)]},
    )
    alert = session.scalars(select(Alert).where(Alert.doctor_id == doctor.id)).one()

    res = client.post(
        f"{API}/doctor/alerts/{alert.id}/actions",
        headers=bearer(doctor),
        json={"action_type": "repeat_test"},
    )
    assert res.status_code == 201
    action = session.scalars(select(DoctorAction).where(DoctorAction.alert_id == alert.id)).one()
    assert action.action_type.value == "repeat_test"


def test_actions_are_owner_only_and_doctor_only(client: TestClient, session: Session) -> None:
    doctor, patient = _pair(session)
    stranger = make_doctor(session)
    body = {"action_type": "rest"}

    res = client.post(
        f"{API}/doctor/patients/{patient.id}/actions", headers=bearer(stranger), json=body
    )
    assert res.status_code == 404
    res = client.post(
        f"{API}/doctor/patients/{patient.id}/actions", headers=bearer(patient), json=body
    )
    assert res.status_code == 403
    assert _inbox(client, patient)["data"] == []


# --------------------------------------------------------------------------- appointments (flow D)


def test_propose_then_confirm(client: TestClient, session: Session) -> None:
    doctor, patient = _pair(session)
    proposal = _propose(client, doctor, patient).json()["data"]

    card = _inbox(client, patient)["data"][0]
    assert card["kind"] == "appointment_proposal"
    assert card["appointment"]["id"] == proposal["id"]
    assert card["appointment"]["status"] == "proposed"
    assert "qabulga taklif qildi" in card["body_uz"] and "10:00" in card["body_uz"]

    res = client.post(f"{API}/appointments/{proposal['id']}/confirm", headers=bearer(patient))
    assert res.status_code == 200 and res.json()["data"]["status"] == "confirmed"
    after = _inbox(client, patient)
    assert after["meta"]["unread"] == 0  # answering marks the proposal read
    assert after["data"][0]["appointment"]["status"] == "confirmed"

    # The doctor's patient page shows it as confirmed.
    detail = client.get(f"{API}/doctor/patients/{patient.id}", headers=bearer(doctor)).json()
    assert detail["data"]["appointments"][0]["status"] == "confirmed"
    assert detail["data"]["next_appointment_at"] is not None


def test_decline_goes_back_to_the_doctors_inbox(
    client: TestClient, session: Session, enqueued
) -> None:
    doctor, patient = _pair(session)
    proposal = _propose(client, doctor, patient).json()["data"]

    client.post(f"{API}/appointments/{proposal['id']}/decline", headers=bearer(patient))

    alert = session.scalars(select(Alert).where(Alert.doctor_id == doctor.id)).one()
    assert alert.kind is AlertKind.APPOINTMENT_DECLINED
    assert str(alert.appointment_id) == proposal["id"]
    inbox = client.get(f"{API}/doctor/alerts", headers=bearer(doctor)).json()["data"]
    assert inbox[0]["kind"] == "appointment_declined"
    assert inbox[0]["appointment_at"] is not None
    assert ("push_doctor", {"alert_id": alert.id}) in enqueued


def test_an_answered_appointment_cannot_be_answered_again(
    client: TestClient, session: Session
) -> None:
    doctor, patient = _pair(session)
    proposal = _propose(client, doctor, patient).json()["data"]
    client.post(f"{API}/appointments/{proposal['id']}/confirm", headers=bearer(patient))

    res = client.post(f"{API}/appointments/{proposal['id']}/decline", headers=bearer(patient))
    assert res.status_code == 409
    appointment = session.get_one(Appointment, proposal["id"])
    session.refresh(appointment)
    assert appointment.status is AppointmentStatus.CONFIRMED


def test_mother_cannot_answer_someone_elses_appointment(
    client: TestClient, session: Session
) -> None:
    doctor, patient = _pair(session)
    other = make_patient(session, doctor)
    make_pregnancy(session, other, week=20)
    proposal = _propose(client, doctor, patient).json()["data"]

    res = client.post(f"{API}/appointments/{proposal['id']}/confirm", headers=bearer(other))
    assert res.status_code == 404
    assert client.get(f"{API}/appointments", headers=bearer(other)).json()["data"] == []


@pytest.mark.parametrize("when", ["past", "too_far", "naive"])
def test_appointment_time_is_validated(client: TestClient, session: Session, when: str) -> None:
    doctor, patient = _pair(session)
    now = clock.now()
    value = {
        "past": (now - timedelta(hours=1)).isoformat(),
        "too_far": (now + timedelta(days=200)).isoformat(),
        "naive": (now + timedelta(days=2)).replace(tzinfo=None).isoformat(),
    }[when]

    res = client.post(
        f"{API}/doctor/patients/{patient.id}/appointments",
        headers=bearer(doctor),
        json={"scheduled_for": value},
    )
    assert res.status_code == 400


# --------------------------------------------------------------------------- inbox


def test_mark_read_is_scoped_to_her_own_messages(client: TestClient, session: Session) -> None:
    doctor, patient = _pair(session)
    _, other = _pair(session)
    client.post(
        f"{API}/doctor/patients/{patient.id}/actions",
        headers=bearer(doctor),
        json={"action_type": "rest"},
    )
    note_id = _inbox(client, patient)["data"][0]["id"]

    assert (
        client.post(f"{API}/notifications/{note_id}/read", headers=bearer(other)).status_code == 404
    )
    assert (
        client.post(f"{API}/notifications/{note_id}/read", headers=bearer(patient)).status_code
        == 204
    )
    assert _inbox(client, patient)["meta"]["unread"] == 0


def test_inbox_never_mentions_a_zone(client: TestClient, session: Session) -> None:
    doctor, patient = _pair(session, zone=Zone.RED)
    client.post(
        f"{API}/doctor/patients/{patient.id}/actions",
        headers=bearer(doctor),
        json={"action_type": "come_in"},
    )
    _propose(client, doctor, patient)

    text = str(_inbox(client, patient)).lower()
    for word in ("zone", "qizil", "sariq", "yashil", "red", "yellow", "green"):
        assert word not in text, word
