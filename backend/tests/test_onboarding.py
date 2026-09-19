from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.engine import load_rules
from app.models import Pregnancy, ZoneEvent
from app.models.enums import ZoneSource
from app.services.health_catalog import CATALOG
from tests.factories import PASSWORD, bearer, make_doctor, make_patient, unique_email

API = "/api/v1"
PROFILE = {
    "full_name": "Zulfiya Rashidova",
    "phone": "+998 90 000 00 13",
    "birth_date": "2001-07-20",
    "region": "Xorazm viloyati",
    "district": "Xonqa tumani",
    "mahalla": "Bogʻishamol",
    "address": "22-uy",
}


def _pregnancy_body(weeks_ago: int = 20, **extra) -> dict:
    lmp = clock.today() - timedelta(weeks=weeks_ago)
    return {"lmp_date": lmp.isoformat(), "pregnancy_number": 1, **extra}


def _leaks_zone(payload) -> bool:
    text = str(payload).lower()
    return any(word in text for word in ("zone", "green", "yellow", "red", "score"))


def test_full_onboarding_flow_a(client: TestClient, session: Session) -> None:
    """Design §5 flow A, end to end through the API."""
    doctor = make_doctor(session)
    code = client.post(f"{API}/doctor/invite-codes", headers=bearer(doctor)).json()["data"]["code"]

    tokens = client.post(
        f"{API}/auth/patient/register", json={"email": unique_email(), "password": PASSWORD}
    ).json()["data"]
    h = {"Authorization": f"Bearer {tokens['access_token']}"}

    assert client.post(f"{API}/patient/redeem-code", headers=h, json={"code": code}).is_success
    assert client.post(f"{API}/patient/pregnancy", headers=h, json=_pregnancy_body(24)).is_success
    assert client.put(f"{API}/patient/profile", headers=h, json=PROFILE).is_success
    conditions = {"conditions": [{"kind": "chronic", "code": "chronic_hypertension"}]}
    assert client.post(f"{API}/patient/health-conditions", headers=h, json=conditions).is_success
    assert client.post(f"{API}/patient/consent", headers=h).is_success

    me = client.get(f"{API}/auth/me", headers=h).json()["data"]
    assert me["full_name"] == "Zulfiya Rashidova"
    assert me["onboarding"] == {
        "doctor_bound": True,
        "pregnancy_created": True,
        "consent_given": True,
    }

    home = client.get(f"{API}/patient/pregnancy", headers=h).json()
    assert home["data"]["week"] == 24 and home["data"]["day"] == 0
    assert home["data"]["doctor"]["phone"] == doctor.phone
    assert not _leaks_zone(home["data"])


def test_pregnancy_starts_with_an_auditable_green_baseline(
    client: TestClient, session: Session
) -> None:
    patient = make_patient(session, make_doctor(session))
    res = client.post(f"{API}/patient/pregnancy", headers=bearer(patient), json=_pregnancy_body())

    assert res.status_code == 201
    pregnancy = session.get_one(Pregnancy, res.json()["data"]["id"])
    assert pregnancy.current_zone == "green"
    assert pregnancy.due_date == pregnancy.lmp_date + timedelta(days=280)
    event = session.scalars(select(ZoneEvent).where(ZoneEvent.pregnancy_id == pregnancy.id)).one()
    assert (event.source, event.from_zone, event.to_zone) == (ZoneSource.INITIAL, None, "green")


def test_pregnancy_requires_a_bound_doctor(client: TestClient, session: Session) -> None:
    patient = make_patient(session)
    res = client.post(f"{API}/patient/pregnancy", headers=bearer(patient), json=_pregnancy_body())

    assert res.status_code == 409
    assert res.json()["error"]["code"] == "doctor_not_bound"


def test_only_one_active_pregnancy(client: TestClient, session: Session) -> None:
    patient = make_patient(session, make_doctor(session))
    url, h = f"{API}/patient/pregnancy", bearer(patient)
    assert client.post(url, headers=h, json=_pregnancy_body()).status_code == 201

    again = client.post(url, headers=h, json=_pregnancy_body(10))
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "pregnancy_exists"


def test_implausible_dates_are_rejected(client: TestClient, session: Session) -> None:
    patient = make_patient(session, make_doctor(session))
    url, h = f"{API}/patient/pregnancy", bearer(patient)

    future = client.post(url, headers=h, json=_pregnancy_body(-1))
    too_old = client.post(url, headers=h, json=_pregnancy_body(43))
    due_before = client.post(
        url,
        headers=h,
        json=_pregnancy_body(20, due_date=(clock.today() - timedelta(weeks=30)).isoformat()),
    )

    assert [r.json()["error"]["code"] for r in (future, too_old, due_before)] == [
        "invalid_lmp_date",
        "invalid_lmp_date",
        "invalid_due_date",
    ]


def test_health_conditions_are_validated_and_replaced(client: TestClient, session: Session) -> None:
    patient = make_patient(session)
    url, h = f"{API}/patient/health-conditions", bearer(patient)

    bad = client.post(url, headers=h, json={"conditions": [{"kind": "chronic", "code": "flu"}]})
    assert bad.status_code == 400 and bad.json()["error"]["code"] == "unknown_condition"

    first = {
        "conditions": [
            {"kind": "chronic", "code": "diabetes"},
            {"kind": "allergy", "code": "penicillin", "note": "toshma"},
        ]
    }
    assert len(client.post(url, headers=h, json=first).json()["data"]) == 2

    replaced = client.post(url, headers=h, json={"conditions": []}).json()["data"]
    assert replaced == []


def test_every_engine_multiplier_condition_is_selectable() -> None:
    offered = {code for options in CATALOG.values() for code in options}
    assert set(load_rules().multipliers.conditions) <= offered


def test_consent_keeps_the_first_timestamp(client: TestClient, session: Session) -> None:
    patient = make_patient(session)
    url, h = f"{API}/patient/consent", bearer(patient)

    first = client.post(url, headers=h).json()["data"]["consent_at"]
    second = client.post(url, headers=h).json()["data"]["consent_at"]
    assert first == second


def test_birth_date_must_be_in_the_past(client: TestClient, session: Session) -> None:
    patient = make_patient(session)
    body = {**PROFILE, "birth_date": (clock.today() + timedelta(days=1)).isoformat()}

    res = client.put(f"{API}/patient/profile", headers=bearer(patient), json=body)
    assert res.status_code == 400


def test_profile_requires_a_specific_address(client: TestClient, session: Session) -> None:
    patient = make_patient(session)
    body = {key: value for key, value in PROFILE.items() if key != "address"}

    res = client.put(f"{API}/patient/profile", headers=bearer(patient), json=body)

    assert res.status_code == 422


def test_doctor_cannot_use_patient_onboarding(client: TestClient, session: Session) -> None:
    doctor = make_doctor(session)
    res = client.post(f"{API}/patient/pregnancy", headers=bearer(doctor), json=_pregnancy_body())
    assert res.status_code == 403
