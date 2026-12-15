"""Verify real public listing capture, API ingestion, generation and browser replay.

Uses a new artifact database. Default generation uses labeled model fixtures;
--live uses the configured Gemini provider. Website content is always live.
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

URL = "https://huggingface.co/models?sort=created"


def capture(directory):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 840})
            page.goto(URL, wait_until="domcontentloaded", timeout=60000)
            page.locator("article.overview-card-wrapper h4").first.wait_for()
            started = datetime.now(timezone.utc).isoformat()
            page.add_script_tag(path=str(ROOT / "extension/.harness/recorder.js"))
            page.evaluate("echoHarness.start(); echoHarness.extract()")
            page.locator("article.overview-card-wrapper h4").first.click()
            page.get_by_role("button", name="Confirm fields", exact=True).click()
            page.evaluate("echoHarness.stop()")
            events = page.evaluate("echoHarness.events")
            extraction = next(e["parameters"]["extraction"] for e in events if e["type"] == "extract")
            assert list(extraction["fields"]) == ["repository_name", "repository_url"], extraction
            assert extraction["identity_field"] == "repository_url"
            assert page.url == URL, "Selecting a card must not navigate to its repository."
            page.screenshot(path=str(directory / "listing.png"))
        finally:
            browser.close()
    events.insert(0, dict(id="navigation", type="navigate", timestamp=started,
        page_url=URL, parameters={"url": URL}, selectors=[]))
    for i, event in enumerate(events):
        event.update(recording_id="huggingface_verification", sequence_number=i + 1)
    return dict(id="huggingface_verification", name="Newest Hugging Face repositories",
        authorized_origin="https://huggingface.co", start_url=URL, started_at=started,
        completed_at=datetime.now(timezone.utc).isoformat(), duration_ms=3000,
        user_confirmed_submission=True, events=events)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    current = get_settings()
    if args.live and not current.gemini_api_key:
        parser.error("GEMINI_API_KEY is required for --live")
    directory = ROOT / "artifacts/huggingface" / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + ("_live" if args.live else "_fixture"))
    directory.mkdir(parents=True)
    result = {"passed": False, "website": URL, "models": "live" if args.live else "fixture"}
    try:
        subprocess.run(["node", str(ROOT / "scripts/build_recorder_harness.mjs")], cwd=ROOT, check=True)
        recording = capture(directory)
        (directory / "recording.json").write_text(json.dumps(recording, indent=2), encoding="utf-8")
        settings = Settings(app_env="test", sqlite_db_path=str(directory / "echo.db"),
            enable_scheduler=False, playwright_headless=True, playwright_action_timeout_ms=30000,
            gemini_api_key=current.gemini_api_key if args.live else "", gemini_model=current.gemini_model,
            gemini_fallback_models=current.gemini_fallback_models, ai_request_timeout_seconds=60,
            allowed_execution_origins=current.allowed_execution_origins, log_level="WARNING")
        assert "https://huggingface.co" in settings.authorized_recording_origins
        app = create_app(settings=settings, provider_override=None if args.live else MockLLMProvider(fixture_response))
        with TestClient(app) as client:
            checked(client.post("/api/v1/recordings", json=recording))
            generation = checked(client.post("/api/v1/recordings/huggingface_verification/generate"))
            generation = wait_for(lambda: checked(client.get(f"/api/v1/generations/{generation['generation_id']}")), lambda d: d["status"] != "running", 180)
            assert generation["status"] == "completed", generation
            workflow = checked(client.get(f"/api/v1/workflows/{generation['workflow_id']}"))
            (directory / "workflow.json").write_text(json.dumps(workflow, indent=2), encoding="utf-8")
            assert workflow["validation_result"]["valid"], workflow["validation_result"]
            checked(client.post(f"/api/v1/workflows/{workflow['id']}/approve", json={"approved": True}))
            execution = checked(client.post(f"/api/v1/workflows/{workflow['id']}/execute", json={"inputs": {}, "execution_mode": "headless", "user_confirmed": True}))
            execution = wait_for(lambda: checked(client.get(f"/api/v1/executions/{execution['execution_id']}")), lambda d: d["status"] not in {"running", "queued"}, 90)
            (directory / "execution.json").write_text(json.dumps(execution, indent=2), encoding="utf-8")
            assert execution["status"] == "completed", execution
            outputs = execution["extracted_outputs"]
            assert outputs and all(o["valid"] for o in outputs), outputs
            rows = next(o["value"] for o in outputs if o["value"] and isinstance(o["value"], list) and "repository_url" in o["value"][0])
            assert len(rows) > 1 and len({r["repository_url"] for r in rows}) == len(rows)
            assert all(r["repository_url"] == "https://huggingface.co/" + r["repository_name"] for r in rows)
            result.update(passed=True, workflow_id=workflow["id"], execution_id=execution["execution_id"],
                generation_ms=generation["duration_ms"], execution_ms=execution["duration_ms"], records=len(rows), sample=rows[:3])
    except Exception as exc:
        result.update(error=str(exc), traceback=traceback.format_exc())
        print(result["traceback"], flush=True)
    finally:
        (directory / "results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"{'PASS' if result['passed'] else 'FAIL'}: {directory / 'results.json'}", flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
