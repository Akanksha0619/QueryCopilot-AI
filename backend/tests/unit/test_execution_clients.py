import pytest

from app.services.python_runner import PythonRunner, PythonRunnerError
from app.services.sql_executor import SqlExecutor


class FakeHTTPClient:
    def __init__(self):
        self.request = None

    async def post(self, path, json):
        self.request = (path, json)
        return FakeResponse()


class FakeResponse:
    def raise_for_status(self):
        return None

    def json(self):
        return {"status": "success", "stdout": "hello\n", "stderr": "", "exit_code": 0, "execution_time_ms": 2}


@pytest.mark.asyncio
async def test_python_runner_uses_authenticated_private_http_transport_without_local_execution():
    runner = PythonRunner("http://python-runner:8765", "x" * 40)
    assert str(runner._client.base_url) == "http://python-runner:8765/"
    assert runner._client.headers["Authorization"] == f"Bearer {'x' * 40}"
    await runner.close()

    runner = PythonRunner.__new__(PythonRunner)
    runner._client = FakeHTTPClient()
    result = await runner.run("print('hello')", "sample\n")
    assert result["stdout"] == "hello\n"
    assert runner._client.request == ("/run", {"code": "print('hello')", "stdin": "sample\n"})


@pytest.mark.asyncio
async def test_python_runner_rejects_malformed_response():
    runner = PythonRunner.__new__(PythonRunner)
    runner._client = FakeHTTPClient()
    runner._client.post = malformed_response
    with pytest.raises(PythonRunnerError, match="invalid response"):
        await runner.run("print('hello')", "")


async def malformed_response(path, json):
    class InvalidResponse(FakeResponse):
        def json(self):
            return {"status": "unexpected"}
    return InvalidResponse()


def test_sql_runner_refuses_any_database_other_than_dedicated_test_database():
    with pytest.raises(ValueError, match="codeagent_test"):
        SqlExecutor("postgresql+psycopg://user:pass@host:5432/app_db")
