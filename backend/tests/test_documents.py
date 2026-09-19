"""Document upload, owner-scoped access, and the printed-only OCR rule."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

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


def test_upload_stores_file_and_queues_ocr(
    client: TestClient, session: Session, fake_storage, enqueued
) -> None:
    _, patient, pregnancy = _mother(session)

    res = _upload(client, patient)

    assert res.status_code == 201
    doc = res.json()["data"]
    assert doc["ocr_status"] == "pending" and doc["doc_type"] == "lab"
    [key] = fake_storage
    assert key.startswith(f"{pregnancy.id}/") and fake_storage[key] == JPEG
    [(job, ids)] = enqueued
    assert job == "ocr_document" and str(ids["document_id"]) == doc["id"]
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


def _doc(client: TestClient, session: Session, doc_type: str = "lab"):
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
