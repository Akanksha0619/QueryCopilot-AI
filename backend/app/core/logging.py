import json
import logging
from contextvars import ContextVar

from app.security.pii_detection import redact

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        data = {"ts": self.formatTime(record), "level": record.levelname, "logger": record.name,
                "request_id": request_id_var.get(), "message": redact(record.getMessage())}
        for key in (
            "workflow", "model", "provider_error_type", "provider_status", "failure_category",
            "error_type", "audio_bytes", "audio_format", "processing_seconds",
        ):
            value = getattr(record, key, None)
            if value is not None:
                data[key] = value
        if record.exc_info:
            # Type only: exception text can echo user input or connection strings.
            data["error_type"] = record.exc_info[0].__name__
            tb = record.exc_info[2]
            while tb and tb.tb_next:
                tb = tb.tb_next
            if tb:
                data["location"] = f"{tb.tb_frame.f_code.co_filename}:{tb.tb_lineno}"
        return json.dumps(data)


def configure_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=level.upper(), handlers=[handler], force=True)
