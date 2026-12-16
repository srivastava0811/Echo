"""Deterministic schedule validation, timezone handling, and trigger building."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger

from app.core.exceptions import AppError
from app.schemas.execution import TriggerType
from app.schemas.schedule import Phase4ScheduleType, ScheduleConfig

_DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
_APSCHEDULER_DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def is_demo_origin_set(origins: list[str], allowed_demo_origins: list[str]) -> bool:
    """Return True iff the workflow has at least one origin and all belong to local demo origins."""
    if not origins:
        return False
    allowed = {o.rstrip("/").lower() for o in allowed_demo_origins}
    return all(o.rstrip("/").lower() in allowed for o in origins)


def validate_schedule_for_origins(
    schedule: ScheduleConfig,
    *,
    workflow_origins: list[str],
    allowed_demo_origins: list[str],
    min_external_interval_minutes: int = 15,
    now_utc: datetime | None = None,
) -> ScheduleConfig:
    """Validate frequency bounds, demo-only intervals, and timezone rules."""
    current = now_utc or datetime.now(timezone.utc)
    if schedule.schedule_type == Phase4ScheduleType.ONE_TIME:
        assert schedule.run_at is not None
        run_at_utc = (
            schedule.run_at.replace(tzinfo=timezone.utc)
            if schedule.run_at.tzinfo is None
            else schedule.run_at.astimezone(timezone.utc)
        )
        if run_at_utc <= current - timedelta(seconds=30):
            raise AppError(
                code="INVALID_SCHEDULE",
                message="One-time schedule run_at must be in the future.",
                status_code=422,
            )
        return schedule

    if schedule.schedule_type == Phase4ScheduleType.INTERVAL:
        is_demo_wf = is_demo_origin_set(workflow_origins, allowed_demo_origins)
        # Explicit public demo exception; other external websites retain their limits.
        allows_short_intervals = is_demo_origin_set(
            workflow_origins, allowed_demo_origins + ["https://huggingface.co", "https://news.ycombinator.com", "https://finance.yahoo.com"]
        )
        if schedule.interval_seconds is not None:
            if schedule.interval_seconds < 60 * min_external_interval_minutes:
                if not allows_short_intervals or schedule.interval_seconds not in (15, 30, 60):
                    raise AppError(
                        code="SCHEDULE_FREQUENCY_RESTRICTED",
                        message=(
                            "High-frequency demo intervals (15s, 30s or 60s) are only permitted "
                            "for authorized local demonstration websites, Hugging Face, Hacker News and Yahoo Finance."
                        ),
                        status_code=422,
                    )
        elif schedule.interval_minutes is not None:
            if schedule.interval_minutes < min_external_interval_minutes and not is_demo_wf:
                raise AppError(
                    code="SCHEDULE_FREQUENCY_RESTRICTED",
                    message=(
                        f"Minimum interval for non-demonstration websites is {min_external_interval_minutes} minutes."
                    ),
                    status_code=422,
                )

    return schedule


def schedule_to_trigger_type(schedule: ScheduleConfig) -> TriggerType:
    """Map Phase4ScheduleType to canonical ExecutionRecord TriggerType."""
    if schedule.schedule_type == Phase4ScheduleType.ONE_TIME:
        return TriggerType.ONE_TIME_SCHEDULED
    if schedule.schedule_type in (Phase4ScheduleType.DAILY, Phase4ScheduleType.WEEKLY):
        return TriggerType.DAILY_TIME
    return TriggerType.RECURRING_INTERVAL


def build_apscheduler_trigger(schedule: ScheduleConfig):
    """Construct a timezone-aware APScheduler trigger for a validated ScheduleConfig.

    DST handling notes:
    - During a spring-forward gap (nonexistent local time), Python ZoneInfo + fold=0 maps the
      instant consistently to the post-transition offset; CronTrigger runs cleanly in the named zone.
    - During a fall-back overlap (ambiguous local time), APScheduler CronTrigger uses first
      occurrence (fold=0) without triggering twice.
    """
    tz = ZoneInfo(schedule.timezone)
    if schedule.schedule_type == Phase4ScheduleType.ONE_TIME:
        assert schedule.run_at is not None
        run_dt = (
            schedule.run_at.replace(tzinfo=tz)
            if schedule.run_at.tzinfo is None
            else schedule.run_at.astimezone(tz)
        )
        return DateTrigger(run_date=run_dt, timezone=tz)

    if schedule.schedule_type == Phase4ScheduleType.INTERVAL:
        seconds = schedule.interval_seconds or (schedule.interval_minutes or 15) * 60
        start_dt = schedule.start_at
        if start_dt is not None and start_dt.tzinfo is None:
            start_dt = start_dt.replace(tzinfo=tz)
        return IntervalTrigger(seconds=seconds, start_date=start_dt, timezone=tz)

    assert schedule.local_time_hhmm is not None
    hh_str, mm_str = schedule.local_time_hhmm.split(":")
    hour, minute = int(hh_str), int(mm_str)

    if schedule.schedule_type == Phase4ScheduleType.DAILY:
        return CronTrigger(hour=hour, minute=minute, timezone=tz)

    dow = ",".join(_APSCHEDULER_DAYS[d] for d in schedule.days_of_week)
    return CronTrigger(day_of_week=dow, hour=hour, minute=minute, timezone=tz)


def compute_next_run_at(
    schedule: ScheduleConfig,
    *,
    after_utc: datetime | None = None,
) -> datetime | None:
    """Compute the next UTC execution instant deterministically using APScheduler trigger logic."""
    now = after_utc or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    tz = ZoneInfo(schedule.timezone)
    now_local = now.astimezone(tz)

    if schedule.schedule_type == Phase4ScheduleType.ONE_TIME:
        assert schedule.run_at is not None
        target = (
            schedule.run_at.replace(tzinfo=tz)
            if schedule.run_at.tzinfo is None
            else schedule.run_at.astimezone(tz)
        )
        target_utc = target.astimezone(timezone.utc)
        return target_utc if target_utc > now else None

    if schedule.schedule_type == Phase4ScheduleType.INTERVAL:
        seconds = schedule.interval_seconds or (schedule.interval_minutes or 15) * 60
        return (now + timedelta(seconds=seconds)).astimezone(timezone.utc)

    trigger = build_apscheduler_trigger(schedule)
    next_fire = trigger.get_next_fire_time(None, now_local)
    if next_fire is None:
        return None
    return next_fire.astimezone(timezone.utc)


def format_schedule_summary(schedule: ScheduleConfig) -> str:
    """Generate a concise, plain-English frequency summary."""
    tz = schedule.timezone
    if schedule.schedule_type == Phase4ScheduleType.ONE_TIME:
        return f"Runs once ({tz})"
    if schedule.schedule_type == Phase4ScheduleType.INTERVAL:
        if schedule.interval_seconds is not None and schedule.interval_seconds < 60:
            return f"Every {schedule.interval_seconds} seconds ({tz} · demo)"
        if schedule.interval_seconds == 60:
            return f"Every 60 seconds ({tz} · demo)"
        mins = schedule.interval_minutes or max(1, (schedule.interval_seconds or 900) // 60)
        if mins % 60 == 0:
            hrs = mins // 60
            return f"Every {hrs} hour{'s' if hrs != 1 else ''} ({tz})"
        return f"Every {mins} minute{'s' if mins != 1 else ''} ({tz})"
    if schedule.schedule_type == Phase4ScheduleType.DAILY:
        return f"Daily at {schedule.local_time_hhmm} ({tz})"
    days = ", ".join(_DAY_NAMES[d] for d in schedule.days_of_week)
    return f"Weekly ({days}) at {schedule.local_time_hhmm} ({tz})"
