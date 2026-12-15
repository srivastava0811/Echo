"""Production UI smoke/visual capture against a copy of measured demo evidence."""
import argparse
import json
import os
import re
from pathlib import Path
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.request
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0)); return sock.getsockname()[1]


def ready(url):
    for _ in range(100):
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                if response.status == 200: return
        except OSError: time.sleep(.2)
    raise RuntimeError("Service did not become ready: " + url)


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("database", type=Path); args = parser.parse_args()
    output = ROOT / "artifacts/phase5-ui"; output.mkdir(parents=True, exist_ok=True)
    database = output / "visual.db"; shutil.copy2(args.database, database)
    backend_port, frontend_port, demo_port = port(), port(), port()
    frontend = f"http://127.0.0.1:{frontend_port}"; backend = f"http://127.0.0.1:{backend_port}"
    env = {**os.environ, "SQLITE_DB_PATH": str(database), "ENABLE_SCHEDULER": "false", "LOG_LEVEL": "WARNING", "FRONTEND_ORIGINS": frontend}
    processes = []
    errors = []
    checks = []
    try:
        processes.append(subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(backend_port)], cwd=ROOT / "backend", env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        processes.append(subprocess.Popen(["node", "--no-experimental-webstorage", "node_modules/next/dist/bin/next", "start", "-p", str(frontend_port)], cwd=ROOT / "frontend", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        processes.append(subprocess.Popen(["node", "server.mjs"], cwd=ROOT / "demo/websites/product-catalog", env={**os.environ, "DEMO_PORT": str(demo_port)}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        ready(backend + "/api/v1/health"); ready(frontend); ready(f"http://127.0.0.1:{demo_port}/control.html")
        with sqlite3.connect(database) as conn:
            wid = conn.execute("SELECT id FROM workflows LIMIT 1").fetchone()[0]
            eid = conn.execute("SELECT execution_id FROM executions WHERE status='completed' ORDER BY started_at DESC LIMIT 1").fetchone()[0]
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 1000}, reduced_motion="reduce")
            def proxy(route):
                suffix = route.request.url.split("/api/v1", 1)[1]
                response = route.fetch(url=backend + "/api/v1" + suffix)
                route.fulfill(response=response)
            context.route("**/api/v1/**", proxy)
            page = context.new_page(); page.on("pageerror", lambda error: errors.append(str(error)))
            for theme in ["dark", "light"]:
                context.add_init_script(f"localStorage.setItem('echo-theme', '{theme}')")
                page.goto(frontend + f"/workflows/{wid}")
                page.get_by_role("tab", name=re.compile("^Review")).click()
                page.get_by_role("button", name="Edit automation", exact=True).wait_for()
                page.screenshot(path=str(output / f"review-{theme}.png"), full_page=True)
                page.get_by_role("button", name="Edit automation", exact=True).click()
                editor = page.get_by_role("region", name="Edit automation", exact=True)
                editor.wait_for()
                editor.locator("summary").last.click()
                page.screenshot(path=str(output / f"editor-{theme}.png"), full_page=True)
                editor.get_by_role("button", name="Validate changes").click()
                editor.get_by_role("region", name="Workflow validation").wait_for()
                checks.append(f"editor_validates_{theme}")
                page.goto(frontend + f"/executions/{eid}")
                page.locator('[data-testid^="result-card-"]').first.wait_for()
                page.screenshot(path=str(output / f"results-{theme}.png"), full_page=True)
                page.get_by_role("tab", name="Trace").click()
                page.get_by_test_id("agent-execution-canvas").wait_for()
                page.screenshot(path=str(output / f"canvas-{theme}.png"), full_page=True)
                checks.append(f"results_and_trace_{theme}")
            page.goto(frontend + "/notifications")
            page.wait_for_timeout(700)
            page.screenshot(path=str(output / "notifications.png"), full_page=True)
            page.goto(frontend + "/settings")
            page.get_by_role("button", name="Check components").click()
            page.get_by_role("button", name="Check components", exact=True).wait_for(timeout=20000)
            page.screenshot(path=str(output / "readiness.png"), full_page=True)
            checks.append("actual_readiness_probe")
            page.set_viewport_size({"width": 390, "height": 844})
            page.goto(frontend + f"/workflows/{wid}")
            page.get_by_role("tab", name=re.compile("^Review")).click()
            page.get_by_role("button", name="Edit automation", exact=True).wait_for()
            page.screenshot(path=str(output / "review-mobile.png"), full_page=True)
            width = page.evaluate("({scroll:document.documentElement.scrollWidth,viewport:innerWidth})")
            checks.append({"mobile_document_width": width})
            page.goto(f"http://127.0.0.1:{demo_port}/control.html")
            page.get_by_role("button", name="Publish synthetic announcement").click()
            page.get_by_text("ann-synthetic-004", exact=False).wait_for()
            page.screenshot(path=str(output / "demo-control.png"), full_page=True)
            checks.append("actual_website_mutation_control")
            context.unroute_all(behavior="wait")
            browser.close()
        result = {"checks": checks, "page_errors": errors, "screenshots": [p.name for p in output.glob("*.png")], "reduced_motion": True}
        (output / "results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(json.dumps(result, indent=2))
        return 0 if not errors else 1
    finally:
        for process in reversed(processes): process.terminate(); process.wait(timeout=10)


if __name__ == "__main__": raise SystemExit(main())
