import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.middleware import GatewayMiddleware
from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.core.logging import configure_logging
from app.core.ratelimit import SlidingWindowLimiter
from app.database.connection import create_sessions
from app.database.repository import Repository
from app.graph.checkpointer import open_checkpointer
from app.services.chat_service import ChatService
from app.services.model_service import build_llm
from app.voice.transcription import Transcriber
from app.workers.schema.schema_worker import SchemaWorker

log = logging.getLogger("api")
SCHEMA_REVISION = "0002"


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL is required")
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine, sessions = create_sessions(settings.database_url)
        async with open_checkpointer(settings.database_url) as checkpointer:
            schema = SchemaWorker(settings.metadata_database_url, settings.split(settings.approved_schemas),
                                  settings.split(settings.approved_tables))
            app.state.engine, app.state.settings = engine, settings
            app.state.repo = Repository(sessions)
            app.state.chat = ChatService(settings, app.state.repo, build_llm(settings), schema, checkpointer)
            from app.services.python_runner import PythonRunner
            from app.services.sql_executor import SqlExecutor
            app.state.python_runner = PythonRunner(
                settings.python_runner_url, settings.python_runner_token.get_secret_value())
            app.state.sql_executor = SqlExecutor(settings.sql_test_database_url) if settings.sql_test_database_url else None
            app.state.transcriber = Transcriber(settings, settings.max_audio_seconds)
            try:
                yield
            finally:
                await app.state.transcriber.close()
                await app.state.python_runner.close()
                if app.state.sql_executor is not None:
                    await app.state.sql_executor.close()
        await engine.dispose()

    app = FastAPI(title="Multi-Agent Code Generation API", version="1.0.0", lifespan=lifespan)
    app.add_middleware(GatewayMiddleware, max_bytes=settings.max_request_size_mb * 1024 * 1024,
                       limiter=SlidingWindowLimiter(settings.rate_limit_per_minute))
    app.add_middleware(CORSMiddleware, allow_origins=settings.split(settings.cors_origins),
                       allow_methods=["GET", "POST", "PATCH", "DELETE"], allow_headers=["Content-Type", "X-Request-ID"])
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.split(settings.allowed_hosts))
    app.include_router(api_router)

    def error(request: Request, status: int, code: str, message: str):
        return JSONResponse({"error": {"code": code, "message": message,
                                       "request_id": getattr(request.state, "request_id", "-")}}, status)

    @app.exception_handler(AppError)
    async def handle_app_error(request, exc: AppError):
        return error(request, exc.status_code, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def handle_validation(request, exc: RequestValidationError):
        fields = sorted({".".join(str(p) for p in e["loc"][1:]) or "body" for e in exc.errors()})
        return error(request, 422, "invalid_input", "Invalid request fields: " + ", ".join(fields))

    @app.exception_handler(Exception)
    async def handle_unexpected(request, exc: Exception):
        log.error("unhandled error", exc_info=exc)
        return error(request, 500, "internal_error", "An internal error occurred.")

    @app.get("/health", tags=["health"])
    async def health():
        return {"status": "ok"}

    @app.get("/health/ready", tags=["health"])
    async def ready(request: Request):
        try:
            async with request.app.state.engine.connect() as connection:
                revision = await connection.scalar(text("SELECT version_num FROM alembic_version"))
                await connection.execute(text("SELECT 1 FROM checkpoints LIMIT 0"))
        except Exception:
            return error(request, 503, "not_ready", "Database or migrations are not ready.")
        if revision != SCHEMA_REVISION:
            return error(request, 503, "not_ready", "Database migrations are out of date.")
        if not await request.app.state.python_runner.health():
            return error(request, 503, "not_ready", "The isolated Python runner is not ready.")
        return {"status": "ready"}

    return app
