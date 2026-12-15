"""Read-only browser check against existing local monitor history; no executions or AI calls."""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import urllib.request

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
API = "http://127.0.0.1:8000/api/v1"


def read(path):
    with urllib.request.urlopen(API + path, timeout=20) as response:
        return json.load(response)


def main():
    directory = ROOT / "artifacts/monitor-history" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    directory.mkdir(parents=True)
    target = None
    for monitor in read("/monitors")["items"]:
        for item in read(f"/monitors/{monitor['id']}/history")["items"]:
            if (item.get("change_summary") or {}).get("state") == "changed":
                target = (monitor, item)
                break
        if target:
            break
    assert target, "No retained changed run available in the local database."
    monitor, item = target
    comparison = read(f"/executions/{item['execution_id']}/comparison")
    assert comparison["compatible"] and comparison["baseline_execution_id"] == item["change_summary"]["baseline_execution_id"]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 1000})
            errors = []
            navigations = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("framenavigated", lambda frame: navigations.append(frame.url) if frame == page.main_frame else None)
            page.goto(f"http://localhost:3100/monitoring/{monitor['id']}")
            row = page.get_by_test_id(f"monitor-history-{item['execution_id']}")
            button = row.get_by_role("button", name=re.compile(r"^\d+ changes?$"))
            button.click()
            panel = row.get_by_test_id("historical-comparison-panel")
            panel.wait_for()
            assert panel.get_by_role("link", name="View previous run").get_attribute("href") == f"/executions/{comparison['baseline_execution_id']}"
            row.scroll_into_view_if_needed()
            page.screenshot(path=str(directory / "desktop.png"))
            before = len(navigations)
            page.wait_for_timeout(5500)
            assert button.get_attribute("aria-expanded") == "true" and len(navigations) == before
            page.set_viewport_size({"width": 390, "height": 844})
            row.scroll_into_view_if_needed()
            page.screenshot(path=str(directory / "mobile.png"))
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "Mobile page overflow"
            assert not errors, errors
            result = {"passed": True, "monitor_id": monitor["id"], "execution_id": item["execution_id"],
                "change_summary": item["change_summary"], "expansion_survives_refresh": True, "mobile_overflow": False, "page_errors": errors}
            (directory / "results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
            print(f"PASS: {directory / 'results.json'}")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
