from datetime import datetime, timedelta, timezone

import pytest
from app.schemas.execution import ExecutionRecord, ExtractedOutput
from app.schemas.future_contracts import ResultSnapshot


@pytest.mark.parametrize("same_timestamp", [False, True])
def test_history_markers_and_expanded_comparisons_use_each_runs_predecessor(client, monkeypatch, same_timestamp):
    # Monitor existence/lifecycle has separate tests. Exercise the actual history
    # endpoint, repositories and comparison service with immutable saved outputs.
    monkeypatch.setattr(client.app.state.monitoring_manager, "get_monitor", lambda _: None)
    now = datetime.now(timezone.utc)
    for index, price in enumerate([10, 10, 12, 12]):
        stamp = now if same_timestamp else now + timedelta(seconds=index)
        eid = f"run_{index}"
        output = ExtractedOutput(output_id="stocks", name="Stocks", output_type="array", source_url="http://localhost:8080/",
            source_step_id="extract", extracted_at=stamp, value=[{"symbol": "DEMO", "price": price}], identity_field="symbol")
        snapshot = ResultSnapshot(id=f"snap_{index}", workflow_id="history_workflow", workflow_version=1,
            execution_id=eid, input_fingerprint="same", created_at=stamp, outputs=[output])
        client.app.state.snapshot_repo.create(snapshot)
        client.app.state.execution_repo.create(ExecutionRecord(execution_id=eid, run_id=eid, workflow_id="history_workflow",
            workflow_name="History", workflow_version=1, trigger_id="monitor_history", trigger_type="recurring_interval",
            status="completed", validation_status="outcome_validated", started_at=stamp, completed_at=stamp,
            extracted_outputs=[output], snapshot_id=snapshot.id))
    history = client.get("/api/v1/monitors/monitor_history/history")
    assert history.status_code == 200, history.text
    items = {item["execution_id"]: item["change_summary"] for item in history.json()["items"]}
    assert items["run_0"]["state"] == "baseline"
    assert items["run_1"]["state"] == "unchanged"
    assert items["run_2"]["state"] == "changed" and items["run_2"]["modified"] == 1
    assert items["run_3"]["state"] == "unchanged"
    assert items["run_2"]["baseline_execution_id"] == "run_1"
    comparison = client.get("/api/v1/executions/run_2/comparison").json()
    assert comparison["baseline_execution_id"] == "run_1"
    assert comparison["modified"][0]["field_diffs"][0]["previous_value"] == 10
    assert comparison["modified"][0]["field_diffs"][0]["current_value"] == 12
    assert not client.app.state.report_repo.get_latest_by_execution("run_2")
