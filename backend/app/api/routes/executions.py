"""Workflow execution history, inspection, outputs, summary, and cancellation endpoints."""

from fastapi import APIRouter, Query, Request

from app.core.exceptions import AppError
from app.schemas.execution import (
    ExecutionListResponse,
    ExecutionRecord,
    ExecutionSummaryReport,
    ExtractedOutput,
)
from app.schemas.recovery import (
    PendingRecoveryApproval,
    RecoveryAttemptRecord,
    RecoveryDecisionRequest,
)
from app.schemas.report import (
    ExecutionReport,
    ReportGenerateRequest,
    SnapshotComparisonResult,
)

router = APIRouter(prefix="/executions", tags=["executions"])


@router.get("", response_model=ExecutionListResponse)
def list_executions(
    request: Request,
    workflow_id: str | None = Query(default=None),
) -> ExecutionListResponse:
    """List persisted workflow executions ordered newest-first."""
    items = request.app.state.execution_repo.list_summaries(workflow_id=workflow_id)
    return ExecutionListResponse(items=items, total=len(items))


@router.get("/{execution_id}", response_model=ExecutionRecord)
def get_execution(execution_id: str, request: Request) -> ExecutionRecord:
    """Retrieve complete execution details, step outcomes, and extracted outputs."""
    record = request.app.state.execution_repo.get_by_id(execution_id)
    if record is None:
        raise AppError(
            code="EXECUTION_NOT_FOUND",
            message=f"Execution '{execution_id}' was not found.",
            status_code=404,
        )
    return record


@router.post("/{execution_id}/cancel", response_model=ExecutionRecord)
async def cancel_execution(execution_id: str, request: Request) -> ExecutionRecord:
    """Cancel an active or queued workflow execution."""
    return await request.app.state.orchestrator.cancel_execution(execution_id)


@router.get("/{execution_id}/outputs", response_model=list[ExtractedOutput])
def get_execution_outputs(execution_id: str, request: Request) -> list[ExtractedOutput]:
    """Retrieve extracted structured outputs with source provenance for an execution."""
    record = request.app.state.execution_repo.get_by_id(execution_id)
    if record is None:
        raise AppError(
            code="EXECUTION_NOT_FOUND",
            message=f"Execution '{execution_id}' was not found.",
            status_code=404,
        )
    return record.extracted_outputs


@router.get("/{execution_id}/summary", response_model=ExecutionSummaryReport)
def get_execution_summary(
    execution_id: str, request: Request
) -> ExecutionSummaryReport:
    """Retrieve the deterministic non-AI execution summary report."""
    record = request.app.state.execution_repo.get_by_id(execution_id)
    if record is None:
        raise AppError(
            code="EXECUTION_NOT_FOUND",
            message=f"Execution '{execution_id}' was not found.",
            status_code=404,
        )
    if record.summary is None:
        raise AppError(
            code="SUMMARY_NOT_READY",
            message=f"Execution '{execution_id}' has not produced a final summary yet.",
            status_code=409,
        )
    return record.summary


@router.get("/{execution_id}/recovery", response_model=list[RecoveryAttemptRecord])
def get_execution_recovery_attempts(
    execution_id: str, request: Request
) -> list[RecoveryAttemptRecord]:
    """Retrieve persisted three-tier recovery attempt records for an execution."""
    record = request.app.state.execution_repo.get_by_id(execution_id)
    if record is None:
        raise AppError(
            code="EXECUTION_NOT_FOUND",
            message=f"Execution '{execution_id}' was not found.",
            status_code=404,
        )
    return request.app.state.recovery_repo.list_attempts_by_execution(execution_id)


@router.get("/{execution_id}/recovery/pending", response_model=PendingRecoveryApproval | None)
def get_pending_recovery_approval(
    execution_id: str, request: Request
) -> PendingRecoveryApproval | None:
    """Retrieve any active human-in-the-loop recovery approval prompt for a paused run."""
    return request.app.state.orchestrator.get_pending_recovery(execution_id)


@router.post("/{execution_id}/recovery/decision", response_model=PendingRecoveryApproval)
def submit_recovery_decision(
    execution_id: str,
    payload: RecoveryDecisionRequest,
    request: Request,
) -> PendingRecoveryApproval:
    """Approve, reject, or cancel a pending human-in-the-loop recovery proposal."""
    return request.app.state.orchestrator.submit_recovery_decision(execution_id, payload)


@router.get("/{execution_id}/comparison", response_model=SnapshotComparisonResult)
def get_execution_comparison(
    execution_id: str, request: Request
) -> SnapshotComparisonResult:
    """Compute or retrieve the deterministic baseline snapshot comparison for an execution."""
    record = request.app.state.execution_repo.get_by_id(execution_id)
    if record is None:
        raise AppError(
            code="EXECUTION_NOT_FOUND",
            message=f"Execution '{execution_id}' was not found.",
            status_code=404,
        )
    return request.app.state.orchestrator.reporting_service.compare_execution_to_baseline(record)


@router.get("/{execution_id}/report", response_model=ExecutionReport)
async def get_execution_report(execution_id: str, request: Request, generate_if_missing: bool = True) -> ExecutionReport:
    """Retrieve persisted report for an execution, generating a deterministic one if absent."""
    existing = request.app.state.report_repo.get_latest_by_execution(execution_id)
    if existing is not None:
        return existing
    if not generate_if_missing:
        raise AppError(code="REPORT_NOT_READY", message="The execution report is not available yet.", status_code=404)
    return await request.app.state.orchestrator.generate_report_for_execution(execution_id)


@router.post("/{execution_id}/report", response_model=ExecutionReport)
async def generate_execution_report(
    execution_id: str,
    payload: ReportGenerateRequest,
    request: Request,
) -> ExecutionReport:
    """Explicitly generate or regenerate a structured report for a completed or failed execution."""
    return await request.app.state.orchestrator.generate_report_for_execution(
        execution_id,
        mode=payload.mode,
        regenerate=payload.regenerate,
    )
