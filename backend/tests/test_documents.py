"""Document upload, owner-scoped access, and the printed-only OCR rule."""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import get_settings
from app.engine import Zone
from app.models import Doctor, Document
from app.models.enums import OcrStatus
from app.services import documents, jobs, ocr, storage
from app.services.ocr import OcrWord
from app.workers import tasks
from tests.factories import bearer, make_doctor, make_patient, make_pregnancy

API = "/api/v1"
JPEG = b"\xff\xd8\xff\xe0fake-jpeg-bytes"


@pytest.fixture(autouse=True)
def fake_storage(monkeypatch) -> dict[str, bytes]:
    blobs: dict[str, bytes] = {}
    monkeypatch.setattr(storage, "put", lambda key, data, ct: blobs.__setitem__(key, data))
    monkeypatch.setattr(storage, "get", lambda key: blobs[key])
    return blobs


@pytest.fixture(autouse=True)
def _restore_ocr_setting():
    before = get_settings().ocr_enabled
    yield
    get_settings().ocr_enabled = before


@pytest.fixture(autouse=True)
def enqueued(monkeypatch) -> list[tuple[str, dict]]:
    calls: list[tuple[str, dict]] = []
    monkeypatch.setattr(jobs, "enqueue", lambda job, **ids: calls.append((job, ids)))
    return calls


def _mother(session: Session, zone: Zone = Zone.GREEN):
    doctor = make_doctor(session)
    patient = make_patient(session, doctor)
    pregnancy = make_pregnancy(session, patient, week=28, zone=zone)
    return doctor, patient, pregnancy


def _upload(
    client: TestClient, patient, doc_type: str = "lab", content_type="image/jpeg", data=JPEG
):
    return client.post(
        f"{API}/documents",
        headers=bearer(patient),
        files={"file": ("slip.jpg", data, content_type)},
        data={"doc_type": doc_type},
    )


# --------------------------------------------------------------------------- upload + access


@pytest.fixture
def ocr_on(monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "ocr_enabled", True)


@pytest.fixture
def ocr_off(monkeypatch) -> None:
    """Pinned, so the result does not depend on OCR_ENABLED in the developer's .env."""
    monkeypatch.setattr(get_settings(), "ocr_enabled", False)


def test_upload_stores_file_without_ocr_by_default(
    client: TestClient, session: Session, fake_storage, enqueued, ocr_off
) -> None:
    """OCR is off (team decision): the photo is stored for the doctor to read himself."""
    _, patient, pregnancy = _mother(session)

    res = _upload(client, patient)

    assert res.status_code == 201
    doc = res.json()["data"]
    assert doc["ocr_status"] == "stored" and doc["doc_type"] == "lab"
    assert doc["reviewed_at"] is None
    [key] = fake_storage
    assert key.startswith(f"{pregnancy.id}/") and fake_storage[key] == JPEG
    assert [job for job, _ in enqueued] == ["push_doctor"]  # the review entry, no OCR job


def test_upload_queues_ocr_when_enabled(
    client: TestClient, session: Session, enqueued, ocr_on
) -> None:
    _, patient, _ = _mother(session)
    doc = _upload(client, patient).json()["data"]

    assert doc["ocr_status"] == "pending"
    assert ("ocr_document", doc["id"]) in [(j, str(ids.get("document_id"))) for j, ids in enqueued]
    listed = client.get(f"{API}/documents", headers=bearer(patient)).json()["data"]
    assert [d["id"] for d in listed] == [doc["id"]]


@pytest.mark.parametrize(
    ("kwargs", "status", "code"),
    [
        ({"content_type": "application/pdf"}, 400, "unsupported_file_type"),
        ({"data": b""}, 400, "empty_file"),
        ({"doc_type": "selfie"}, 422, "validation_error"),
    ],
)
def test_upload_validation(client: TestClient, session: Session, kwargs, status, code) -> None:
    _, patient, _ = _mother(session)
    res = _upload(client, patient, **kwargs)
    assert res.status_code == status and res.json()["error"]["code"] == code


def test_upload_size_limit(client: TestClient, session: Session, monkeypatch) -> None:
    monkeypatch.setattr(documents, "MAX_BYTES", 10)
    _, patient, _ = _mother(session)
    assert _upload(client, patient).status_code == 413


def test_upload_needs_patient_with_pregnancy(client: TestClient, session: Session) -> None:
    assert _upload(client, make_doctor(session)).status_code == 403
    no_pregnancy = make_patient(session, make_doctor(session))
    assert _upload(client, no_pregnancy).status_code == 404


