"""SQLite repositories for Phase 4 monitors, concurrency locks, dispatches, and notifications."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Literal

from app.database.execution_repository import _SQLiteMixin
from app.schemas.monitor import (
    MonitorActivityStatus,
    MonitorExecutionPolicy,
    MonitorLifecycleStatus,
    MonitorNotificationPreferences,
    MonitorRecord,
    MonitoringCondition,
    ReportingPolicyMode,
)
from app.schemas.notification import (
    NotificationRecord,
    NotificationSeverity,
    NotificationType,
)
from app.schemas.schedule import ScheduleConfig


class SQLiteMonitorRepository(_SQLiteMixin):
    """Persists monitors, distributed-safe single-node locks, dispatches, and condition state."""

    def initialize(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS monitors (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL,
                    workflow_id TEXT NOT NULL,
                    workflow_name TEXT NOT NULL,
                    approved_workflow_version INTEGER NOT NULL,
                    approval_fingerprint TEXT NOT NULL,
                    authorized_origins_json TEXT NOT NULL,
                    persistent_inputs_json TEXT NOT NULL,
                    schedule_json TEXT NOT NULL,
                    schedule_summary TEXT NOT NULL,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    lifecycle_status TEXT NOT NULL,
                    activity_status TEXT NOT NULL,
                    execution_policy_json TEXT NOT NULL,
                    conditions_json TEXT NOT NULL,
                    notification_prefs_json TEXT NOT NULL,
                    reporting_policy TEXT NOT NULL,
                    baseline_execution_id TEXT,
                    last_execution_id TEXT,
                    last_execution_status TEXT,
                    last_execution_at TEXT,
                    next_run_at TEXT,
                    consecutive_failures INTEGER NOT NULL DEFAULT 0,
                    total_runs INTEGER NOT NULL DEFAULT 0,
                    total_discoveries INTEGER NOT NULL DEFAULT 0,
                    attention_reason TEXT,
                    last_skipped_reason TEXT,
                    recurring_authorized INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_monitors_workflow
                ON monitors (workflow_id, updated_at DESC);
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS monitor_locks (
                    monitor_id TEXT PRIMARY KEY,
                    execution_id TEXT NOT NULL,
                    acquired_at TEXT NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS monitor_dispatches (
                    dispatch_key TEXT PRIMARY KEY,
                    monitor_id TEXT NOT NULL,
                    scheduled_for TEXT,
                    execution_id TEXT,
                    status TEXT NOT NULL,
                    reason TEXT,
                    created_at TEXT NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_monitor_dispatches_monitor
                ON monitor_dispatches (monitor_id, created_at DESC);
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS monitor_condition_states (
                    monitor_id TEXT NOT NULL,
                    condition_id TEXT NOT NULL,
                    last_matched INTEGER NOT NULL DEFAULT 0,
                    last_observed_value TEXT,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (monitor_id, condition_id)
                );
                """
            )
            conn.commit()

    def _row_to_monitor(self, row) -> MonitorRecord:
        return MonitorRecord(
            id=row["id"],
            name=row["name"],
            description=row["description"],
            workflow_id=row["workflow_id"],
            workflow_name=row["workflow_name"],
            approved_workflow_version=row["approved_workflow_version"],
            approval_fingerprint=row["approval_fingerprint"],
            authorized_origins=json.loads(row["authorized_origins_json"]),
            persistent_inputs=json.loads(row["persistent_inputs_json"]),
            schedule=ScheduleConfig.model_validate(json.loads(row["schedule_json"])),
            schedule_summary=row["schedule_summary"],
            enabled=bool(row["enabled"]),
            lifecycle_status=MonitorLifecycleStatus(row["lifecycle_status"]),
            activity_status=MonitorActivityStatus(row["activity_status"]),
            execution_policy=MonitorExecutionPolicy.model_validate(
                json.loads(row["execution_policy_json"])
            ),
            conditions=[
                MonitoringCondition.model_validate(item)
                for item in json.loads(row["conditions_json"])
            ],
            notification_preferences=MonitorNotificationPreferences.model_validate(
                json.loads(row["notification_prefs_json"])
            ),
            reporting_policy=ReportingPolicyMode(row["reporting_policy"]),
            baseline_execution_id=row["baseline_execution_id"],
            last_execution_id=row["last_execution_id"],
            last_execution_status=row["last_execution_status"],
            last_execution_at=(
                datetime.fromisoformat(row["last_execution_at"])
                if row["last_execution_at"]
                else None
            ),
            next_run_at=(
                datetime.fromisoformat(row["next_run_at"]) if row["next_run_at"] else None
            ),
            consecutive_failures=row["consecutive_failures"],
            total_runs=row["total_runs"],
            total_discoveries=row["total_discoveries"],
            attention_reason=row["attention_reason"],
            last_skipped_reason=row["last_skipped_reason"],
            recurring_authorized=bool(row["recurring_authorized"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def create(self, monitor: MonitorRecord) -> MonitorRecord:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO monitors (
                    id, name, description, workflow_id, workflow_name,
                    approved_workflow_version, approval_fingerprint,
                    authorized_origins_json, persistent_inputs_json,
                    schedule_json, schedule_summary, enabled,
                    lifecycle_status, activity_status, execution_policy_json,
                    conditions_json, notification_prefs_json, reporting_policy,
                    baseline_execution_id, last_execution_id, last_execution_status,
                    last_execution_at, next_run_at, consecutive_failures,
                    total_runs, total_discoveries, attention_reason, last_skipped_reason,
                    recurring_authorized, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    monitor.id,
                    monitor.name,
                    monitor.description,
                    monitor.workflow_id,
                    monitor.workflow_name,
                    monitor.approved_workflow_version,
                    monitor.approval_fingerprint,
                    json.dumps(monitor.authorized_origins),
                    json.dumps(monitor.persistent_inputs),
                    json.dumps(monitor.schedule.model_dump(mode="json")),
                    monitor.schedule_summary,
                    1 if monitor.enabled else 0,
                    monitor.lifecycle_status.value,
                    monitor.activity_status.value,
                    json.dumps(monitor.execution_policy.model_dump(mode="json")),
                    json.dumps([c.model_dump(mode="json") for c in monitor.conditions]),
                    json.dumps(monitor.notification_preferences.model_dump(mode="json")),
                    monitor.reporting_policy.value,
                    monitor.baseline_execution_id,
                    monitor.last_execution_id,
                    monitor.last_execution_status,
                    monitor.last_execution_at.isoformat() if monitor.last_execution_at else None,
                    monitor.next_run_at.isoformat() if monitor.next_run_at else None,
                    monitor.consecutive_failures,
                    monitor.total_runs,
                    monitor.total_discoveries,
                    monitor.attention_reason,
                    monitor.last_skipped_reason,
                    1 if monitor.recurring_authorized else 0,
                    monitor.created_at.isoformat(),
                    monitor.updated_at.isoformat(),
                ),
            )
            conn.commit()
        return monitor

    def update(self, monitor: MonitorRecord) -> MonitorRecord:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE monitors
                SET name = ?, description = ?, workflow_name = ?,
                    approved_workflow_version = ?, approval_fingerprint = ?,
                    authorized_origins_json = ?, persistent_inputs_json = ?,
                    schedule_json = ?, schedule_summary = ?, enabled = ?,
                    lifecycle_status = ?, activity_status = ?, execution_policy_json = ?,
                    conditions_json = ?, notification_prefs_json = ?, reporting_policy = ?,
                    baseline_execution_id = ?, last_execution_id = ?, last_execution_status = ?,
                    last_execution_at = ?, next_run_at = ?, consecutive_failures = ?,
                    total_runs = ?, total_discoveries = ?, attention_reason = ?,
                    last_skipped_reason = ?, recurring_authorized = ?, updated_at = ?
                WHERE id = ?;
                """,
                (
                    monitor.name,
                    monitor.description,
                    monitor.workflow_name,
                    monitor.approved_workflow_version,
                    monitor.approval_fingerprint,
                    json.dumps(monitor.authorized_origins),
                    json.dumps(monitor.persistent_inputs),
                    json.dumps(monitor.schedule.model_dump(mode="json")),
                    monitor.schedule_summary,
                    1 if monitor.enabled else 0,
                    monitor.lifecycle_status.value,
                    monitor.activity_status.value,
                    json.dumps(monitor.execution_policy.model_dump(mode="json")),
                    json.dumps([c.model_dump(mode="json") for c in monitor.conditions]),
                    json.dumps(monitor.notification_preferences.model_dump(mode="json")),
                    monitor.reporting_policy.value,
                    monitor.baseline_execution_id,
                    monitor.last_execution_id,
                    monitor.last_execution_status,
                    monitor.last_execution_at.isoformat() if monitor.last_execution_at else None,
                    monitor.next_run_at.isoformat() if monitor.next_run_at else None,
                    monitor.consecutive_failures,
                    monitor.total_runs,
                    monitor.total_discoveries,
                    monitor.attention_reason,
                    monitor.last_skipped_reason,
                    1 if monitor.recurring_authorized else 0,
                    monitor.updated_at.isoformat(),
                    monitor.id,
                ),
            )
            conn.commit()
        return monitor

    def get_by_id(self, monitor_id: str) -> MonitorRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM monitors WHERE id = ?;", (monitor_id,)
            ).fetchone()
        if row is None:
            return None
        return self._row_to_monitor(row)

    def list_all(self, *, status_filter: str | None = None) -> list[MonitorRecord]:
        with self._connect() as conn:
            if status_filter:
                rows = conn.execute(
                    "SELECT * FROM monitors WHERE lifecycle_status = ? ORDER BY updated_at DESC;",
                    (status_filter,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM monitors ORDER BY updated_at DESC;"
                ).fetchall()
        return [self._row_to_monitor(r) for r in rows]

    def list_by_workflow(self, workflow_id: str) -> list[MonitorRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM monitors WHERE workflow_id = ? ORDER BY updated_at DESC;",
                (workflow_id,),
            ).fetchall()
        return [self._row_to_monitor(r) for r in rows]

    def delete_by_id(self, monitor_id: str) -> bool:
        with self._connect() as conn:
            conn.execute("DELETE FROM monitor_locks WHERE monitor_id = ?;", (monitor_id,))
            conn.execute("DELETE FROM monitor_condition_states WHERE monitor_id = ?;", (monitor_id,))
            cur = conn.execute("DELETE FROM monitors WHERE id = ?;", (monitor_id,))
            conn.commit()
            return cur.rowcount > 0

    # --- Concurrency Lock & Dispatch Deduplication ---

    def acquire_lock(self, monitor_id: str, execution_id: str) -> bool:
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO monitor_locks (monitor_id, execution_id, acquired_at)
                VALUES (?, ?, ?);
                """,
                (monitor_id, execution_id, now_iso),
            )
            conn.commit()
            return cur.rowcount == 1

    def release_lock(self, monitor_id: str, execution_id: str | None = None) -> None:
        with self._connect() as conn:
            if execution_id:
                conn.execute(
                    "DELETE FROM monitor_locks WHERE monitor_id = ? AND execution_id = ?;",
                    (monitor_id, execution_id),
                )
            else:
                conn.execute("DELETE FROM monitor_locks WHERE monitor_id = ?;", (monitor_id,))
            conn.commit()

    def is_locked(self, monitor_id: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM monitor_locks WHERE monitor_id = ?;", (monitor_id,)
            ).fetchone()
            return row is not None

    def release_stale_locks(self) -> int:
        """Clear stale locks and reset runtime activity to idle after backend restart."""
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM monitor_locks;")
            conn.execute(
                "UPDATE monitors SET activity_status = ? WHERE activity_status != ?;",
                (MonitorActivityStatus.IDLE.value, MonitorActivityStatus.IDLE.value),
            )
            conn.commit()
            return cur.rowcount

    def record_dispatch(
        self,
        *,
        dispatch_key: str,
        monitor_id: str,
        scheduled_for: datetime | None,
        execution_id: str | None,
        status: Literal["dispatched", "skipped", "missed"],
        reason: str | None = None,
    ) -> bool:
        """Record dispatch key atomically. Returns False if dispatch_key was already handled."""
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO monitor_dispatches (
                    dispatch_key, monitor_id, scheduled_for, execution_id, status, reason, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    dispatch_key,
                    monitor_id,
                    scheduled_for.isoformat() if scheduled_for else None,
                    execution_id,
                    status,
                    reason,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            conn.commit()
            return cur.rowcount == 1

    def count_recent_dispatches(self, monitor_id: str, *, since_utc: datetime) -> int:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS cnt FROM monitor_dispatches
                WHERE monitor_id = ? AND status = 'dispatched' AND created_at >= ?;
                """,
                (monitor_id, since_utc.isoformat()),
            ).fetchone()
            return int(row["cnt"]) if row else 0

    def get_condition_state(self, monitor_id: str, condition_id: str) -> tuple[bool, str | None]:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT last_matched, last_observed_value FROM monitor_condition_states
                WHERE monitor_id = ? AND condition_id = ?;
                """,
                (monitor_id, condition_id),
            ).fetchone()
        if row is None:
            return False, None
        return bool(row["last_matched"]), row["last_observed_value"]

    def save_condition_state(
        self,
        monitor_id: str,
        condition_id: str,
        *,
        matched: bool,
        observed_value: str | None,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO monitor_condition_states (
                    monitor_id, condition_id, last_matched, last_observed_value, updated_at
                )
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(monitor_id, condition_id) DO UPDATE SET
                    last_matched = excluded.last_matched,
                    last_observed_value = excluded.last_observed_value,
                    updated_at = excluded.updated_at;
                """,
                (
                    monitor_id,
                    condition_id,
                    1 if matched else 0,
                    observed_value,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            conn.commit()


class SQLiteNotificationRepository(_SQLiteMixin):
    """Persists deduplicated in-app notifications with read/unread tracking."""

    def initialize(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS notifications (
                    id TEXT PRIMARY KEY,
                    notification_type TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    monitor_id TEXT,
                    monitor_name TEXT,
                    execution_id TEXT,
                    report_id TEXT,
                    comparison_id TEXT,
                    dedup_key TEXT NOT NULL UNIQUE,
                    destination_path TEXT NOT NULL,
                    is_read INTEGER NOT NULL DEFAULT 0,
                    read_at TEXT,
                    created_at TEXT NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_notifications_created
                ON notifications (created_at DESC);
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_notifications_unread
                ON notifications (is_read, created_at DESC);
                """
            )
            conn.commit()

    def _row_to_notification(self, row) -> NotificationRecord:
        return NotificationRecord(
            id=row["id"],
            notification_type=NotificationType(row["notification_type"]),
            severity=NotificationSeverity(row["severity"]),
            title=row["title"],
            description=row["description"],
            monitor_id=row["monitor_id"],
            monitor_name=row["monitor_name"],
            execution_id=row["execution_id"],
            report_id=row["report_id"],
            comparison_id=row["comparison_id"],
            dedup_key=row["dedup_key"],
            destination_path=row["destination_path"],
            is_read=bool(row["is_read"]),
            read_at=datetime.fromisoformat(row["read_at"]) if row["read_at"] else None,
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    def create_if_unique(self, record: NotificationRecord) -> NotificationRecord | None:
        """Persist notification unless dedup_key already exists (returns None if deduplicated)."""
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO notifications (
                    id, notification_type, severity, title, description,
                    monitor_id, monitor_name, execution_id, report_id, comparison_id,
                    dedup_key, destination_path, is_read, read_at, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    record.id,
                    record.notification_type.value,
                    record.severity.value,
                    record.title,
                    record.description,
                    record.monitor_id,
                    record.monitor_name,
                    record.execution_id,
                    record.report_id,
                    record.comparison_id,
                    record.dedup_key,
                    record.destination_path,
                    1 if record.is_read else 0,
                    record.read_at.isoformat() if record.read_at else None,
                    record.created_at.isoformat(),
                ),
            )
            conn.commit()
            if cur.rowcount == 0:
                return None
        return record

    def list_notifications(
        self,
        *,
        unread_only: bool = False,
        notification_type: str | None = None,
        monitor_id: str | None = None,
        limit: int = 50,
    ) -> list[NotificationRecord]:
        clauses: list[str] = []
        params: list[object] = []
        if unread_only:
            clauses.append("is_read = 0")
        if notification_type:
            clauses.append("notification_type = ?")
            params.append(notification_type)
        if monitor_id:
            clauses.append("monitor_id = ?")
            params.append(monitor_id)
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM notifications {where_sql} ORDER BY created_at DESC LIMIT ?;"
        params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
        return [self._row_to_notification(r) for r in rows]

    def unread_count(self) -> int:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM notifications WHERE is_read = 0;"
            ).fetchone()
            return int(row["cnt"]) if row else 0

    def mark_read(self, notification_id: str) -> NotificationRecord | None:
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE notifications
                SET is_read = 1, read_at = COALESCE(read_at, ?)
                WHERE id = ?;
                """,
                (now_iso, notification_id),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM notifications WHERE id = ?;", (notification_id,)
            ).fetchone()
        if row is None:
            return None
        return self._row_to_notification(row)

    def mark_all_read(self) -> int:
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                """
                UPDATE notifications
                SET is_read = 1, read_at = COALESCE(read_at, ?)
                WHERE is_read = 0;
                """,
                (now_iso,),
            )
            conn.commit()
            return cur.rowcount
