"""Live Hacker News recording, generation, replay and actual scheduled monitoring.

All data is isolated under artifacts/hackernews. --live selects real Gemini;
otherwise only generation is mocked. Public content is never mutated or invented.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright
from app.core.config import Settings, get_settings
from app.main import create_app
from app.providers.llm.mock_provider import MockLLMProvider
from verify_phase5 import checked, fixture_response, wait_for

URL = "https://news.ycombinator.com/newest"


def capture(directory):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 840})
            page.goto(URL, wait_until="domcontentloaded", timeout=45000)
            page.locator("tr.athing .titleline > a").first.wait_for()
            started = datetime.now(timezone.utc).isoformat()
            page.add_script_tag(path=str(ROOT / "extension/.harness/recorder.js"))
            page.evaluate("echoHarness.start(); echoHarness.extract()")
            page.locator("tr.athing .titleline > a").first.click()
            page.get_by_role("button", name="Confirm fields", exact=True).click()
            page.evaluate("echoHarness.stop()")
            events = page.evaluate("echoHarness.events")
            spec = next(e["parameters"]["extraction"] for e in events if e["type"] == "extract")
            assert set(spec["fields"]) == {"story_title", "article_url", "story_url"}, spec
            assert spec["identity_field"] == "story_url"
            assert page.url == URL, "Selecting a story must not open its article."
            assert not any(e["type"] == "click" for e in events)
            page.screenshot(path=str(directory / "listing.png"))
        finally:
            browser.close()
    events.insert(0, dict(id="navigation", type="navigate", timestamp=started,
        page_url=URL, parameters={"url": URL}, selectors=[]))
    for index, event in enumerate(events):
        event.update(recording_id="hackernews_verification", sequence_number=index + 1)
    return dict(id="hackernews_verification", name="Newest Hacker News stories",
        authorized_origin="https://news.ycombinator.com", start_url=URL, started_at=started,
        completed_at=datetime.now(timezone.utc).isoformat(), duration_ms=3000,
        user_confirmed_submission=True, events=events)


def validate_rows(execution):
    assert execution["status"] == "completed", execution
    assert execution["snapshot_id"], execution
    outputs = execution["extracted_outputs"]
    assert outputs and all(o["valid"] for o in outputs), outputs
    output = next(o for o in outputs if o["identity_field"] == "story_url")
    rows = output["value"]
    assert len(rows) > 1 and len({r["story_url"] for r in rows}) == len(rows)
    assert all(r["story_url"].startswith("https://news.ycombinator.com/item?id=") and r["story_title"] for r in rows)
    return rows


def main(*, site="hackernews", url=URL, capture_recording=capture, validate_execution=validate_rows, conditions=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    current = get_settings()
    if args.live and not current.gemini_api_key:
        parser.error("GEMINI_API_KEY is required for --live")
    directory = ROOT / "artifacts" / site / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + ("_live" if args.live else "_fixture"))
    directory.mkdir(parents=True)
    result = {"passed": False, "website": url, "models": "live" if args.live else "fixture"}
    try:
        subprocess.run(["node", str(ROOT / "scripts/build_recorder_harness.mjs")], cwd=ROOT, check=True)
        recording = capture_recording(directory)
        (directory / "recording.json").write_text(json.dumps(recording, indent=2), encoding="utf-8")
        settings = Settings(app_env="test", sqlite_db_path=str(directory / "echo.db"),
            enable_scheduler=True, playwright_headless=True, playwright_action_timeout_ms=30000,
            gemini_api_key=current.gemini_api_key if args.live else "", gemini_model=current.gemini_model,
            gemini_fallback_models=current.gemini_fallback_models, ai_request_timeout_seconds=60,
            allowed_execution_origins=current.allowed_execution_origins, log_level="WARNING")
        app = create_app(settings=settings, provider_override=None if args.live else MockLLMProvider(fixture_response))
        with TestClient(app) as client:
            checked(client.post("/api/v1/recordings", json=recording))
            generation = checked(client.post(f"/api/v1/recordings/{recording['id']}/generate"))
            generation = wait_for(lambda: checked(client.get(f"/api/v1/generations/{generation['generation_id']}")), lambda d: d["status"] != "running", 180)
            assert generation["status"] == "completed", generation
            workflow = checked(client.get(f"/api/v1/workflows/{generation['workflow_id']}"))
            (directory / "workflow.json").write_text(json.dumps(workflow, indent=2), encoding="utf-8")
            assert workflow["validation_result"]["valid"], workflow["validation_result"]
            checked(client.post(f"/api/v1/workflows/{workflow['id']}/approve", json={"approved": True}))
            execution = checked(client.post(f"/api/v1/workflows/{workflow['id']}/execute", json={"inputs": {}, "execution_mode": "headless", "user_confirmed": True}))
            execution = wait_for(lambda: checked(client.get(f"/api/v1/executions/{execution['execution_id']}")), lambda d: d["status"] not in {"running", "queued"}, 90)
            (directory / "execution.json").write_text(json.dumps(execution, indent=2), encoding="utf-8")
            rows = validate_execution(execution)
            monitor = checked(client.post("/api/v1/monitors", json={"workflow_id": workflow["id"], "name": f"{site} live verification",
                "persistent_inputs": {}, "schedule": {"schedule_type": "interval", "interval_seconds": 30, "is_demo_interval": True},
                "execution_policy": {"execution_mode": "headless", "max_runs_per_hour": 120}, "recurring_authorized": True,
                "reporting_policy": "deterministic_only", "conditions": conditions if conditions is not None else [{"id": "new_stories", "condition_type": "new_record_discovered"}]}))
            mid = monitor["id"]
            print(f"Waiting for actual 30-second {site} scheduler dispatch...", flush=True)
            history = wait_for(lambda: checked(client.get(f"/api/v1/monitors/{mid}/history"))["items"],
                lambda items: any(item["status"] not in {"queued", "running"} for item in items), 70)
            latest = next(item for item in history if item["status"] not in {"queued", "running"})
            scheduled = checked(client.get(f"/api/v1/executions/{latest['execution_id']}"))
            scheduled_rows = validate_execution(scheduled)
            comparison = checked(client.get(f"/api/v1/executions/{latest['execution_id']}/comparison"))
            assert comparison["compatible"], comparison
            checked(client.post(f"/api/v1/monitors/{mid}/pause"))
            (directory / "scheduled_execution.json").write_text(json.dumps(scheduled, indent=2), encoding="utf-8")
            (directory / "comparison.json").write_text(json.dumps(comparison, indent=2), encoding="utf-8")
            result.update(passed=True, workflow_id=workflow["id"], execution_id=execution["execution_id"],
                generation_ms=generation["duration_ms"], execution_ms=execution["duration_ms"], records=len(rows), sample=rows[:3],
                scheduled_execution_id=scheduled["execution_id"], scheduled_records=len(scheduled_rows),
                added=len(comparison["added"]), modified=len(comparison["modified"]), removed=len(comparison["removed"]))
    except Exception as exc:
        result.update(error=str(exc), traceback=traceback.format_exc())
        print(result["traceback"], flush=True)
    finally:
        (directory / "results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"{'PASS' if result['passed'] else 'FAIL'}: {directory / 'results.json'}", flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
