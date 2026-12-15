"""Authoritative Pydantic schemas for Phase 4 schedules and time zone settings."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_HHMM_RE = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")


class Phase4ScheduleType(str, Enum):
    """Supported autonomous scheduling modes."""

    ONE_TIME = "one_time"
    INTERVAL = "interval"
    DAILY = "daily"
    WEEKLY = "weekly"


class MissedExecutionPolicy(str, Enum):
    """Deterministic behavior when scheduled triggers occurred while offline."""

    COALESCE_SKIP = "coalesce_skip"
    COALESCE_RUN_ONCE = "coalesce_run_once"


class ScheduleConfig(BaseModel):
    """Validated schedule configuration for a persistent monitor."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    schedule_type: Phase4ScheduleType
    preset: str | None = Field(default=None, max_length=64)
    interval_minutes: int | None = Field(default=None, ge=1, le=43200)
    interval_seconds: int | None = Field(default=None, ge=30, le=86400)
    run_at: datetime | None = None
    local_time_hhmm: str | None = Field(default="09:00", max_length=5)
    days_of_week: list[int] = Field(default_factory=list)
    timezone: str = Field(default="UTC", min_length=1, max_length=80)
    start_at: datetime | None = None
    missed_execution_policy: MissedExecutionPolicy = MissedExecutionPolicy.COALESCE_SKIP
    grace_period_seconds: int = Field(default=300, ge=30, le=86400)
    is_demo_interval: bool = False

    @field_validator("timezone")
    @classmethod
    def validate_iana_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"Unsupported IANA timezone '{value}'.") from exc
        return value

    @field_validator("local_time_hhmm")
    @classmethod
    def validate_hhmm(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not _HHMM_RE.match(value):
            raise ValueError("local_time_hhmm must use 24-hour HH:MM format (e.g. '09:00').")
        return value

    @field_validator("days_of_week")
    @classmethod
    def validate_days_of_week(cls, value: list[int]) -> list[int]:
        deduped = sorted(set(value))
        for day in deduped:
            if day < 0 or day > 6:
                raise ValueError("days_of_week entries must be 0 (Mon) through 6 (Sun).")
        return deduped

    @model_validator(mode="after")
    def validate_schedule_fields(self) -> "ScheduleConfig":
        if self.schedule_type == Phase4ScheduleType.ONE_TIME:
            if self.run_at is None:
                raise ValueError("one_time schedule requires run_at timestamp.")
        elif self.schedule_type == Phase4ScheduleType.INTERVAL:
            if self.interval_seconds is not None:
                if self.interval_seconds not in (30, 60) and self.interval_minutes is None:
                    raise ValueError(
                        "Sub-minute demo intervals must be explicitly 30s or 60s, or specify interval_minutes."
                    )
            elif self.interval_minutes is None:
                raise ValueError("interval schedule requires interval_minutes or demo interval_seconds.")
        elif self.schedule_type == Phase4ScheduleType.DAILY:
            if not self.local_time_hhmm:
                raise ValueError("daily schedule requires local_time_hhmm.")
        elif self.schedule_type == Phase4ScheduleType.WEEKLY:
            if not self.local_time_hhmm:
                raise ValueError("weekly schedule requires local_time_hhmm.")
            if not self.days_of_week:
                raise ValueError("weekly schedule requires at least one day in days_of_week.")
        return self
