"""Groq-hosted Whisper transcription; uploaded audio and transcripts stay in memory."""
import io
import logging
import time

from app.core.config import Settings
from app.core.exceptions import (
    AppError,
    InvalidInput,
    ModelError,
    ModelTimeout,
    RateLimited,
    ServiceUnavailable,
    TranscriptionError,
)
from app.voice.audio_validation import sniff_format

log = logging.getLogger("transcription")

_MIME_TYPES = {
    "wav": "audio/wav",
    "webm": "audio/webm",
    "ogg": "audio/ogg",
    "flac": "audio/flac",
    "mp3": "audio/mpeg",
    "mp4": "audio/mp4",
}


def _audio_duration(data: bytes) -> float:
    """Read container duration in memory; decoding is delegated to the provider."""
    try:
        import av

        with av.open(io.BytesIO(data), mode="r") as container:
            if container.duration is None:
                raise InvalidInput("The audio duration could not be determined.")
            return container.duration / av.time_base
    except InvalidInput:
        raise
    except Exception as exc:
        raise InvalidInput("The audio file is corrupted or could not be read.") from exc


class Transcriber:
    """Async Groq transcription client using the app's existing Groq credentials."""

    def __init__(self, settings: Settings, max_seconds: int):
        self.settings = settings
        self.max_seconds = max_seconds
        self.model = settings.voice_transcription_model
        self._client = None

    def _get_client(self):
        if not self.settings.llm_api_key.get_secret_value().strip():
            raise ServiceUnavailable("Voice transcription is not configured.")
        if self.settings.llm_base_url.rstrip("/") not in {
            "https://api.groq.com",
            "https://api.groq.com/openai/v1",
        }:
            raise ServiceUnavailable("Voice transcription requires the configured Groq endpoint.")
        if self._client is None:
            from groq import AsyncGroq

            s = self.settings
            self._client = AsyncGroq(
                api_key=s.llm_api_key.get_secret_value(),
                base_url=s.llm_base_url,
                timeout=s.llm_timeout_seconds,
                max_retries=s.llm_transport_retries,
            )
        return self._client

    async def transcribe(self, data: bytes) -> str:
        if not data:
            raise InvalidInput("The audio file is empty.")
        kind = sniff_format(data)
        if kind is None:
            raise InvalidInput("Unsupported audio format. Use WAV, WebM, OGG, FLAC, MP3 or M4A.")
        duration = _audio_duration(data)
        if duration <= 0:
            raise InvalidInput("The audio file contains no playable audio.")
        if duration > self.max_seconds:
            raise TranscriptionError(f"Audio is longer than {self.max_seconds} seconds.")

        started = time.monotonic()
        try:
            result = await self._get_client().audio.transcriptions.create(
                file=(f"recording.{kind}", data, _MIME_TYPES[kind]),
                model=self.model,
                response_format="verbose_json",
                temperature=0.0,
            )
        except AppError:
            raise
        except Exception as exc:
            status = getattr(exc, "status_code", None)
            name = type(exc).__name__.lower()
            log.warning("Groq transcription failed", extra={
                "model": self.model,
                "audio_bytes": len(data),
                "audio_format": kind,
                "provider_error_type": type(exc).__name__,
                "provider_status": status,
            })
            if status == 401 or status == 403 or "authentication" in name or "permission" in name:
                raise ModelError("Groq rejected the transcription request. Check the configured API key and access.") from exc
            if status == 429 or "ratelimit" in name:
                raise RateLimited("Transcription is temporarily rate limited. Try again shortly.") from exc
            if "timeout" in name or "timeout" in str(exc).lower():
                raise ModelTimeout("The transcription request timed out. Try again.") from exc
            if status == 400 or "badrequest" in name or "unprocessable" in name:
                raise TranscriptionError("The audio could not be processed. Try another recording.") from exc
            if status == 404:
                raise ServiceUnavailable("The configured transcription model is unavailable.") from exc
            if status is not None and status >= 500 or "connection" in name or "connecterror" in name:
                raise ServiceUnavailable("The transcription service is temporarily unavailable.") from exc
            raise TranscriptionError("The audio could not be transcribed.") from exc

        text = getattr(result, "text", None)
        if not isinstance(text, str):
            raise ServiceUnavailable("The transcription service returned an unexpected response.")
        text = " ".join(text.split())
        if not text:
            raise TranscriptionError("No speech was detected.")

        # Whisper exposes no_speech_prob in verbose segments. Reject only when every
        # reported segment strongly indicates silence; short/low-confidence speech
        # remains eligible for transcription.
        segments = getattr(result, "segments", None)
        if segments:
            probabilities = [getattr(segment, "no_speech_prob", None) for segment in segments]
            if probabilities and all(isinstance(p, (int, float)) and p >= 0.9 for p in probabilities):
                raise TranscriptionError("No clear speech was detected. Try speaking closer to the microphone.")

        log.info("Groq transcription completed", extra={
            "model": self.model,
            "audio_bytes": len(data),
            "audio_format": kind,
            "processing_seconds": round(time.monotonic() - started, 3),
        })
        return text

    async def close(self) -> None:
        if self._client is not None:
            await self._client.close()
            self._client = None
