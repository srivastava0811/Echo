"""Authoritative Pydantic schemas for Phase 4 operational analytics."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

AnalyticsTimeRange = Literal["24h", "7d", "30d", "all"]


class AnalyticsSummaryMetrics(BaseModel):
    """Deterministic operational totals and accurately denominator-scoped rates."""

    model_config = ConfigDict(extra="forbid")

    total_executions: int = Field(ge=0)
    manual_executions: int = Field(ge=0)
    scheduled_executions: int = Field(ge=0)
    successful_executions: int = Field(ge=0)
    failed_executions: int = Field(ge=0)
    partial_executions: int = Field(ge=0)
    cancelled_executions: int = Field(ge=0)
    execution_success_rate: float | None = None
    average_duration_ms: int | None = None
    recovery_attempts: int = Field(ge=0)
    successful_recoveries: int = Field(ge=0)
    recovery_success_rate: float | None = None
    active_monitors: int = Field(ge=0)
    total_monitors: int = Field(ge=0)
    discoveries_count: int = Field(ge=0)
    notifications_count: int = Field(ge=0)
    ai_invocations: int = Field(ge=0)
    total_input_tokens: int = Field(ge=0)
    total_output_tokens: int = Field(ge=0)
    estimated_cost_usd: float = Field(ge=0.0)


class ExecutionActivityBucket(BaseModel):
    """Time-bucketed execution success/failure counts."""

    model_config = ConfigDict(extra="forbid")

    bucket: str
    succeeded: int = Field(ge=0)
    failed: int = Field(ge=0)
    other: int = Field(ge=0)


class OutcomeDistributionItem(BaseModel):
    """Execution status breakdown."""

    model_config = ConfigDict(extra="forbid")

    status: str
    count: int = Field(ge=0)


class RecoveryPerformanceBucket(BaseModel):
    """Recovery attempts segmented by tier and outcome."""

    model_config = ConfigDict(extra="forbid")

    tier: str
    succeeded: int = Field(ge=0)
    failed: int = Field(ge=0)
    stopped: int = Field(ge=0)


class DiscoveryTrendBucket(BaseModel):
    """Time-bucketed meaningful monitoring discoveries."""

    model_config = ConfigDict(extra="forbid")

    bucket: str
    discoveries: int = Field(ge=0)


class WorkflowPerformanceRow(BaseModel):
    """Per-workflow execution reliability & timing summary."""

    model_config = ConfigDict(extra="forbid")

    workflow_id: str
    workflow_name: str
    total_executions: int = Field(ge=0)
    successful_executions: int = Field(ge=0)
    success_rate: float | None = None
    average_duration_ms: int | None = None


class AnalyticsDashboardResponse(BaseModel):
    """Complete analytics payload derived strictly from persisted SQLite data."""

    model_config = ConfigDict(extra="forbid")

    time_range: AnalyticsTimeRange
    summary: AnalyticsSummaryMetrics
    execution_activity: list[ExecutionActivityBucket] = Field(default_factory=list)
    outcome_distribution: list[OutcomeDistributionItem] = Field(default_factory=list)
    recovery_performance: list[RecoveryPerformanceBucket] = Field(default_factory=list)
    discovery_trends: list[DiscoveryTrendBucket] = Field(default_factory=list)
    workflow_performance: list[WorkflowPerformanceRow] = Field(default_factory=list)
