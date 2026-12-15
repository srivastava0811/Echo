"""Authoritative Workflow JSON specification and cross-field validators."""

from datetime import datetime
from enum import Enum
import re
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.action import (
    ActionParameters,
    ValidationCondition,
    WorkflowActionType,
)
from app.schemas.execution import ExecutionSettings
from app.schemas.permissions import PermissionPolicy
from app.schemas.recovery import RecoveryPolicy
from app.schemas.selector import ElementSelector
from app.schemas.variable import WorkflowInputVariable, WorkflowOutputDefinition

_STEP_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")
_WORKFLOW_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{1,120}$")
_TEMPLATE_EXPR_RE = re.compile(r"\{\{(.*?)\}\}")
_VALID_INPUT_REF_RE = re.compile(r"^\s*inputs\.([a-zA-Z_][a-zA-Z0-9_]{0,63})\s*$")

_TARGET_REQUIRED_ACTIONS = frozenset(
    {
        WorkflowActionType.CLICK,
        WorkflowActionType.FILL,
        WorkflowActionType.SELECT,
        WorkflowActionType.CHECK,
        WorkflowActionType.UNCHECK,
        WorkflowActionType.RADIO,
        WorkflowActionType.SUBMIT,
    }
)


class WorkflowStatus(str, Enum):
    """Workflow lifecycle states."""

    DRAFT = "draft"
    VALIDATED = "validated"
    APPROVED = "approved"
    REJECTED = "rejected"
    ACTIVE = "active"
    ARCHIVED = "archived"


class TriggerPreferences(BaseModel):
    """Future scheduling trigger preferences (disabled by default in Phase 2)."""

    model_config = ConfigDict(extra="forbid")

    mode: Literal["manual", "scheduled"] = "manual"
    scheduling_enabled: bool = False


class ReportingPreferences(BaseModel):
    """Future AI Reporter Agent preferences (disabled by default in Phase 2)."""

    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    trigger: Literal["never", "always", "on_change", "on_error"] = "never"
    format: Literal["brief", "detailed", "json"] = "brief"
    custom_instructions: str | None = Field(default=None, max_length=1000)


class MonitoringPreferences(BaseModel):
    """Future snapshot comparison & change detection preferences (disabled by default)."""

    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    comparison_strategy: Literal["previous_successful_execution"] = (
        "previous_successful_execution"
    )
    snapshot_retention_limit: int = Field(default=25, ge=1, le=200)


class WorkflowTarget(BaseModel):
    """Target element specification within a workflow step."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    role: str | None = Field(default=None, max_length=64)
    accessible_name: str | None = Field(default=None, max_length=240)
    tag_name: str | None = Field(default=None, max_length=64)
    associated_label: str | None = Field(default=None, max_length=240)
    placeholder: str | None = Field(default=None, max_length=240)
    test_id: str | None = Field(default=None, max_length=160)
    selectors: list[ElementSelector] = Field(min_length=1, max_length=12)
    semantic_context: str | None = Field(default=None, max_length=300)


class WorkflowStep(BaseModel):
    """Single deterministic step in an Echo workflow."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: str = Field(pattern=_STEP_ID_RE.pattern)
    type: WorkflowActionType
    name: str = Field(min_length=1, max_length=160)
    intent: str = Field(min_length=1, max_length=500)
    target: WorkflowTarget | None = None
    parameters: ActionParameters = Field(default_factory=ActionParameters)
    expected_outcomes: list[ValidationCondition] = Field(default_factory=list, max_length=10)
    recovery_policy: RecoveryPolicy | None = None
    requires_approval: bool = False
    repeatable: bool = True
    source_event_ids: list[str] = Field(default_factory=list, max_length=20)
    depends_on: list[str] = Field(default_factory=list, max_length=25)
    preconditions: list[ValidationCondition] = Field(default_factory=list, max_length=10)
    objective_critical: bool = False
    next_step: str | None = Field(default=None, max_length=64)


