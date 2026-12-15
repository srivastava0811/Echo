"""Workflow JSON validation service against authoritative Pydantic contracts."""

from typing import Any

from pydantic import ValidationError

from app.schemas.workflow import WorkflowDefinition, WorkflowValidationResult
from app.services.workflow_compiler import compile_workflow


def validate_workflow_payload(raw_payload: Any) -> WorkflowValidationResult:
    """Validate an arbitrary JSON object against WorkflowDefinition."""
    if not isinstance(raw_payload, dict):
        return WorkflowValidationResult(
            valid=False,
            errors=["Workflow payload must be a JSON object."],
        )

    try:
        workflow = WorkflowDefinition.model_validate(raw_payload)
    except ValidationError as exc:
        formatted_errors: list[str] = []
        for err in exc.errors():
            loc = ".".join(str(part) for part in err.get("loc", ()))
            msg = err.get("msg", "Invalid value")
            formatted_errors.append(f"{loc}: {msg}" if loc else msg)
        return WorkflowValidationResult(
            valid=False,
            errors=formatted_errors,
            workflow_id=raw_payload.get("id")
            if isinstance(raw_payload.get("id"), str)
            else None,
        )

    _, result = compile_workflow(workflow)
    if not workflow.permissions.require_consequential_action_approval:
        result.warnings.append(
            "require_consequential_action_approval is disabled; consequential steps will not pause for approval."
        )

    return result
