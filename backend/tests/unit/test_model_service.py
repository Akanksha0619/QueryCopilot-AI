"""Groq request construction and provider error mapping without live credentials."""
import asyncio
import sys
import types

import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.core.exceptions import ModelError, ModelTimeout
from app.services.model_service import GroqLLM


class ProviderException(Exception):
    def __init__(self, status_code=None, message="provider error"):
        super().__init__(message)
        self.status_code = status_code


def stub_groq(monkeypatch, invoke=None):
    seen = {"client_count": 0, "requests": []}

    class FakeGroq:
        def __init__(self, **kwargs):
            seen["client_count"] += 1
            seen["client_kwargs"] = kwargs
            self.chat = types.SimpleNamespace(completions=types.SimpleNamespace(create=self.create))

        async def create(self, **kwargs):
            seen["requests"].append(kwargs)
            if invoke:
                return await invoke()
            return types.SimpleNamespace(choices=[types.SimpleNamespace(
                message=types.SimpleNamespace(content='{"code":"answer","explanation":"ok"}'))])

    package = types.ModuleType("groq")
    package.AsyncGroq = FakeGroq
    monkeypatch.setitem(sys.modules, "groq", package)
    return seen


def make_llm():
    return GroqLLM(Settings(
        llm_provider="groq", llm_base_url="https://api.groq.com/openai/v1",
        llm_api_key=SecretStr("test-secret"), super_agent_model="planner-model",
        sql_generation_model="sql-model", python_generation_model="python-model",
        llm_timeout_seconds=30, llm_transport_retries=2, llm_max_tokens=700))


def test_success_uses_groq_client_and_supported_completion_limit(monkeypatch):
    seen = stub_groq(monkeypatch)
    llm = make_llm()
    result = asyncio.run(llm.generate("sql", [("system", "rules"), ("human", "request {literal}")]))
    assert seen["client_count"] == 1
    assert seen["client_kwargs"] == {
        "api_key": "test-secret", "base_url": "https://api.groq.com/openai/v1",
        "timeout": 30, "max_retries": 2}
    request = seen["requests"][0]
    assert request["model"] == "sql-model"
    assert request["messages"][1]["role"] == "user"
    assert request["max_completion_tokens"] == 700 and "max_tokens" not in request
    assert "temperature" not in request and "top_p" not in request and "response_format" not in request
    assert request["messages"][1]["content"] == "request {literal}"
    assert result.code == "answer" and llm.model_id("super_agent") == "planner-model"


@pytest.mark.parametrize(("status", "message", "expected"), [
    (401, "unauthorized", "Groq rejected the API key"),
    (403, "forbidden", "account or project permissions"),
    (404, "model_not_found", "model was not found"),
    (400, "Unsupported parameter: temperature", "rejected a request parameter"),
    (429, "rate limited", "rate limiting"),
    (503, "server error", "Groq request failed"),
])
def test_provider_http_errors_are_sanitized(monkeypatch, status, message, expected):
    async def fail():
        raise ProviderException(status, message)

    stub_groq(monkeypatch, fail)
    with pytest.raises(ModelError) as raised:
        asyncio.run(make_llm().generate("python", [("system", "rules"), ("user", "request")]))
    assert expected in str(raised.value)
    assert "test-secret" not in str(raised.value)


def test_timeout_is_actionable(monkeypatch):
    class APITimeoutError(Exception):
        pass

    async def fail():
        raise APITimeoutError("timeout")

    stub_groq(monkeypatch, fail)
    with pytest.raises(ModelTimeout, match="timed out"):
        asyncio.run(make_llm().generate("python", [("system", "rules"), ("user", "request")]))


def test_connection_failure_is_actionable(monkeypatch):
    class APIConnectionError(Exception):
        pass

    async def fail():
        raise APIConnectionError("connection failed")

    stub_groq(monkeypatch, fail)
    with pytest.raises(ModelError, match="Groq could not be reached"):
        asyncio.run(make_llm().generate("sql", [("system", "rules"), ("user", "request")]))


def test_missing_key_fails_before_creating_sdk_client():
    llm = make_llm()
    llm.settings.llm_api_key = SecretStr("")
    with pytest.raises(ModelError, match="Groq API key"):
        asyncio.run(llm.generate("sql", [("system", "rules"), ("user", "request")]))


def test_super_agent_plan_uses_its_configured_model(monkeypatch):
    async def response():
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=types.SimpleNamespace(
            content='{"intent":"code","output_type":"sql","is_follow_up":false,"response":""}'))])

    seen = stub_groq(monkeypatch, response)
    plan = asyncio.run(make_llm().plan([("system", "rules"), ("user", "request")]))
    assert plan.intent == "code" and plan.output_type == "sql"
    assert seen["requests"][0]["model"] == "planner-model"
