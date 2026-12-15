"""Echo FastAPI application entrypoint and lifecycle management."""

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.analytics.analytics_service import AnalyticsService
from app.api.router import api_v1_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.database.execution_repository import (
    SQLiteExecutionRepository,
    SQLiteGenerationRepository,
    SQLiteRunEventRepository,
    SQLiteSnapshotRepository,
)
from app.database.phase3_repository import (
    SQLiteRecoveryRepository,
    SQLiteReportRepository,
)
from app.database.phase4_repository import (
    SQLiteMonitorRepository,
    SQLiteNotificationRepository,
)
from app.database.sqlite_repository import SQLiteRecordingRepository
from app.database.workflow_repository import SQLiteWorkflowRepository
from app.engine.browser_manager import BrowserManager
from app.monitoring.monitor_manager import MonitoringManager
from app.notifications.notification_manager import NotificationManager
from app.orchestrator.events import RunEventManager
from app.orchestrator.orchestrator import EchoOrchestrator
from app.orchestrator.state import RunControlRegistry
from app.providers.llm.base import BaseLLMProvider
from app.scheduling.scheduler import EchoScheduler
from app.security.origin_guard import RequestOriginMiddleware
from app.security.payload_guard import PayloadSizeLimitMiddleware


def create_app(
    settings: Settings | None = None,
    provider_override: BaseLLMProvider | None = None,
) -> FastAPI:
    """Construct and configure the Echo FastAPI application."""
    active_settings = settings or get_settings()
    configure_logging(active_settings.log_level)
    logger = get_logger("echo.main")

    db_path = active_settings.resolved_sqlite_path
    repository = SQLiteRecordingRepository(db_path)
    workflow_repo = SQLiteWorkflowRepository(db_path)
    generation_repo = SQLiteGenerationRepository(db_path)
    execution_repo = SQLiteExecutionRepository(db_path)
    snapshot_repo = SQLiteSnapshotRepository(db_path)
    run_event_repo = SQLiteRunEventRepository(db_path)
    recovery_repo = SQLiteRecoveryRepository(db_path)
    report_repo = SQLiteReportRepository(db_path)
    monitor_repo = SQLiteMonitorRepository(db_path)
    notification_repo = SQLiteNotificationRepository(db_path)

    event_manager = RunEventManager(run_event_repo)
    run_control = RunControlRegistry()
    browser_manager = BrowserManager(
        action_timeout_ms=active_settings.playwright_action_timeout_ms,
        navigation_timeout_ms=active_settings.playwright_navigation_timeout_ms,
    )
    orchestrator = EchoOrchestrator(
        settings=active_settings,
        recording_repo=repository,
        workflow_repo=workflow_repo,
        generation_repo=generation_repo,
        execution_repo=execution_repo,
        snapshot_repo=snapshot_repo,
        recovery_repo=recovery_repo,
        report_repo=report_repo,
        event_manager=event_manager,
        run_control=run_control,
        browser_manager=browser_manager,
        provider_override=provider_override,
    )
    notification_manager = NotificationManager(notification_repo)
    analytics_service = AnalyticsService(db_path)

    monitoring_manager_holder: list[MonitoringManager] = []

    async def _scheduler_dispatch(monitor_id: str, scheduled_for, dispatch_key):
        if monitoring_manager_holder:
            await monitoring_manager_holder[0].dispatch_scheduled_monitor(
                monitor_id, scheduled_for, dispatch_key
            )

    scheduler = EchoScheduler(
        monitor_repo=monitor_repo,
        dispatch_callback=_scheduler_dispatch,
        enabled=active_settings.enable_scheduler,
    )
    monitoring_manager = MonitoringManager(
        settings=active_settings,
        monitor_repo=monitor_repo,
        workflow_repo=workflow_repo,
        execution_repo=execution_repo,
        orchestrator=orchestrator,
        notification_manager=notification_manager,
        event_manager=event_manager,
        scheduler=scheduler,
    )
    monitoring_manager_holder.append(monitoring_manager)

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI) -> AsyncIterator[None]:
        repository.initialize()
        workflow_repo.initialize()
        generation_repo.initialize()
        execution_repo.initialize()
        snapshot_repo.initialize()
        run_event_repo.initialize()
        recovery_repo.initialize()
        report_repo.initialize()
        monitor_repo.initialize()
        notification_repo.initialize()
        monitoring_manager.reconcile_authorizations()
        scheduler.start()
        reconciled = await scheduler.reconcile_on_startup()
        logger.info(
            "Echo backend initialized",
            extra={
                "environment": active_settings.app_env,
                "db_path": str(db_path),
                "ai_configured": bool(active_settings.gemini_api_key.strip()),
                "scheduler_running": scheduler.is_running,
                "reconciled_monitors": len(reconciled),
            },
        )
        yield
        scheduler.shutdown()
        await browser_manager.shutdown()
        logger.info("Echo backend shutting down")

    app = FastAPI(
        title=active_settings.app_name,
        version=active_settings.app_version,
        description="Echo recording ingestion, agentic workflow generation, and deterministic Playwright execution API.",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url=f"{active_settings.api_v1_prefix}/openapi.json",
        lifespan=lifespan,
    )

    app.state.settings = active_settings
    app.state.repository = repository
    app.state.workflow_repo = workflow_repo
    app.state.generation_repo = generation_repo
    app.state.execution_repo = execution_repo
    app.state.snapshot_repo = snapshot_repo
    app.state.run_event_repo = run_event_repo
    app.state.recovery_repo = recovery_repo
    app.state.report_repo = report_repo
    app.state.monitor_repo = monitor_repo
    app.state.notification_repo = notification_repo
    app.state.notification_manager = notification_manager
    app.state.monitoring_manager = monitoring_manager
    app.state.scheduler = scheduler
    app.state.analytics_service = analytics_service
    app.state.event_manager = event_manager
    app.state.run_control = run_control
    app.state.browser_manager = browser_manager
    app.state.orchestrator = orchestrator

    app.add_middleware(
        RequestOriginMiddleware,
        allowed_origins=active_settings.cors_allow_origins,
        allow_origin_regex=active_settings.cors_allow_origin_regex,
    )
    app.add_middleware(
        PayloadSizeLimitMiddleware,
        max_bytes=active_settings.max_recording_payload_bytes,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=active_settings.cors_allow_origins,
        allow_origin_regex=active_settings.cors_allow_origin_regex,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )

    register_exception_handlers(app)
    app.include_router(api_v1_router, prefix=active_settings.api_v1_prefix)
    return app


app = create_app()
