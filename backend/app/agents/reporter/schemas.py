"""Typed input and structured output schemas for the Phase 3 Reporter Agent."""

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.execution import ExtractedOutput
from app.schemas.recovery import RecoveryAttemptRecord
from app.schemas.report import ReportFinding, SnapshotComparisonResult


class ReporterInput(BaseModel):
    """Sanitized execution evidence supplied to the Reporter Agent."""

    model_config = ConfigDict(extra="forbid")

    execution_id: str
    workflow_id: str
    workflow_name: str
    workflow_version: int = Field(ge=1)
    task_objective: str
    sanitized_inputs: dict[str, str | int | float | bool] = Field(default_factory=dict)
    execution_status: str
    duration_ms: int = Field(ge=0)
    completed_steps: list[str] = Field(default_factory=list)
    failed_step_id: str | None = None
    incomplete_work: list[str] = Field(default_factory=list)
    validated_outputs: list[ExtractedOutput] = Field(default_factory=list)
    source_references: list[str] = Field(default_factory=list)
    recovery_attempts: list[RecoveryAttemptRecord] = Field(default_factory=list)
    comparison: SnapshotComparisonResult | None = None
    deterministic_summary_text: str = ""
    deterministic_metrics: dict[str, int | float | dict[str, int]] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)


class ReporterStructuredOutput(BaseModel):
    """Grounded structured report output validated before persistence."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    executive_summary: str = Field(min_length=1, max_length=1600)
    key_findings: list[ReportFinding] = Field(default_factory=list)
    accomplishments: list[str] = Field(default_factory=list)
    detected_changes: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    incomplete_work: list[str] = Field(default_factory=list)
    source_references: list[str] = Field(default_factory=list)
    recommended_next_steps: list[str] = Field(default_factory=list)
