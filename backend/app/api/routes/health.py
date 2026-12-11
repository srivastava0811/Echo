"""Health and non-secret runtime configuration status endpoint."""

from datetime import datetime, timezone

from fastapi import APIRouter, Request
from pydantic import BaseModel

from app.core.config import Settings
from app.database.base import RecordingRepository

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    """Public non-secret backend health and Phase 1/2 capability status."""

    status: str
    app_name: str
    version: str
    environment: str
    database_status: str
    recording_count: int
    workflow_count: int = 0
    execution_count: int = 0
    ai_configured: bool = False
    ai_model: str | None = None
    playwright_browser: str = "chromium"
    allowed_demo_origins: list[str]
    allowed_execution_origins: list[str] = []
    max_recording_payload_bytes: int
    max_recording_events: int
    timestamp: datetime


@router.get("/health", response_model=HealthResponse)
def get_health(request: Request) -> HealthResponse:
    """Return service health, database connectivity, and non-secret capability status."""
    settings: Settings = request.app.state.settings
    repository: RecordingRepository = request.app.state.repository
    db_ok = repository.health_check()
    recording_count = repository.count() if db_ok else 0

    workflow_repo = getattr(request.app.state, "workflow_repo", None)
    execution_repo = getattr(request.app.state, "execution_repo", None)
    workflow_count = workflow_repo.count() if db_ok and workflow_repo else 0
    execution_count = (
        len(execution_repo.list_summaries()) if db_ok and execution_repo else 0
    )

    return HealthResponse(
        status="ok" if db_ok else "degraded",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        database_status="connected" if db_ok else "unavailable",
        recording_count=recording_count,
        workflow_count=workflow_count,
        execution_count=execution_count,
        ai_configured=bool(settings.gemini_api_key.strip()),
        ai_model=settings.gemini_model,
        playwright_browser=settings.playwright_browser,
        allowed_demo_origins=settings.allowed_demo_origins,
        allowed_execution_origins=settings.allowed_execution_origins,
        max_recording_payload_bytes=settings.max_recording_payload_bytes,
        max_recording_events=settings.max_recording_events,
        timestamp=datetime.now(timezone.utc),
    )
