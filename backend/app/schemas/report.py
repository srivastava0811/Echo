"""Phase 3 Historical Snapshot Comparison and Reporter Agent output schemas."""

from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ReportingStatus(str, Enum):
    """Lifecycle state of report generation tracked independently from execution."""

    NOT_REQUESTED = "not_requested"
    PENDING = "pending"
    GENERATING = "generating"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ReportMode(str, Enum):
    """Supported execution reporting policies."""

    DETERMINISTIC = "deterministic"
    AUTO = "auto"
    AI = "ai"


class SnapshotFieldDiff(BaseModel):
    """Field-level change detected deterministically between compatible snapshots."""

    model_config = ConfigDict(extra="forbid")

    field: str
    previous_value: Any = None
    current_value: Any = None
    numeric_delta: float | None = None
    percent_change: float | None = None


class SnapshotRecordChange(BaseModel):
    """Added, removed, or modified structured item between snapshots."""

    model_config = ConfigDict(extra="forbid")

    record_key: str
    change_type: Literal["added", "removed", "modified"]
    previous_record: dict[str, Any] | None = None
    current_record: dict[str, Any] | None = None
    field_diffs: list[SnapshotFieldDiff] = Field(default_factory=list)


class SnapshotComparisonResult(BaseModel):
    """Deterministic comparison between a current execution snapshot and compatible baseline."""

    model_config = ConfigDict(extra="forbid")

    compatible: bool
    reason: str | None = None
    baseline_snapshot_id: str | None = None
    baseline_execution_id: str | None = None
    current_snapshot_id: str | None = None
    current_execution_id: str
    added: list[SnapshotRecordChange] = Field(default_factory=list)
    removed: list[SnapshotRecordChange] = Field(default_factory=list)
    modified: list[SnapshotRecordChange] = Field(default_factory=list)
    unchanged_count: int = Field(default=0, ge=0)
    summary_text: str


class ReportFinding(BaseModel):
    """Single structured, source-attributed finding inside an ExecutionReport."""

    model_config = ConfigDict(extra="forbid")

    id: str
    title: str
    description: str
    category: Literal["data", "change", "recovery", "warning", "completion"] = "data"
    supporting_output_ids: list[str] = Field(default_factory=list)
    source_urls: list[str] = Field(default_factory=list)
    uncertainty: str | None = None


class ExecutionReport(BaseModel):
    """Persisted, grounded execution report combining Reporter Agent or deterministic analysis."""

    model_config = ConfigDict(extra="forbid")

    id: str
    execution_id: str
    workflow_id: str
    workflow_version: int = Field(ge=1)
    schema_version: str = "1.0.0"
    status: ReportingStatus
    generation_mode: Literal["ai", "deterministic"]
    title: str
    executive_summary: str
    execution_status: str
    key_findings: list[ReportFinding] = Field(default_factory=list)
    accomplishments: list[str] = Field(default_factory=list)
    detected_changes: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    incomplete_work: list[str] = Field(default_factory=list)
    source_references: list[str] = Field(default_factory=list)
    recommended_next_steps: list[str] = Field(default_factory=list)
    comparison: SnapshotComparisonResult | None = None
    recovery_summary: str | None = None
    model_name: str | None = None
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    estimated_cost_usd: float = Field(default=0.0, ge=0.0)
    duration_ms: int = Field(default=0, ge=0)
    generated_at: datetime
    error_message: str | None = None


class ReportGenerateRequest(BaseModel):
    """Explicit request to generate or regenerate an execution report."""

    model_config = ConfigDict(extra="forbid")

    mode: ReportMode = ReportMode.AUTO
    regenerate: bool = False
