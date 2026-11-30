import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

OutputType = Literal["sql", "python"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PythonRunIn(Strict):
    code: str = Field(min_length=1, max_length=50_000)
    stdin: str = Field("", max_length=10_000)


class PythonRunOut(BaseModel):
    status: Literal["success", "failed", "timed_out", "output_limit", "rejected"]
    stdout: str = ""
    stderr: str = ""
    error: str | None = None
    exit_code: int | None = None
    execution_time_ms: int = 0
    validation: "ValidationOut | None" = None


class SqlRunIn(Strict):
    query: str = Field(min_length=1, max_length=20_000)
    parameters: dict[str, str | int | float | bool | None] = Field(default_factory=dict, max_length=50)

    @field_validator("parameters")
    @classmethod
    def valid_parameter_names(cls, value):
        import re

        if any(not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,62}", key) for key in value):
            raise ValueError("SQL parameter names must be simple identifiers.")
        if any(isinstance(item, str) and len(item) > 10_000 for item in value.values()):
            raise ValueError("SQL string parameters are too large.")
        return value


class SqlRunOut(BaseModel):
    status: Literal["success", "failed", "timed_out", "rejected"]
    columns: list[str] = []
    rows: list[list[object]] = []
    row_count: int = 0
    execution_time_ms: int = 0
    truncated: bool = False
    error: str | None = None
    validation: "ValidationOut | None" = None


class AIEditIn(Strict):
    conversation_id: uuid.UUID
    message_id: uuid.UUID
    instruction: str = Field(min_length=1, max_length=2_000)
    current_code: str = Field(min_length=1, max_length=50_000)
    idempotency_key: str = Field(pattern=r"^[A-Za-z0-9-]{8,64}$")


class AIEditOut(BaseModel):
    status: Literal["approved", "failed", "blocked", "clarification", "error", "conversation"]
    code: str | None = None
    output_type: OutputType | None = None
    message: str
    validation: "ValidationOut | None" = None
    retry_count: int = 0


class SaveCodeIn(Strict):
    code: str = Field(min_length=1, max_length=50_000)


class SaveCodeOut(BaseModel):
    message_id: str
    edited_code: str


class ChatIn(Strict):
    conversation_id: uuid.UUID
    message: str = Field(min_length=1, max_length=20_000)
    requested_output: OutputType | None = None
    input_mode: Literal["text", "voice"] = "text"
    idempotency_key: str = Field(pattern=r"^[A-Za-z0-9-]{8,64}$")


class ValidationIssue(BaseModel):
    code: str
    message: str
    line: int | None = None


class ValidationOut(BaseModel):
    passed: bool
    errors: list[ValidationIssue] = []
    warnings: list[ValidationIssue] = []
    checks: list[str] = []
    note: str = ""


PythonRunOut.model_rebuild()
SqlRunOut.model_rebuild()
AIEditOut.model_rebuild()


class ChatOut(BaseModel):
    conversation_id: str
    request_id: str
    user_message_id: str
    assistant_message_id: str
    status: Literal["approved", "failed", "blocked", "clarification", "error", "conversation"]
    output_type: OutputType | None
    message: str
    code: str | None
    validation: ValidationOut | None
    retry_count: int
    policy_reasons: list[str] = []
    error_code: str | None = None


class ConversationCreate(Strict):
    title: str | None = Field(None, max_length=200)


class ConversationUpdate(Strict):
    title: str = Field(min_length=1, max_length=200)

    @field_validator("title")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("title cannot be blank")
        return value.strip()


class ConversationOut(BaseModel):
    id: str
    title: str
    status: str
    created_at: datetime
    updated_at: datetime


class MessageOut(BaseModel):
    id: str
    role: Literal["user", "assistant"]
    content: str
    requested_output: OutputType | None
    generated_code: str | None
    edited_code: str | None = None
    ai_edited_code: str | None = None
    validation_status: str | None
    metadata: dict
    created_at: datetime


class TranscriptOut(BaseModel):
    text: str
