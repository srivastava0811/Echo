"""Standardized execution and generation event schemas (Section 37)."""

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class RunEventType(str, Enum):
    """Phase 2 real-time generation and execution event types."""

    GENERATION_STARTED = "generation.started"
    GENERATION_COMPLETED = "generation.completed"
    GENERATION_FAILED = "generation.failed"
    GENERATION_CANCELLED = "generation.cancelled"

    AGENT_STARTED = "agent.started"
    AGENT_COMPLETED = "agent.completed"
    AGENT_FAILED = "agent.failed"
    AGENT_RETRYING = "agent.retrying"

    VALIDATION_STARTED = "validation.started"
    VALIDATION_COMPLETED = "validation.completed"
    VALIDATION_FAILED = "validation.failed"

    APPROVAL_REQUIRED = "approval.required"
    APPROVAL_COMPLETED = "approval.completed"
    APPROVAL_REJECTED = "approval.rejected"

    EXECUTION_QUEUED = "execution.queued"
    EXECUTION_STARTED = "execution.started"
    EXECUTION_COMPLETED = "execution.completed"
    EXECUTION_FAILED = "execution.failed"
    EXECUTION_CANCELLED = "execution.cancelled"

    STEP_STARTED = "step.started"
    STEP_COMPLETED = "step.completed"
    STEP_FAILED = "step.failed"

    OUTPUT_GENERATED = "output.generated"
    SNAPSHOT_CREATED = "snapshot.created"
    SUMMARY_GENERATED = "summary.generated"

    RECOVERY_STARTED = "recovery.started"
    RECOVERY_CLASSIFIED = "recovery.classified"
    RECOVERY_TIER_ATTEMPTED = "recovery.tier_attempted"
    RECOVERY_CANDIDATES_FOUND = "recovery.candidates_found"
    RECOVERY_PROPOSAL_GENERATED = "recovery.proposal_generated"
    RECOVERY_APPROVAL_REQUESTED = "recovery.approval_requested"
    RECOVERY_APPROVAL_RECEIVED = "recovery.approval_received"
    RECOVERY_REJECTED = "recovery.rejected"
    RECOVERY_SUCCEEDED = "recovery.succeeded"
    RECOVERY_FAILED = "recovery.failed"

    COMPARISON_COMPLETED = "comparison.completed"
    REPORT_STARTED = "report.started"
    REPORT_COMPLETED = "report.completed"
    REPORT_FAILED = "report.failed"

    MONITOR_DISPATCHED = "monitor.dispatched"
    MONITOR_VALIDATED = "monitor.validated"
    CONDITION_EVALUATED = "condition.evaluated"
    NOTIFICATION_GENERATED = "notification.generated"


class ExecutionEvent(BaseModel):
    """Single immutable event persisted and streamed for a generation or execution run."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=120)
    run_id: str = Field(min_length=1, max_length=120)
    sequence_number: int = Field(ge=1)
    event_type: RunEventType
    timestamp: datetime
    node_id: str = Field(min_length=1, max_length=120)
    parent_node_id: str | None = Field(default=None, max_length=120)
    status: str = Field(min_length=1, max_length=40)
    message: str = Field(min_length=1, max_length=1000)
    duration_ms: int | None = Field(default=None, ge=0)
    metadata: dict[str, Any] = Field(default_factory=dict)


class GenerationRunStatus(str, Enum):
    """Status of an asynchronous workflow generation run."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class GenerationRunRecord(BaseModel):
    """Persisted record of a recording-to-workflow generation pipeline run."""

    model_config = ConfigDict(extra="forbid")

    id: str
    recording_id: str
    status: GenerationRunStatus
    workflow_id: str | None = None
    interpreter_summary: dict[str, Any] | None = None
    model_calls: int = Field(default=0, ge=0)
    total_input_tokens: int = Field(default=0, ge=0)
    total_output_tokens: int = Field(default=0, ge=0)
    estimated_cost_usd: float = Field(default=0.0, ge=0.0)
    started_at: datetime
    completed_at: datetime | None = None
    duration_ms: int = Field(default=0, ge=0)
    error_message: str | None = None


class GenerationStartResponse(BaseModel):
    """Immediate response returned by POST /api/v1/recordings/{id}/generate."""

    model_config = ConfigDict(extra="forbid")

    generation_id: str
    run_id: str
    recording_id: str
    status: GenerationRunStatus
