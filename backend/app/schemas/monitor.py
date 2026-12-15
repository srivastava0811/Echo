"""Authoritative Pydantic schemas for Phase 4 autonomous monitors & conditions."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.execution import ExecutionMode
from app.schemas.schedule import ScheduleConfig


class MonitorLifecycleStatus(str, Enum):
    """Persistent lifecycle status for a monitor."""

    ACTIVE = "active"
    PAUSED = "paused"
    DISABLED = "disabled"
    COMPLETED = "completed"
    REQUIRES_REVIEW = "requires_review"
    REQUIRES_ATTENTION = "requires_attention"


class MonitorActivityStatus(str, Enum):
    """Live runtime activity tracked separately from lifecycle status."""

    IDLE = "idle"
    QUEUED = "queued"
    RUNNING = "running"
    RECOVERING = "recovering"
    AWAITING_APPROVAL = "awaiting_approval"
    REPORTING = "reporting"


class ReportingPolicyMode(str, Enum):
    """Controls when Reporter Agent AI synthesis runs after scheduled execution."""

    MEANINGFUL_CHANGES_ONLY = "meaningful_changes_only"
    EVERY_EXECUTION = "every_execution"
    CONDITIONS_SATISFIED = "conditions_satisfied"
    MANUAL_ONLY = "manual_only"
    DETERMINISTIC_ONLY = "deterministic_only"


class MonitoringConditionType(str, Enum):
    """Deterministic structured monitoring condition rules (no executable code)."""

    ANY_MEANINGFUL_CHANGE = "any_meaningful_change"
    NEW_RECORD_DISCOVERED = "new_record_discovered"
    RECORD_REMOVED = "record_removed"
    SELECTED_FIELD_CHANGED = "selected_field_changed"
    NUMERIC_BELOW_THRESHOLD = "numeric_below_threshold"
    NUMERIC_ABOVE_THRESHOLD = "numeric_above_threshold"
    NUMERIC_CHANGED_BY = "numeric_changed_by"
    EXECUTION_FAILED = "execution_failed"
    HUMAN_APPROVAL_REQUIRED = "human_approval_required"
    EVERY_COMPLETED_EXECUTION = "every_completed_execution"


class MonitoringCondition(BaseModel):
    """Structured rule evaluated deterministically against execution & comparison results."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: str = Field(min_length=1, max_length=64)
    condition_type: MonitoringConditionType
    output_id: str | None = Field(default=None, max_length=64)
    field_name: str | None = Field(default=None, max_length=80)
    threshold_value: float | None = None
    currency_or_unit: str | None = Field(default=None, max_length=24)
    transition_only: bool = True
    repeat_notify: bool = False
    description: str | None = Field(default=None, max_length=240)

    @model_validator(mode="after")
    def validate_condition_fields(self) -> "MonitoringCondition":
        if self.condition_type == MonitoringConditionType.SELECTED_FIELD_CHANGED:
            if not self.field_name:
                raise ValueError("selected_field_changed requires field_name.")
        if self.condition_type in (
            MonitoringConditionType.NUMERIC_BELOW_THRESHOLD,
            MonitoringConditionType.NUMERIC_ABOVE_THRESHOLD,
            MonitoringConditionType.NUMERIC_CHANGED_BY,
        ):
            if not self.field_name or self.threshold_value is None:
                raise ValueError(
                    f"{self.condition_type.value} requires both field_name and threshold_value."
                )
        return self


class ConditionEvaluationResult(BaseModel):
    """Result of evaluating a single structured condition for a monitor run."""

    model_config = ConfigDict(extra="forbid")

    condition_id: str
    condition_type: MonitoringConditionType
    matched: bool
    notified: bool = False
    observed_value: str | None = None
    explanation: str
    skipped_reason: str | None = None


class MonitorExecutionPolicy(BaseModel):
    """Bounded operational guardrails for autonomous executions."""

    model_config = ConfigDict(extra="forbid")

    execution_mode: ExecutionMode = ExecutionMode.HEADLESS
    self_healing: bool = True
    max_duration_seconds: int = Field(default=120, ge=15, le=600)
    max_recovery_attempts: int = Field(default=2, ge=0, le=5)
    max_consecutive_failures: int = Field(default=3, ge=1, le=20)
    max_runs_per_hour: int = Field(default=60, ge=1, le=120)
    max_ai_calls_per_execution: int = Field(default=3, ge=0, le=10)


