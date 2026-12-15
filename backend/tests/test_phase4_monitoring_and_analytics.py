"""Comprehensive Phase 4 tests for scheduling, monitoring, conditions, notifications, and analytics."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.database.phase4_repository import (
    SQLiteMonitorRepository,
    SQLiteNotificationRepository,
)
from app.main import create_app
from app.monitoring.condition_evaluator import evaluate_monitoring_conditions
from app.notifications.notification_manager import NotificationManager
from app.providers.llm.mock_provider import MockLLMProvider
from app.schemas.execution import (
    ExecutionMode,
    ExecutionRecord,
    ExecutionStatus,
    ExtractedOutput,
    OutcomeValidationStatus,
    TriggerType,
)
from app.schemas.monitor import (
    MonitorExecutionPolicy,
    MonitorLifecycleStatus,
    MonitoringCondition,
    MonitoringConditionType,
)
from app.schemas.notification import NotificationSeverity, NotificationType
from app.schemas.recovery import FailureClass, RecoveryAttemptRecord, RecoveryTier
from app.schemas.report import SnapshotComparisonResult, SnapshotFieldDiff, SnapshotRecordChange
from app.schemas.schedule import (
    MissedExecutionPolicy,
    Phase4ScheduleType,
    ScheduleConfig,
)
from app.schemas.workflow import (
    WorkflowDefinition,
    WorkflowRecord,
    WorkflowStatus,
    WorkflowValidationResult,
)
from app.scheduling.schedule_validator import (
    compute_next_run_at,
    format_schedule_summary,
    validate_schedule_for_origins,
)
from app.scheduling.scheduler import EchoScheduler


def _seed_approved_workflow(client: TestClient) -> str:
    wf_def = WorkflowDefinition.model_validate(
        {
            "schema_version": "1.0.0",
            "id": "wf_phase4_test",
            "version": 1,
            "name": "Catalog Monitor Flow",
            "description": "Monitor demo catalog",
            "status": "draft",
            "inputs": [
                {
                    "id": "product",
                    "name": "Product Name",
                    "type": "string",
                    "required": True,
                    "default": "Laptop",
                }
            ],
            "outputs": [],
            "permissions": {
                "allowed_domains": ["localhost"],
                "allowed_origins": ["http://localhost:8080"],
                "allow_external_navigation": False,
                "require_consequential_action_approval": True,
            },
            "settings": {
                "browser": "chromium",
                "execution_mode": "headless",
                "timeout_ms": 5000,
                "max_retries": 1,
                "self_healing": True,
            },
            "steps": [
                {
                    "id": "step_001",
                    "type": "navigate",
                    "name": "Open catalog",
                    "intent": "Open demo catalog",
                    "parameters": {"url": "http://localhost:8080/"},
                    "next_step": None,
                }
            ],
        }
    )
    now = datetime.now(timezone.utc)
    wf_record = WorkflowRecord(
        id=wf_def.id,
        name=wf_def.name,
        description=wf_def.description,
        version=wf_def.version,
        status=WorkflowStatus.DRAFT,
        definition=wf_def,
        validation_result=WorkflowValidationResult(
            valid=True,
            workflow_id=wf_def.id,
            step_count=len(wf_def.steps),
            input_count=len(wf_def.inputs),
        ),
        created_at=now,
        updated_at=now,
    )
    client.app.state.workflow_repo.create(wf_record)
    resp = client.post(f"/api/v1/workflows/{wf_record.id}/approve", json={"approved": True})
    assert resp.status_code == 200
    return wf_record.id


def test_schedule_validation_timezones_and_demo_frequency_guards() -> None:
    # Valid IANA timezone + weekly schedule summary
    weekly = ScheduleConfig(
        schedule_type=Phase4ScheduleType.WEEKLY,
        local_time_hhmm="09:30",
        days_of_week=[0, 4],
        timezone="America/New_York",
    )
    nxt = compute_next_run_at(weekly, after_utc=datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc))
    assert nxt is not None and nxt.tzinfo == timezone.utc
    assert "America/New_York" in format_schedule_summary(weekly)

    # Demo 30s allowed ONLY for localhost demo origins
    demo_sched = ScheduleConfig(
        schedule_type=Phase4ScheduleType.INTERVAL,
        interval_seconds=30,
        is_demo_interval=True,
        timezone="UTC",
    )
    validated = validate_schedule_for_origins(
        demo_sched,
        workflow_origins=["http://localhost:8080"],
        allowed_demo_origins=["http://localhost:8080"],
    )
    assert validated.interval_seconds == 30

    # External origin MUST reject 30s high-frequency schedule
    with pytest.raises(Exception) as exc_info:
        validate_schedule_for_origins(
            demo_sched,
            workflow_origins=["https://public-site.example.com"],
            allowed_demo_origins=["http://localhost:8080"],
        )
    assert "only permitted" in str(exc_info.value)

    # One-time past timestamp rejected
    with pytest.raises(Exception):
        validate_schedule_for_origins(
            ScheduleConfig(
                schedule_type=Phase4ScheduleType.ONE_TIME,
                run_at=datetime.now(timezone.utc) - timedelta(hours=1),
                timezone="UTC",
            ),
            workflow_origins=["http://localhost:8080"],
            allowed_demo_origins=["http://localhost:8080"],
        )


def test_condition_evaluator_transition_threshold_and_incompatible_baseline(tmp_path: Path) -> None:
    db_file = tmp_path / "cond.db"
    monitor_repo = SQLiteMonitorRepository(db_file)
    monitor_repo.initialize()

    cond = MonitoringCondition(
        id="price_drop",
        condition_type=MonitoringConditionType.NUMERIC_BELOW_THRESHOLD,
        output_id="products",
        field_name="price",
        threshold_value=800.0,
        currency_or_unit="USD",
        transition_only=True,
    )
    change_cond = MonitoringCondition(
        id="new_item",
        condition_type=MonitoringConditionType.NEW_RECORD_DISCOVERED,
    )
    now = datetime.now(timezone.utc)

    def _make_exec(eid: str, price: str) -> ExecutionRecord:
        return ExecutionRecord(
            execution_id=eid,
            run_id=eid,
            workflow_id="wf_1",
            workflow_name="Monitor",
            workflow_version=1,
            trigger_type=TriggerType.RECURRING_INTERVAL,
            execution_mode=ExecutionMode.HEADLESS,
            status=ExecutionStatus.COMPLETED,
            validation_status=OutcomeValidationStatus.OUTCOME_VALIDATED,
            started_at=now,
            completed_at=now,
            duration_ms=100,
            extracted_outputs=[
                ExtractedOutput(
                    output_id="products",
                    name="Products",
                    output_type="array",
                    source_url="http://localhost:8080/",
                    source_step_id="step_001",
                    extracted_at=now,
                    value=[{"name": "Laptop", "price": price}],
                    valid=True,
                )
            ],
        )

    # Run 1: $900 (above $800) -> no match; incompatible comparison -> skipped cleanly
    incomp = SnapshotComparisonResult(
        compatible=False,
        reason="No baseline",
        current_execution_id="e1",
        summary_text="Baseline saved.",
    )
    res1 = evaluate_monitoring_conditions(
        monitor_id="mon_1",
        conditions=[cond, change_cond],
        record=_make_exec("e1", "$900"),
        comparison=incomp,
        monitor_repo=monitor_repo,
    )
    assert res1[0].matched is False and res1[0].notified is False
    assert res1[1].skipped_reason == "incompatible_or_missing_baseline"

    # Run 2: drops to $750 -> initial crossing below $800 -> matched & notified!
    comp_add = SnapshotComparisonResult(
        compatible=True,
        current_execution_id="e2",
        added=[SnapshotRecordChange(record_key="New Model", change_type="added")],
        modified=[
            SnapshotRecordChange(
                record_key="Laptop",
                change_type="modified",
                field_diffs=[
                    SnapshotFieldDiff(
                        field="price",
                        previous_value="$900",
                        current_value="$750",
                        numeric_delta=-150.0,
                    )
                ],
            )
        ],
        unchanged_count=0,
        summary_text="1 added, 1 modified",
    )
    res2 = evaluate_monitoring_conditions(
        monitor_id="mon_1",
        conditions=[cond, change_cond],
        record=_make_exec("e2", "$750"),
        comparison=comp_add,
        monitor_repo=monitor_repo,
    )
    assert res2[0].matched is True and res2[0].notified is True
    assert res2[1].matched is True and res2[1].notified is True

    # Run 3: stays at $740 (still below $800) -> transition_only suppresses repeat notification!
    res3 = evaluate_monitoring_conditions(
        monitor_id="mon_1",
        conditions=[cond],
        record=_make_exec("e3", "$740"),
        comparison=None,
        monitor_repo=monitor_repo,
    )
    assert res3[0].matched is True and res3[0].notified is False


def test_monitor_crud_auth_invalidation_locking_failures_and_notifications(tmp_path: Path) -> None:
    db_file = tmp_path / "phase4_api.db"
    settings = Settings(
        app_env="test",
        sqlite_db_path=str(db_file),
        allowed_demo_origins=["http://localhost:8080"],
        allowed_execution_origins=["http://localhost:8080"],
        enable_scheduler=False,
    )
    app = create_app(settings=settings, provider_override=MockLLMProvider())

    with TestClient(app) as client:
        wf_id = _seed_approved_workflow(client)

        # Reject monitor creation without recurring_authorized=True
        bad_resp = client.post(
            "/api/v1/monitors",
            json={
                "workflow_id": wf_id,
                "name": "Unauthorized Monitor",
                "schedule": {
                    "schedule_type": "interval",
                    "interval_minutes": 15,
                    "timezone": "UTC",
                },
                "recurring_authorized": False,
            },
        )
        assert bad_resp.status_code == 400

        # Create authorized monitor with 30s local demo interval
        create_resp = client.post(
            "/api/v1/monitors",
            json={
                "workflow_id": wf_id,
                "name": "Catalog Watch",
                "description": "Watches catalog changes",
                "persistent_inputs": {"product": "Monitor"},
                "schedule": {
                    "schedule_type": "interval",
                    "interval_seconds": 30,
                    "is_demo_interval": True,
                    "timezone": "UTC",
                },
                "execution_policy": {
                    "execution_mode": "headless",
                    "max_consecutive_failures": 2,
                },
                "conditions": [
                    {
                        "id": "c_any",
                        "condition_type": "any_meaningful_change",
                    }
                ],
                "recurring_authorized": True,
            },
        )
        assert create_resp.status_code == 201
        monitor = create_resp.json()
        mon_id = monitor["id"]
        assert monitor["lifecycle_status"] == "active"
        assert monitor["next_run_at"] is not None

        # Pause & resume
        p_resp = client.post(f"/api/v1/monitors/{mon_id}/pause")
        assert p_resp.status_code == 200 and p_resp.json()["lifecycle_status"] == "paused"
        r_resp = client.post(f"/api/v1/monitors/{mon_id}/resume")
        assert r_resp.status_code == 200 and r_resp.json()["lifecycle_status"] == "active"

        # Lock prevents concurrent run-now
        assert app.state.monitor_repo.acquire_lock(mon_id, "exec_fake_busy") is True
        busy_resp = client.post(f"/api/v1/monitors/{mon_id}/run-now")
        assert busy_resp.status_code == 409
        app.state.monitor_repo.release_stale_locks()

        # Workflow rejection invalidates dependent monitor -> REQUIRES_REVIEW + notification!
        rej_resp = client.post(f"/api/v1/workflows/{wf_id}/reject", json={})
        assert rej_resp.status_code == 200
        mon_after = client.get(f"/api/v1/monitors/{mon_id}").json()
        assert mon_after["lifecycle_status"] == "requires_review"
        assert mon_after["enabled"] is False

        # Notification deduplication & read endpoints
        ntf_mgr: NotificationManager = app.state.notification_manager
        first = ntf_mgr.emit_notification(
            notification_type=NotificationType.NEW_INFORMATION_DISCOVERED,
            severity=NotificationSeverity.SUCCESS,
            title="New release",
            description="Found v2 announcement",
            dedup_key="dedup_test_1",
            monitor_id=mon_id,
            destination_path=f"/monitoring/{mon_id}",
        )
        dup = ntf_mgr.emit_notification(
            notification_type=NotificationType.NEW_INFORMATION_DISCOVERED,
            severity=NotificationSeverity.SUCCESS,
            title="New release",
            description="Duplicate event",
            dedup_key="dedup_test_1",
            monitor_id=mon_id,
            destination_path=f"/monitoring/{mon_id}",
        )
        assert first is not None and dup is None

        ntfs = client.get("/api/v1/notifications").json()
        assert ntfs["unread_count"] >= 2
        read_one = client.post(f"/api/v1/notifications/{first.id}/read")
        assert read_one.status_code == 200 and read_one.json()["is_read"] is True
        read_all = client.post("/api/v1/notifications/read-all")
        assert read_all.status_code == 200 and read_all.json()["unread_count"] == 0

        # Delete cancels schedule & deletes monitor
        del_resp = client.delete(f"/api/v1/monitors/{mon_id}")
        assert del_resp.status_code == 204
        assert client.get(f"/api/v1/monitors/{mon_id}").status_code == 404


def test_analytics_aggregations_and_accurate_denominators(tmp_path: Path) -> None:
    db_file = tmp_path / "analytics_test.db"
    settings = Settings(
        app_env="test",
        sqlite_db_path=str(db_file),
        allowed_demo_origins=["http://localhost:8080"],
        enable_scheduler=False,
    )
    app = create_app(settings=settings, provider_override=MockLLMProvider())

    with TestClient(app) as client:
        # Empty dataset returns zero counts and None rates (no fake 0% / 100%)
        empty_dash = client.get("/api/v1/analytics/dashboard?range=30d").json()
        assert empty_dash["summary"]["total_executions"] == 0
        assert empty_dash["summary"]["execution_success_rate"] is None
        assert empty_dash["summary"]["recovery_success_rate"] is None

        now = datetime.now(timezone.utc)
        app.state.execution_repo.create(
            ExecutionRecord(
                execution_id="ex_1",
                run_id="ex_1",
                workflow_id="wf_a",
                workflow_name="Alpha",
                workflow_version=1,
                trigger_type=TriggerType.MANUAL,
                execution_mode=ExecutionMode.HEADED,
                status=ExecutionStatus.COMPLETED,
                validation_status=OutcomeValidationStatus.OUTCOME_VALIDATED,
                started_at=now,
                completed_at=now,
                duration_ms=1000,
            )
        )
        app.state.execution_repo.create(
            ExecutionRecord(
                execution_id="ex_2",
                run_id="ex_2",
                workflow_id="wf_a",
                workflow_name="Alpha",
                workflow_version=1,
                trigger_type=TriggerType.RECURRING_INTERVAL,
                trigger_id="mon_x",
                execution_mode=ExecutionMode.HEADLESS,
                status=ExecutionStatus.FAILED,
                validation_status=OutcomeValidationStatus.ACTION_FAILED,
                started_at=now,
                completed_at=now,
                duration_ms=2000,
            )
        )
        # 2 recovery attempts (1 succeeded, 1 failed) -> recovery_success_rate MUST be 50.0%
        app.state.recovery_repo.create_attempt(
            RecoveryAttemptRecord(
                id="att_a",
                execution_id="ex_1",
                workflow_id="wf_a",
                workflow_version=1,
                step_id="step_001",
                failure_class=FailureClass.ELEMENT_NOT_FOUND,
                tier=RecoveryTier.TIER2_SEMANTIC,
                status="succeeded",
                explanation="Matched semantic target",
                created_at=now,
            )
        )
        app.state.recovery_repo.create_attempt(
            RecoveryAttemptRecord(
                id="att_b",
                execution_id="ex_2",
                workflow_id="wf_a",
                workflow_version=1,
                step_id="step_002",
                failure_class=FailureClass.ELEMENT_NOT_FOUND,
                tier=RecoveryTier.TIER3_AI_AGENT,
                status="failed",
                explanation="No match",
                created_at=now,
            )
        )

        dash = client.get("/api/v1/analytics/dashboard?range=30d").json()
        assert dash["summary"]["total_executions"] == 2
        assert dash["summary"]["manual_executions"] == 1
        assert dash["summary"]["scheduled_executions"] == 1
        assert dash["summary"]["execution_success_rate"] == 50.0
        assert dash["summary"]["recovery_attempts"] == 2
        assert dash["summary"]["successful_recoveries"] == 1
        assert dash["summary"]["recovery_success_rate"] == 50.0
        assert dash["summary"]["ai_invocations"] == 1

        # Trigger filter isolates scheduled execution cleanly
        sched_dash = client.get("/api/v1/analytics/dashboard?range=30d&trigger_type=scheduled").json()
        assert sched_dash["summary"]["total_executions"] == 1
        assert sched_dash["summary"]["execution_success_rate"] == 0.0


@pytest.mark.anyio
async def test_apscheduler_reconciliation_missed_runs_and_consecutive_auto_pause(tmp_path: Path) -> None:
    db_file = tmp_path / "sched_reconcile.db"
    settings = Settings(
        app_env="test",
        sqlite_db_path=str(db_file),
        allowed_demo_origins=["http://localhost:8080"],
        enable_scheduler=True,
    )
    app = create_app(settings=settings, provider_override=MockLLMProvider())

    with TestClient(app) as client:
        wf_id = _seed_approved_workflow(client)
        create_resp = client.post(
            "/api/v1/monitors",
            json={
                "workflow_id": wf_id,
                "name": "Restart Reconcile Monitor",
                "schedule": {
                    "schedule_type": "interval",
                    "interval_seconds": 60,
                    "is_demo_interval": True,
                    "timezone": "UTC",
                    "missed_execution_policy": "coalesce_skip",
                },
                "execution_policy": {
                    "execution_mode": "headless",
                    "max_consecutive_failures": 2,
                },
                "recurring_authorized": True,
            },
        )
        assert create_resp.status_code == 201
        mon = app.state.monitor_repo.get_by_id(create_resp.json()["id"])
        assert mon is not None
        # Simulate offline missed run -> reconciliation must coalesce & record skipped without bursting
        mon.next_run_at = datetime.now(timezone.utc) - timedelta(minutes=10)
        app.state.monitor_repo.update(mon)
        reconciled = await app.state.scheduler.reconcile_on_startup()
        assert mon.id in reconciled

        # Resetting interval on Run Now must push APScheduler next_run_time forward by ~60s
        reset_before = datetime.now(timezone.utc)
        reset_next = app.state.scheduler.sync_monitor(mon, reset_interval=True)
        assert reset_next is not None
        assert reset_next >= reset_before + timedelta(seconds=55)
        job = app.state.scheduler._scheduler.get_job(app.state.scheduler._job_id(mon.id))
        assert job is not None and job.next_run_time is not None
        assert job.next_run_time.astimezone(timezone.utc) >= reset_before + timedelta(seconds=55)

        # Simulate 2 consecutive failed monitor finalizations -> must auto-pause to requires_attention
        now = datetime.now(timezone.utc)
        for i in range(1, 3):
            failed_rec = ExecutionRecord(
                execution_id=f"exec_f_{i}",
                run_id=f"exec_f_{i}",
                workflow_id=wf_id,
                workflow_name=mon.workflow_name,
                workflow_version=1,
                trigger_type=TriggerType.RECURRING_INTERVAL,
                trigger_id=mon.id,
                execution_mode=ExecutionMode.HEADLESS,
                status=ExecutionStatus.FAILED,
                validation_status=OutcomeValidationStatus.ACTION_FAILED,
                started_at=now,
                completed_at=now,
                duration_ms=50,
                error_summary="Simulated element missing",
            )
            await app.state.monitoring_manager._finalize_monitor_run(mon.id, failed_rec, None, None)

        updated = app.state.monitor_repo.get_by_id(mon.id)
        assert updated is not None
        assert updated.lifecycle_status == MonitorLifecycleStatus.REQUIRES_ATTENTION
        assert updated.enabled is False
        assert updated.consecutive_failures == 2
