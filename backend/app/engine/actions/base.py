"""Shared runtime context and result contracts for Playwright action handlers."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from playwright.async_api import Locator, Page

from app.schemas.action import ActionParameters
from app.schemas.execution import ExtractedOutput
from app.schemas.permissions import PermissionPolicy
from app.schemas.workflow import WorkflowDefinition, WorkflowStep


@dataclass
class ActionExecutionContext:
    """Mutable per-execution state available to deterministic action handlers."""

    execution_id: str
    workflow: WorkflowDefinition
    step: WorkflowStep
    resolved_parameters: ActionParameters
    permissions: PermissionPolicy
    page: Page
    timeout_ms: int
    allowed_origins: set[str]
    runtime_variables: dict[str, Any] = field(default_factory=dict)
    extracted_outputs: dict[str, ExtractedOutput] = field(default_factory=dict)
    baseline_page_text: str | None = None
    override_locator: Locator | None = None
    override_selector_desc: str | None = None


@dataclass
class ActionHandlerResult:
    """Structured result emitted by an individual action handler."""

    selector_used: str | None = None
    extracted_output: ExtractedOutput | None = None
    validation_passed: bool | None = None
    validation_details: str | None = None
