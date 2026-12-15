from datetime import datetime, timezone
import json
import time
from pathlib import Path

import pytest
from app.engine.execution_budget import ExecutionBudget, current_budget, consume_ai_call, consume_recovery
from app.core.exceptions import AppError
from app.providers.llm.base import LLMProviderError
from app.agents.reporter.schemas import ReporterInput, ReporterStructuredOutput
from app.reporting.report_validator import validate_and_ground_report_output
from app.reporting.output_normalizer import values_semantically_equal
from app.schemas.execution import ExtractedOutput
from tests.test_phase4_monitoring_and_analytics import _seed_approved_workflow


def test_monitor_execution_limits_are_enforced_and_task_scoped():
    token = current_budget.set(ExecutionBudget(time.perf_counter() + 10, 1, 1))
    try:
        consume_ai_call(); consume_recovery()
        with pytest.raises(LLMProviderError): consume_ai_call()
        with pytest.raises(AppError): consume_recovery()
    finally:
        current_budget.reset(token)
    consume_ai_call(); consume_recovery()  # unrelated work has no monitor budget


def test_workflow_reorder_rechains_invalidates_and_blocks_approval(client):
    wid = _seed_approved_workflow(client)
    workflow = client.get(f"/api/v1/workflows/{wid}").json()
    step = {"id": "extract", "type": "extract", "name": "Read records", "intent": "Collect", "parameters": {"output_key": "records", "collection_selector": ".card", "fields": {"id": ".id"}}, "depends_on": ["step_001"]}
    saved = client.patch(f"/api/v1/workflows/{wid}", json={"steps": [step, *workflow["definition"]["steps"]],
        "outputs": [{"id": "records", "name": "Records", "type": "array", "source_step_id": "extract"}]}).json()
    assert saved["approval_hash"] is None and saved["status"] == "draft"
    assert saved["definition"]["entry_step"] == "extract"
    assert saved["definition"]["steps"][0]["next_step"] == "step_001"
    assert not saved["validation_result"]["valid"]
    assert client.post(f"/api/v1/workflows/{wid}/approve").status_code == 422
    fixed = client.patch(f"/api/v1/workflows/{wid}", json={"steps": list(reversed(saved["definition"]["steps"]))}).json()
    assert fixed["validation_result"]["valid"]
    assert client.post(f"/api/v1/workflows/{wid}/approve").status_code == 200


def test_edit_cannot_expand_origin_and_approval_false_revokes(client):
    wid = _seed_approved_workflow(client)
    before = client.get(f"/api/v1/workflows/{wid}").json()
    steps = before["definition"]["steps"]
    steps[0]["parameters"]["url"] = "https://unapproved.example/"
    assert client.patch(f"/api/v1/workflows/{wid}", json={"steps": steps}).status_code == 403
    assert client.get(f"/api/v1/workflows/{wid}").json()["approval_hash"] == before["approval_hash"]


def test_browser_crash_finalizes_monitor_failure_and_auto_pause(client, monkeypatch):
    wid = _seed_approved_workflow(client)
    async def crash(*args, **kwargs): raise RuntimeError("Synthetic browser crash")
    monkeypatch.setattr(client.app.state.orchestrator.executor, "execute_workflow", crash)
    response = client.post("/api/v1/monitors", json={"workflow_id": wid, "name": "Failure test", "recurring_authorized": True,
        "schedule": {"schedule_type": "interval", "interval_seconds": 60, "is_demo_interval": True},
        "execution_policy": {"max_consecutive_failures": 1}})
    assert response.status_code == 201, response.text
    mid = response.json()["id"]
    assert client.post(f"/api/v1/monitors/{mid}/run-now").status_code == 202
    for _ in range(50):
        monitor = client.get(f"/api/v1/monitors/{mid}").json()
        if monitor["consecutive_failures"]: break
        time.sleep(.02)
    assert monitor["consecutive_failures"] == 1
    assert not monitor["enabled"] and monitor["lifecycle_status"] == "requires_attention"
    assert monitor["activity_status"] == "idle"
    assert client.get(f"/api/v1/notifications?monitor_id={mid}").json()["total"] > 0


def test_report_rejects_unsupported_numeric_claims_and_does_not_attach_unrelated_sources():
    out = ExtractedOutput(output_id="data", name="Data", output_type="array", source_url="http://localhost:8080/",
        source_step_id="extract", extracted_at=datetime.now(timezone.utc), value=[{"id": "a", "price": 12}])
    payload = ReporterInput(execution_id="exec", workflow_id="wf", workflow_name="Test", workflow_version=1,
        task_objective="Read prices", execution_status="completed", duration_ms=100, validated_outputs=[out])
    raw = ReporterStructuredOutput(title="Result", executive_summary="Found 999999 records.")
    with pytest.raises(ValueError): validate_and_ground_report_output(raw, payload)
    raw = ReporterStructuredOutput(title="Result", executive_summary="Records found", key_findings=[{
        "id": "f", "title": "Finding", "description": "Data", "supporting_output_ids": ["data"], "source_urls": ["https://unrelated.example/"]}])
    with pytest.raises(ValueError): validate_and_ground_report_output(raw, payload)