class MonitorNotificationPreferences(BaseModel):
    """User preferences controlling non-routine notifications."""

    model_config = ConfigDict(extra="forbid")

    notify_on_change: bool = True
    notify_on_condition: bool = True
    notify_on_failure: bool = True
    notify_on_approval_required: bool = True
    notify_on_auto_paused: bool = True
    notify_on_reporting_failure: bool = True
    notify_on_completed: bool = False


class MonitorRecord(BaseModel):
    """Persisted autonomous monitor definition & runtime state."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: str
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=500)
    workflow_id: str
    workflow_name: str
    approved_workflow_version: int = Field(ge=1)
    approval_fingerprint: str
    authorized_origins: list[str] = Field(default_factory=list)
    persistent_inputs: dict[str, str | int | float | bool] = Field(default_factory=dict)
    schedule: ScheduleConfig
    schedule_summary: str = ""
    enabled: bool = True
    lifecycle_status: MonitorLifecycleStatus = MonitorLifecycleStatus.ACTIVE
    activity_status: MonitorActivityStatus = MonitorActivityStatus.IDLE
    execution_policy: MonitorExecutionPolicy = Field(default_factory=MonitorExecutionPolicy)
    conditions: list[MonitoringCondition] = Field(default_factory=list)
    notification_preferences: MonitorNotificationPreferences = Field(
        default_factory=MonitorNotificationPreferences
    )
    reporting_policy: ReportingPolicyMode = ReportingPolicyMode.MEANINGFUL_CHANGES_ONLY
    baseline_execution_id: str | None = None
    last_execution_id: str | None = None
    last_execution_status: str | None = None
    last_execution_at: datetime | None = None
    next_run_at: datetime | None = None
    consecutive_failures: int = Field(default=0, ge=0)
    total_runs: int = Field(default=0, ge=0)
    total_discoveries: int = Field(default=0, ge=0)
    attention_reason: str | None = None
    last_skipped_reason: str | None = None
    recurring_authorized: bool = True
    created_at: datetime
    updated_at: datetime


class MonitorCreateRequest(BaseModel):
    """Request to create & authorize an autonomous workflow monitor."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    workflow_id: str
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=500)
    persistent_inputs: dict[str, str | int | float | bool] = Field(default_factory=dict)
    schedule: ScheduleConfig
    execution_policy: MonitorExecutionPolicy = Field(default_factory=MonitorExecutionPolicy)
    conditions: list[MonitoringCondition] = Field(default_factory=list)
    notification_preferences: MonitorNotificationPreferences = Field(
        default_factory=MonitorNotificationPreferences
    )
    reporting_policy: ReportingPolicyMode = ReportingPolicyMode.MEANINGFUL_CHANGES_ONLY
    recurring_authorized: bool = False
    enabled: bool = True


class MonitorUpdateRequest(BaseModel):
    """Partial update to an existing monitor."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    persistent_inputs: dict[str, str | int | float | bool] | None = None
    schedule: ScheduleConfig | None = None
    execution_policy: MonitorExecutionPolicy | None = None
    conditions: list[MonitoringCondition] | None = None
    notification_preferences: MonitorNotificationPreferences | None = None
    reporting_policy: ReportingPolicyMode | None = None
    recurring_authorized: bool | None = None


class MonitorListResponse(BaseModel):
    """List wrapper for monitors."""

    model_config = ConfigDict(extra="forbid")

    items: list[MonitorRecord] = Field(default_factory=list)
    total: int = Field(ge=0)


class MonitorNextRunResponse(BaseModel):
    """Next scheduled dispatch calculation."""

    model_config = ConfigDict(extra="forbid")

    monitor_id: str
    next_run_at: datetime | None = None
    timezone: str
    schedule_summary: str
    lifecycle_status: MonitorLifecycleStatus
