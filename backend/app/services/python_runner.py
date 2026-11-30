"""Authenticated HTTP client for the separately sandboxed Python runner."""
import httpx
from pydantic import ValidationError

from app.api.v1.schemas import PythonRunOut


class PythonRunnerError(RuntimeError):
    """The isolated execution service could not return a valid result."""


class PythonRunner:
    def __init__(self, base_url: str, token: str):
        self._client = httpx.AsyncClient(
            base_url=base_url,
            headers={"Authorization": f"Bearer {token}"},
            timeout=httpx.Timeout(8.0, connect=1.0),
            limits=httpx.Limits(max_connections=8, max_keepalive_connections=4),
        )

    async def run(self, code: str, stdin: str) -> dict:
        try:
            response = await self._client.post("/run", json={"code": code, "stdin": stdin})
            response.raise_for_status()
            return PythonRunOut.model_validate(response.json()).model_dump()
        except (httpx.HTTPError, ValueError, ValidationError) as exc:
            raise PythonRunnerError("The isolated Python runner is unavailable or returned an invalid response.") from exc

    async def health(self) -> bool:
        try:
            response = await self._client.get("/health", timeout=2.0)
            response.raise_for_status()
            return response.json() == {"status": "ready"}
        except (httpx.HTTPError, ValueError):
            return False

    async def close(self) -> None:
        await self._client.aclose()
