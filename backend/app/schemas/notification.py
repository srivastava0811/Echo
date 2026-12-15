"""Authoritative Pydantic schemas for Phase 4 in-app notifications."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class NotificationType(str, Enum):
    """Supported deterministic in-app notification types."""

    NEW_INFORMATION_DISCOVERED = "new_information_discovered"
    TRACKED_VALUE_CHANGED = "tracked_value_changed"
    THRESHOLD_CONDITION_SATISFIED = "threshold_condition_satisfied"
    EXECUTION_FAILED = "execution_failed"
    HUMAN_APPROVAL_REQUIRED = "human_approval_required"
    MONITOR_AUTO_PAUSED = "monitor_auto_paused"
    WORKFLOW_REVIEW_REQUIRED = "workflow_review_required"
    REPORTING_FAILURE = "reporting_failure"
    SCHEDULED_EXECUTION_COMPLETED = "scheduled_execution_completed"


class NotificationSeverity(str, Enum):
    """Semantic severity levels mapping to Obsidian Studio states."""

    INFO = "info"
    SUCCESS = "success"
    WARNING = "warning"
    ERROR = "error"


class NotificationRecord(BaseModel):
    """Persisted in-app notification record with safe internal route navigation."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: str
    notification_type: NotificationType
    severity: NotificationSeverity
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=600)
    monitor_id: str | None = None
    monitor_name: str | None = None
    execution_id: str | None = None
    report_id: str | None = None
    comparison_id: str | None = None
    dedup_key: str = Field(min_length=1, max_length=240)
    destination_path: str = Field(default="/monitoring", max_length=240)
    is_read: bool = False
    read_at: datetime | None = None
    created_at: datetime

    @field_validator("destination_path")
    @classmethod
    def validate_safe_internal_destination(cls, value: str) -> str:
        if not value.startswith("/") or value.startswith("//"):
            raise ValueError("destination_path must be a relative internal route starting with '/'.")
        return value


class NotificationListResponse(BaseModel):
    """Paginated/filtered notifications list."""

    model_config = ConfigDict(extra="forbid")

    items: list[NotificationRecord] = Field(default_factory=list)
    total: int = Field(ge=0)
    unread_count: int = Field(ge=0)


class UnreadCountResponse(BaseModel):
    """Compact header bell unread badge response."""

    model_config = ConfigDict(extra="forbid")

    unread_count: int = Field(ge=0)
