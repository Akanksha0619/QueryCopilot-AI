import asyncio
from io import BytesIO
from types import SimpleNamespace

import pytest
from starlette.datastructures import UploadFile

from app.api.v1.endpoints.voice import transcribe
from app.core.exceptions import PayloadTooLarge, ServiceUnavailable, InvalidInput


class StubTranscriber:
    async def transcribe(self, data):
        return "recognized words"


def request(max_mb=1, transcriber=None):
    return SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(
        settings=SimpleNamespace(max_request_size_mb=max_mb),
        transcriber=transcriber or StubTranscriber(),
    )))


def wav_bytes():
    return b"RIFF" + b"\0" * 4 + b"WAVE" + b"audio payload"


def test_transcribe_endpoint_preserves_response_contract():
    upload = UploadFile(file=BytesIO(wav_bytes()), filename="speech.wav")
    assert asyncio.run(transcribe(request(), upload)) == {"text": "recognized words"}


@pytest.mark.parametrize("contents,expected", [
    (b"", InvalidInput),
    (b"not audio", InvalidInput),
])
def test_transcribe_endpoint_rejects_empty_and_invalid_uploads(contents, expected):
    upload = UploadFile(file=BytesIO(contents), filename="audio.wav")
    with pytest.raises(expected):
        asyncio.run(transcribe(request(), upload))


def test_transcribe_endpoint_rejects_oversized_upload():
    upload = UploadFile(file=BytesIO(wav_bytes()), filename="audio.wav")
    with pytest.raises(PayloadTooLarge):
        asyncio.run(transcribe(request(max_mb=0), upload))


def test_transcribe_endpoint_propagates_safe_provider_failure():
    class FailedTranscriber:
        async def transcribe(self, _):
            raise ServiceUnavailable("Transcription service is temporarily unavailable.")

    upload = UploadFile(file=BytesIO(wav_bytes()), filename="audio.wav")
    with pytest.raises(ServiceUnavailable):
        asyncio.run(transcribe(request(transcriber=FailedTranscriber()), upload))