def test_file_access_is_owner_scoped(client: TestClient, session: Session) -> None:
    doctor, patient, _ = _mother(session)
    stranger_doctor, stranger_mother, _ = _mother(session)
    doc_id = _upload(client, patient).json()["data"]["id"]

    own = client.get(f"{API}/documents/{doc_id}/file", headers=bearer(patient))
    assert own.status_code == 200 and own.content == JPEG
    assert (
        client.get(f"{API}/documents/{doc_id}/file", headers=bearer(stranger_mother)).status_code
        == 404
    )

    doctor_url = f"{API}/doctor/patients/{patient.id}/documents/{doc_id}/file"
    assert client.get(doctor_url, headers=bearer(doctor)).content == JPEG
    assert client.get(doctor_url, headers=bearer(stranger_doctor)).status_code == 404
    # Right doctor, but the document id belongs to another patient's pregnancy.
    other_doc = _upload(client, stranger_mother).json()["data"]["id"]
    wrong = f"{API}/doctor/patients/{patient.id}/documents/{other_doc}/file"
    assert client.get(wrong, headers=bearer(doctor)).status_code == 404


# --------------------------------------------------------------------------- OCR job

PRINTED_TEXT = (
    "Klinik laboratoriya tahlili\nГемоглобин 104 г/л\nГлюкоза 5,4 ммоль/л\nБелок мочи 0,3 г/л\n"
)
PRINTED_WORDS = [OcrWord(w, 91.0) for w in PRINTED_TEXT.split()]  # 13 confident words
SCRAWL = [OcrWord(w, 31.0) for w in ["~r", "Hb", "1O4", "q"]]


def _doc(client: TestClient, session: Session, doc_type: str = "lab", *, ocr: bool = True):
    if ocr:
        get_settings().ocr_enabled = True  # restored by the autouse fixture below
    _, patient, pregnancy = _mother(session, zone=Zone.YELLOW)
    doc_id = _upload(client, patient, doc_type=doc_type).json()["data"]["id"]
    return session.get_one(Document, doc_id), pregnancy


def test_printed_lab_slip_is_read_but_never_moves_the_zone(
    client: TestClient, session: Session
) -> None:
    doc, pregnancy = _doc(client, session)

    status = tasks.ocr_document(
        str(doc.id), session=session, reader=lambda _: (PRINTED_WORDS, PRINTED_TEXT)
    )

    session.refresh(doc)
    assert status == "done" and doc.is_handwritten is False
    assert doc.extracted_values["hemoglobin"]["value"] == 104.0  # would be Yellow if trusted
    assert doc.extracted_values["blood_glucose"]["value"] == 5.4
    session.refresh(pregnancy)
    assert pregnancy.current_zone is Zone.YELLOW  # unchanged: OCR is reference only


def test_handwriting_is_stored_but_not_read(client: TestClient, session: Session) -> None:
    doc, _ = _doc(client, session)

    status = tasks.ocr_document(str(doc.id), session=session, reader=lambda _: (SCRAWL, "Hb 1O4"))

    session.refresh(doc)
    assert status == "skipped_handwritten"
    assert doc.is_handwritten is True and doc.extracted_values is None


def test_booklet_pages_are_never_ocrd(client: TestClient, session: Session) -> None:
    doc, _ = _doc(client, session, doc_type="booklet")

    def must_not_run(_):
        raise AssertionError("booklet page was sent to OCR")

    assert (
        tasks.ocr_document(str(doc.id), session=session, reader=must_not_run)
        == "skipped_handwritten"
    )


def test_ocr_failure_is_recorded_and_job_is_idempotent(
    client: TestClient, session: Session
) -> None:
    doc, _ = _doc(client, session)

    def broken(_):
        raise RuntimeError("tesseract crashed")

    assert tasks.ocr_document(str(doc.id), session=session, reader=broken) == "failed"
    # A retry does not re-run a finished document.
    assert tasks.ocr_document(str(doc.id), session=session, reader=broken) == "failed"
    session.refresh(doc)
    assert doc.ocr_status is OcrStatus.FAILED


def test_doctor_sees_document_with_values(client: TestClient, session: Session) -> None:
    doc, pregnancy = _doc(client, session)
    tasks.ocr_document(str(doc.id), session=session, reader=lambda _: (PRINTED_WORDS, PRINTED_TEXT))
    doctor = session.get_one(Doctor, pregnancy.doctor_id)
    url = f"{API}/doctor/patients/{pregnancy.patient_id}"
    detail = client.get(url, headers=bearer(doctor)).json()["data"]
    [shown] = detail["documents"]
    assert (
        shown["ocr_status"] == "done" and shown["extracted_values"]["hemoglobin"]["value"] == 104.0
    )


