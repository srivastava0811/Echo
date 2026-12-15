"""Deterministic Monitoring Manager coordinating authorization, locking, execution, conditions & notifications."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.logging import get_logger
from app.database.execution_repository import SQLiteExecutionRepository
from app.database.phase4_repository import SQLiteMonitorRepository
from app.database.workflow_repository import (
    SQLiteWorkflowRepository,
    compute_workflow_approval_hash,
)
from app.engine.variable_resolver import VariableResolver
from app.monitoring.condition_evaluator import evaluate_monitoring_conditions
from app.notifications.notification_manager import NotificationManager
from app.orchestrator.events import RunEventManager
from app.orchestrator.orchestrator import EchoOrchestrator
from app.schemas.events import RunEventType
from app.schemas.execution import ExecutionRecord, ExecutionRequest, ExecutionStatus, TriggerType
from app.schemas.monitor import (
    MonitorActivityStatus,
    MonitorCreateRequest,
    MonitorLifecycleStatus,
    MonitorNextRunResponse,
    MonitorRecord,
    MonitorUpdateRequest,
)
from app.schemas.notification import NotificationSeverity, NotificationType
from app.schemas.report import ExecutionReport, SnapshotComparisonResult
from app.schemas.schedule import Phase4ScheduleType
from app.schemas.workflow import WorkflowRecord, WorkflowStatus
from app.scheduling.schedule_validator import (
    compute_next_run_at,
    format_schedule_summary,
    schedule_to_trigger_type,
    validate_schedule_for_origins,
)
from app.scheduling.scheduler import EchoScheduler
from app.security.policy_validator import validate_workflow_security_policy

logger = get_logger("echo.monitoring.manager")


class MonitoringManager:
    """Coordinates autonomous monitoring lifecycle, authorization, locks, and reporting."""

    def __init__(
        self,
        *,
        settings: Settings,
        monitor_repo: SQLiteMonitorRepository,
        workflow_repo: SQLiteWorkflowRepository,
        execution_repo: SQLiteExecutionRepository,
        orchestrator: EchoOrchestrator,
        notification_manager: NotificationManager,
        event_manager: RunEventManager,
        scheduler: EchoScheduler,
    ) -> None:
        self.settings = settings
        self.monitor_repo = monitor_repo
        self.workflow_repo = workflow_repo
        self.execution_repo = execution_repo
        self.orchestrator = orchestrator
        self.notification_manager = notification_manager
        self.event_manager = event_manager
        self.scheduler = scheduler

    def reconcile_authorizations(self) -> None:
        """Pause incompatible monitors before registering restart/catch-up jobs."""
        for wid in {m.workflow_id for m in self.monitor_repo.list_all() if m.enabled}:
            try:
                self._require_approved_workflow(wid)
            except AppError as exc:
                self.invalidate_monitors_for_workflow(wid, exc.message)

    def _require_approved_workflow(self, workflow_id: str) -> WorkflowRecord:
        wf = self.workflow_repo.get_by_id(workflow_id)
        if wf is None:
            raise AppError(
                code="WORKFLOW_NOT_FOUND",
                message=f"Workflow '{workflow_id}' was not found.",
                status_code=404,
            )
        if wf.status != WorkflowStatus.APPROVED or wf.approval_hash is None:
            raise AppError(
                code="WORKFLOW_NOT_APPROVED",
                message="Only explicitly approved workflows can be monitored autonomously.",
                status_code=403,
            )
        if compute_workflow_approval_hash(wf.definition) != wf.approval_hash:
            raise AppError(
                code="APPROVAL_INVALIDATED",
                message="Workflow changed after approval and must be reviewed before enabling monitoring.",
                status_code=409,
            )
        validate_workflow_security_policy(
            wf.definition, self.settings.allowed_execution_origins
        )
        return wf

    def create_monitor(self, payload: MonitorCreateRequest) -> MonitorRecord:
        if not payload.recurring_authorized:
            raise AppError(
                code="RECURRING_AUTHORIZATION_REQUIRED",
                message=(
                    "Explicit recurring execution authorization (recurring_authorized=true) "
                    "is required to enable autonomous monitoring."
                ),
                status_code=400,
            )

        wf = self._require_approved_workflow(payload.workflow_id)
        sanitized_inputs = VariableResolver.validate_and_resolve_inputs(
            wf.definition.inputs, payload.persistent_inputs
        )
        origins = list(wf.definition.permissions.allowed_origins)
        validated_schedule = validate_schedule_for_origins(
            payload.schedule,
            workflow_origins=origins,
            allowed_demo_origins=self.settings.allowed_demo_origins,
            min_external_interval_minutes=self.settings.min_external_interval_minutes,
        )

        now = datetime.now(timezone.utc)
        lifecycle = (
            MonitorLifecycleStatus.ACTIVE
            if payload.enabled
            else MonitorLifecycleStatus.PAUSED
        )
        next_run = compute_next_run_at(validated_schedule, after_utc=now) if payload.enabled else None

        monitor = MonitorRecord(
            id=f"mon_{uuid4().hex[:12]}",
            name=payload.name,
            description=payload.description,
            workflow_id=wf.id,
            workflow_name=wf.name,
            approved_workflow_version=wf.version,
            approval_fingerprint=wf.approval_hash or "",
            authorized_origins=origins,
            persistent_inputs=sanitized_inputs,
            schedule=validated_schedule,
            schedule_summary=format_schedule_summary(validated_schedule),
            enabled=payload.enabled,
            lifecycle_status=lifecycle,
            activity_status=MonitorActivityStatus.IDLE,
            execution_policy=payload.execution_policy,
            conditions=payload.conditions,
            notification_preferences=payload.notification_preferences,
            reporting_policy=payload.reporting_policy,
            next_run_at=next_run,
            recurring_authorized=True,
            created_at=now,
            updated_at=now,
        )
        self.monitor_repo.create(monitor)
        self.scheduler.sync_monitor(monitor)
        return self.monitor_repo.get_by_id(monitor.id) or monitor

    def get_monitor(self, monitor_id: str) -> MonitorRecord:
        monitor = self.monitor_repo.get_by_id(monitor_id)
        if monitor is None:
            raise AppError(
                code="MONITOR_NOT_FOUND",
                message=f"Monitor '{monitor_id}' was not found.",
                status_code=404,
            )
        return monitor

    def list_monitors(self, *, status_filter: str | None = None) -> list[MonitorRecord]:
        return self.monitor_repo.list_all(status_filter=status_filter)

    def update_monitor(self, monitor_id: str, patch: MonitorUpdateRequest) -> MonitorRecord:
        monitor = self.get_monitor(monitor_id)
        wf = self._require_approved_workflow(monitor.workflow_id)

        if patch.name is not None:
            monitor.name = patch.name
        if patch.description is not None:
            monitor.description = patch.description
        if patch.persistent_inputs is not None:
            monitor.persistent_inputs = VariableResolver.validate_and_resolve_inputs(
                wf.definition.inputs, patch.persistent_inputs
            )
        if patch.schedule is not None:
            validated_schedule = validate_schedule_for_origins(
                patch.schedule,
                workflow_origins=list(wf.definition.permissions.allowed_origins),
                allowed_demo_origins=self.settings.allowed_demo_origins,
                min_external_interval_minutes=self.settings.min_external_interval_minutes,
            )
            monitor.schedule = validated_schedule
            monitor.schedule_summary = format_schedule_summary(validated_schedule)
        if patch.execution_policy is not None:
            monitor.execution_policy = patch.execution_policy
        if patch.conditions is not None:
            monitor.conditions = patch.conditions
        if patch.notification_preferences is not None:
            monitor.notification_preferences = patch.notification_preferences
        if patch.reporting_policy is not None:
            monitor.reporting_policy = patch.reporting_policy
        if patch.recurring_authorized is True:
            monitor.recurring_authorized = True
            monitor.approved_workflow_version = wf.version
            monitor.approval_fingerprint = wf.approval_hash or ""
            monitor.authorized_origins = list(wf.definition.permissions.allowed_origins)
            if monitor.lifecycle_status in (
                MonitorLifecycleStatus.REQUIRES_REVIEW,
                MonitorLifecycleStatus.REQUIRES_ATTENTION,
            ):
                monitor.lifecycle_status = MonitorLifecycleStatus.PAUSED
                monitor.attention_reason = None

        monitor.updated_at = datetime.now(timezone.utc)
        if monitor.enabled and monitor.lifecycle_status == MonitorLifecycleStatus.ACTIVE:
            monitor.next_run_at = compute_next_run_at(monitor.schedule)
        self.monitor_repo.update(monitor)
        self.scheduler.sync_monitor(monitor)
        return self.monitor_repo.get_by_id(monitor.id) or monitor

    def pause_monitor(self, monitor_id: str) -> MonitorRecord:
        """Pause future scheduled dispatches cleanly (in-flight runs finish safely)."""
        monitor = self.get_monitor(monitor_id)
        monitor.enabled = False
        monitor.lifecycle_status = MonitorLifecycleStatus.PAUSED
        monitor.next_run_at = None
        monitor.updated_at = datetime.now(timezone.utc)
        self.monitor_repo.update(monitor)
        self.scheduler.remove_monitor(monitor.id)
        return monitor

    def resume_monitor(self, monitor_id: str) -> MonitorRecord:
        monitor = self.get_monitor(monitor_id)
        wf = self._require_approved_workflow(monitor.workflow_id)
        if monitor.approval_fingerprint != wf.approval_hash:
            raise AppError(
                code="WORKFLOW_REVIEW_REQUIRED",
                message=(
                    "Workflow permissions or steps changed since monitoring was authorized. "
                    "Please re-authorize monitoring after reviewing the workflow."
                ),
                status_code=409,
            )
        if not monitor.recurring_authorized:
            raise AppError(
                code="RECURRING_AUTHORIZATION_REQUIRED",
                message="Monitor requires explicit recurring execution authorization.",
                status_code=403,
            )

        monitor.enabled = True
        monitor.lifecycle_status = MonitorLifecycleStatus.ACTIVE
        monitor.consecutive_failures = 0
        monitor.attention_reason = None
        monitor.next_run_at = compute_next_run_at(monitor.schedule)
        monitor.updated_at = datetime.now(timezone.utc)
        self.monitor_repo.update(monitor)
        self.scheduler.sync_monitor(monitor)
        return self.monitor_repo.get_by_id(monitor.id) or monitor

    def disable_monitor(self, monitor_id: str) -> MonitorRecord:
        monitor = self.get_monitor(monitor_id)
        monitor.enabled = False
        monitor.lifecycle_status = MonitorLifecycleStatus.DISABLED
        monitor.next_run_at = None
        monitor.updated_at = datetime.now(timezone.utc)
        self.monitor_repo.update(monitor)
        self.scheduler.remove_monitor(monitor.id)
        return monitor

    def delete_monitor(self, monitor_id: str) -> bool:
        self.scheduler.remove_monitor(monitor_id)
        return self.monitor_repo.delete_by_id(monitor_id)

    def get_next_run_info(self, monitor_id: str) -> MonitorNextRunResponse:
        monitor = self.get_monitor(monitor_id)
        return MonitorNextRunResponse(
            monitor_id=monitor.id,
            next_run_at=monitor.next_run_at,
            timezone=monitor.schedule.timezone,
            schedule_summary=monitor.schedule_summary,
            lifecycle_status=monitor.lifecycle_status,
        )

    def invalidate_monitors_for_workflow(self, workflow_id: str, reason: str) -> list[str]:
        """Pause affected monitors when an underlying workflow changes or loses approval."""
        affected: list[str] = []
        for monitor in self.monitor_repo.list_by_workflow(workflow_id):
            monitor.enabled = False
            monitor.lifecycle_status = MonitorLifecycleStatus.REQUIRES_REVIEW
            monitor.next_run_at = None
            monitor.attention_reason = reason
            monitor.updated_at = datetime.now(timezone.utc)
            self.monitor_repo.update(monitor)
            self.scheduler.remove_monitor(monitor.id)
            self.notification_manager.emit_notification(
                notification_type=NotificationType.WORKFLOW_REVIEW_REQUIRED,
                severity=NotificationSeverity.WARNING,
                title=f"Review needed: {monitor.name}",
                description=reason,
                dedup_key=f"wf_review:{monitor.id}:{datetime.now(timezone.utc).strftime('%Y%m%d%H%M')}",
                monitor_id=monitor.id,
                monitor_name=monitor.name,
                destination_path=f"/monitoring/{monitor.id}",
            )
            affected.append(monitor.id)
        return affected

    async def run_now(self, monitor_id: str) -> ExecutionRecord:
        """Execute an authorized monitor immediately while enforcing concurrency locks."""
        monitor = self.get_monitor(monitor_id)
        wf = self._require_approved_workflow(monitor.workflow_id)
        if monitor.approval_fingerprint != wf.approval_hash:
            self.invalidate_monitors_for_workflow(
                wf.id, "Workflow changed since monitor authorization; review required."
            )
            raise AppError(
                code="WORKFLOW_REVIEW_REQUIRED",
                message="Workflow changed after monitoring authorization and requires review.",
                status_code=409,
            )
        exec_record = await self._dispatch_execution(
            monitor=monitor,
            trigger_type=TriggerType.MANUAL,
            dispatch_key=f"manual_now:{monitor.id}:{uuid4().hex[:8]}",
            scheduled_for=None,
            raise_on_busy=True,
        )
        fresh = self.monitor_repo.get_by_id(monitor.id)
        if (
            fresh is not None
            and fresh.enabled
            and fresh.lifecycle_status == MonitorLifecycleStatus.ACTIVE
            and fresh.schedule.schedule_type == Phase4ScheduleType.INTERVAL
        ):
            self.scheduler.sync_monitor(fresh, reset_interval=True)
        return exec_record

    async def dispatch_scheduled_monitor(
        self,
        monitor_id: str,
        scheduled_for: datetime | None,
        dispatch_key: str | None,
    ) -> ExecutionRecord | None:
        """Entrypoint invoked by APScheduler when a recurring/one-time job fires."""
        monitor = self.monitor_repo.get_by_id(monitor_id)
        if monitor is None:
            return None
        if not monitor.enabled or monitor.lifecycle_status != MonitorLifecycleStatus.ACTIVE:
            return None

        try:
            wf = self._require_approved_workflow(monitor.workflow_id)
            if monitor.approval_fingerprint != wf.approval_hash:
                self.invalidate_monitors_for_workflow(
                    wf.id, "Workflow changed since monitor authorization; monitor paused for review."
                )
                return None
        except AppError as exc:
            self.invalidate_monitors_for_workflow(monitor.workflow_id, exc.message)
            return None

        key = dispatch_key or f"sched:{monitor.id}:{datetime.now(timezone.utc).isoformat()}"
        return await self._dispatch_execution(
            monitor=monitor,
            trigger_type=schedule_to_trigger_type(monitor.schedule),
            dispatch_key=key,
            scheduled_for=scheduled_for,
            raise_on_busy=False,
        )

    async def _dispatch_execution(
        self,
        *,
        monitor: MonitorRecord,
        trigger_type: TriggerType,
        dispatch_key: str,
        scheduled_for: datetime | None,
        raise_on_busy: bool,
    ) -> ExecutionRecord:
        now = datetime.now(timezone.utc)
        since_hour = now - timedelta(hours=1)
        if (
            self.monitor_repo.count_recent_dispatches(monitor.id, since_utc=since_hour)
            >= monitor.execution_policy.max_runs_per_hour
        ):
            reason = (
                f"Skipped scheduled run: exceeded limit of {monitor.execution_policy.max_runs_per_hour} runs/hour."
            )
            self.monitor_repo.record_dispatch(
                dispatch_key=dispatch_key,
                monitor_id=monitor.id,
                scheduled_for=scheduled_for,
                execution_id=None,
                status="skipped",
                reason=reason,
            )
            monitor.last_skipped_reason = reason
            monitor.updated_at = now
            self.monitor_repo.update(monitor)
            if raise_on_busy:
                raise AppError(code="MONITOR_RATE_LIMIT", message=reason, status_code=429)
            return None  # type: ignore[return-value]

        temp_lock_token = f"pending_{uuid4().hex[:8]}"
        if not self.monitor_repo.acquire_lock(monitor.id, temp_lock_token):
            reason = "Previous execution still running; overlapping run skipped cleanly."
            self.monitor_repo.record_dispatch(
                dispatch_key=dispatch_key,
                monitor_id=monitor.id,
                scheduled_for=scheduled_for,
                execution_id=None,
                status="skipped",
                reason=reason,
            )
            monitor.last_skipped_reason = reason
            monitor.updated_at = now
            self.monitor_repo.update(monitor)
            if raise_on_busy:
                raise AppError(code="MONITOR_ALREADY_RUNNING", message=reason, status_code=409)
            return None  # type: ignore[return-value]

        if not self.monitor_repo.record_dispatch(
            dispatch_key=dispatch_key,
            monitor_id=monitor.id,
            scheduled_for=scheduled_for,
            execution_id=None,
            status="dispatched",
        ):
            self.monitor_repo.release_lock(monitor.id, temp_lock_token)
            if raise_on_busy:
                raise AppError(
                    code="DUPLICATE_DISPATCH",
                    message="Duplicate dispatch prevented.",
                    status_code=409,
                )
            return None  # type: ignore[return-value]

        monitor.activity_status = MonitorActivityStatus.QUEUED
        monitor.last_skipped_reason = None
        monitor.updated_at = now
        self.monitor_repo.update(monitor)

        async def _post_hook(
            exec_record: ExecutionRecord,
            comparison: SnapshotComparisonResult | None,
            report: ExecutionReport | None,
        ) -> None:
            await self._finalize_monitor_run(monitor.id, exec_record, comparison, report)

        async def _cleanup_hook(exec_record: ExecutionRecord) -> None:
            self.monitor_repo.release_lock(monitor.id)
            fresh = self.monitor_repo.get_by_id(monitor.id)
            if fresh is not None and fresh.activity_status != MonitorActivityStatus.IDLE:
                fresh.activity_status = MonitorActivityStatus.IDLE
                fresh.updated_at = datetime.now(timezone.utc)
                self.monitor_repo.update(fresh)

        try:
            exec_req = ExecutionRequest(
                inputs=monitor.persistent_inputs,
                execution_mode=monitor.execution_policy.execution_mode,
                self_healing=monitor.execution_policy.self_healing,
                user_confirmed=True,
            )
            exec_record = await self.orchestrator.start_execution(
                monitor.workflow_id,
                exec_req,
                trigger_type=trigger_type,
                trigger_id=monitor.id,
                reporting_policy=monitor.reporting_policy,
                execution_policy=monitor.execution_policy,
                post_execution_hook=_post_hook,
                on_cleanup_hook=_cleanup_hook,
            )
            return exec_record
        except Exception:
            self.monitor_repo.release_lock(monitor.id, temp_lock_token)
            fresh = self.monitor_repo.get_by_id(monitor.id)
            if fresh is not None:
                fresh.activity_status = MonitorActivityStatus.IDLE
                fresh.updated_at = datetime.now(timezone.utc)
                self.monitor_repo.update(fresh)
            if raise_on_busy:
                raise
            return None  # type: ignore[return-value]

    async def _finalize_monitor_run(
        self,
        monitor_id: str,
        exec_record: ExecutionRecord,
        comparison: SnapshotComparisonResult | None,
        report: ExecutionReport | None,
    ) -> None:
        monitor = self.monitor_repo.get_by_id(monitor_id)
        if monitor is None:
            return

        now = datetime.now(timezone.utc)
        monitor.last_execution_id = exec_record.execution_id
        monitor.last_execution_status = exec_record.status.value
        monitor.last_execution_at = exec_record.completed_at or now
        monitor.total_runs += 1
        monitor.activity_status = MonitorActivityStatus.IDLE

        succeeded = exec_record.status in (
            ExecutionStatus.COMPLETED,
            ExecutionStatus.SUCCEEDED,
        )
        if succeeded and exec_record.snapshot_id:
            if not monitor.baseline_execution_id:
                monitor.baseline_execution_id = exec_record.execution_id

        auto_paused = False
        if exec_record.status == ExecutionStatus.AWAITING_APPROVAL:
            monitor.lifecycle_status = MonitorLifecycleStatus.PAUSED
            monitor.enabled = False
            monitor.attention_reason = "Execution paused awaiting human recovery approval."
            self.scheduler.remove_monitor(monitor.id)
        elif exec_record.status in (
            ExecutionStatus.FAILED,
            ExecutionStatus.OUTCOME_UNCERTAIN,
        ):
            monitor.consecutive_failures += 1
            if (
                monitor.consecutive_failures
                >= monitor.execution_policy.max_consecutive_failures
            ):
                auto_paused = True
                monitor.enabled = False
                monitor.lifecycle_status = MonitorLifecycleStatus.REQUIRES_ATTENTION
                monitor.attention_reason = (
                    f"Automatically paused after {monitor.consecutive_failures} consecutive failure(s)."
                )
                monitor.next_run_at = None
                self.scheduler.remove_monitor(monitor.id)
        elif succeeded:
            monitor.consecutive_failures = 0
            if monitor.schedule.schedule_type == Phase4ScheduleType.ONE_TIME:
                monitor.enabled = False
                monitor.lifecycle_status = MonitorLifecycleStatus.COMPLETED
                monitor.next_run_at = None
                self.scheduler.remove_monitor(monitor.id)

        # Evaluate structured monitoring conditions deterministically
        cond_results = evaluate_monitoring_conditions(
            monitor_id=monitor.id,
            conditions=monitor.conditions,
            record=exec_record,
            comparison=comparison,
            monitor_repo=self.monitor_repo,
        )
        matched_cnt = sum(1 for c in cond_results if c.matched)
        await self.event_manager.emit(
            exec_record.run_id,
            RunEventType.CONDITION_EVALUATED,
            "condition_evaluator",
            "succeeded",
            (
                f"Evaluated {len(cond_results)} rule(s): {matched_cnt} matched"
                if cond_results
                else "No custom monitoring rules configured"
            ),
            metadata={
                "monitor_id": monitor.id,
                "results": [c.model_dump(mode="json") for c in cond_results],
            },
        )

        # Generate deduplicated in-app notifications
        emitted_ntfs = self.notification_manager.evaluate_run_notifications(
            monitor=monitor,
            execution=exec_record,
            comparison=comparison,
            condition_results=cond_results,
            report=report,
            auto_paused=auto_paused,
        )
        if emitted_ntfs:
            monitor.total_discoveries += sum(
                1
                for n in emitted_ntfs
                if n.notification_type
                in (
                    NotificationType.NEW_INFORMATION_DISCOVERED,
                    NotificationType.TRACKED_VALUE_CHANGED,
                    NotificationType.THRESHOLD_CONDITION_SATISFIED,
                )
            )
            await self.event_manager.emit(
                exec_record.run_id,
                RunEventType.NOTIFICATION_GENERATED,
                "notification_manager",
                "succeeded",
                f"Generated {len(emitted_ntfs)} notification(s)",
                metadata={"notification_ids": [n.id for n in emitted_ntfs]},
            )
        else:
            await self.event_manager.emit(
                exec_record.run_id,
                RunEventType.NOTIFICATION_GENERATED,
                "notification_manager",
                "skipped",
                "Recorded cleanly without routine notification",
            )

        if monitor.enabled and monitor.lifecycle_status == MonitorLifecycleStatus.ACTIVE:
            should_reset = (
                monitor.schedule.schedule_type == Phase4ScheduleType.INTERVAL
                and exec_record.trigger_type == TriggerType.MANUAL
            )
            self.scheduler.sync_monitor(monitor, reset_interval=should_reset)
        else:
            monitor.updated_at = now
            self.monitor_repo.update(monitor)
