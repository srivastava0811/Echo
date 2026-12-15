"""Trusted security policy validator for workflows and execution destinations."""

from __future__ import annotations

from urllib.parse import urlparse

from app.core.exceptions import AppError
from app.schemas.action import WorkflowActionType
from app.schemas.workflow import WorkflowDefinition
from app.utils.urls import normalize_origin


def validate_workflow_security_policy(
    workflow: WorkflowDefinition,
    allowed_execution_origins: list[str],
) -> None:
    """Enforce backend-trusted domain, origin, and action safety boundaries."""
    normalized_allowed_origins = {
        normalize_origin(origin) for origin in allowed_execution_origins
    }
    allowed_hosts = {
        urlparse(origin).hostname.lower()
        for origin in normalized_allowed_origins
        if urlparse(origin).hostname
    }

    if workflow.permissions.allow_external_navigation:
        raise AppError(
            code="SECURITY_POLICY_VIOLATION",
            message="External navigation outside authorized demonstration origins is disabled in Phase 2.",
            status_code=403,
        )

    for domain in workflow.permissions.allowed_domains:
        host = domain.split(":")[0].lower()
        if host not in allowed_hosts:
            raise AppError(
                code="UNAUTHORIZED_DOMAIN",
                message=f"Workflow domain '{domain}' is not in backend allowed_execution_origins.",
                status_code=403,
            )

    for origin in workflow.permissions.allowed_origins:
        if normalize_origin(origin) not in normalized_allowed_origins:
            raise AppError(
                code="UNAUTHORIZED_ORIGIN",
                message=f"Workflow origin '{origin}' is not in backend allowed_execution_origins.",
                status_code=403,
            )

    for step in workflow.steps:
        if step.type == WorkflowActionType.NAVIGATE and step.parameters.url:
            if "{{" not in step.parameters.url:
                nav_origin = normalize_origin(step.parameters.url)
                if nav_origin not in normalized_allowed_origins or nav_origin not in {normalize_origin(o) for o in workflow.permissions.allowed_origins}:
                    raise AppError(
                        code="UNAUTHORIZED_ORIGIN",
                        message=f"Step '{step.id}' targets unauthorized origin '{nav_origin}'.",
                        status_code=403,
                    )
