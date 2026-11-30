class AppError(Exception):
    """Expected failure with a message that is safe to show to the client."""
    status_code = 500
    code = "internal_error"

    def __init__(self, message: str = "An internal error occurred."):
        super().__init__(message)
        self.message = message


class InvalidInput(AppError):
    status_code, code = 422, "invalid_input"


class NotFound(AppError):
    status_code, code = 404, "not_found"


class Conflict(AppError):
    status_code, code = 409, "conflict"


class PayloadTooLarge(AppError):
    status_code, code = 413, "payload_too_large"


class RateLimited(AppError):
    status_code, code = 429, "rate_limited"


class ModelError(AppError):
    status_code, code = 502, "model_error"


class ModelTimeout(ModelError):
    status_code, code = 504, "model_timeout"


class SchemaUnavailable(AppError):
    status_code, code = 503, "schema_unavailable"


class TranscriptionError(AppError):
    status_code, code = 422, "transcription_failed"


class ServiceUnavailable(AppError):
    status_code, code = 503, "service_unavailable"
