"""AI boundaries tested without external calls or a database reset."""

import io
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from PIL import Image

from app.core.config import get_settings
from app.core.errors import AppError, ForbiddenError, NotFoundError
from app.engine import EngineResult, Zone
from app.models import Alert
from app.models.enums import AlertKind, DocumentType
from app.services import (
    ai_consent,
    clinical_ai,
    doctor_views,
    risk,
    speech,
    storage,
    symptom_report,
)


def _no_storage(*args: object, **kwargs: object) -> None:
    raise AssertionError("audio must never be written to storage")


def _must_not_be_called(*args: object, **kwargs: object) -> str:
    raise AssertionError("the external service must not be called")


def _jpeg() -> bytes:
    data = io.BytesIO()
    Image.new("RGB", (50, 50), "white").save(data, format="JPEG")
    return data.getvalue()


def test_voice_returns_whitelisted_suggestions_and_does_not_store_audio(monkeypatch) -> None:
    symptom = SimpleNamespace(id=uuid.uuid4(), code="qon_ketishi", label_uz="Qon ketishi")
    sent: dict[str, object] = {}

    def fake_transcribe(data: bytes, *, filename: str, content_type: str) -> str:
        sent.update(data=data, filename=filename, content_type=content_type)
        return "Qon ketmoqda"

    monkeypatch.setattr(speech, "transcribe", fake_transcribe)
    monkeypatch.setattr(storage, "put", _no_storage)
    client = MagicMock()
    client.chat.completions.create.return_value = SimpleNamespace(
        choices=[
            SimpleNamespace(message=SimpleNamespace(content='{"codes":["qon_ketishi","fake"]}'))
        ]
    )

    result = clinical_ai.transcribe_symptoms(
        [symptom], b"\x1a\x45\xdf\xa3voice", "audio/webm", client
    )

    assert result.text == "Qon ketmoqda"
    assert result.suggested_symptom_ids == [symptom.id]  # "fake" is not in the catalogue
    assert sent["content_type"] == "audio/webm" and sent["filename"] == "shikoyat.webm"


def test_voice_suggestions_are_skipped_without_an_openai_key(monkeypatch) -> None:
    """VoiceLab alone still returns the transcript; the tick suggestions just stay empty."""
    monkeypatch.setattr(speech, "transcribe", lambda data, **kw: "Qon ketmoqda")
    monkeypatch.setattr(get_settings(), "openai_api_key", None)

    result = clinical_ai.transcribe_symptoms([], b"\x1a\x45\xdf\xa3voice", "audio/webm")

    assert result.text == "Qon ketmoqda"
    assert result.suggested_symptom_ids == []


def test_voice_rejects_invalid_audio_before_external_call(monkeypatch) -> None:
    monkeypatch.setattr(speech, "transcribe", _must_not_be_called)
    with pytest.raises(AppError) as error:
        clinical_ai.transcribe_symptoms([], b"not audio", "audio/webm", MagicMock())
    assert error.value.code == "invalid_audio"


def test_ai_consent_can_be_granted_and_revoked() -> None:
    patient = SimpleNamespace(
        consent_at=datetime.now(UTC),
        ai_processing_consent_at=None,
        ai_processing_revoked_at=None,
    )
    session = MagicMock()
    with pytest.raises(ForbiddenError):
        ai_consent.require(patient)

    assert ai_consent.set_enabled(session, patient, True).enabled is True
    ai_consent.require(patient)
    assert ai_consent.set_enabled(session, patient, False).enabled is False
    with pytest.raises(ForbiddenError):
        ai_consent.require(patient)
    assert session.commit.call_count == 2


def test_doctor_cannot_send_unowned_patient_documents(monkeypatch) -> None:
    def denied(*_args):
        raise NotFoundError("Patient not found.", code="patient_not_found")

    monkeypatch.setattr(doctor_views, "owned_patient", denied)
    get = MagicMock()
    monkeypatch.setattr(storage, "get", get)
    client = MagicMock()

    with pytest.raises(NotFoundError) as error:
        clinical_ai.answer_documents(
            MagicMock(),
            SimpleNamespace(),
            uuid.uuid4(),
            [uuid.uuid4()],
            "UTT natijasi?",
            client=client,
        )
    assert error.value.code == "patient_not_found"
    get.assert_not_called()
    client.chat.completions.create.assert_not_called()


def test_doctor_answer_uses_only_selected_patient_documents(monkeypatch) -> None:
    patient = SimpleNamespace(
        ai_processing_consent_at=datetime.now(UTC), ai_processing_revoked_at=None
    )
    pregnancy = SimpleNamespace(id=uuid.uuid4())
    monkeypatch.setattr(doctor_views, "owned_patient", lambda *_: patient)
    monkeypatch.setattr(doctor_views, "owned_active_pregnancy", lambda *_: pregnancy)
    document = SimpleNamespace(
        id=uuid.uuid4(),
        pregnancy_id=pregnancy.id,
        file_url="selected.jpg",
        doc_type=DocumentType.UTT,
        uploaded_at=datetime(2026, 6, 1, tzinfo=UTC),
    )
    session = MagicMock()
    session.scalars.return_value.all.return_value = [document]
    get = MagicMock(return_value=_jpeg())
    monkeypatch.setattr(storage, "get", get)
    client = MagicMock()
    client.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content="Aniq koʻrinmaydi [1]."))]
    )

    result = clinical_ai.answer_documents(
        session, SimpleNamespace(), uuid.uuid4(), [document.id], "UTT natijasi?", client=client
    )

    assert result.answer == "Aniq koʻrinmaydi [1]."
    assert [source.id for source in result.sources] == [document.id]
    get.assert_called_once_with("selected.jpg")
    call = client.chat.completions.create.call_args.kwargs
    assert call["store"] is False
    assert call["model"] == "gpt-4o-mini"
    image_url = call["messages"][1]["content"][2]["image_url"]["url"]
    assert image_url.startswith("data:image/jpeg;base64,")


def test_document_answer_denies_missing_consent_before_loading_image(monkeypatch) -> None:
    patient = SimpleNamespace(ai_processing_consent_at=None, ai_processing_revoked_at=None)
    monkeypatch.setattr(doctor_views, "owned_patient", lambda *_: patient)
    get = MagicMock()
    monkeypatch.setattr(storage, "get", get)
    with pytest.raises(ForbiddenError) as error:
        clinical_ai.answer_documents(
            MagicMock(), SimpleNamespace(), uuid.uuid4(), [uuid.uuid4()], "UTT natijasi?"
        )
    assert error.value.code == "ai_consent_required"
    get.assert_not_called()


def test_patient_note_creates_doctor_review_alert_without_changing_zone(monkeypatch) -> None:
    event = SimpleNamespace(id=uuid.uuid4())
    monkeypatch.setattr(risk, "record_zone_event", lambda *_args, **_kwargs: event)
    session = MagicMock()
    pregnancy = SimpleNamespace(id=uuid.uuid4(), doctor_id=uuid.uuid4(), current_zone=Zone.GREEN)
    report = SimpleNamespace(id=uuid.uuid4(), patient_note="Qoʻshimcha holat")
    patient = SimpleNamespace(id=uuid.uuid4())

    result = symptom_report._record_result(
        session, patient, pregnancy, report, EngineResult(Zone.GREEN, None, ())
    )

    assert result.zone is Zone.GREEN
    assert isinstance(result.alert, Alert)
    assert result.alert.kind is AlertKind.REPORT_NOTE
    assert result.alert.zone_event_id == event.id