# --------------------------------------------------------------------------- pure rules


@pytest.mark.parametrize(
    ("words", "printed"),
    [
        ([OcrWord("soz", 90)] * 12, True),
        ([OcrWord("soz", 90)] * 11, False),  # too few words to judge → treat as handwritten
        ([OcrWord("soz", 60)] * 30, False),  # many words but low confidence
        ([OcrWord("soz", 65)] * 12, True),
        ([], False),
    ],
)
def test_looks_printed(words: list[OcrWord], printed: bool) -> None:
    assert ocr.looks_printed(words) is printed


def test_parse_values_across_languages() -> None:
    text = "HGB ...... 118 g/L\nQand (nahorgi): 4,9\nProtein in urine: 0.1\nBelok: otr"
    values = ocr.parse_values(text)

    assert values["hemoglobin"]["value"] == 118.0
    assert values["blood_glucose"]["value"] == 4.9
    assert values["urine_protein"]["value"] == 0.1
    assert ocr.parse_values("Белок: отр.\nЛейкоциты 5") == {}


# --------------------------------------------------------------------------- doctor review


def _alerts(client: TestClient, doctor) -> list[dict]:
    return client.get(f"{API}/doctor/alerts", headers=bearer(doctor)).json()["data"]


def test_one_review_entry_per_visit_and_no_alarm(
    client: TestClient, session: Session, enqueued
) -> None:
    doctor, patient, _ = _mother(session)
    for doc_type in ("lab", "utt", "booklet"):
        assert _upload(client, patient, doc_type=doc_type).status_code == 201

    [entry] = _alerts(client, doctor)
    assert entry["kind"] == "documents_uploaded" and entry["new_documents"] == 3
    assert entry["zone"] is None and entry["current_zone"] == "green"  # not urgent, no zone
    assert [job for job, _ in enqueued].count("push_doctor") == 1  # notified once, not per photo


def test_compare_groups_uploads_into_visits(client: TestClient, session: Session) -> None:
    doctor, patient, pregnancy = _mother(session)
    now = clock.now()
    for days_ago, doc_type in ((33, "lab"), (32, "utt"), (2, "lab"), (0, "booklet")):
        session.add(
            Document(
                pregnancy_id=pregnancy.id,
                file_url=f"{pregnancy.id}/{days_ago}.jpg",
                doc_type=doc_type,
                uploaded_at=now - timedelta(days=days_ago),
                ocr_status="stored",
                reviewed_at=now if days_ago > 30 else None,
            )
        )
    session.flush()

    data = client.get(
        f"{API}/doctor/patients/{patient.id}/documents/compare", headers=bearer(doctor)
    ).json()["data"]

    assert [d["doc_type"] for d in data["current"]["documents"]] == ["booklet", "lab"]
    assert [d["doc_type"] for d in data["previous"]["documents"]] == ["lab", "utt"]
    assert data["unreviewed"] == 2


def test_first_visit_has_nothing_to_compare_with(client: TestClient, session: Session) -> None:
    doctor, patient, _ = _mother(session)
    _upload(client, patient)
    data = client.get(
        f"{API}/doctor/patients/{patient.id}/documents/compare", headers=bearer(doctor)
    ).json()["data"]
    assert data["previous"] is None and len(data["current"]["documents"]) == 1


def test_reviewed_closes_the_entry_and_tells_the_mother(
    client: TestClient, session: Session
) -> None:
    doctor, patient, _ = _mother(session)
    _upload(client, patient)
    _upload(client, patient, doc_type="utt")

    res = client.post(
        f"{API}/doctor/patients/{patient.id}/documents/review", headers=bearer(doctor)
    )

    assert res.json()["data"] == {"reviewed": 2}
    assert _alerts(client, doctor) == []  # handled
    mine = client.get(f"{API}/documents", headers=bearer(patient)).json()["data"]
    assert all(d["reviewed_at"] for d in mine)
    # A later upload opens a fresh entry for the next visit.
    _upload(client, patient)
    assert [a["new_documents"] for a in _alerts(client, doctor)] == [1]


def test_compare_and_review_are_owner_only(client: TestClient, session: Session) -> None:
    _, patient, _ = _mother(session)
    stranger = make_doctor(session)
    _upload(client, patient)
    base = f"{API}/doctor/patients/{patient.id}/documents"

    assert client.get(f"{base}/compare", headers=bearer(stranger)).status_code == 404
    assert client.post(f"{base}/review", headers=bearer(stranger)).status_code == 404
    assert client.get(f"{base}/compare", headers=bearer(patient)).status_code == 403
