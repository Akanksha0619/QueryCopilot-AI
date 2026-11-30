from app.core.exceptions import InvalidInput, PayloadTooLarge


def sniff_format(data: bytes) -> str | None:
    """Identify the container from its content, not the client-supplied name or MIME type."""
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "wav"
    if data[:4] == b"\x1aE\xdf\xa3":
        return "webm"
    if data[:4] == b"OggS":
        return "ogg"
    if data[:4] == b"fLaC":
        return "flac"
    if data[:3] == b"ID3" or (len(data) > 1 and data[0] == 0xFF and data[1] & 0xE0 == 0xE0):
        return "mp3"
    if data[4:8] == b"ftyp":
        return "mp4"
    return None


def validate_audio(data: bytes, max_bytes: int) -> str:
    if not data:
        raise InvalidInput("The audio file is empty.")
    if len(data) > max_bytes:
        raise PayloadTooLarge("The audio file is too large.")
    kind = sniff_format(data)
    if kind is None:
        raise InvalidInput("Unsupported audio format. Use WAV, WebM, OGG, FLAC, MP3 or M4A.")
    return kind
