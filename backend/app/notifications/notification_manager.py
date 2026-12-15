"""Deterministic Notification Manager with stable deduplication and internal routing."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from app.database.phase4_repository import SQLiteNotificationRepository
from app.schemas.execution import ExecutionRecord, ExecutionStatus
from app.schemas.monitor import (
    ConditionEvaluationResult,
    MonitorRecord,
    MonitoringConditionType,
)
from app.schemas.notification import (
    NotificationRecord,
    NotificationSeverity,
    NotificationType,
)
from app.schemas.report import ExecutionReport, ReportingStatus, SnapshotComparisonResult


class NotificationManager:
    """Evaluates monitor run outcomes into deduplicated, safe in-app notifications."""

    def __init__(self, repo: SQLiteNotificationRepository) -> None:
        self.repo = repo

    def emit_notification(
        self,
        *,
        notification_type: NotificationType,
        severity: NotificationSeverity,
        title: str,
        description: str,
        dedup_key: str,
        monitor_id: str | None = None,
        monitor_name: str | None = None,
        execution_id: str | None = None,
        report_id: str | None = None,
        comparison_id: str | None = None,
        destination_path: str = "/monitoring",
    ) -> NotificationRecord | None:
        record = NotificationRecord(
            id=f"ntf_{uuid4().hex[:12]}",
            notification_type=notification_type,
            severity=severity,
            title=title[:200],
            description=description[:600],
            monitor_id=monitor_id,
            monitor_name=monitor_name,
            execution_id=execution_id,
            report_id=report_id,
            comparison_id=comparison_id,
            dedup_key=dedup_key[:240],
            destination_path=destination_path if destination_path.startswith("/") else "/monitoring",
            is_read=False,
            created_at=datetime.now(timezone.utc),
        )
        return self.repo.create_if_unique(record)

    def evaluate_run_notifications(
        self,
        *,
        monitor: MonitorRecord,
        execution: ExecutionRecord,
        comparison: SnapshotComparisonResult | None,
        condition_results: list[ConditionEvaluationResult],
        report: ExecutionReport | None,
        auto_paused: bool = False,
    ) -> list[NotificationRecord]:
        """Generate notifications strictly following Phase 4 default rules & user prefs."""
        emitted: list[NotificationRecord] = []
        prefs = monitor.notification_preferences
        exec_dest = f"/executions/{execution.execution_id}"
        monitor_dest = f"/monitoring/{monitor.id}"

        def _push(ntf: NotificationRecord | None) -> None:
            if ntf is not None:
                emitted.append(ntf)

        # 1. Human approval required
        if execution.status == ExecutionStatus.AWAITING_APPROVAL and prefs.notify_on_approval_required:
            _push(
                self.emit_notification(
                    notification_type=NotificationType.HUMAN_APPROVAL_REQUIRED,
                    severity=NotificationSeverity.WARNING,
                    title=f"Approval needed: {monitor.name}",
                    description="Scheduled run paused awaiting human review of a recovery proposal.",
                    dedup_key=f"approval:{monitor.id}:{execution.execution_id}",
                    monitor_id=monitor.id,
                    monitor_name=monitor.name,
                    execution_id=execution.execution_id,
                    destination_path=exec_dest,
                )
            )

        # 2. Execution failure (unresolved)
        if execution.status in (ExecutionStatus.FAILED, ExecutionStatus.OUTCOME_UNCERTAIN) and prefs.notify_on_failure:
            _push(
                self.emit_notification(
                    notification_type=NotificationType.EXECUTION_FAILED,
                    severity=NotificationSeverity.ERROR,
                    title=f"Monitor failed: {monitor.name}",
                    description=execution.error_summary or "Scheduled browser execution did not complete.",
                    dedup_key=f"failed:{monitor.id}:{execution.execution_id}",
                    monitor_id=monitor.id,
                    monitor_name=monitor.name,
                    execution_id=execution.execution_id,
                    destination_path=exec_dest,
                )
            )

        # 3. Monitor auto-paused due to consecutive failures
        if auto_paused and prefs.notify_on_auto_paused:
            _push(
                self.emit_notification(
                    notification_type=NotificationType.MONITOR_AUTO_PAUSED,
                    severity=NotificationSeverity.ERROR,
                    title=f"Monitor auto-paused: {monitor.name}",
                    description=monitor.attention_reason
                    or "Paused automatically after reaching consecutive failure limit.",
                    dedup_key=f"autopause:{monitor.id}:{execution.execution_id}",
                    monitor_id=monitor.id,
                    monitor_name=monitor.name,
                    execution_id=execution.execution_id,
                    destination_path=monitor_dest,
                )
            )

        # 4. Reporting failure (does not fail browser execution)
        if report and report.status == ReportingStatus.FAILED and prefs.notify_on_reporting_failure:
            _push(
                self.emit_notification(
                    notification_type=NotificationType.REPORTING_FAILURE,
                    severity=NotificationSeverity.WARNING,
                    title=f"AI reporting fallback used: {monitor.name}",
                    description=report.error_message
                    or "AI report generation failed; verified deterministic summary was saved.",
                    dedup_key=f"rpt_fail:{monitor.id}:{execution.execution_id}",
                    monitor_id=monitor.id,
                    monitor_name=monitor.name,
                    execution_id=execution.execution_id,
                    report_id=report.id,
                    destination_path=exec_dest,
                )
            )

        # 5. Threshold / condition satisfied
        threshold_notified = False
        for cond_res in condition_results:
            if not cond_res.notified:
                continue
            if cond_res.condition_type in (
                MonitoringConditionType.NUMERIC_BELOW_THRESHOLD,
                MonitoringConditionType.NUMERIC_ABOVE_THRESHOLD,
                MonitoringConditionType.NUMERIC_CHANGED_BY,
                MonitoringConditionType.SELECTED_FIELD_CHANGED,
            ):
                if prefs.notify_on_condition:
                    threshold_notified = True
                    _push(
                        self.emit_notification(
                            notification_type=NotificationType.THRESHOLD_CONDITION_SATISFIED,
                            severity=NotificationSeverity.INFO,
                            title=f"Condition matched: {monitor.name}",
                            description=cond_res.explanation,
                            dedup_key=f"cond:{monitor.id}:{cond_res.condition_id}:{execution.execution_id}",
                            monitor_id=monitor.id,
                            monitor_name=monitor.name,
                            execution_id=execution.execution_id,
                            report_id=report.id if report else None,
                            destination_path=exec_dest,
                        )
                    )

        # 6. Historical changes / new information discovered
        if comparison and comparison.compatible and prefs.notify_on_change:
            if comparison.added:
                keys = ", ".join(a.record_key for a in comparison.added[:3])
                _push(
                    self.emit_notification(
                        notification_type=NotificationType.NEW_INFORMATION_DISCOVERED,
                        severity=NotificationSeverity.SUCCESS,
                        title=f"New information: {monitor.name}",
                        description=f"Discovered {len(comparison.added)} new item(s): {keys}.",
                        dedup_key=f"added:{monitor.id}:{comparison.current_snapshot_id or execution.execution_id}:{keys}",
                        monitor_id=monitor.id,
                        monitor_name=monitor.name,
                        execution_id=execution.execution_id,
                        report_id=report.id if report else None,
                        comparison_id=comparison.current_snapshot_id,
                        destination_path=exec_dest,
                    )
                )
            elif (comparison.modified or comparison.removed) and not threshold_notified:
                _push(
                    self.emit_notification(
                        notification_type=NotificationType.TRACKED_VALUE_CHANGED,
                        severity=NotificationSeverity.INFO,
                        title=f"Tracked value updated: {monitor.name}",
                        description=comparison.summary_text,
                        dedup_key=f"changed:{monitor.id}:{comparison.current_snapshot_id or execution.execution_id}",
                        monitor_id=monitor.id,
                        monitor_name=monitor.name,
                        execution_id=execution.execution_id,
                        report_id=report.id if report else None,
                        comparison_id=comparison.current_snapshot_id,
                        destination_path=exec_dest,
                    )
                )

        # 7. Routine completion ONLY when explicitly opted in AND no higher-priority notification fired
        if (
            prefs.notify_on_completed
            and not emitted
            and execution.status in (ExecutionStatus.COMPLETED, ExecutionStatus.SUCCEEDED)
        ):
            _push(
                self.emit_notification(
                    notification_type=NotificationType.SCHEDULED_EXECUTION_COMPLETED,
                    severity=NotificationSeverity.INFO,
                    title=f"Scheduled run completed: {monitor.name}",
                    description=execution.summary.summary_text
                    if execution.summary
                    else "Completed cleanly.",
                    dedup_key=f"completed:{monitor.id}:{execution.execution_id}",
                    monitor_id=monitor.id,
                    monitor_name=monitor.name,
                    execution_id=execution.execution_id,
                    report_id=report.id if report else None,
                    destination_path=exec_dest,
                )
            )

        return emitted
