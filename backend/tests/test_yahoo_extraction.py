"""Synthetic Yahoo-style DOM: typed numbers, hidden mobile duplicates and row identity."""
import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path

from playwright.async_api import async_playwright
from app.engine.actions.base import ActionExecutionContext
from app.engine.actions.data_actions import handle_extract
from app.reporting.snapshot_comparator import compare_result_snapshots
from app.schemas.action import ActionParameters
from app.schemas.future_contracts import ResultSnapshot
from app.schemas.workflow import WorkflowDefinition


def test_stock_prices_are_typed_and_matched_by_symbol_across_row_reordering():
    async def run():
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=True)
            try:
                page = await browser.new_page()
                await page.route("https://finance.yahoo.com/**", lambda route: route.fulfill(body="<main></main>"))
                await page.goto("https://finance.yahoo.com/markets/stocks/most-active/")
                params = ActionParameters(output_key="stocks", collection_selector='tr[data-testid="data-table-v2-row"]', identity_field="symbol",
                    fields={"symbol": 'a[data-testid="table-cell-ticker"]', "price": 'td[data-testid-cell="full_day_price"] [data-testid="change"]',
                        "change": 'td[data-testid-cell="full_day_change"] [data-testid="colorChange"]',
                        "change_percent": 'td[data-testid-cell="full_day_change_percent"] [data-testid="colorChange"]',
                        "quote_url": 'a[data-testid="table-cell-ticker"]'},
                    field_specs={"symbol": {"type": "text"}, "price": {"type": "number"}, "change": {"type": "number"},
                        "change_percent": {"type": "number", "unit": "%"}, "quote_url": {"type": "url"}})
                data = json.loads((Path(__file__).resolve().parents[2] / "shared/examples/product_catalog_search.workflow.json").read_text())
                data["permissions"]["allowed_origins"] = ["https://finance.yahoo.com"]
                data["permissions"]["approved_extraction_selectors"] = [params.collection_selector]
                data["outputs"] = [{"id": "stocks", "name": "Stocks", "type": "array", "source_step_id": "extract"}]
                data["steps"] = [{"id": "extract", "type": "extract", "name": "Read stocks", "intent": "Read table", "parameters": params.model_dump()}]
                wf = WorkflowDefinition.model_validate(data)
                def row(symbol, price):
                    return f'''<tr data-testid="data-table-v2-row"><td><a data-testid="table-cell-ticker" href="/quote/{symbol}/">{symbol}</a></td>
                        <td data-testid-cell="full_day_price"><div><span data-testid="change">{price}</span><div hidden><fin-streamer>-2.00</fin-streamer><fin-streamer>(-0.20%)</fin-streamer></div></div></td>
                        <td data-testid-cell="full_day_change"><span data-testid="colorChange">-2.00</span></td>
                        <td data-testid-cell="full_day_change_percent"><span data-testid="colorChange">-0.20%</span></td></tr>'''
                async def extract(rows):
                    await page.set_content("<table><tbody>" + "".join(rows) + "</tbody></table>")
                    ctx = ActionExecutionContext(execution_id="yahoo_test", workflow=wf, step=wf.steps[0], resolved_parameters=params,
                        permissions=wf.permissions, page=page, timeout_ms=1000, allowed_origins={"https://finance.yahoo.com"})
                    return (await handle_extract(ctx)).extracted_output
                original = await extract([row("AAA", "1,234.50"), row("BBB", "99.00")])
                assert original.valid
                assert original.value[0] == {"symbol": "AAA", "price": 1234.5, "change": -2, "change_percent": -.2,
                    "quote_url": "https://finance.yahoo.com/quote/AAA/"}
                assert original.field_metadata["change_percent"]["unit"] == "%"
                current = await extract([row("BBB", "100.00"), row("AAA", "1,234.50")])
                assert current.valid
                def snapshot(sid, output):
                    return ResultSnapshot(id=sid, workflow_id=wf.id, workflow_version=1, execution_id=sid,
                        input_fingerprint="same", created_at=datetime.now(timezone.utc), outputs=[output])
                comparison = compare_result_snapshots(snapshot("before", original), snapshot("after", current), current_execution_id="after")
                assert comparison.compatible and not comparison.added and not comparison.removed
                assert len(comparison.modified) == 1
                assert comparison.modified[0].field_diffs[0].field == "price"
                missing = await extract([row("AAA", "--")])
                assert not missing.valid and "price" not in missing.value[0]
                ambiguous = await extract([row("AAA", "10").replace('</span><div hidden>', '</span><span data-testid="change">20</span><div hidden>')])
                assert not ambiguous.valid
            finally:
                await browser.close()
    asyncio.run(run())
