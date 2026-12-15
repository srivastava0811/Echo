"""Autonomous monitoring CRUD, lifecycle controls, run-now, and history routes."""

from fastapi import APIRouter, Query, Request, Response, status

from app.schemas.execution import ExecutionChangeSummary, ExecutionListResponse, ExecutionRecord
from app.schemas.monitor import (
    MonitorCreateRequest,
    MonitorListResponse,
    MonitorNextRunResponse,
    MonitorRecord,
    MonitorUpdateRequest,
)

router = APIRouter(prefix="/monitors", tags=["monitors"])


@router.get("", response_model=MonitorListResponse)
def list_monitors(
    request: Request,
    status_filter: str | None = Query(default=None, alias="status"),
) -> MonitorListResponse:
    """List autonomous monitors newest-first with optional lifecycle status filter."""
    items = request.app.state.monitoring_manager.list_monitors(status_filter=status_filter)
    return MonitorListResponse(items=items, total=len(items))


@router.post("", response_model=MonitorRecord, status_code=status.HTTP_201_CREATED)
def create_monitor(payload: MonitorCreateRequest, request: Request) -> MonitorRecord:
    """Create and authorize a persistent autonomous monitor for an approved workflow."""
    return request.app.state.monitoring_manager.create_monitor(payload)


@router.get("/{monitor_id}", response_model=MonitorRecord)
def get_monitor(monitor_id: str, request: Request) -> MonitorRecord:
    """Retrieve full monitor configuration and lifecycle state."""
    return request.app.state.monitoring_manager.get_monitor(monitor_id)


@router.patch("/{monitor_id}", response_model=MonitorRecord)
def update_monitor(
    monitor_id: str,
    patch: MonitorUpdateRequest,
    request: Request,
) -> MonitorRecord:
    """Modify monitor schedule, persistent inputs, rules, or re-authorization."""
    return request.app.state.monitoring_manager.update_monitor(monitor_id, patch)


@router.delete("/{monitor_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_monitor(monitor_id: str, request: Request) -> Response:
    """Cancel future schedules and delete monitor configuration (preserves execution history)."""
    deleted = request.app.state.monitoring_manager.delete_monitor(monitor_id)
    if not deleted:
        request.app.state.monitoring_manager.get_monitor(monitor_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{monitor_id}/pause", response_model=MonitorRecord)
def pause_monitor(monitor_id: str, request: Request) -> MonitorRecord:
    """Pause future scheduled executions cleanly."""
    return request.app.state.monitoring_manager.pause_monitor(monitor_id)


@router.post("/{monitor_id}/resume", response_model=MonitorRecord)
def resume_monitor(monitor_id: str, request: Request) -> MonitorRecord:
    """Resume an authorized paused monitor."""
    return request.app.state.monitoring_manager.resume_monitor(monitor_id)


@router.post("/{monitor_id}/disable", response_model=MonitorRecord)
def disable_monitor(monitor_id: str, request: Request) -> MonitorRecord:
    """Disable a monitor and remove its scheduled job."""
    return request.app.state.monitoring_manager.disable_monitor(monitor_id)


@router.post(
    "/{monitor_id}/run-now",
    response_model=ExecutionRecord,
    status_code=status.HTTP_202_ACCEPTED,
)
async def run_monitor_now(monitor_id: str, request: Request) -> ExecutionRecord:
    """Immediately dispatch an execution using the monitor's persisted settings."""
    return await request.app.state.monitoring_manager.run_now(monitor_id)


@router.get("/{monitor_id}/history", response_model=ExecutionListResponse)
def get_monitor_history(
    monitor_id: str,
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
) -> ExecutionListResponse:
    """Return execution history associated with this monitor."""
    request.app.state.monitoring_manager.get_monitor(monitor_id)
    items = request.app.state.execution_repo.list_by_monitor(monitor_id, limit=limit)
    for item in items:
        if item.status.value not in {"completed", "succeeded"}:
            continue
        record = request.app.state.execution_repo.get_by_id(item.execution_id)
        if record is None:
            continue
        comparison = request.app.state.orchestrator.reporting_service.compare_execution_to_baseline(record)
        if comparison.compatible:
            added, modified, removed = len(comparison.added), len(comparison.modified), len(comparison.removed)
            item.change_summary = ExecutionChangeSummary(
                state="changed" if added + modified + removed else "unchanged",
                added=added, modified=modified, removed=removed,
                baseline_execution_id=comparison.baseline_execution_id,
            )
        else:
            item.change_summary = ExecutionChangeSummary(
                state="baseline" if item.snapshot_id and comparison.reason and
                    comparison.reason.startswith("No compatible previous") else "unavailable"
            )
    return ExecutionListResponse(items=items, total=len(items))


@router.get("/{monitor_id}/next-run", response_model=MonitorNextRunResponse)
def get_monitor_next_run(monitor_id: str, request: Request) -> MonitorNextRunResponse:
    """Return next scheduled dispatch timestamp and timezone metadata."""
    return request.app.state.monitoring_manager.get_next_run_info(monitor_id)
