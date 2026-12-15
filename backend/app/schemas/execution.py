"""Workflow execution settings, requests, records, and recovery contracts."""

from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.permissions import PermissionPolicy
from app.schemas.selector import ElementMetadata


class BrowserEngine(str, Enum):
    """Supported execution browser engine."""

    CHROMIUM = "chromium"


class ExecutionMode(str, Enum):
    """Supported browser visibility modes."""

    HEADED = "headed"
    HEADLESS = "headless"


class ExecutionSettings(BaseModel):
    """Runtime settings for executing a workflow."""

    model_config = ConfigDict(extra="forbid")

    browser: BrowserEngine = BrowserEngine.CHROMIUM
    execution_mode: ExecutionMode = ExecutionMode.HEADED
    timeout_ms: int = Field(default=10000, ge=500, le=120000)
    max_retries: int = Field(default=2, ge=0, le=5)
    self_healing: bool = False


class TriggerType(str, Enum):
    """Execution trigger source (only MANUAL is operational in Phase 2)."""

    MANUAL = "manual"
    RECURRING_INTERVAL = "recurring_interval"
    DAILY_TIME = "daily_time"
    ONE_TIME_SCHEDULED = "one_time_scheduled"
    EVENT_TRIGGERED = "event_triggered"


class ExecutionStatus(str, Enum):
    """Execution lifecycle state."""

    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    AWAITING_APPROVAL = "awaiting_approval"
    OUTCOME_UNCERTAIN = "outcome_uncertain"


class OutcomeValidationStatus(str, Enum):
    """Granular outcome validation status per Section 26."""

    ATTEMPTED = "attempted"
    ACTION_COMPLETED = "action_completed"
    OUTCOME_VALIDATED = "outcome_validated"
    OUTCOME_UNCERTAIN = "outcome_uncertain"
    ACTION_FAILED = "action_failed"


class StepValidationOutcome(BaseModel):
    """Detailed validation outcome for a single step."""

    model_config = ConfigDict(extra="forbid")

    condition_type: str
    expected: str
    passed: bool
    status: OutcomeValidationStatus
    details: str | None = None


class StepExecutionResult(BaseModel):
    """Execution outcome for an individual workflow step."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    step_id: str = Field(min_length=1, max_length=64)
    step_name: str | None = Field(default=None, max_length=160)
    action_type: str | None = Field(default=None, max_length=64)
    status: ExecutionStatus
    validation_status: OutcomeValidationStatus = OutcomeValidationStatus.ACTION_COMPLETED
    validation_outcomes: list[StepValidationOutcome] = Field(default_factory=list)
    started_at: datetime
    completed_at: datetime | None = None
    duration_ms: int = Field(default=0, ge=0)
    attempts: int = Field(default=1, ge=1, le=10)
    recovery_tier_used: int | None = Field(default=None, ge=1, le=3)
    selector_used: str | None = Field(default=None, max_length=500)
    error_message: str | None = Field(default=None, max_length=1000)


class ExtractedOutput(BaseModel):
    """Structured output record with full source provenance."""

    model_config = ConfigDict(extra="forbid")

    output_id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    output_type: str
    source_url: str = Field(max_length=2048)
    source_step_id: str = Field(max_length=64)
    extracted_at: datetime
    value: Any
    valid: bool = True
    validation_error: str | None = None
    completeness: str = "complete"
    field_errors: list[str] = Field(default_factory=list)
    display_values: list[dict[str, str]] = Field(default_factory=list)
    field_metadata: dict[str, dict[str, str]] = Field(default_factory=dict)
    repairs: list[dict[str, str]] = Field(default_factory=list)
    identity_field: str | None = None


class ExecutionSummaryReport(BaseModel):
    """Non-AI deterministic execution summary derived strictly from execution records."""

    model_config = ConfigDict(extra="forbid")

    workflow_id: str
    workflow_name: str
    execution_id: str
    status: ExecutionStatus
    trigger_type: TriggerType
    started_at: datetime
    completed_at: datetime | None = None
    duration_ms: int = Field(ge=0)
    total_steps: int = Field(ge=0)
    completed_steps: int = Field(ge=0)
    failed_steps: int = Field(ge=0)
    results_validated: bool
    validation_status: OutcomeValidationStatus
    extracted_output_counts: dict[str, int] = Field(default_factory=dict)
    sources_checked: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    incomplete_work: list[str] = Field(default_factory=list)
    summary_text: str


class ExecutionRequest(BaseModel):
    """Client request to manually execute an approved workflow."""

    model_config = ConfigDict(extra="forbid")

    inputs: dict[str, str | int | float | bool] = Field(default_factory=dict)
    execution_mode: ExecutionMode | None = None
    self_healing: bool | None = None
    user_confirmed: bool = False
    idempotency_key: str | None = Field(default=None, max_length=120)


class ExecutionRecord(BaseModel):
    """Persisted execution record for a workflow run."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    execution_id: str = Field(min_length=1, max_length=120)
    run_id: str = Field(min_length=1, max_length=120)
    workflow_id: str = Field(min_length=1, max_length=120)
    workflow_name: str = Field(min_length=1, max_length=160)
    workflow_version: int = Field(ge=1)
    trigger_type: TriggerType = TriggerType.MANUAL
    trigger_id: str | None = None
    sanitized_inputs: dict[str, str | int | float | bool] = Field(default_factory=dict)
    execution_mode: ExecutionMode = ExecutionMode.HEADED
    status: ExecutionStatus
    validation_status: OutcomeValidationStatus = OutcomeValidationStatus.ATTEMPTED
    started_at: datetime
    completed_at: datetime | None = None
    duration_ms: int = Field(default=0, ge=0)
    current_step_id: str | None = None
    completed_step_count: int = Field(default=0, ge=0)
    total_steps: int = Field(default=0, ge=0)
    failed_step_id: str | None = None
    step_results: list[StepExecutionResult] = Field(default_factory=list)
    extracted_outputs: list[ExtractedOutput] = Field(default_factory=list)
    sources_checked: list[str] = Field(default_factory=list)
    snapshot_id: str | None = None
    summary: ExecutionSummaryReport | None = None
    error_summary: str | None = Field(default=None, max_length=1000)


