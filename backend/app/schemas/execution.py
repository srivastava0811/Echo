"""Workflow execution settings and result schemas."""

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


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
    self_healing: bool = True


class ExecutionStatus(str, Enum):
    """Execution lifecycle state."""

    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    AWAITING_APPROVAL = "awaiting_approval"


class StepExecutionResult(BaseModel):
    """Execution outcome for an individual workflow step."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    step_id: str = Field(min_length=1, max_length=64)
    status: ExecutionStatus
    started_at: datetime
    completed_at: datetime | None = None
    duration_ms: int = Field(default=0, ge=0)
    attempts: int = Field(default=1, ge=1, le=10)
    recovery_tier_used: int | None = Field(default=None, ge=1, le=3)
    error_message: str | None = Field(default=None, max_length=1000)


class ExecutionResult(BaseModel):
    """Complete execution outcome for a workflow run."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    execution_id: str = Field(min_length=1, max_length=120)
    workflow_id: str = Field(min_length=1, max_length=120)
    workflow_version: int = Field(ge=1)
    status: ExecutionStatus
    started_at: datetime
    completed_at: datetime | None = None
    duration_ms: int = Field(default=0, ge=0)
    step_results: list[StepExecutionResult] = Field(default_factory=list)
    outputs: dict[str, str | int | float | bool | None] = Field(default_factory=dict)
    error_summary: str | None = Field(default=None, max_length=1000)
