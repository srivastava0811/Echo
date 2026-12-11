"""Workflow execution history, inspection, outputs, summary, and cancellation endpoints."""

from fastapi import APIRouter, Query, Request

from app.core.exceptions import AppError
from app.schemas.execution import (
    ExecutionListResponse,
    ExecutionRecord,
    ExecutionSummaryReport,
    ExtractedOutput,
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
