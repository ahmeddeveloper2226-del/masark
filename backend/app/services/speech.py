"""Speech to text, so a student can answer out loud. The recording is sent to be turned into text and
is never saved; the student sees the text and can fix it before sending it as their answer."""
from __future__ import annotations

import structlog

from app.core.config import get_settings
from app.core.exceptions import AIServiceError, MasarkError
from app.services import groq_service

log = structlog.get_logger()

MAX_BYTES = 8 * 1024 * 1024
TYPES = ("m4a", "mp4", "aac", "mp3", "wav", "ogg", "webm", "flac")


def transcribe(data: bytes, filename: str, *, language: str | None = None, hint: str = "") -> str:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in TYPES:
        raise MasarkError("This recording type is not supported.", status_code=415)
    if not data:
        raise MasarkError("The recording is empty.", status_code=422)
    if len(data) > MAX_BYTES:
        raise MasarkError("This recording is too long.", status_code=413)
    kw: dict = {"language": language} if language in ("ar", "en") else {}
    if hint:
        kw["prompt"] = hint[:200]  # the subject's words help it hear terms correctly
    try:
        r = groq_service._get_client().audio.transcriptions.create(
            file=(f"answer.{ext}", data), model=get_settings().GROQ_SPEECH_MODEL,
            response_format="verbose_json", temperature=0, timeout=60, **kw)
    except Exception as exc:  # noqa: BLE001
        kind = groq_service._classify(exc)
        log.error("speech.failed", kind=kind, error=str(exc)[:200])
        if kind == "bad_request":
            raise MasarkError("This recording could not be read. Try again.", status_code=422) from exc
        raise AIServiceError("Voice answers are unavailable right now. You can type your answer.") from exc
    segments = getattr(r, "segments", None)
    if segments is None:
        return (r.text or "").strip()
    # silence makes the model invent words: keep only parts where it did hear speech
    get = lambda s, k: s.get(k) if isinstance(s, dict) else getattr(s, k, None)  # noqa: E731
    return " ".join(str(get(s, "text") or "").strip() for s in segments if (get(s, "no_speech_prob") or 0) < 0.6).strip()
