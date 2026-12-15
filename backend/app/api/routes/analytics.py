"""Deterministic operational analytics endpoints derived strictly from SQLite."""

from fastapi import APIRouter, Query, Request

from app.schemas.analytics import (
    AnalyticsDashboardResponse,
    AnalyticsSummaryMetrics,
    AnalyticsTimeRange,
    DiscoveryTrendBucket,
    ExecutionActivityBucket,
    RecoveryPerformanceBucket,
    WorkflowPerformanceRow,
)

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/dashboard", response_model=AnalyticsDashboardResponse)
def get_analytics_dashboard(
    request: Request,
    time_range: AnalyticsTimeRange = Query(default="30d", alias="range"),
    workflow_id: str | None = Query(default=None),
    monitor_id: str | None = Query(default=None),
    trigger_type: str | None = Query(default=None),
) -> AnalyticsDashboardResponse:
    """Return full aggregated metrics and chart datasets."""
    return request.app.state.analytics_service.get_dashboard(
        time_range=time_range,
        workflow_id=workflow_id,
        monitor_id=monitor_id,
        trigger_type=trigger_type,
    )


@router.get("/summary", response_model=AnalyticsSummaryMetrics)
def get_analytics_summary(
    request: Request,
    time_range: AnalyticsTimeRange = Query(default="30d", alias="range"),
    workflow_id: str | None = Query(default=None),
    monitor_id: str | None = Query(default=None),
    trigger_type: str | None = Query(default=None),
) -> AnalyticsSummaryMetrics:
    return request.app.state.analytics_service.get_dashboard(
        time_range=time_range,
        workflow_id=workflow_id,
        monitor_id=monitor_id,
        trigger_type=trigger_type,
    ).summary


@router.get("/execution-activity", response_model=list[ExecutionActivityBucket])
def get_execution_activity(
    request: Request,
    time_range: AnalyticsTimeRange = Query(default="30d", alias="range"),
    workflow_id: str | None = Query(default=None),
    monitor_id: str | None = Query(default=None),
    trigger_type: str | None = Query(default=None),
) -> list[ExecutionActivityBucket]:
    return request.app.state.analytics_service.get_dashboard(
        time_range=time_range,
        workflow_id=workflow_id,
        monitor_id=monitor_id,
        trigger_type=trigger_type,
    ).execution_activity


@router.get("/recovery-performance", response_model=list[RecoveryPerformanceBucket])
def get_recovery_performance(
    request: Request,
    time_range: AnalyticsTimeRange = Query(default="30d", alias="range"),
    workflow_id: str | None = Query(default=None),
    monitor_id: str | None = Query(default=None),
    trigger_type: str | None = Query(default=None),
) -> list[RecoveryPerformanceBucket]:
    return request.app.state.analytics_service.get_dashboard(
        time_range=time_range,
        workflow_id=workflow_id,
        monitor_id=monitor_id,
        trigger_type=trigger_type,
    ).recovery_performance


@router.get("/discoveries", response_model=list[DiscoveryTrendBucket])
def get_monitoring_discoveries(
    request: Request,
    time_range: AnalyticsTimeRange = Query(default="30d", alias="range"),
    workflow_id: str | None = Query(default=None),
    monitor_id: str | None = Query(default=None),
    trigger_type: str | None = Query(default=None),
) -> list[DiscoveryTrendBucket]:
    return request.app.state.analytics_service.get_dashboard(
        time_range=time_range,
        workflow_id=workflow_id,
        monitor_id=monitor_id,
        trigger_type=trigger_type,
    ).discovery_trends


@router.get("/workflows", response_model=list[WorkflowPerformanceRow])
def get_workflow_performance(
    request: Request,
    time_range: AnalyticsTimeRange = Query(default="30d", alias="range"),
    workflow_id: str | None = Query(default=None),
    monitor_id: str | None = Query(default=None),
    trigger_type: str | None = Query(default=None),
) -> list[WorkflowPerformanceRow]:
    return request.app.state.analytics_service.get_dashboard(
        time_range=time_range,
        workflow_id=workflow_id,
        monitor_id=monitor_id,
        trigger_type=trigger_type,
    ).workflow_performance
