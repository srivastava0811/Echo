"""Real catalog recorder/generation/replay regression; isolated state, optional live models."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright
from app.core.config import Settings, get_settings
from app.main import create_app
from app.providers.llm.mock_provider import MockLLMProvider, _extract_json_block, _build_mock_interpretation, _build_mock_workflow_draft
from verify_phase5 import checked, wait_for, mutate, fixture_response


def capture(origin):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            page.goto(origin + "/")
            page.locator(".product-card").first.wait_for()
            started = datetime.now(timezone.utc).isoformat()
            page.add_script_tag(path=str(ROOT / "extension/.harness/recorder.js"))
            page.evaluate("echoHarness.start()")
            page.get_by_label("Search products", exact=True).fill("Laptop")
            page.get_by_role("button", name="Search", exact=True).click()
            page.get_by_test_id("view-details-prod_01").click()
            page.get_by_test_id("close-modal-button").click()
            page.get_by_label("Sort by", exact=True).select_option("price-asc")
            page.get_by_test_id("view-details-prod_01").click()
            page.get_by_test_id("close-modal-button").click()
            page.evaluate("echoHarness.extract()")
            page.locator(".product-card").first.click()
            page.get_by_role("button", name="Confirm fields").click()
            page.evaluate("echoHarness.stop()")
            events = page.evaluate("echoHarness.events")
        finally:
            browser.close()
    events.insert(0, dict(id="navigation", type="navigate", timestamp=started, page_url=origin + "/", parameters={"url": origin + "/"}, selectors=[]))
    for i, event in enumerate(events):
        event.update(recording_id="catalog_regression", sequence_number=i + 1)
    return dict(id="catalog_regression", name="Search, inspect, sort, inspect and extract catalog",
        authorized_origin=origin, start_url=origin + "/", started_at=started, duration_ms=3000,
        completed_at=datetime.now(timezone.utc).isoformat(), user_confirmed_submission=True, events=events)


def broken_fixture(request):
    payload = _extract_json_block(request.user_prompt)
    if request.output_schema.__name__ == "ReporterStructuredOutput":
        return fixture_response(request)
    if request.output_schema.__name__ == "InterpretationResult":
        result = _build_mock_interpretation(payload)
        result["candidate_outputs"] = []; result["expected_outcomes"] = []; result["proposed_additional_actions"] = []
        result["actions"] = [a for a in result["actions"] if not any(e["type"] == "extract" and e["id"] in a["source_event_ids"] for e in payload["events"])]
    else:
        result = _build_mock_workflow_draft(payload)
        events = {e["id"]: e for e in payload["events"]}
        modal = [s for s in result["steps"] if any(token in ((events.get(s["source_event_ids"][0], {}).get("element") or {}).get("test_id") or "") for token in ["view-details", "close-modal"])]
        result["steps"] = [s for s in result["steps"] if s not in modal]
        result["steps"].extend([dict(id="standalone_check", type="validate", name="Verify results", intent="Check sorting", parameters={"condition": "results_updated"}), *modal[:2]])
        for i, step in enumerate(result["steps"]):
            step["next_step"] = result["steps"][i + 1]["id"] if i + 1 < len(result["steps"]) else None
    return request.output_schema.model_validate(result)


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--live", action="store_true"); args = parser.parse_args()
    current = get_settings()
    if args.live and not current.gemini_api_key:
        parser.error("GEMINI_API_KEY is required for live mode")
    directory = ROOT / "artifacts/catalog" / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + ("_live" if args.live else "_fixture"))
    directory.mkdir(parents=True)
    subprocess.run(["node", str(ROOT / "scripts/build_recorder_harness.mjs")], cwd=ROOT, check=True)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0)); port = sock.getsockname()[1]
    origin = f"http://127.0.0.1:{port}"
    server = subprocess.Popen(["node", "server.mjs"], cwd=ROOT / "demo/websites/product-catalog",
        env={**os.environ, "DEMO_PORT": str(port)}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    result = {"mode": "live_models" if args.live else "deliberately_broken_model_fixture", "passed": False}
    try:
        for _ in range(40):
            try: mutate(origin, "reset"); break
            except OSError: time.sleep(.1)
        recording = capture(origin)
        (directory / "recording.json").write_text(json.dumps(recording, indent=2), encoding="utf-8")
        settings = Settings(app_env="test", sqlite_db_path=str(directory / "echo.db"), enable_scheduler=False,
            gemini_api_key=current.gemini_api_key if args.live else "", gemini_model=current.gemini_model,
            gemini_fallback_models=current.gemini_fallback_models, ai_request_timeout_seconds=60,
            allowed_demo_origins=[origin], allowed_execution_origins=[origin], playwright_headless=True, log_level="WARNING")
        app = create_app(settings=settings, provider_override=None if args.live else MockLLMProvider(broken_fixture))
        with TestClient(app) as client:
            stored = checked(client.post("/api/v1/recordings", json=recording))
            generation = checked(client.post("/api/v1/recordings/catalog_regression/generate"))
            generation = wait_for(lambda: checked(client.get(f"/api/v1/generations/{generation['generation_id']}")), lambda d: d["status"] != "running", 140)
            assert generation["status"] == "completed", generation
            workflow = checked(client.get(f"/api/v1/workflows/{generation['workflow_id']}"))
            (directory / "workflow.json").write_text(json.dumps(workflow, indent=2), encoding="utf-8")
            assert workflow["validation_result"]["valid"], workflow["validation_result"]
            modal_events = [e["id"] for e in stored["events"] if any(t in ((e.get("element") or {}).get("test_id") or "") for t in ["view-details", "close-modal"])]
            modal_steps = [s for s in workflow["definition"]["steps"] if any(eid in modal_events for eid in s["source_event_ids"])]
            assert [s["source_event_ids"][0] for s in modal_steps] == modal_events and len(modal_steps) == 4
            query_event = next(e["id"] for e in stored["events"] if e["type"] == "input")
            query_id = next(v["id"] for v in workflow["definition"]["inputs"] if query_event in v["source_event_ids"])
            checked(client.post(f"/api/v1/workflows/{workflow['id']}/approve", json={"approved": True}))
            runs = []
            for query in ["Laptop", "Pro"]:
                inputs = {v["id"]: v["default"] if v.get("default") is not None else v["original_value"] for v in workflow["definition"]["inputs"]}
                inputs[query_id] = query
                execution = checked(client.post(f"/api/v1/workflows/{workflow['id']}/execute", json={"inputs": inputs, "execution_mode": "headless", "user_confirmed": True}))
                execution = wait_for(lambda: checked(client.get(f"/api/v1/executions/{execution['execution_id']}")), lambda d: d["status"] not in {"running", "queued"}, 60)
                (directory / f"execution_{query}.json").write_text(json.dumps(execution, indent=2), encoding="utf-8")
                assert execution["status"] == "completed", execution
                assert execution["extracted_outputs"] and all(o["valid"] for o in execution["extracted_outputs"])
                runs.append({"query": query, "execution_id": execution["execution_id"], "status": execution["status"], "duration_ms": execution["duration_ms"], "records": execution["extracted_outputs"][0]["value"]})
            assert runs[0]["records"] != runs[1]["records"]
            result.update(passed=True, generation_ms=generation["duration_ms"], workflow_id=workflow["id"], modal_actions=len(modal_steps), executions=runs,
                compiler_corrections=workflow["definition"]["metadata"]["assembly_corrections"])
    except Exception as exc:
        result.update(error=str(exc), traceback=traceback.format_exc()); print(result["traceback"], flush=True)
    finally:
        server.terminate(); server.wait(timeout=5)
        (directory / "results.json").write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(f"{'PASS' if result['passed'] else 'FAIL'}: {directory / 'results.json'}", flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
