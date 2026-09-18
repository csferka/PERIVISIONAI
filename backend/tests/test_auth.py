import uuid
from datetime import UTC, datetime, timedelta

import jwt
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.enums import UserType
from tests.factories import PASSWORD, bearer, make_clinic, make_doctor, make_patient, unique_email

API = "/api/v1"


def _register_patient(client: TestClient, email: str, password: str = PASSWORD):
    return client.post(f"{API}/auth/patient/register", json={"email": email, "password": password})


def _doctor_body(clinic_id: uuid.UUID, email: str) -> dict:
    return {
        "email": email,
        "password": PASSWORD,
        "clinic_id": str(clinic_id),
        "full_name": "Dilnoza Ahmedova",
        "phone": "+998 91 000 00 01",
    }


# --------------------------------------------------------------------------- registration


def test_patient_register_returns_tokens_and_fresh_onboarding(client: TestClient) -> None:
    res = _register_patient(client, unique_email())

    assert res.status_code == 201
    tokens = res.json()["data"]
    assert tokens["role"] == "patient" and tokens["token_type"] == "bearer"
    assert tokens["expires_in"] == 30 * 60

    me = client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert me.json()["data"]["onboarding"] == {
        "doctor_bound": False,
        "pregnancy_created": False,
        "consent_given": False,
    }


def test_access_token_carries_only_design_claims(client: TestClient) -> None:
    token = _register_patient(client, unique_email()).json()["data"]["access_token"]
    claims = jwt.decode(token, options={"verify_signature": False})

    assert set(claims) == {"sub", "role", "iat", "exp"}
    assert claims["role"] == "patient"


def test_email_is_case_insensitive_and_unique(client: TestClient) -> None:
    email = unique_email()
    assert _register_patient(client, email.upper()).status_code == 201

    res = _register_patient(client, email)
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "email_taken"


def test_short_password_is_a_validation_error(client: TestClient) -> None:
    res = _register_patient(client, unique_email(), password="short")

    assert res.status_code == 422
    assert res.json()["error"]["code"] == "validation_error"


def test_doctor_register_requires_existing_clinic(client: TestClient) -> None:
    res = client.post(
        f"{API}/auth/doctor/register", json=_doctor_body(uuid.uuid4(), unique_email())
    )

    assert res.status_code == 404
    assert res.json()["error"]["code"] == "clinic_not_found"


def test_doctor_register_and_me(client: TestClient, session: Session) -> None:
    clinic = make_clinic(session)
    res = client.post(f"{API}/auth/doctor/register", json=_doctor_body(clinic.id, unique_email()))
    assert res.status_code == 201

    token = res.json()["data"]["access_token"]
    me = client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {token}"}).json()["data"]
    assert me["role"] == "doctor"
    assert me["clinic_id"] == str(clinic.id)
    assert me["phone"] == "+998 91 000 00 01"


def test_clinics_list_is_public(client: TestClient, session: Session) -> None:
    make_clinic(session, "Zulfiqor Klinikasi")

    res = client.get(f"{API}/clinics")
    assert res.status_code == 200
    assert "Zulfiqor Klinikasi" in [c["name"] for c in res.json()["data"]]


# --------------------------------------------------------------------------- login


def test_login_success_and_uniform_failures(client: TestClient, session: Session) -> None:
    patient = make_patient(session)
    url = f"{API}/auth/patient/login"

    ok = client.post(url, json={"email": patient.email, "password": PASSWORD})
    assert ok.status_code == 200 and ok.json()["data"]["role"] == "patient"

    wrong = client.post(url, json={"email": patient.email, "password": "Wrong-pass1"})
    unknown = client.post(url, json={"email": unique_email(), "password": PASSWORD})
    # Same status and message: the response must not reveal which emails exist.
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"] == unknown.json()["error"]


def test_doctor_credentials_do_not_open_the_patient_app(
    client: TestClient, session: Session
) -> None:
    doctor = make_doctor(session)

    res = client.post(
        f"{API}/auth/patient/login", json={"email": doctor.email, "password": PASSWORD}
    )
    assert res.status_code == 401


def test_login_is_rate_limited_per_email(client: TestClient, session: Session) -> None:
    patient = make_patient(session)
    url = f"{API}/auth/patient/login"
    body = {"email": patient.email, "password": "Wrong-pass1"}

    statuses = [client.post(url, json=body).status_code for _ in range(5)]
    assert statuses == [401] * 5

    blocked = client.post(url, json={"email": patient.email, "password": PASSWORD})
    assert blocked.status_code == 429  # even the right password, until the window resets
    assert blocked.json()["error"]["code"] == "rate_limited"


# --------------------------------------------------------------------------- refresh


def test_refresh_rotates_and_old_token_dies(client: TestClient) -> None:
    first = _register_patient(client, unique_email()).json()["data"]
    url = f"{API}/auth/refresh"

    second = client.post(url, json={"refresh_token": first["refresh_token"]})
    assert second.status_code == 200
    assert second.json()["data"]["refresh_token"] != first["refresh_token"]

    replay = client.post(url, json={"refresh_token": first["refresh_token"]})
    assert replay.status_code == 401
    assert replay.json()["error"]["code"] == "invalid_refresh_token"


def test_unknown_refresh_token_is_rejected(client: TestClient) -> None:
    res = client.post(f"{API}/auth/refresh", json={"refresh_token": "x" * 64})
    assert res.status_code == 401


# --------------------------------------------------------------------------- bad tokens


def _token(claims: dict, secret: str | None = None) -> dict[str, str]:
    token = jwt.encode(claims, secret or get_settings().jwt_secret, algorithm="HS256")
    return {"Authorization": f"Bearer {token}"}


def test_me_requires_a_token(client: TestClient) -> None:
    res = client.get(f"{API}/auth/me")
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "unauthorized"


def test_rejects_expired_forged_and_malformed_tokens(client: TestClient, session: Session) -> None:
    patient = make_patient(session)
    base = {"sub": str(patient.id), "role": "patient"}
    now = datetime.now(UTC)

    expired = client.get(f"{API}/auth/me", headers=_token({**base, "exp": now - timedelta(1)}))
    forged = client.get(
        f"{API}/auth/me",
        headers=_token({**base, "exp": now + timedelta(hours=1)}, secret="not-the-secret" * 4),
    )
    bad_role = client.get(
        f"{API}/auth/me",
        headers=_token({**base, "role": "admin", "exp": now + timedelta(hours=1)}),
    )
    garbage = client.get(f"{API}/auth/me", headers={"Authorization": "Bearer not.a.jwt"})

    assert expired.json()["error"]["code"] == "token_expired"
    for res in (expired, forged, bad_role, garbage):
        assert res.status_code == 401


def test_token_for_deleted_account_is_rejected(client: TestClient, session: Session) -> None:
    patient = make_patient(session)
    headers = bearer(patient)
    session.delete(patient)
    session.flush()

    assert client.get(f"{API}/auth/me", headers=headers).status_code == 401


def test_patient_and_doctor_ids_never_cross_roles(client: TestClient, session: Session) -> None:
    """A patient token whose sub happens to be a doctor's id must not act as that doctor."""
    doctor = make_doctor(session)
    now = datetime.now(UTC) + timedelta(hours=1)
    headers = _token({"sub": str(doctor.id), "role": UserType.PATIENT.value, "exp": now})

    assert client.get(f"{API}/doctor/invite-codes", headers=headers).status_code == 403
    assert client.get(f"{API}/auth/me", headers=headers).status_code == 401
