"""Persistent APScheduler coordinator backed by SQLiteMonitorRepository."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.core.logging import get_logger
from app.database.phase4_repository import SQLiteMonitorRepository
from app.schemas.monitor import MonitorLifecycleStatus, MonitorRecord
from app.schemas.schedule import MissedExecutionPolicy, Phase4ScheduleType
from app.scheduling.schedule_validator import (
    build_apscheduler_trigger,
    compute_next_run_at,
)

logger = get_logger("echo.scheduling.scheduler")


class EchoScheduler:
    """Singleton APScheduler coordinator reconciling persisted SQLite monitor schedules."""

    def __init__(
        self,
        *,
        monitor_repo: SQLiteMonitorRepository,
        dispatch_callback: Callable[[str, datetime | None, str | None], Awaitable[None]],
        enabled: bool = True,
    ) -> None:
        self.monitor_repo = monitor_repo
        self.dispatch_callback = dispatch_callback
        self.enabled = enabled
        self._scheduler: AsyncIOScheduler | None = None
        self._started = False

    @property
    def is_running(self) -> bool:
        return self._started and self._scheduler is not None and self._scheduler.running

    def start(self) -> None:
        if not self.enabled or self._started:
            return
        self._scheduler = AsyncIOScheduler(
            timezone=timezone.utc,
            job_defaults={"coalesce": True, "max_instances": 1, "misfire_grace_time": 120},
        )
        self._scheduler.start()
        self._started = True
        logger.info("Echo APScheduler started")

    def shutdown(self) -> None:
        if self._scheduler is not None and self._scheduler.running:
            self._scheduler.shutdown(wait=False)
        self._scheduler = None
        self._started = False
        logger.info("Echo APScheduler shut down")

    async def reconcile_on_startup(self) -> list[str]:
        """Release stale locks, handle missed runs without bursting, and register active jobs."""
        self.monitor_repo.release_stale_locks()
        now = datetime.now(timezone.utc)
        reconciled_ids: list[str] = []

        for monitor in self.monitor_repo.list_all():
            if not monitor.enabled or monitor.lifecycle_status != MonitorLifecycleStatus.ACTIVE:
                self.remove_monitor(monitor.id)
                continue

            if monitor.next_run_at is not None:
                next_utc = (
                    monitor.next_run_at.replace(tzinfo=timezone.utc)
                    if monitor.next_run_at.tzinfo is None
                    else monitor.next_run_at.astimezone(timezone.utc)
                )
                if next_utc < now:
                    missed_age = (now - next_utc).total_seconds()
                    dispatch_key = f"missed:{monitor.id}:{next_utc.isoformat()}"
                    if (
                        monitor.schedule.missed_execution_policy == MissedExecutionPolicy.COALESCE_RUN_ONCE
                        and missed_age <= monitor.schedule.grace_period_seconds
                    ):
                        recorded = self.monitor_repo.record_dispatch(
                            dispatch_key=dispatch_key,
                            monitor_id=monitor.id,
                            scheduled_for=next_utc,
                            execution_id=None,
                            status="missed",
                            reason="Coalesced single catch-up within grace period after restart.",
                        )
                        if recorded:
                            try:
                                await self.dispatch_callback(
                                    monitor.id,
                                    next_utc,
                                    f"catchup:{monitor.id}:{next_utc.isoformat()}",
                                )
                            except Exception as exc:
                                logger.warning(
                                    "Catch-up dispatch failed during reconciliation",
                                    extra={"monitor_id": monitor.id, "error": str(exc)},
                                )
                    else:
                        self.monitor_repo.record_dispatch(
                            dispatch_key=dispatch_key,
                            monitor_id=monitor.id,
                            scheduled_for=next_utc,
                            execution_id=None,
                            status="skipped",
                            reason="Missed while backend offline; coalesced to next scheduled slot.",
                        )

            self.sync_monitor(monitor)
            reconciled_ids.append(monitor.id)

        return reconciled_ids

    def sync_monitor(
        self,
        monitor: MonitorRecord,
        *,
        reset_interval: bool = False,
    ) -> datetime | None:
        """Register, update, or remove the APScheduler job for a monitor."""
        if not monitor.enabled or monitor.lifecycle_status != MonitorLifecycleStatus.ACTIVE:
            self.remove_monitor(monitor.id)
            return None

        now = datetime.now(timezone.utc)
        if (
            reset_interval
            and monitor.schedule.schedule_type == Phase4ScheduleType.INTERVAL
        ):
            seconds = monitor.schedule.interval_seconds or (
                (monitor.schedule.interval_minutes or 15) * 60
            )
            next_utc: datetime | None = now + timedelta(seconds=seconds)
        else:
            next_utc = compute_next_run_at(monitor.schedule, after_utc=now)

        if next_utc is None:
            self.remove_monitor(monitor.id)
            return None

        if self.is_running and self._scheduler is not None:
            if (
                reset_interval
                and monitor.schedule.schedule_type == Phase4ScheduleType.INTERVAL
            ):
                seconds = monitor.schedule.interval_seconds or (
                    (monitor.schedule.interval_minutes or 15) * 60
                )
                tz = ZoneInfo(monitor.schedule.timezone)
                trigger = IntervalTrigger(
                    seconds=seconds,
                    start_date=next_utc.astimezone(tz),
                    timezone=tz,
                )
            else:
                trigger = build_apscheduler_trigger(monitor.schedule)
            job_id = self._job_id(monitor.id)
            self._scheduler.add_job(
                self._fire_job,
                trigger=trigger,
                id=job_id,
                args=[monitor.id],
                replace_existing=True,
                coalesce=True,
                max_instances=1,
                misfire_grace_time=monitor.schedule.grace_period_seconds,
            )
            job = self._scheduler.get_job(job_id)
            if job is not None and job.next_run_time is not None:
                next_utc = job.next_run_time.astimezone(timezone.utc)

        if monitor.next_run_at != next_utc:
            monitor.next_run_at = next_utc
            monitor.updated_at = now
            self.monitor_repo.update(monitor)

        return next_utc

    def remove_monitor(self, monitor_id: str) -> None:
        if self._scheduler is not None and self._scheduler.running:
            job_id = self._job_id(monitor_id)
            if self._scheduler.get_job(job_id) is not None:
                self._scheduler.remove_job(job_id)

    async def _fire_job(self, monitor_id: str) -> None:
        now = datetime.now(timezone.utc)
        # Round dispatch bucket to 10-second windows to prevent sub-second duplicate triggers
        bucket = int(now.timestamp() // 10)
        dispatch_key = f"sched:{monitor_id}:{bucket}"
        await self.dispatch_callback(monitor_id, now, dispatch_key)

    @staticmethod
    def _job_id(monitor_id: str) -> str:
        return f"echo_monitor_{monitor_id}"
