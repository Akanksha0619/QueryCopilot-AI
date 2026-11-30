"""Provider-independent model layer: one adapter interface, one cached client per model."""
import json
import logging
import re
from typing import Protocol

from pydantic import BaseModel, Field, ValidationError

from app.agents.super_agent.planner import SuperAgentPlan, is_follow_up, resolve_output_type
from app.core.config import Settings
from app.core.exceptions import AppError, ModelError, ModelTimeout

log = logging.getLogger("llm")


class Generation(BaseModel):
    code: str = Field(max_length=60_000)
    explanation: str = Field("", max_length=4_000)


class LLM(Protocol):
    def model_id(self, kind: str) -> str: ...
    async def generate(self, kind: str, messages: list[tuple[str, str]]) -> Generation: ...
    async def plan(self, messages: list[tuple[str, str]]) -> SuperAgentPlan: ...


def parse_generation(raw: str) -> Generation:
    text = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", raw)
    try:
        return Generation.model_validate(json.loads(text))
    except (json.JSONDecodeError, ValidationError) as exc:
        raise ModelError("The model returned an unexpected response format.") from exc


class MockLLM:
    """Canned, deterministic output for development and tests. NOT a language model."""
    NOTE = "Mock provider: this is fixed sample output, not generated from your wording."

    def model_id(self, kind: str) -> str:
        return f"mock-{kind}"

    async def plan(self, messages) -> SuperAgentPlan:
        request = messages[-1][1].split("<current_request>")[-1].split("</current_request>")[0]
        selected = messages[-1][1].split("<selected_output>")[-1].split("</selected_output>")[0]
        previous = messages[-1][1].split("<last_output_type>")[-1].split("</last_output_type>")[0]
        output, _ = resolve_output_type(request, selected if selected != "none" else None,
                                        previous if previous != "none" else None)
        follow_up = bool(previous != "none" and is_follow_up(request))
        return SuperAgentPlan(intent="code", output_type=output, is_follow_up=follow_up)

    async def generate(self, kind, messages) -> Generation:
        request = messages[-1][1].split("<request>")[-1].lower()
        if kind == "python":
            code = ('def compound_interest(principal: float, rate: float, periods_per_year: int, years: float) -> float:\n'
                    '    """Return the final amount; rate is a decimal such as 0.05."""\n'
                    '    if periods_per_year <= 0:\n'
                    '        raise ValueError("periods_per_year must be positive")\n'
                    '    return principal * (1 + rate / periods_per_year) ** (periods_per_year * years)\n')
        elif "department" in request and "group" in request:
            code = ("SELECT d.name, COUNT(e.id) AS employee_count\nFROM demo.employees AS e\n"
                    "JOIN demo.departments AS d ON d.id = e.department_id\n"
                    "WHERE e.salary > 50000\nGROUP BY d.name")
        else:
            code = ("SELECT e.id, e.full_name, e.salary\nFROM demo.employees AS e\nWHERE e.salary > 50000")
        return Generation(code=code, explanation=self.NOTE)


class GroqLLM:
    """Shared async Groq client for Super Agent, SQL, and Python model requests."""

    API_BASE_URL = "https://api.groq.com"

    def __init__(self, settings: Settings):
        self.settings = settings
        self._client_instance = None

    def model_id(self, kind: str) -> str:
        return {
            "super_agent": self.settings.super_agent_model,
            "sql": self.settings.sql_generation_model,
            "python": self.settings.python_generation_model,
        }.get(kind, "")

    def _client(self):
        if not self.settings.llm_api_key.get_secret_value().strip():
            raise ModelError("LLM_API_KEY is not configured. Add a Groq API key before generating code.")
        if self.settings.llm_base_url.rstrip("/") != self.API_BASE_URL:
            raise ModelError("LLM_BASE_URL must use Groq's official endpoint: https://api.groq.com/openai/v1")
        if self._client_instance is None:
            from groq import AsyncGroq
            s = self.settings
            self._client_instance = AsyncGroq(
                api_key=s.llm_api_key.get_secret_value(), base_url=s.llm_base_url,
                timeout=s.llm_timeout_seconds, max_retries=s.llm_transport_retries)
        return self._client_instance

    async def generate(self, kind, messages) -> Generation:
        content = await self._complete(kind, messages)
        return parse_generation(content)

    async def plan(self, messages) -> SuperAgentPlan:
        content = await self._complete("super_agent", messages)
        text = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", content)
        try:
            return SuperAgentPlan.model_validate_json(text)
        except ValidationError as exc:
            raise ModelError("Groq returned an invalid Super Agent plan. Try again.") from exc

    async def _complete(self, kind: str, messages: list[tuple[str, str]]) -> str:
        model = self.model_id(kind)
        if not model:
            raise ModelError(f"The Groq {kind.replace('_', ' ')} model is not configured.")
        try:
            result = await self._client().chat.completions.create(
                model=model,
                messages=[{"role": {"human": "user", "ai": "assistant"}.get(role, role),
                           "content": content} for role, content in messages],
                max_completion_tokens=self.settings.llm_max_tokens)
        except AppError:
            raise
        except Exception as exc:
            name = type(exc).__name__.lower()
            status = getattr(exc, "status_code", None)
            detail = str(exc).lower()
            # Log only non-sensitive diagnostics; provider exception text may contain request details.
            log.warning("Groq request failed", extra={
                "workflow": kind, "model": model, "provider_error_type": type(exc).__name__,
                "provider_status": status})
            if "timeout" in name or "timeout" in detail:
                raise ModelTimeout("The model request timed out.") from exc
            if status == 401 or "authenticationerror" in name:
                raise ModelError("Groq rejected the API key. Check that LLM_API_KEY contains a Groq key with API access.") from exc
            if status == 403:
                if "model" in detail and ("blocked" in detail or "permission" in detail):
                    raise ModelError("Groq denied access to this model. Check organization and project model permissions in Groq Console.") from exc
                raise ModelError("Groq denied this request due to account or project permissions. Check API key permissions in Groq Console.") from exc
            if (status == 404 or "model_not_found" in detail or "does not exist" in detail
                    or "model has been decommissioned" in detail or "unsupported model" in detail):
                raise ModelError("The configured Groq model was not found or is unavailable to this account. Check the model ID and Groq console access.") from exc
            if status == 429 or "ratelimit" in name:
                raise ModelError("Groq is rate limiting requests. Try again shortly or check account limits.") from exc
            if status == 400 and ("unsupported parameter" in detail or "unsupported value" in detail):
                raise ModelError("The configured Groq model rejected a request parameter. Check model and API compatibility.") from exc
            if "connection" in name or "connecterror" in name:
                raise ModelError("Groq could not be reached. Check LLM_BASE_URL and network access.") from exc
            raise ModelError("The Groq request failed. Check provider availability and configuration.") from exc
        if not getattr(result, "choices", None):
            raise ModelError("Groq returned no completion choices. Try the request again.")
        content = result.choices[0].message.content
        if not content:
            raise ModelError("Groq returned an empty response. Try the request again.")
        return content


def build_llm(settings: Settings) -> LLM:
    return MockLLM() if settings.llm_provider == "mock" else GroqLLM(settings)
