from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import InviteCode, Patient
from app.services.invite import ALPHABET, CODE_LENGTH
from tests.factories import bearer, make_clinic, make_doctor, make_patient

API = "/api/v1"


def _generate(client: TestClient, doctor) -> dict:
    res = client.post(f"{API}/doctor/invite-codes", headers=bearer(doctor))
    assert res.status_code == 201
    return res.json()["data"]


def _redeem(client: TestClient, patient, code: str):
    return client.post(f"{API}/patient/redeem-code", headers=bearer(patient), json={"code": code})


# --------------------------------------------------------------------------- role gate


def test_role_gate(client: TestClient, session: Session) -> None:
    doctor, patient = make_doctor(session), make_patient(session)

    assert client.get(f"{API}/doctor/invite-codes").status_code == 401
    assert client.get(f"{API}/doctor/invite-codes", headers=bearer(patient)).status_code == 403
    assert _redeem(client, doctor, "ABCDEF").status_code == 403


# --------------------------------------------------------------------------- generate / list


def test_generated_code_is_short_unambiguous_and_expires_in_7_days(
    client: TestClient, session: Session
) -> None:
    code = _generate(client, make_doctor(session))

    assert len(code["code"]) == CODE_LENGTH
    assert set(code["code"]) <= set(ALPHABET)
    assert code["status"] == "unused" and code["used_by"] is None
    expires = datetime.fromisoformat(code["expires_at"])
    assert timedelta(days=6, hours=23) < expires - datetime.now(UTC) <= timedelta(days=7)


def test_doctor_sees_only_his_own_codes(client: TestClient, session: Session) -> None:
    clinic = make_clinic(session)
    mine, theirs = make_doctor(session, clinic), make_doctor(session, clinic)
    my_code = _generate(client, mine)["code"]
    their_code = _generate(client, theirs)["code"]

    listed = client.get(f"{API}/doctor/invite-codes", headers=bearer(mine)).json()["data"]
    codes = [c["code"] for c in listed]
    assert my_code in codes and their_code not in codes


# --------------------------------------------------------------------------- redeem


def test_redeem_binds_patient_and_marks_code_used(client: TestClient, session: Session) -> None:
    doctor, patient = make_doctor(session), make_patient(session)
    patient.full_name = "Zulfiya Rashidova"
    code = _generate(client, doctor)["code"]

    res = _redeem(client, patient, f"  {code.lower()} ")  # typed loosely on a phone

    assert res.status_code == 200
    data = res.json()["data"]
    assert data["doctor"]["id"] == str(doctor.id)
    assert data["doctor"]["phone"] == doctor.phone  # needed for the emergency screen
    assert data["clinic"]["id"] == str(doctor.clinic_id)
    session.refresh(patient)
    assert patient.doctor_id == doctor.id

    listed = client.get(f"{API}/doctor/invite-codes", headers=bearer(doctor)).json()["data"]
    assert listed[0]["status"] == "used"
    assert listed[0]["used_by"] == {"id": str(patient.id), "full_name": "Zulfiya Rashidova"}


def test_code_is_single_use(client: TestClient, session: Session) -> None:
    doctor = make_doctor(session)
    code = _generate(client, doctor)["code"]
    assert _redeem(client, make_patient(session), code).status_code == 200

    second = make_patient(session)
    res = _redeem(client, second, code)

    assert res.status_code == 400
    assert res.json()["error"]["code"] == "invalid_invite_code"
    session.refresh(second)
    assert second.doctor_id is None


def test_unknown_and_expired_codes_look_the_same(client: TestClient, session: Session) -> None:
    doctor = make_doctor(session)
    session.add(
        InviteCode(
            code="OLDOLD", doctor_id=doctor.id, expires_at=datetime.now(UTC) - timedelta(minutes=1)
        )
    )
    session.flush()

    expired = _redeem(client, make_patient(session), "OLDOLD")
    unknown = _redeem(client, make_patient(session), "NOSUCH")

    assert expired.status_code == unknown.status_code == 400
    assert expired.json()["error"] == unknown.json()["error"]


def test_bound_patient_cannot_switch_doctor_and_code_stays_free(
    client: TestClient, session: Session
) -> None:
    first_doctor = make_doctor(session)
    patient = make_patient(session, doctor=first_doctor)
    other_code = _generate(client, make_doctor(session))["code"]

    res = _redeem(client, patient, other_code)

    assert res.status_code == 409
    assert res.json()["error"]["code"] == "already_bound"
    session.refresh(patient)
    assert patient.doctor_id == first_doctor.id
    code_row = session.query(InviteCode).filter_by(code=other_code).one()
    assert code_row.used_at is None and code_row.used_by_patient_id is None


def test_redeem_ignores_any_patient_id_in_body(client: TestClient, session: Session) -> None:
    """Identity comes from the token (design §11 rule 3); extra fields change nothing."""
    doctor = make_doctor(session)
    me, victim = make_patient(session), make_patient(session)
    code = _generate(client, doctor)["code"]

    res = client.post(
        f"{API}/patient/redeem-code",
        headers=bearer(me),
        json={"code": code, "patient_id": str(victim.id)},
    )

    assert res.status_code == 200
    assert session.get(Patient, me.id).doctor_id == doctor.id
    session.refresh(victim)
    assert victim.doctor_id is None
