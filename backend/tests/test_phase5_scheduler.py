"""Real repository/scheduler lifecycle tests; browser actions are explicitly stubbed."""
import asyncio
from datetime import datetime, timezone
import threading
import time

import pytest
from fastapi.testclient import TestClient
from app.core.config import Settings
from app.main import create_app
from app.providers.llm.mock_provider import MockLLMProvider
from app.engine.executor import ExecutionOutcome
from app.schemas.execution import ExecutionStatus, OutcomeValidationStatus
from tests.test_phase4_monitoring_and_analytics import _seed_approved_workflow


def create_monitor(client, wid):
    response = client.post("/api/v1/monitors", json={"workflow_id": wid, "name": "Lifecycle test", "recurring_authorized": True,
        "schedule": {"schedule_type": "interval", "interval_seconds": 60, "is_demo_interval": True}})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def completed():
    return ExecutionOutcome(status=ExecutionStatus.COMPLETED, validation_status=OutcomeValidationStatus.OUTCOME_VALIDATED,
        step_results=[], extracted_outputs=[], sources_checked=[], completed_step_count=1)


def test_real_lifespan_restart_rehydrates_authorized_schedule_and_releases_stale_lock(tmp_path):
    settings = Settings(app_env="test", sqlite_db_path=str(tmp_path / "restart.db"), enable_scheduler=True)
    first = create_app(settings=settings, provider_override=MockLLMProvider())
    with TestClient(first) as client:
        wid = _seed_approved_workflow(client); mid = create_monitor(client, wid)
        assert first.state.monitor_repo.acquire_lock(mid, "stale_execution")
    second = create_app(settings=settings, provider_override=MockLLMProvider())
    with TestClient(second) as client:
        monitor = client.get(f"/api/v1/monitors/{mid}").json()
        assert monitor["enabled"] and monitor["lifecycle_status"] == "active"
        assert second.state.scheduler.is_running
        assert second.state.scheduler._scheduler.get_job(second.state.scheduler._job_id(mid))
        assert second.state.monitor_repo.acquire_lock(mid, "fresh_execution")


def test_duplicate_scheduled_dispatch_does_not_create_another_execution(client, monkeypatch):
    wid = _seed_approved_workflow(client); mid = create_monitor(client, wid)
    calls = []
    async def execute(*args, **kwargs): calls.append(1); return completed()
    monkeypatch.setattr(client.app.state.orchestrator.executor, "execute_workflow", execute)
    dispatch = client.app.state.monitoring_manager.dispatch_scheduled_monitor
    client.portal.call(dispatch, mid, datetime.now(timezone.utc), "fixed_dispatch_key")
    for _ in range(50):
        if client.get(f"/api/v1/monitors/{mid}").json()["total_runs"]: break
        time.sleep(.02)
    assert client.portal.call(dispatch, mid, datetime.now(timezone.utc), "fixed_dispatch_key") is None
    assert len(calls) == 1


@pytest.mark.parametrize("operation", ["pause", "delete"])
def test_monitor_pause_or_delete_during_execution_does_not_resurrect_schedule(client, monkeypatch, operation):
    gate = threading.Event(); started = threading.Event()
    async def execute(*args, **kwargs):
        started.set()
        while not gate.is_set(): await asyncio.sleep(.01)
        return completed()
    monkeypatch.setattr(client.app.state.orchestrator.executor, "execute_workflow", execute)
    wid = _seed_approved_workflow(client); mid = create_monitor(client, wid)
    response = client.post(f"/api/v1/monitors/{mid}/run-now"); assert response.status_code == 202
    assert started.wait(timeout=2)
    if operation == "pause": assert client.post(f"/api/v1/monitors/{mid}/pause").status_code == 200
    else: assert client.delete(f"/api/v1/monitors/{mid}").status_code == 204
    gate.set()
    eid = response.json()["execution_id"]
    for _ in range(50):
        if client.get(f"/api/v1/executions/{eid}").json()["status"] == "completed": break
        time.sleep(.02)
    if operation == "pause": assert not client.get(f"/api/v1/monitors/{mid}").json()["enabled"]
    else: assert client.get(f"/api/v1/monitors/{mid}").status_code == 404
    assert client.app.state.scheduler._scheduler.get_job(client.app.state.scheduler._job_id(mid)) is None