class ExecutionChangeSummary(BaseModel):
    """Read-only comparison metadata for monitor history; no report generation."""
    state: Literal["changed", "unchanged", "baseline", "unavailable"]
    added: int = 0
    modified: int = 0
    removed: int = 0
    baseline_execution_id: str | None = None


class ExecutionSummaryItem(BaseModel):
    """Lightweight list item for GET /api/v1/executions."""

    model_config = ConfigDict(extra="forbid")

    execution_id: str
    run_id: str
    workflow_id: str
    workflow_name: str
    workflow_version: int
    trigger_type: TriggerType
    execution_mode: ExecutionMode
    status: ExecutionStatus
    started_at: datetime
    completed_at: datetime | None = None
    duration_ms: int
    completed_step_count: int
    total_steps: int
    output_count: int
    snapshot_id: str | None = None
    change_summary: ExecutionChangeSummary | None = None


class ExecutionListResponse(BaseModel):
    """Collection response for workflow executions."""

    model_config = ConfigDict(extra="forbid")

    items: list[ExecutionSummaryItem]
    total: int = Field(ge=0)


class ExecutionResult(BaseModel):
    """Canonical execution result contract (kept backwards-compatible with Phase 1 schema)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    execution_id: str = Field(min_length=1, max_length=120)
    workflow_id: str = Field(min_length=1, max_length=120)
    workflow_version: int = Field(ge=1)
    status: ExecutionStatus
    started_at: datetime
    completed_at: datetime | None = None
    duration_ms: int = Field(default=0, ge=0)
    step_results: list[StepExecutionResult] = Field(default_factory=list)
    outputs: dict[str, Any] = Field(default_factory=dict)
    error_summary: str | None = Field(default=None, max_length=1000)


class RecoveryRequest(BaseModel):
    """Typed Phase 3 recovery request contract emitted when deterministic resolution fails."""

    model_config = ConfigDict(extra="forbid")

    execution_id: str
    workflow_id: str
    workflow_version: int = Field(ge=1)
    failed_step_id: str
    original_intent: str
    target_metadata: ElementMetadata | None = None
    failure_category: str
    sanitized_page_url: str
    sanitized_page_title: str | None = None
    permissions: PermissionPolicy
    attempt_history: list[str] = Field(default_factory=list)
