from fastapi import APIRouter, File, Request, UploadFile

from app.api.v1.schemas import TranscriptOut
from app.voice.audio_validation import validate_audio

router = APIRouter(prefix="/voice", tags=["voice"])


@router.post("/transcribe", response_model=TranscriptOut)
async def transcribe(request: Request, file: UploadFile = File(...)):
    """Returns text only. The client submits it to POST /chat, so voice and text share one pipeline."""
    max_bytes = request.app.state.settings.max_request_size_mb * 1024 * 1024
    try:
        data = await file.read(max_bytes + 1)
    finally:
        await file.close()
    validate_audio(data, max_bytes)
    