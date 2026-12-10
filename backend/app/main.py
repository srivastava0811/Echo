"""Echo FastAPI application entrypoint and lifecycle management."""

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_v1_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.database.sqlite_repository import SQLiteRecordingRepository
from app.security.payload_guard import PayloadSizeLimitMiddleware


def create_app(settings: Settings | None = None) -> FastAPI:
    """Construct and configure the Echo FastAPI application."""
    active_settings = settings or get_settings()
    configure_logging(active_settings.log_level)
    logger = get_logger("echo.main")

    repository = SQLiteRecordingRepository(active_settings.resolved_sqlite_path)

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI) -> AsyncIterator[None]:
        repository.initialize()
        logger.info(
            "Echo backend initialized",
            extra={
                "environment": active_settings.app_env,
                "db_path": str(active_settings.resolved_sqlite_path),
            },
        )
        yield
        logger.info("Echo backend shutting down")

    app = FastAPI(
        title=active_settings.app_name,
        version=active_settings.app_version,
        description="Echo Phase 1 recording ingestion, sanitization, and schema validation API.",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url=f"{active_settings.api_v1_prefix}/openapi.json",
        lifespan=lifespan,
    )

    app.state.settings = active_settings
    app.state.repository = repository

    app.add_middleware(
        PayloadSizeLimitMiddleware,
        max_bytes=active_settings.max_recording_payload_bytes,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=active_settings.cors_allow_origins,
        allow_origin_regex=active_settings.cors_allow_origin_regex,
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )

    register_exception_handlers(app)
    app.include_router(api_v1_router, prefix=active_settings.api_v1_prefix)
    return app


app = create_app()
