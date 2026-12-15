"""Verify Yahoo's real Most Active DOM with isolated generation/replay/monitoring."""
from datetime import datetime, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from playwright.sync_api import sync_playwright
from verify_hackernews import main as verify_public_site

URL = "https://finance.yahoo.com/markets/stocks/most-active/"
COLLECTION = 'table:has(th[data-testid-header="ticker"]) tbody > tr[data-testid="data-table-v2-row"]'


def capture(directory):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 1000})
            page.goto(URL, wait_until="domcontentloaded", timeout=45000)
            page.locator(COLLECTION).first.wait_for(timeout=15000)
            started = datetime.now(timezone.utc).isoformat()
            # The shipped recorder runs as an extension content script. Inject
            # its test bridge directly; add_script_tag can report unrelated ad CSP errors.
            page.evaluate((ROOT / "extension/.harness/recorder.js").read_text(encoding="utf-8"))
            page.evaluate("echoHarness.start(); echoHarness.extract()")
            page.locator(COLLECTION).first.locator('a[data-testid="table-cell-ticker"]').click()
            page.get_by_role("button", name="Confirm fields", exact=True).click()
            page.evaluate("echoHarness.stop()")
            events = page.evaluate("echoHarness.events")
            spec = next(e["parameters"]["extraction"] for e in events if e["type"] == "extract")
            assert set(spec["fields"]) == {"symbol", "company", "price", "change", "change_percent", "volume", "quote_url"}, spec
            assert spec["identity_field"] == "symbol" and spec["field_specs"]["price"]["type"] == "number"
            assert spec["field_specs"]["change_percent"]["unit"] == "%"
            assert page.url == URL and not any(e["type"] == "click" for e in events)
            page.screenshot(path=str(directory / "listing.png"))
        finally:
            browser.close()
    events.insert(0, dict(id="navigation", type="navigate", timestamp=started,
        page_url=URL, parameters={"url": URL}, selectors=[]))
    for index, event in enumerate(events):
        event.update(recording_id="yahoo_verification", sequence_number=index + 1)
    return dict(id="yahoo_verification", name="Yahoo Finance Most Active stocks",
        authorized_origin="https://finance.yahoo.com", start_url=URL, started_at=started,
        completed_at=datetime.now(timezone.utc).isoformat(), duration_ms=3000,
        user_confirmed_submission=True, events=events)


def validate_rows(execution):
    assert execution["status"] == "completed" and execution["snapshot_id"], execution
    outputs = execution["extracted_outputs"]
    assert outputs and all(o["valid"] for o in outputs), outputs
    output = next(o for o in outputs if o["identity_field"] == "symbol")
    rows = output["value"]
    assert len(rows) > 1 and len({r["symbol"] for r in rows}) == len(rows)
    assert output["field_metadata"]["change_percent"]["unit"] == "%"
    assert all(isinstance(row["price"], (int, float)) and row["price"] > 0 and
        isinstance(row["change"], (int, float)) and isinstance(row["change_percent"], (int, float)) and
        row["quote_url"] == f"https://finance.yahoo.com/quote/{row['symbol']}/" for row in rows)
    return rows


if __name__ == "__main__":
    raise SystemExit(verify_public_site(site="yahoo", url=URL, capture_recording=capture, validate_execution=validate_rows,
        conditions=[{"id": "price_changes", "condition_type": "selected_field_changed", "field_name": "price"}]))
