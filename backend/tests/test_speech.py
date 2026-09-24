"""VoiceLab boundaries, tested without touching the network."""

from types import SimpleNamespace

import pytest

from app.core.config import get_settings
from app.core.errors import AppError
from app.services import speech, storage

WAV = b"RIFF\x00\x00\x00\x00WAVE"


class _FakeClient:
    def __init__(self, calls: list[dict]) -> None:
        self.tts = SimpleNamespace(synthesize=self._synthesize)
        self._calls = calls

    def _synthesize(self, **kwargs: object) -> SimpleNamespace:
        self._calls.append(kwargs)
        return SimpleNamespace(audio=WAV, content_type="audio/wav")

    def close(self) -> None:
        pass


@pytest.fixture
def cache(monkeypatch) -> dict[str, bytes]:
    blobs: dict[str, bytes] = {}
    monkeypatch.setattr(storage, "find", blobs.get)
    monkeypatch.setattr(storage, "put", lambda key, data, ct: blobs.__setitem__(key, data))
    return blobs


def test_synthesis_is_generated_once_and_then_served_from_the_cache(monkeypatch, cache) -> None:
    calls: list[dict] = []
    monkeypatch.setattr(speech, "_client", lambda: _FakeClient(calls))

    first = speech.synthesize("Qon ketishi")
    second = speech.synthesize("Qon ketishi")

    assert first == second == WAV
    assert len(calls) == 1  # every later tap on the same line costs nothing
    assert calls[0]["language"] == "uz"
    assert len(cache) == 1


def test_different_texts_do_not_share_an_entry(monkeypatch, cache) -> None:
    calls: list[dict] = []
    monkeypatch.setattr(speech, "_client", lambda: _FakeClient(calls))

    speech.synthesize("Qon ketishi")
    speech.synthesize("Bosh ogʻrigʻi")

    assert len(calls) == 2 and len(cache) == 2


def test_missing_key_is_a_clear_error_not_a_crash(monkeypatch, cache) -> None:
    monkeypatch.setattr(get_settings(), "voicelab_api_key", None)

    with pytest.raises(AppError) as error:
        speech.synthesize("Qon ketishi")

    assert error.value.code == "speech_unavailable" and error.value.status_code == 503


def test_empty_text_never_reaches_the_service(monkeypatch, cache) -> None:
    monkeypatch.setattr(speech, "_client", _FakeClient.__call__)

    with pytest.raises(AppError) as error:
        speech.synthesize("   ")

    assert error.value.code == "empty_text"
