"""Workflow CRUD, validation, approval lifecycle, and execution endpoints."""

from typing import Any

from fastapi import APIRouter, Body, Request, Response, status

from app.core.exceptions import AppError
from app.schemas.execution import ExecutionRecord, ExecutionRequest
from app.schemas.workflow import (
    WorkflowApproveRequest,
    WorkflowListResponse,
    WorkflowPatchRequest,
    WorkflowRecord,
    WorkflowRejectRequest,
    WorkflowValidationResult,
)
from app.services.workflow_validation_service import validate_workflow_payload
from app.security.policy_validator import validate_workflow_security_policy

router = APIRouter(prefix="/workflows", tags=["workflows"])


@router.post("/validate", response_model=WorkflowValidationResult)
def validate_workflow(
    payload: Any = Body(...),
) -> WorkflowValidationResult:
    """Validate a WorkflowDefinition JSON payload without executing it."""
    return validate_workflow_payload(payload)


@router.get("", response_model=WorkflowListResponse)
def list_workflows(request: Request) -> WorkflowListResponse:
    """List saved workflows ordered newest-first."""
    items = request.app.state.workflow_repo.list_summaries()
    return WorkflowListResponse(items=items, total=len(items))


@router.get("/{workflow_id}", response_model=WorkflowRecord)
def get_workflow(workflow_id: str, request: Request) -> WorkflowRecord:
    """Retrieve full persisted workflow definition, validation, and interpretation metadata."""
    record = request.app.state.workflow_repo.get_by_id(workflow_id)
    if record is None:
        raise AppError(
            code="WORKFLOW_NOT_FOUND",
            message=f"Workflow '{workflow_id}' was not found.",
            status_code=404,
        )
    record.validation_result = validate_workflow_payload(record.definition.model_dump(mode="json"))
    return record


@router.patch("/{workflow_id}", response_model=WorkflowRecord)
def update_workflow(
    workflow_id: str,
    patch: WorkflowPatchRequest,
    request: Request,
) -> WorkflowRecord:
    """Apply permitted workflow edits (invalidates approval & dependent monitor authorizations)."""
    prev = request.app.state.workflow_repo.get_by_id(workflow_id)
    if prev:
        candidate = prev.definition.model_copy(deep=True)
        if patch.steps is not None:
            candidate.steps = patch.steps
        validate_workflow_security_policy(candidate, request.app.state.settings.allowed_execution_origins)
    updated = request.app.state.workflow_repo.update(workflow_id, patch)
    if prev is not None and updated.approval_hash != prev.approval_hash:
        request.app.state.monitoring_manager.invalidate_monitors_for_workflow(
            workflow_id,
            "Workflow definition changed after monitor authorization; review required.",
        )
    return updated


@router.delete("/{workflow_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_workflow(workflow_id: str, request: Request) -> Response:
    """Delete a saved workflow permanently and disable dependent monitors."""
    request.app.state.monitoring_manager.invalidate_monitors_for_workflow(
        workflow_id,
        "Underlying workflow was deleted.",
    )
    deleted = request.app.state.workflow_repo.delete_by_id(workflow_id)
    if not deleted:
        raise AppError(
            code="WORKFLOW_NOT_FOUND",
            message=f"Workflow '{workflow_id}' was not found.",
            status_code=404,
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{workflow_id}/approve", response_model=WorkflowRecord)
def approve_workflow(
    workflow_id: str,
    request: Request,
    payload: WorkflowApproveRequest | None = None,
) -> WorkflowRecord:
    """Approve the current validated workflow version for execution."""
    if payload is not None and not payload.approved:
        rejected = request.app.state.workflow_repo.reject(workflow_id)
        request.app.state.monitoring_manager.invalidate_monitors_for_workflow(
            workflow_id, "Workflow approval was revoked; review required.")
        return rejected
    record = request.app.state.workflow_repo.get_by_id(workflow_id)
    if record:
        validate_workflow_security_policy(record.definition, request.app.state.settings.allowed_execution_origins)
    return request.app.state.workflow_repo.approve(workflow_id)


@router.post("/{workflow_id}/reject", response_model=WorkflowRecord)
def reject_workflow(
    workflow_id: str,
    request: Request,
    _payload: WorkflowRejectRequest | None = None,
) -> WorkflowRecord:
    """Reject a workflow draft, revoke approval, and pause dependent monitors."""
    rejected = request.app.state.workflow_repo.reject(workflow_id)
    request.app.state.monitoring_manager.invalidate_monitors_for_workflow(
        workflow_id,
        "Workflow approval was revoked; recurring monitoring requires re-approval.",
    )
    return rejected


@router.post(
    "/{workflow_id}/duplicate",
    response_model=WorkflowRecord,
    status_code=status.HTTP_201_CREATED,
)
def duplicate_workflow(workflow_id: str, request: Request) -> WorkflowRecord:
    """Clone an existing workflow into a fresh unapproved draft."""
    return request.app.state.workflow_repo.duplicate(workflow_id)


@router.post(
    "/{workflow_id}/execute",
    response_model=ExecutionRecord,
    status_code=status.HTTP_202_ACCEPTED,
)
async def execute_workflow(
    workflow_id: str,
    payload: ExecutionRequest,
    request: Request,
) -> ExecutionRecord:
    """Manually execute an approved workflow with supplied input values via Playwright."""
    return await request.app.state.orchestrator.start_execution(workflow_id, payload)
