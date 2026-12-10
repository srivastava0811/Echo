"""Workflow definition validation endpoint."""

from typing import Any

from fastapi import APIRouter, Body

from app.schemas.workflow import WorkflowValidationResult
from app.services.workflow_validation_service import validate_workflow_payload

router = APIRouter(prefix="/workflows", tags=["workflows"])


@router.post("/validate", response_model=WorkflowValidationResult)
def validate_workflow(
    payload: Any = Body(...),
) -> WorkflowValidationResult:
    """Validate a WorkflowDefinition JSON payload without executing it."""
    return validate_workflow_payload(payload)
