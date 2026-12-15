"""Health and non-secret runtime configuration status endpoint."""

from datetime import datetime, timezone
from pathlib import Path
import asyncio

from fastapi import APIRouter, Request
from pydantic import BaseModel

from app.core.config import Settings
from app.database.base import RecordingRepository

router = APIRouter(tags=["health"])


@router.get("/readiness")
async def readiness(request: Request) -> dict:
    """Probe local components explicitly; configured AI is never labeled operational."""
    import httpx
    from playwright.async_api import async_playwright
    from app.engine.recovery.scoring import _try_get_embedder
    settings = request.app.state.settings
    statuses = {"backend": "available", "database": "available" if request.app.state.repository.health_check() else "unavailable",
        "scheduler": "available" if request.app.state.scheduler.is_running else "unavailable",
        "ai_provider": "configured_but_unverified" if settings.gemini_api_key.strip() else "unavailable",
        "extension_build": "available" if (Path(__file__).resolve().parents[4] / "extension/dist/manifest.json").exists() else "unavailable"}
    async def probe(name, url):
        try:
            async with httpx.AsyncClient(timeout=3, trust_env=False) as client:
                response = await client.get(url)
                statuses[name] = "available" if response.is_success else "unavailable"
        except Exception:
            statuses[name] = "unavailable"
    await asyncio.gather(probe("frontend", settings.frontend_origins[0] if settings.frontend_origins else "http://127.0.0.1:3100"),
        probe("demo_website", settings.allowed_demo_origins[0] + "/api/lab/state" if settings.allowed_demo_origins else "http://127.0.0.1:8080/api/lab/state"))
    try:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=True)
            await browser.close()
        statuses["chromium"] = "available"
    except Exception:
        statuses["chromium"] = "unavailable"
    statuses["local_embeddings"] = "available" if await asyncio.to_thread(_try_get_embedder) is not None else "optional_dependency_unavailable"
    return {"components": statuses, "ai_note": "No paid request was made. Run the explicit live demo verification to test provider connectivity.",
        "monitoring_note": "Scheduled monitoring requires the backend and host machine to remain running."}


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