def test_incompatible_currency_is_never_numeric_equality():
    assert not values_semantically_equal("$12", "€12")
    assert values_semantically_equal("$1,200.00", "$1200")


def test_typed_currency_metadata_guards_threshold_conditions(tmp_path):
    from app.monitoring.condition_evaluator import evaluate_monitoring_conditions
    from app.database.phase4_repository import SQLiteMonitorRepository
    from app.schemas.execution import ExecutionRecord
    from app.schemas.monitor import MonitoringCondition
    repo = SQLiteMonitorRepository(tmp_path / "units.db"); repo.initialize()
    out = ExtractedOutput(output_id="prices", name="Prices", output_type="array", source_url="http://localhost:8080/",
        source_step_id="extract", extracted_at=datetime.now(timezone.utc), value=[{"id": "a", "price": 12}], field_metadata={"price": {"type": "currency", "currency": "USD"}})
    record = ExecutionRecord(execution_id="e", run_id="e", workflow_id="wf", workflow_name="Prices", workflow_version=1,
        started_at=datetime.now(timezone.utc), status="completed", extracted_outputs=[out])
    conditions = [MonitoringCondition(id=unit, condition_type="numeric_below_threshold", field_name="price", threshold_value=20, currency_or_unit=unit) for unit in ["USD", "EUR"]]
    results = evaluate_monitoring_conditions(monitor_id="m", conditions=conditions, record=record, comparison=None, monitor_repo=repo)
    assert results[0].matched
    assert not results[1].matched and results[1].skipped_reason == "incompatible_unit"
    record.status = "failed"
    results = evaluate_monitoring_conditions(monitor_id="m", conditions=conditions, record=record, comparison=None, monitor_repo=repo)
    assert not any(result.matched for result in results)
    assert all(result.skipped_reason == "incomplete_execution" for result in results)


def test_demo_reset_requires_marker_scope_and_explicit_confirmation(tmp_path, monkeypatch):
    from scripts import reset_demo
    monkeypatch.setattr(reset_demo, "ROOT", tmp_path)
    directory = tmp_path / "artifacts/demo-session"; directory.mkdir(parents=True)
    database = directory / "echo.db"; database.write_text("synthetic")
    marker = directory / "DEMO_LAB_ARTIFACT.json"; marker.write_text(json.dumps({"kind": "echo-demo-lab"}))
    with pytest.raises(ValueError): reset_demo.reset_isolated_database(directory, False)
    with pytest.raises(ValueError): reset_demo.reset_isolated_database(tmp_path, True)
    assert database.exists()
    reset_demo.reset_isolated_database(directory, True)
    assert not database.exists() and marker.exists()


def test_action_completion_alone_does_not_prove_objective():
    import asyncio
    from types import SimpleNamespace
    from app.engine.executor import WorkflowExecutor
    from app.engine.actions.base import ActionHandlerResult
    from app.schemas.workflow import WorkflowDefinition
    from app.schemas.execution import ExecutionMode
    class Browser:
        async def open_session(self, *args, **kwargs): return SimpleNamespace(page=SimpleNamespace(url="http://localhost:8080/"))
        async def close_session(self, *args): pass
    class Events:
        async def emit(self, *args, **kwargs): pass
    class Registry:
        def get_handler(self, _):
            async def completed(_): return ActionHandlerResult()
            return completed
    wf = WorkflowDefinition.model_validate({"id": "wf", "name": "Click task", "version": 1,
        "permissions": {"allowed_domains": ["localhost"], "allowed_origins": ["http://localhost:8080"]},
        "steps": [{"id": "open", "name": "Open", "intent": "Open", "type": "navigate", "parameters": {"url": "http://localhost:8080/"}},
                  {"id": "click", "name": "Click", "intent": "Click", "type": "click", "target": {"selectors": [{"type": "css", "value": "button"}]}}]})
    executor = WorkflowExecutor(browser_manager=Browser(), action_registry=Registry(), event_manager=Events(), run_control=SimpleNamespace(is_cancelled=lambda _: False))
    outcome = asyncio.run(executor.execute_workflow(wf, execution_id="e", run_id="e", sanitized_inputs={}, execution_mode=ExecutionMode.HEADLESS, allowed_execution_origins=["http://localhost:8080"]))
    assert outcome.completed_step_count == 2
    assert outcome.status.value == "outcome_uncertain"


def test_disabled_root_recovery_policy_is_honored(client):
    import asyncio
    wid = _seed_approved_workflow(client)
    wf = client.app.state.workflow_repo.get_by_id(wid).definition
    wf.recovery_policy.enabled = False
    result = asyncio.run(client.app.state.orchestrator.recovery_manager.attempt_step_recovery(
        execution_id="e", run_id="e", workflow=wf, step=wf.steps[0], page=None,
        allowed_origins={"http://localhost:8080"}, failure_category="element_not_found", error_message="Missing", attempt_history=[]))
    assert not result.recovered and "disabled" in result.explanation
