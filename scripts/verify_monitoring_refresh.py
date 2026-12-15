"""Verify production monitoring UI refresh against actual scheduled local browser runs."""
import argparse
from datetime import datetime, timezone
import json
import os
import re
from pathlib import Path
import sqlite3
import subprocess
import sys
import traceback
import urllib.request
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright, expect
from verify_phase5_ui import port, ready

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("database", type=Path); args = parser.parse_args()
    output = ROOT / "artifacts/monitoring-refresh" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"); output.mkdir(parents=True)
    database = output / "browser.db"
    with sqlite3.connect(args.database) as source, sqlite3.connect(database) as destination:
        source.backup(destination)
    with sqlite3.connect(database) as connection:
        row = connection.execute("SELECT id, definition_json FROM workflows WHERE status='approved' LIMIT 1").fetchone()
    wid, workflow = row[0], json.loads(row[1])
    origin = workflow["permissions"]["allowed_origins"][0]
    backend = f"http://127.0.0.1:{port()}"; frontend = f"http://127.0.0.1:{port()}"
    env = {**os.environ, "SQLITE_DB_PATH": str(database), "ENABLE_SCHEDULER": "true", "GEMINI_API_KEY": "",
           "LOG_LEVEL": "WARNING", "FRONTEND_ORIGINS": frontend,
           "ALLOWED_EXECUTION_ORIGINS": origin, "ALLOWED_DEMO_ORIGINS": origin}
    processes = []; result = {"passed": False, "page_errors": [], "checks": []}
    def request(path, payload=None):
        req = urllib.request.Request(backend + "/api/v1" + path,
            data=json.dumps(payload).encode() if payload is not None else None,
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as response: return json.load(response)
    try:
        processes.append(subprocess.Popen(["node", "server.mjs"], cwd=ROOT / "demo/websites/product-catalog",
            env={**os.environ, "DEMO_PORT": str(urlparse(origin).port)}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        processes.append(subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(urlparse(backend).port)],
            cwd=ROOT / "backend", env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        processes.append(subprocess.Popen(["node", "--no-experimental-webstorage", "node_modules/next/dist/bin/next", "start", "-p", str(urlparse(frontend).port)],
            cwd=ROOT / "frontend", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        ready(origin + "/"); ready(backend + "/api/v1/health"); ready(frontend)
        inputs = {v["id"]: v["default"] if v.get("default") is not None else v["original_value"] for v in workflow["inputs"]}
        monitor = request("/monitors", dict(workflow_id=wid, name="Live catalog refresh verification", persistent_inputs=inputs,
            schedule=dict(schedule_type="interval", interval_seconds=30, is_demo_interval=True, timezone="America/New_York"),
            execution_policy={"execution_mode": "headless"}, recurring_authorized=True, reporting_policy="deterministic_only"))
        mid = monitor["id"]
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                context = browser.new_context(viewport={"width": 1440, "height": 1000}, reduced_motion="reduce")
                def proxy(route):
                    response = route.fetch(url=backend + "/api/v1" + route.request.url.split("/api/v1", 1)[1])
                    route.fulfill(response=response)
                context.route("**/api/v1/**", proxy)
                page = context.new_page(); page.on("pageerror", lambda error: result["page_errors"].append(str(error)))
                navigations = []
                page.on("framenavigated", lambda frame: navigations.append(frame.url) if frame == page.main_frame else None)
                page.goto(frontend + "/monitoring")
                row = page.get_by_test_id(f"monitor-row-{mid}")
                expect(row).to_contain_text("Never")
                baseline = len(navigations)
                print("Waiting for a real scheduled catalog run to update the dashboard...", flush=True)
                expect(row).to_contain_text("(completed)", timeout=55000)
                assert len(navigations) == baseline, navigations
                result["checks"].append("scheduled_run_updates_dashboard_without_reload")
                page.screenshot(path=str(output / "dashboard.png"), full_page=True)
                page.goto(frontend + f"/monitoring/{mid}")
                expect(page.get_by_role("heading", name="Execution History (1)", exact=True)).to_be_visible()
                baseline = len(navigations)
                print("Waiting for the next scheduled run to update detail history and findings...", flush=True)
                expect(page.get_by_role("heading", name="Execution History (2)", exact=True)).to_be_visible(timeout=50000)
                expect(page.get_by_text(re.compile(r"^2 runs"))).to_be_visible(timeout=20000)
                expect(page.get_by_role("heading", name="Latest Findings", exact=True)).to_be_visible()
                latest = request(f"/monitors/{mid}")["last_execution_id"]
                expect(page.get_by_test_id("latest-monitor-findings")).to_have_attribute("data-execution-id", latest, timeout=10000)
                assert len(navigations) == baseline, navigations
                result["checks"].append("scheduled_run_updates_detail_history_and_report_without_reload")
                page.screenshot(path=str(output / "detail.png"), full_page=True)
                page.get_by_role("button", name="Configure", exact=True).click()
                field = page.locator("#mon-name"); field.fill("Unsaved demonstration name")
                # Wait over a refresh interval without changing the editor's data.
                page.wait_for_timeout(5500)
                expect(field).to_have_value("Unsaved demonstration name")
                result["checks"].append("configuration_draft_survives_refresh_interval")
                request(f"/monitors/{mid}/pause", {})
                result["monitor"] = request(f"/monitors/{mid}")
                assert result["monitor"]["total_runs"] >= 2 and result["monitor"]["consecutive_failures"] == 0
                assert not result["page_errors"], result["page_errors"]
                result["passed"] = True
            finally: browser.close()
    except Exception:
        result["error"] = traceback.format_exc()
        raise
    finally:
        for process in reversed(processes):
            process.terminate(); process.wait(timeout=10)
        (output / "results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"PASS: {output / 'results.json'}", flush=True)


if __name__ == "__main__": main()
