import asyncio
from types import SimpleNamespace

import pytest

from app.core.config import Settings
from app.core.exceptions import (
    InvalidInput,
    ModelError,
    ModelTimeout,
    PayloadTooLarge,
    RateLimited,
    ServiceUnavailable,
    TranscriptionError,
)
from app.voice import transcription
from app.voice.audio_validation import validate_audio
from app.voice.transcription import Transcriber


class FakeClient:
    def __init__(self, result=None, error=None):
        self.result, self.error, self.closed = result, error, False
        self.audio = SimpleNamespace(transcriptions=SimpleNamespace(create=self.create))

    async def create(self, **kwargs):
        self.kwargs = kwargs
        if self.error:
            raise self.error
        return self.result

    async def close(self):
        self.closed = True


def make_transcriber(monkeypatch, result=None, error=None, duration=1):
    monkeypatch.setattr(transcription, "_audio_duration", lambda _: duration)
    service = Transcriber(Settings(llm_api_key="test-key"), max_seconds=120)
    client = FakeClient(result, error)
    service._client = client
    return service, client


def test_supported_language_transcripts_are_returned(monkeypatch):
    for spoken_text in ("नमस्ते, मेरा नाम सीमा है।", "Hello, my name is Sam.", "Kal meeting at ten baje hai."):
        service, client = make_transcriber(monkeypatch, SimpleNamespace(text=spoken_text, segments=[]))
        assert asyncio.run(service.transcribe(b"RIFF" + b"\0" * 4 + b"WAVE")) == spoken_text
        assert client.kwargs["model"] == "whisper-large-v3"
        assert client.kwargs["temperature"] == 0.0
        assert "language" not in client.kwargs  # Whisper detects language automatically.
        assert client.kwargs["response_format"] == "verbose_json"


def test_empty_unsupported_and_corrupt_audio_rejected(monkeypatch):
    service, _ = make_transcriber(monkeypatch, SimpleNamespace(text="ok", segments=[]))
    with pytest.raises(InvalidInput):
        asyncio.run(service.transcribe(b""))
    with pytest.raises(InvalidInput):
        validate_audio(b"not an audio file", 1024)
    monkeypatch.setattr(transcription, "_audio_duration", lambda _: (_ for _ in ()).throw(InvalidInput("bad")))
    with pytest.raises(InvalidInput):
        asyncio.run(service.transcribe(b"RIFF" + b"\0" * 4 + b"WAVE"))


def test_empty_transcript_and_silence_metadata_rejected(monkeypatch):
    for response in (
        SimpleNamespace(text=" \n", segments=[]),
        SimpleNamespace(text="thanks for watching", segments=[SimpleNamespace(no_speech_prob=0.97)]),
    ):
        service, _ = make_transcriber(monkeypatch, response)
        with pytest.raises(TranscriptionError):
            asyncio.run(service.transcribe(b"RIFF" + b"\0" * 4 + b"WAVE"))


def test_short_valid_speech_not_rejected_for_low_confidence_metadata(monkeypatch):
    service, _ = make_transcriber(
        monkeypatch,
        SimpleNamespace(text="Yes.", segments=[SimpleNamespace(no_speech_prob=0.42)]),
    )
    assert asyncio.run(service.transcribe(b"RIFF" + b"\0" * 4 + b"WAVE")) == "Yes."


def test_size_duration_and_provider_response_validation(monkeypatch):
    with pytest.raises(PayloadTooLarge):
        validate_audio(b"RIFF" + b"\0" * 4 + b"WAVE", 4)
    service, _ = make_transcriber(monkeypatch, SimpleNamespace(text="ok", segments=[]), duration=121)
    with pytest.raises(TranscriptionError):
        asyncio.run(service.transcribe(b"RIFF" + b"\0" * 4 + b"WAVE"))
    service, _ = make_transcriber(monkeypatch, SimpleNamespace(segments=[]))
    with pytest.raises(ServiceUnavailable):
        asyncio.run(service.transcribe(b"RIFF" + b"\0" * 4 + b"WAVE"))


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (type("AuthenticationError", (Exception,), {"status_code": 401})("private"), ModelError),
        (type("RateLimitError", (Exception,), {"status_code": 429})("private"), RateLimited),
        (TimeoutError("private"), ModelTimeout),
        (type("APIConnectionError", (Exception,), {})("private"), ServiceUnavailable),
    ],
)
def test_provider_errors_are_mapped_safely(monkeypatch, error, expected):
    service, _ = make_transcriber(monkeypatch, error=error)
    with pytest.raises(expected) as raised:
        asyncio.run(service.transcribe(b"RIFF" + b"\0" * 4 + b"WAVE"))
    assert str(error) not in str(raised.value)


def test_client_cleanup(monkeypatch):
    service, client = make_transcriber(monkeypatch)
    asyncio.run(service.close())
    assert client.closed
    assert service._client is None