class WorkflowMetadata(BaseModel):
    """Optional workflow provenance metadata."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    created_at: datetime | None = None
    updated_at: datetime | None = None
    source_recording_id: str | None = Field(default=None, max_length=120)
    author: str | None = Field(default=None, max_length=120)
    recording_event_order: list[str] = Field(default_factory=list, max_length=5000)
    assembly_corrections: list[str] = Field(default_factory=list, max_length=1000)


class WorkflowDefinition(BaseModel):
    """Standardized, declarative, non-executable Echo workflow definition."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    schema_version: Literal["1.0.0"] = "1.0.0"
    id: str = Field(pattern=_WORKFLOW_ID_RE.pattern)
    version: int = Field(ge=1)
    name: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=1000)
    status: WorkflowStatus = WorkflowStatus.DRAFT
    created_at: datetime | None = None
    updated_at: datetime | None = None
    source_recording_id: str | None = Field(default=None, max_length=120)
    entry_step: str | None = Field(default=None, max_length=64)
    metadata: WorkflowMetadata | None = None
    inputs: list[WorkflowInputVariable] = Field(default_factory=list, max_length=100)
    outputs: list[WorkflowOutputDefinition] = Field(default_factory=list, max_length=100)
    permissions: PermissionPolicy
    settings: ExecutionSettings = Field(default_factory=ExecutionSettings)
    recovery_policy: RecoveryPolicy = Field(default_factory=RecoveryPolicy)
    trigger_preferences: TriggerPreferences = Field(default_factory=TriggerPreferences)
    reporting: ReportingPreferences = Field(default_factory=ReportingPreferences)
    monitoring: MonitoringPreferences = Field(default_factory=MonitoringPreferences)
    steps: list[WorkflowStep] = Field(min_length=1, max_length=250)

    @model_validator(mode="after")
    def validate_workflow_integrity(self) -> "WorkflowDefinition":
        self._validate_unique_ids()
        step_map = {step.id: step for step in self.steps}
        input_ids = {var.id for var in self.inputs}
        output_ids = {out.id for out in self.outputs}

        if self.entry_step is None:
            self.entry_step = self.steps[0].id
        elif self.entry_step not in step_map:
            raise ValueError(f"entry_step '{self.entry_step}' does not exist in steps.")

        self._validate_step_references_and_linear_flow(step_map)
        self._validate_output_references(step_map)
        self._validate_step_actions_and_templates(input_ids, output_ids)
        return self

    def _validate_unique_ids(self) -> None:
        seen_steps: set[str] = set()
        for step in self.steps:
            if step.id in seen_steps:
                raise ValueError(f"Duplicate step ID '{step.id}'.")
            seen_steps.add(step.id)

        seen_inputs: set[str] = set()
        for var in self.inputs:
            if var.id in seen_inputs:
                raise ValueError(f"Duplicate input variable ID '{var.id}'.")
            seen_inputs.add(var.id)

        seen_outputs: set[str] = set()
        for out in self.outputs:
            if out.id in seen_outputs:
                raise ValueError(f"Duplicate output variable ID '{out.id}'.")
            seen_outputs.add(out.id)

    def _validate_step_references_and_linear_flow(
        self, step_map: dict[str, WorkflowStep]
    ) -> None:
        for step in self.steps:
            if step.next_step is not None and step.next_step not in step_map:
                raise ValueError(
                    f"Step '{step.id}' references unknown next_step '{step.next_step}'."
                )

        has_explicit_next = any(step.next_step is not None for step in self.steps)
        if not has_explicit_next:
            return

        visited: set[str] = set()
        current_id: str | None = self.entry_step or self.steps[0].id
        while current_id is not None:
            if current_id in visited:
                raise ValueError(
                    f"Cycle detected in workflow steps involving '{current_id}'."
                )
            visited.add(current_id)
            current_id = step_map[current_id].next_step

        if len(visited) != len(self.steps):
            unreachable = [s.id for s in self.steps if s.id not in visited]
            raise ValueError(
                f"Unreachable steps in linear workflow flow: {', '.join(unreachable)}."
            )

    def _validate_output_references(self, step_map: dict[str, WorkflowStep]) -> None:
        for out in self.outputs:
            if out.source_step_id is not None and out.source_step_id not in step_map:
                raise ValueError(
                    f"Output '{out.id}' references unknown source_step_id '{out.source_step_id}'."
                )

    def _validate_step_actions_and_templates(
        self, input_ids: set[str], output_ids: set[str]
    ) -> None:
        allowed_domains = {d.split(":")[0].lower() for d in self.permissions.allowed_domains}

        for step in self.steps:
            if step.type in _TARGET_REQUIRED_ACTIONS and step.target is None:
                raise ValueError(
                    f"Step '{step.id}' of type '{step.type.value}' requires a target."
                )

            self._validate_action_parameters(step, allowed_domains, output_ids)
            self._validate_template_expressions(step, input_ids)

    def _validate_action_parameters(
        self,
        step: WorkflowStep,
        allowed_domains: set[str],
        output_ids: set[str],
    ) -> None:
        params = step.parameters
        if step.type == WorkflowActionType.NAVIGATE:
            if not params.url:
                raise ValueError(f"Navigate step '{step.id}' requires parameters.url.")
            if "{{" not in params.url:
                parsed = urlparse(params.url)
                if parsed.scheme not in ("http", "https") or not parsed.hostname:
                    raise ValueError(
                        f"Navigate step '{step.id}' url must be a valid http/https URL."
                    )
                host = parsed.hostname.lower()
                if not self.permissions.allow_external_navigation and host not in allowed_domains:
                    raise ValueError(
                        f"Navigate step '{step.id}' host '{host}' is not in permissions.allowed_domains."
                    )
        elif step.type == WorkflowActionType.FILL:
            if params.value is None:
                raise ValueError(f"Fill step '{step.id}' requires parameters.value.")
        elif step.type == WorkflowActionType.SELECT:
            if not (params.option_value or params.option_label or params.value):
                raise ValueError(
                    f"Select step '{step.id}' requires option_value, option_label, or value."
                )
        elif step.type == WorkflowActionType.SCROLL:
            if params.scroll_y is None and params.direction is None:
                raise ValueError(
                    f"Scroll step '{step.id}' requires scroll_y or direction."
                )
        elif step.type == WorkflowActionType.WAIT:
            if params.wait_ms is None and not step.expected_outcomes:
                raise ValueError(
                    f"Wait step '{step.id}' requires wait_ms or expected_outcomes."
                )
        elif step.type == WorkflowActionType.EXTRACT:
            if not params.output_key:
                raise ValueError(
                    f"Extract step '{step.id}' requires parameters.output_key."
                )
            if output_ids and params.output_key not in output_ids:
                raise ValueError(
                    f"Extract step '{step.id}' output_key '{params.output_key}' must be declared in workflow outputs."
                )
            if step.target is None and not params.collection_selector:
                raise ValueError(
                    f"Extract step '{step.id}' requires either target or parameters.collection_selector."
                )
            if not self.permissions.allow_data_extraction:
                raise ValueError(
                    f"Extract step '{step.id}' is not permitted when allow_data_extraction is False."
                )
        elif step.type == WorkflowActionType.SET_VARIABLE:
            if not params.variable_name or params.value is None:
                raise ValueError(
                    f"set_variable step '{step.id}' requires parameters.variable_name and parameters.value."
                )
        elif step.type == WorkflowActionType.VALIDATE:
            if not step.expected_outcomes and params.condition is None:
                raise ValueError(
                    f"Validate step '{step.id}' requires expected_outcomes or parameters.condition."
                )

    def _validate_template_expressions(
        self, step: WorkflowStep, input_ids: set[str]
    ) -> None:
        string_fields = [
            step.parameters.url,
            step.parameters.value,
            step.parameters.option_value,
            step.parameters.option_label,
            step.parameters.expected,
        ]
        for cond in [*step.preconditions, *step.expected_outcomes]:
            string_fields.append(cond.expected)

        for raw in string_fields:
            if not raw:
                continue
            for expr in _TEMPLATE_EXPR_RE.findall(raw):
                match = _VALID_INPUT_REF_RE.match(expr)
                if not match:
                    raise ValueError(
                        f"Step '{step.id}' contains unsupported template expression '{{{{{expr}}}}}'. "
                        "Only '{{inputs.<variable_id>}}' is allowed."
                    )
                ref_id = match.group(1)
                if ref_id not in input_ids:
                    raise ValueError(
                        f"Step '{step.id}' references undeclared input variable '{ref_id}'."
                    )


