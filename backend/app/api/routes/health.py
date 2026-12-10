"""Health and non-secret runtime configuration status endpoint."""

from datetime import datetime, timezone

from fastapi import APIRouter, Request
from pydantic import BaseModel

from app.core.config import Settings
from app.database.base import RecordingRepository

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    """Public non-secret backend health and Phase 1 capability status."""

    status: str
    app_name: str
    version: str
    environment: str
    database_status: str
    recording_count: int
    allowed_demo_origins: list[str]
    max_recording_payload_bytes: int
    max_recording_events: int
    timestamp: datetime


@router.get("/health", response_model=HealthResponse)
def get_health(request: Request) -> HealthResponse:
    """Return service health, database connectivity, and non-secret Phase 1 limits."""
    settings: Settings = request.app.state.settings
    repository: RecordingRepository = request.app.state.repository
    db_ok = repository.health_check()
    recording_count = repository.count() if db_ok else 0

    return HealthResponse(
        status="ok" if db_ok else "degraded",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        database_status="connected" if db_ok else "unavailable",
        recording_count=recording_count,
        allowed_demo_origins=settings.allowed_demo_origins,
        max_recording_payload_bytes=settings.max_recording_payload_bytes,
        max_recording_events=settings.max_recording_events,
        timestamp=datetime.now(timezone.utc),
    )
