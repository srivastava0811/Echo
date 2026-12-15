"""Reproducible real Chromium + SQLite + APScheduler vertical slice.

Default uses explicitly labeled deterministic model fixtures. --live uses the configured
provider for generation/reporting. Neither mode fabricates execution or monitoring results.
All state lives in a new artifact directory; the user's database is never copied or reset.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import traceback
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright
from app.core.config import Settings, get_settings
from app.main import create_app
from app.providers.llm.mock_provider import MockLLMProvider, _extract_json_block, _build_mock_interpretation, _build_mock_workflow_draft


def fixture_response(request):
    payload = _extract_json_block(request.user_prompt)
    schema = request.output_schema.__name__
    if schema == "InterpretationResult":
        result = _build_mock_interpretation(payload)
        result["candidate_outputs"] = []  # explicit extraction evidence is assembled by production code
        result["expected_outcomes"] = []
        result["proposed_additional_actions"] = []
        result["actions"] = [a for a in result["actions"] if not any(
            e.get("type") == "extract" and e["id"] in a["source_event_ids"] for e in payload["events"])]
    elif schema == "WorkflowBuilderDraft":
        result = _build_mock_workflow_draft(payload)
        for step in result["steps"]:
            if step["type"] == "click":
                step["expected_outcomes"] = [{"type": "element_text_contains", "expected": "{{inputs.product}}",
                    "target_selector": {"type": "css", "value": "#announcement-summary", "confidence": 1}}]
                step["objective_critical"] = True
    elif schema == "ReporterStructuredOutput":
        result = {"title": "Fixture summary of validated records", "executive_summary": payload.get("deterministic_summary_text") or "Validated execution evidence is available.",
            "source_references": payload.get("source_references", []),
            "key_findings": [{"id": f"output_{i}", "title": out["name"], "description": "Validated structured records are available.",
                "supporting_output_ids": [out["output_id"]], "source_urls": [out["source_url"]]} for i, out in enumerate(payload.get("validated_outputs", []))]}
    else:
        raise ValueError("Unsupported fixture schema")
    return request.output_schema.model_validate(result)


def checked(response):
    if not response.is_success:
        raise AssertionError(f"HTTP {response.status_code}: {response.text[:2000]}")
    return response.json()


def wait_for(fetch, predicate, timeout=60):
    deadline = time.perf_counter() + timeout
    last = None
    while time.perf_counter() < deadline:
        last = fetch()
        if predicate(last):
            return last
        time.sleep(0.15)
    raise AssertionError(f"Timed out: {str(last)[:2000]}")


def capture(origin):
    """Drive actual clicks through the production recorder and extraction selection UI."""
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(origin + "/announcements.html")
        page.locator(".announcement-card").first.wait_for()
        started = datetime.now(timezone.utc).isoformat()
        page.add_script_tag(path=str(ROOT / "extension/.harness/recorder.js"))
        page.evaluate("echoHarness.start()")
        page.get_by_label("Search announcements").fill("Aurora")
        page.get_by_role("button", name="Apply Filters").click()
        page.evaluate("echoHarness.extract()")
        page.locator(".announcement-card").first.click()
        page.get_by_role("button", name="Confirm fields").click()
        events = page.evaluate("echoHarness.events")
        assert any(e["type"] == "extract" for e in events), events
        assert not any(e["type"] == "click" and e.get("element", {}).get("tag_name") == "article" for e in events)
        page.evaluate("echoHarness.stop()")
        browser.close()
    events.insert(0, {"id": "evt_navigation", "timestamp": started, "type": "navigate", "page_url": origin + "/announcements.html",
        "parameters": {"url": origin + "/announcements.html"}, "selectors": []})
    for i, event in enumerate(events):
        event.update(recording_id="demo_lab_recording", sequence_number=i + 1)
    return {"id": "demo_lab_recording", "name": "Demo Lab announcement monitor", "authorized_origin": origin,
        "start_url": origin + "/announcements.html", "started_at": started, "completed_at": datetime.now(timezone.utc).isoformat(),
        "duration_ms": 3000, "user_confirmed_submission": True, "events": events}


def run_once(origin, directory, live):
    directory.mkdir(parents=True)
    recording = capture(origin)
    (directory / "recording.json").write_text(json.dumps(recording, indent=2), encoding="utf-8")
    current = get_settings()
    settings = Settings(app_env="test", sqlite_db_path=str(directory / "echo.db"),
        allowed_demo_origins=[origin], allowed_execution_origins=[origin], enable_scheduler=True,
        gemini_api_key=current.gemini_api_key if live else "", gemini_model=current.gemini_model,
        gemini_fallback_models=current.gemini_fallback_models, ai_request_timeout_seconds=45,
        playwright_headless=True, log_level="WARNING")
    provider = None if live else MockLLMProvider(fixture_response)
    result = {"mode": "live_models" if live else "mock_models_real_browser_scheduler_database", "checks": [], "latencies_ms": {}}
    app = create_app(settings=settings, provider_override=provider)
    with TestClient(app) as client:
        checked(client.post("/api/v1/recordings", json=recording)); result["checks"].append("actual_recorder_capture")
        start = time.perf_counter()
        generation = checked(client.post("/api/v1/recordings/demo_lab_recording/generate"))
        generation = wait_for(lambda: checked(client.get(f"/api/v1/generations/{generation['generation_id']}")), lambda d: d["status"] in {"completed", "failed", "cancelled"}, 100)
        assert generation["status"] == "completed", generation
        result["generation"] = generation
        result["latencies_ms"]["generation"] = round((time.perf_counter() - start) * 1000)
        wid = generation["workflow_id"]
        workflow = checked(client.get(f"/api/v1/workflows/{wid}"))
        (directory / "workflow.json").write_text(json.dumps(workflow, indent=2), encoding="utf-8")
        assert workflow["validation_result"]["valid"], workflow["validation_result"]
        assert workflow["definition"]["outputs"], "No structured outputs generated"
        checked(client.post(f"/api/v1/workflows/{wid}/approve", json={"approved": True}))
        result["checks"] += ["workflow_generated", "compiler_validated", "explicit_approval"]
        variables = workflow["definition"]["inputs"]
        query_id = next((v["id"] for v in variables if any("search" in (e.get("element") or {}).get("element_id", "") and e["id"] in v.get("source_event_ids", []) for e in recording["events"])), variables[0]["id"] if variables else None)
        assert query_id, "Search input must remain reusable"

        def execute(query):
            started = time.perf_counter()
            execution = checked(client.post(f"/api/v1/workflows/{wid}/execute", json={"inputs": {query_id: query}, "execution_mode": "headless", "user_confirmed": True}))
            execution = wait_for(lambda: checked(client.get(f"/api/v1/executions/{execution['execution_id']}")), lambda d: d["status"] in {"completed", "failed", "outcome_uncertain", "cancelled"}, 60)
            assert execution["status"] == "completed", execution
            assert all(o["valid"] for o in execution["extracted_outputs"]), execution
            assert execution["snapshot_id"], execution
            result["latencies_ms"][f"execution_{query}"] = round((time.perf_counter() - started) * 1000)
            return execution
        baseline = execute("Aurora")
        changed_input = execute("Selector")
        assert baseline["extracted_outputs"][0]["value"] != changed_input["extracted_outputs"][0]["value"]
        result["checks"] += ["real_browser_execution", "typed_structured_output", "historical_baseline", "changed_input_execution"]
        monitor = checked(client.post("/api/v1/monitors", json={"workflow_id": wid, "name": "Demo Lab scheduled announcements", "persistent_inputs": {query_id: "Aurora"},
            "schedule": {"schedule_type": "interval", "interval_seconds": 30, "is_demo_interval": True, "timezone": "America/New_York"}, "recurring_authorized": True,
            "reporting_policy": "meaningful_changes_only"}))
        mid = monitor["id"]
        history = lambda: checked(client.get(f"/api/v1/monitors/{mid}/history"))["items"]
        result["checks"].append("monitoring_authorized")
        print("Waiting for actual 30-second APScheduler dispatch...", flush=True)
        first = wait_for(history, lambda items: any(i["status"] == "completed" for i in items), 50)
        result["checks"].append("actual_scheduled_execution")
        # These controls mutate only the website, never Echo state.
        mutation_time = time.perf_counter()
        for action in ["fields", "publish"]:
            mutate(origin, action)
        previous_ids = {i["execution_id"] for i in first}
        print("Website mutated; waiting for next scheduled run and discovery...", flush=True)
        next_runs = wait_for(history, lambda items: any(i["execution_id"] not in previous_ids and i["status"] in {"completed", "failed", "outcome_uncertain"} for i in items), 50)
        latest = next(i for i in next_runs if i["execution_id"] not in previous_ids)
        final = checked(client.get(f"/api/v1/executions/{latest['execution_id']}"))
        assert final["status"] == "completed", final
        assert any(o.get("repairs") for o in final["extracted_outputs"]), final
        comparison = checked(client.get(f"/api/v1/executions/{final['execution_id']}/comparison"))
        assert comparison["compatible"] and len(comparison["added"]) == 1, comparison
        notifications = wait_for(lambda: checked(client.get(f"/api/v1/notifications?monitor_id={mid}"))["items"], lambda ns: any(n["notification_type"] == "new_information_discovered" for n in ns), 15)
        discovery = next(n for n in notifications if n["notification_type"] == "new_information_discovered")
        assert final["execution_id"] in discovery["destination_path"], discovery
        report = checked(client.get(f"/api/v1/executions/{final['execution_id']}/report"))
        assert report["status"] == "completed" and report["source_references"], report
        checked(client.post(f"/api/v1/monitors/{mid}/pause"))
        result["latencies_ms"]["mutation_to_notification"] = round((time.perf_counter() - mutation_time) * 1000)
        result["checks"] += ["validated_extraction_recovery", "new_validated_snapshot", "correct_change_detection", "grounded_report", "persisted_notification", "correct_notification_link", "monitor_history"]
        result.update(final_execution=final, comparison=comparison, report=report, notifications=notifications, monitor_id=mid)
        result["events"] = checked(client.get(f"/api/v1/runs/{final['run_id']}/events/history"))
        repeated = checked(client.post(f"/api/v1/monitors/{mid}/run-now"))
        repeated = wait_for(lambda: checked(client.get(f"/api/v1/executions/{repeated['execution_id']}")), lambda d: d["status"] in {"completed", "failed", "outcome_uncertain"})
        assert repeated["status"] == "completed" and any(r.get("reused") == "true" for o in repeated["extracted_outputs"] for r in o.get("repairs", [])), repeated
        repeat_comparison = checked(client.get(f"/api/v1/executions/{repeated['execution_id']}/comparison"))
        assert not repeat_comparison["added"] and not repeat_comparison["modified"] and not repeat_comparison["removed"], repeat_comparison
        wait_for(lambda: checked(client.get(f"/api/v1/runs/{repeated['run_id']}/events/history")),
            lambda events: any(e["event_type"] in {"execution.completed", "execution.failed"} for e in events), 40)
        repeat_notifications = checked(client.get(f"/api/v1/notifications?monitor_id={mid}"))["items"]
        assert not any(n["execution_id"] == repeated["execution_id"] and n["notification_type"] == "new_information_discovered" for n in repeat_notifications)
        result["checks"] += ["verified_repair_revalidated_and_reused", "unchanged_run_no_false_discovery"]
        # Repeated website mutations must never replace the valid baseline on incomplete output.
        mutate(origin, "missing")
        failed = checked(client.post(f"/api/v1/monitors/{mid}/run-now"))
        failed = wait_for(lambda: checked(client.get(f"/api/v1/executions/{failed['execution_id']}")), lambda d: d["status"] in {"completed", "failed", "outcome_uncertain"})
        assert failed["status"] != "completed" and failed["snapshot_id"] is None, failed
        wait_for(lambda: checked(client.get(f"/api/v1/runs/{failed['run_id']}/events/history")),
            lambda events: any(e["event_type"] == "execution.failed" for e in events), 40)
        result["checks"].append("incomplete_extraction_rejected_from_baseline")
        result["incomplete_execution"] = failed
    return result


def mutate(origin, action):
    request = urllib.request.Request(origin + "/api/lab/mutate", data=json.dumps({"action": action}).encode(), headers={"Content-Type": "application/json", "X-Echo-Lab": "local-control"}, method="POST")
    with urllib.request.urlopen(request, timeout=3) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--repeats", type=int, default=2)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.live and not get_settings().gemini_api_key.strip():
        parser.error("Live mode requires GEMINI_API_KEY in backend/.env")
    subprocess.run(["node", str(ROOT / "scripts/build_recorder_harness.mjs")], cwd=ROOT, check=True)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0)); port = sock.getsockname()[1]
    origin = f"http://127.0.0.1:{port}"
    output = (args.output or ROOT / "artifacts/phase5" / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + ("_live" if args.live else "_fixture"))).resolve()
    output.mkdir(parents=True, exist_ok=True)
    server = subprocess.Popen(["node", "server.mjs"], cwd=ROOT / "demo/websites/product-catalog", env={**os.environ, "DEMO_PORT": str(port), "DEMO_HOST": "127.0.0.1"}, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    results = []
    try:
        for _ in range(30):
            try:
                mutate(origin, "reset"); break
            except OSError: time.sleep(0.1)
        for repeat in range(args.repeats):
            mutate(origin, "reset")
            print(f"Demo verification {repeat + 1}/{args.repeats} ({'live' if args.live else 'fixture models'})", flush=True)
            try:
                result = run_once(origin, output / f"run_{repeat + 1}", args.live)
                result["passed"] = True
            except Exception as exc:
                result = {"passed": False, "error": str(exc), "traceback": traceback.format_exc()}
                print(result["traceback"], flush=True)
            results.append(result)
            (output / "results.json").write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
            print(f"Run {repeat + 1}: {'PASS' if result['passed'] else 'FAIL'}", flush=True)
    finally:
        server.terminate(); server.wait(timeout=5)
    print(f"Measured results: {output / 'results.json'}", flush=True)
    return 0 if all(r["passed"] for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
