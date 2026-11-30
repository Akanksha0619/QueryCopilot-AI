"""Pure ASGI middleware (no framework dependency): request id, size limit, rate limit, safe headers."""
import json
import re
import uuid

from app.core.logging import request_id_var
from app.core.ratelimit import SlidingWindowLimiter

_VALID_ID = re.compile(r"^[A-Za-z0-9-]{8,64}$")


class GatewayMiddleware:
    def __init__(self, app, *, max_bytes: int, limiter: SlidingWindowLimiter):
        self.app, self.max_bytes, self.limiter = app, max_bytes, limiter

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = {k.decode().lower(): v.decode("latin-1") for k, v in scope["headers"]}
        supplied = headers.get("x-request-id", "")
        request_id = supplied if _VALID_ID.match(supplied) else str(uuid.uuid4())
        scope.setdefault("state", {})["request_id"] = request_id
        token = request_id_var.set(request_id)

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                message["headers"] = [*message.get("headers", []), (b"x-request-id", request_id.encode()),
                                      (b"x-content-type-options", b"nosniff"), (b"cache-control", b"no-store")]
            await send(message)

        async def reject(status, code, text):
            body = json.dumps({"error": {"code": code, "message": text, "request_id": request_id}}).encode()
            await send_with_headers({"type": "http.response.start", "status": status,
                                     "headers": [(b"content-type", b"application/json")]})
            await send({"type": "http.response.body", "body": body})

        try:
            # Only model-backed POSTs are limited. The key is the socket peer; forwarded headers are not trusted.
            if scope["method"] == "POST" and scope["path"] in (
                "/api/v1/chat", "/api/v1/voice/transcribe", "/api/v1/execution/ai-edit",
                "/api/v1/execution/python", "/api/v1/execution/sql",
            ):
                if not self.limiter.allow((scope.get("client") or ("unknown",))[0]):
                    return await reject(429, "rate_limited", "Too many requests. Wait a moment and try again.")
            chunks, size = [], 0
            while True:  # buffer with a hard cap, including chunked uploads without Content-Length
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                chunks.append(message.get("body", b""))
                size += len(chunks[-1])
                if size > self.max_bytes:
                    return await reject(413, "payload_too_large", "The request body is too large.")
                if not message.get("more_body"):
                    break
            replayed = False

            async def replay():
                nonlocal replayed
                if replayed:
                    return await receive()
                replayed = True
                return {"type": "http.request", "body": b"".join(chunks), "more_body": False}

            await self.app(scope, replay, send_with_headers)
        finally:
            request_id_var.reset(token)