class CompilerDiagnostic(BaseModel):
    model_config = ConfigDict(extra="forbid")
    category: str
    severity: Literal["error", "warning", "info"]
    message: str
    step_id: str | None = None
    evidence: list[str] = Field(default_factory=list)


class WorkflowValidationResult(BaseModel):
    """Response payload for POST /api/v1/workflows/validate."""

    model_config = ConfigDict(extra="forbid")

    valid: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    diagnostics: list[CompilerDiagnostic] = Field(default_factory=list)
    workflow_id: str | None = None
    step_count: int = Field(default=0, ge=0)
    input_count: int = Field(default=0, ge=0)


class WorkflowRecord(BaseModel):
    """Persisted workflow record with approval hash & generation provenance."""

    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    description: str = ""
    version: int = Field(ge=1)
    status: WorkflowStatus
    source_recording_id: str | None = None
    generation_run_id: str | None = None
    definition: WorkflowDefinition
    validation_result: WorkflowValidationResult
    interpretation_json: dict | None = None
    proposed_actions_count: int = Field(default=0, ge=0)
    approval_hash: str | None = None
    approved_version: int | None = None
    approved_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class WorkflowSummary(BaseModel):
    """List item returned by GET /api/v1/workflows."""

    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    description: str = ""
    status: WorkflowStatus
    version: int
    step_count: int
    input_count: int
    output_count: int
    source_recording_id: str | None = None
    created_at: datetime
    updated_at: datetime
    approved_version: int | None = None
    last_execution_status: str | None = None
    last_execution_id: str | None = None


class WorkflowListResponse(BaseModel):
    """Collection response for workflows."""

    model_config = ConfigDict(extra="forbid")

    items: list[WorkflowSummary]
    total: int = Field(ge=0)


class WorkflowVariableUpdate(BaseModel):
    """Permitted edits for an existing workflow input variable."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: str
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    required: bool | None = None
    default: str | int | float | bool | None = None
    convert_to_constant: bool = False


class WorkflowPatchRequest(BaseModel):
    """Editable fields on a saved workflow (execution edits invalidate prior approval)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=1000)
    inputs: list[WorkflowInputVariable] | None = None
    steps: list[WorkflowStep] | None = None
    outputs: list[WorkflowOutputDefinition] | None = None
    settings: ExecutionSettings | None = None
    promote_constant_step_id: str | None = None
    promote_variable_id: str | None = None
    promote_variable_name: str | None = None


class WorkflowApproveRequest(BaseModel):
    """Explicit user approval payload."""

    model_config = ConfigDict(extra="forbid")

    approved: bool = True
    notes: str | None = Field(default=None, max_length=500)


class WorkflowRejectRequest(BaseModel):
    """Explicit workflow rejection payload."""

    model_config = ConfigDict(extra="forbid")

    reason: str | None = Field(default=None, max_length=500)
