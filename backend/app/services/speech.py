"""Uzbek speech through VoiceLab: transcription for Shikoyat, synthesis for her screens.

Speech never touches the risk engine. A transcript only pre-fills the Shikoyat form and the
patient confirms it before a report is submitted; synthesized audio is read-only playback of
text the app already shows her.

Audio is request-scoped: recordings are transcribed and dropped, never stored. Synthesized
audio is the exception — it is cached in MinIO, keyed by a hash of the text, so a catalogue
question costs one generation instead of one per tap.
"""

import hashlib
import logging
import time

from voicelab import VoiceLab
from voicelab.errors import VoiceLabError

from app.core.config import get_settings
from app.core.errors import AppError
from app.services import storage

logger = logging.getLogger(__name__)

MAX_TTS_CHARS = 5000  # VoiceLab's per-request limit
TRANSCRIBE_DEADLINE_SECONDS = 60.0
POLL_SECONDS = 1.0


def configured() -> bool:
    return bool(get_settings().voicelab_api_key)


def _client() -> VoiceLab:
    key = get_settings().voicelab_api_key
    if not key:
        raise AppError(
            "Ovoz xizmati hozir sozlanmagan. Matnni qoʻlda kiriting.",
            code="speech_unavailable",
            status_code=503,
        )
    return VoiceLab(api_key=key)


def transcribe(data: bytes, *, filename: str, content_type: str) -> str:
    """Uzbek audio to text. Returns the transcript; the patient confirms it before use."""
    client = _client()
    try:
        result = client.stt.transcribe(
            audio=data,
            language=get_settings().voicelab_language,
            filename=filename,
            content_type=content_type,
        )
        # Uploads come back queued: poll until the transcript is final (design §10 — the
        # patient is waiting on this screen, so it is bounded, not retried forever).
        deadline = time.monotonic() + TRANSCRIBE_DEADLINE_SECONDS
        while result.status not in ("completed", "failed"):
            if time.monotonic() >= deadline:
                logger.warning("stt_timeout", extra={"transcription_id": result.id})
                raise AppError(
                    "Ovozni matnga aylantirish uzoq davom etdi. Qayta urinib koʻring.",
                    code="ai_unavailable",
                    status_code=503,
                )
            time.sleep(POLL_SECONDS)
            result = client.stt.get_transcription(result.id)
        if result.status == "failed":
            reason = _failure_reason(result.id)
            logger.warning("stt_failed", extra={"transcription_id": result.id, "reason": reason})
            if reason == "no_speech_detected":
                # Her recording arrived intact and simply had no audible speech in it: a
                # muted or far-away microphone. Saying so beats "try again".
                raise AppError(
                    "Ovoz eshitilmadi. Mikrofon yoniqligini tekshiring, unga yaqinroq va "
                    "balandroq gapiring.",
                    code="no_speech",
                )
            raise AppError(
                "Ovozni matnga aylantirib boʻlmadi. Qayta urinib koʻring.",
                code="ai_unavailable",
                status_code=503,
            )
    except VoiceLabError as exc:
        logger.warning("stt_unavailable", extra={"error_type": type(exc).__name__})
        raise AppError(
            "Ovozni matnga aylantirib boʻlmadi. Qayta urinib koʻring.",
            code="ai_unavailable",
            status_code=503,
        ) from exc
    finally:
        client.close()

    transcript = (result.transcript or "").strip()[:1000]
    if not transcript:
        raise AppError("Ovoz tushunilmadi. Qayta urinib koʻring.", code="empty_transcript")
    return transcript


def _failure_reason(transcription_id: str) -> str | None:
    """VoiceLab's error code for a failed job. Best effort: the SDK model omits it."""
    try:
        import httpx

        response = httpx.get(
            f"https://api.voicelab.uz/v1/stt/transcriptions/{transcription_id}",
            headers={"Authorization": f"Bearer {get_settings().voicelab_api_key}"},
            timeout=10,
        )
        body = response.json()
        return (body.get("data") or body).get("error", {}).get("code")
    except Exception:  # never let diagnostics break the patient's screen
        return None


def _cache_key(text: str, voice_id: str, speed: float) -> str:
    digest = hashlib.sha256(f"{voice_id}|{speed}|{text}".encode()).hexdigest()
    return f"tts/{digest}.wav"


def synthesize(text: str) -> bytes:
    """Uzbek text to a 24 kHz WAV, generated once per distinct text and then cached."""
    text = text.strip()
    if not text:
        raise AppError("Oʻqish uchun matn yoʻq.", code="empty_text")
    settings = get_settings()
    voice_id, speed = settings.voicelab_voice_id, settings.voicelab_speed
    key = _cache_key(text, voice_id, speed)
    cached = storage.find(key)
    if cached is not None:
        return cached

    client = _client()
    try:
        speech = client.tts.synthesize(
            text=text[:MAX_TTS_CHARS],
            language=settings.voicelab_language,
            voice_id=voice_id,
            speed=speed,
        )
    except VoiceLabError as exc:
        logger.warning("tts_unavailable", extra={"error_type": type(exc).__name__})
        raise AppError(
            "Ovozli oʻqish hozir ishlamayapti. Matnni oʻqib chiqing.",
            code="ai_unavailable",
            status_code=503,
        ) from exc
    finally:
        client.close()

    storage.put(key, speech.audio, speech.content_type)
    return speech.audio
