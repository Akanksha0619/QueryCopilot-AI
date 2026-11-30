"""Central, validated settings read from environment variables."""
import os
from functools import lru_cache
from typing import Literal
from urllib.parse import unquote, urlsplit

from pydantic import BaseModel, Field, SecretStr, field_validator


class Settings(BaseModel):
    app_env: str = "development"
    log_level: str = "INFO"
    database_url: str = ""
    metadata_database_url: str = ""
    approved_schemas: str = "demo"
    approved_tables: str = ""  # optional "schema.table" list; empty = all tables in approved schemas
    cors_origins: str = "http://localhost:3000"
    allowed_hosts: str = "localhost,127.0.0.1"  # blocks DNS rebinding against this unauthenticated API
    # Real provider is the default. Missing endpoint/model configuration is reported
    # on generation requests, so the UI and API can still start and explain setup.
    llm_provider: Literal["mock", "groq"] = "groq"
    llm_base_url: str = "https://api.groq.com"
    llm_api_key: SecretStr = SecretStr("")
    super_agent_model: str = ""
    sql_generation_model: str = ""
    python_generation_model: str = ""
    llm_timeout_seconds: float = Field(60, gt=0)
    llm_max_tokens: int = Field(1500, gt=0, le=16000)
    llm_transport_retries: int = Field(1, ge=0, le=5)
    voice_transcription_model: str = "whisper-large-v3"
    # This URL is deliberately separate from DATABASE_URL and restricted to the
    # dedicated synthetic database name. There is no fallback to the app DB.
    sql_test_database_url: str = ""
    python_runner_url: str = "http://python-runner:8765"
    python_runner_token: SecretStr = SecretStr("local-development-runner-token-32-bytes")
    max_agent_retries: int = Field(2, ge=0, le=5)
    max_request_size_mb: int = Field(10, gt=0, le=50)
    max_input_chars: int = Field(4000, gt=0)
    max_audio_seconds: int = Field(120, gt=0)
    rate_limit_per_minute: int = Field(30, gt=0)
    request_stale_seconds: int = Field(600, gt=0)

    @field_validator("llm_provider", mode="before")
    @classmethod
    def _reject_removed_provider(cls, value):
        if value == "openai_compatible":
            raise ValueError("OpenAI-compatible generation was removed. Update .env to LLM_PROVIDER=groq and use a Groq API key.")
        return value

    @field_validator("sql_test_database_url")
    @classmethod
    def _restrict_execution_database(cls, value: str) -> str:
        if value:
            parsed = urlsplit(value)
            database = unquote(parsed.path.lstrip("/")).split("/", 1)[0]
            if database != "codeagent_test" or parsed.hostname != "sql-test-db":
                raise ValueError("SQL_TEST_DATABASE_URL must target codeagent_test on the dedicated sql-test-db service.")
        return value

    @field_validator("python_runner_url")
    @classmethod
    def _restrict_python_runner_url(cls, value: str) -> str:
        parsed = urlsplit(value)
        if parsed.scheme != "http" or parsed.hostname != "python-runner" or parsed.port != 8765:
            raise ValueError("PYTHON_RUNNER_URL must target the private python-runner service on port 8765.")
        return value.rstrip("/")

    @field_validator("python_runner_token")
    @classmethod
    def _require_runner_token(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < 32:
            raise ValueError("PYTHON_RUNNER_TOKEN must contain at least 32 characters.")
        return value

    @staticmethod
    def split(value: str) -> list[str]:
        return [v.strip() for v in value.split(",") if v.strip()]

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> "Settings":
        source = os.environ if env is None else env
        return cls(**{n: source[n.upper()] for n in cls.model_fields if source.get(n.upper())})


@lru_cache
def get_settings() -> Settings:
    return Settings.from_env()
