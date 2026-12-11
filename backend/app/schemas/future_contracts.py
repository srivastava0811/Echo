"""Documented Phase 3+ contracts (Reporter Agent, Scheduling, Change Detection, Notifications).

NOTE: These schemas establish typed contracts only. Operational AI reporting,
recurring scheduling, change detection, and notification delivery are deferred to Phase 3+.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.execution import ExecutionRecord, ExtractedOutput


class ResultSnapshot(BaseModel):
    """Persisted validated output snapshot for future comparable change detection."""

    model_config = ConfigDict(extra="forbid")

    id: str
    workflow_id: str
    workflow_version: int = Field(ge=1)
    execution_id: str
    input_fingerprint: str
    sanitized_inputs: dict[str, str | int | float | bool] = Field(default_factory=dict)
    created_at: datetime
    output_schema_version: str = "1.0.0"
    outputs: list[ExtractedOutput] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    complete: bool = True


class ChangeSetRecord(BaseModel):
    """Future deterministic comparison output between two comparable snapshots (Phase 3)."""

    model_config = ConfigDict(extra="forbid")

    baseline_snapshot_id: str
    current_snapshot_id: str
    added: list[dict[str, Any]] = Field(default_factory=list)
    removed: list[dict[str, Any]] = Field(default_factory=list)
    modified: list[dict[str, Any]] = Field(default_factory=list)
    unchanged_count: int = Field(default=0, ge=0)


class ReporterAgentInput(BaseModel):
    """Typed Phase 3 input contract for the future Reporter Agent."""

    model_config = ConfigDict(extra="forbid")

    workflow_id: str
    workflow_name: str
    task_objective: str
    execution_record: ExecutionRecord
    validated_outputs: list[ExtractedOutput]
    previous_snapshot: ResultSnapshot | None = None
    change_set: ChangeSetRecord | None = None
    recovery_summary: str | None = None
    report_format: Literal["brief", "detailed", "json"] = "brief"
    custom_instructions: str | None = None
    source_references: list[str] = Field(default_factory=list)
    completeness_notes: list[str] = Field(default_factory=list)


class ReporterAgentOutput(BaseModel):
    """Typed Phase 3 output contract for the future Reporter Agent."""

    model_config = ConfigDict(extra="forbid")

    title: str
    executive_summary: str
    findings: list[str] = Field(default_factory=list)
    changes: list[str] = Field(default_factory=list)
    source_references: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    incomplete_information: list[str] = Field(default_factory=list)
    suggested_next_actions: list[str] = Field(default_factory=list)


class ScheduleType(str, Enum):
    """Future scheduling modes (Phase 3+)."""

    MANUAL = "manual"
    RECURRING_INTERVAL = "recurring_interval"
    DAILY_TIME = "daily_time"
    ONE_TIME = "one_time"


class ScheduleRecordContract(BaseModel):
    """Future persisted schedule record contract (Phase 3+ — inactive in Phase 2)."""

    model_config = ConfigDict(extra="forbid")

    id: str
    workflow_id: str
    approved_workflow_version: int = Field(ge=1)
    schedule_type: ScheduleType
    interval_minutes: int | None = Field(default=None, ge=15)
    local_time_hhmm: str | None = None
    timezone: str = "UTC"
    approved_inputs: dict[str, str | int | float | bool] = Field(default_factory=dict)
    enabled: bool = False
    next_run_at: datetime | None = None
    last_run_at: datetime | None = None
    missed_execution_policy: Literal["skip", "run_once"] = "skip"
    concurrency_policy: Literal["forbid"] = "forbid"
    failure_count: int = Field(default=0, ge=0)
    created_at: datetime
    updated_at: datetime


class NotificationCategory(str, Enum):
    """Future in-app notification categories (Phase 3+)."""

    WORKFLOW_COMPLETED = "workflow_completed"
    WORKFLOW_FAILED = "workflow_failed"
    CHANGES_DETECTED = "changes_detected"
    REPORT_GENERATED = "report_generated"
    APPROVAL_REQUIRED = "approval_required"
    SCHEDULE_SUSPENDED = "schedule_suspended"
    RECOVERY_COMPLETED = "recovery_completed"


class NotificationRecordContract(BaseModel):
    """Future in-app notification record contract (Phase 3+ — inactive in Phase 2)."""

    model_config = ConfigDict(extra="forbid")

    id: str
    category: NotificationCategory
    title: str
    summary: str
    workflow_id: str | None = None
    execution_id: str | None = None
    report_id: str | None = None
    created_at: datetime
    read: bool = False
    deduplication_key: str | None = None
