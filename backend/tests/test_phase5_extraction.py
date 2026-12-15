"""Real DOM extraction tests with synthetic ground truth; no AI or network dependency."""
import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path

import pytest
from playwright.async_api import async_playwright
from app.engine.actions.base import ActionExecutionContext
from app.engine.actions.data_actions import handle_extract
from app.schemas.action import ActionParameters
from app.schemas.workflow import WorkflowDefinition, WorkflowStep
from app.reporting.snapshot_manager import maybe_create_snapshot
from app.schemas.execution import ExecutionRecord, ExtractedOutput
from app.database.execution_repository import SQLiteSnapshotRepository


def base_workflow():
    data = json.loads((Path(__file__).resolve().parents[2] / "shared/examples/product_catalog_search.workflow.json").read_text())
    data["outputs"] = [{"id": "records", "name": "Records", "type": "array", "source_step_id": "extract"}]
    data["permissions"]["approved_extraction_selectors"] = [".record"]
    data["steps"] = [data["steps"][0], {"id": "extract", "type": "extract", "name": "Extract", "intent": "Collect records", "parameters": {"output_key": "records", "collection_selector": ".record"}}]
    data["steps"][0]["next_step"] = "extract"
    return WorkflowDefinition.model_validate(data)


def extraction_scenarios():
    card = '<article class="record"><span class="id">a</span><span class="price">$12.50</span><span class="note">Optional</span></article>'
    return [
        ("original", card, True, "complete"),
        ("field_renamed", card.replace('class="price"', 'class="new-price" data-price="true"'), True, "complete"),
        ("optional_missing", card.replace('<span class="note">Optional</span>', ''), True, "complete"),
        ("required_missing", card.replace('<span class="price">$12.50</span>', ''), False, "partial"),
        ("ambiguous_replacement", card.replace('class="price"', 'class="new-price"') + '<article class="record"><span class="id">b</span><span class="new-price">$9</span><span data-price="true">$8</span></article>', False, "partial"),
        ("valid_empty", '', True, "empty"),
        ("broken_collection", card.replace('class="record"', 'class="unknown"'), False, "missing_container"),
        ("invalid_type", card.replace('$12.50', 'unavailable'), False, "partial"),
        ("wrong_currency", card.replace('$12.50', '€12.50'), False, "partial"),
        ("duplicate_identity", card + card, False, "partial"),
        ("hidden_required", card.replace('class="price"', 'class="price" hidden'), False, "partial"),
    ]


def test_real_browser_extraction_contract_matrix():
    async def run():
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=True)
            page = await browser.new_page()
            await page.route("http://localhost:8080/**", lambda route: route.fulfill(body="<main></main>"))
            await page.goto("http://localhost:8080/")
            for name, html, expected, completeness in extraction_scenarios():
                wf = base_workflow()
                wf.settings.self_healing = True
                params = ActionParameters(output_key="records", collection_selector=".record", collection_container="#collection",
                    fields={"id": ".id", "price": ".price", "note": ".note"}, identity_field="id", allow_empty=name == "valid_empty",
                    empty_state_selector="#empty-state" if name == "valid_empty" else None,
                    field_specs={"price": {"type": "currency", "currency": "USD", "evidence": "observed", "selector_alternatives": [".new-price", "[data-price]"]}, "note": {"required": False}})
                step = wf.steps[1]
                step.parameters = params
                await page.set_content('<section id="collection" style="min-height:1px">' + html + '</section>' + ('<p id="empty-state">No records</p>' if name == "valid_empty" else ''))
                ctx = ActionExecutionContext(execution_id="test", workflow=wf, step=step, resolved_parameters=params,
                    permissions=wf.permissions, page=page, timeout_ms=1000, allowed_origins={"http://localhost:8080"})
                result = (await handle_extract(ctx)).extracted_output
                assert result.valid == expected, (name, result)
                assert result.completeness == completeness, (name, result)
                if expected and html:
                    assert result.value[0]["price"] == 12.5
                if name == "field_renamed":
                    assert result.repairs[0]["field"] == "price"
                if name == "original":
                    # A missing href must not silently become the current page URL.
                    ctx.resolved_parameters = ActionParameters(output_key="records", collection_selector=".record",
                        fields={"url": ".note"}, field_specs={"url": {"type": "url"}})
                    missing_link = (await handle_extract(ctx)).extracted_output
                    assert not missing_link.valid
                    assert "url" not in missing_link.value[0]
            await browser.close()
    asyncio.run(run())


@pytest.mark.parametrize("invalid_kind", ["partial", "duplicate", "unstructured"])
def test_invalid_outputs_cannot_replace_valid_baseline(tmp_path, invalid_kind):
    repo = SQLiteSnapshotRepository(tmp_path / "baseline.db"); repo.initialize()
    now = datetime.now(timezone.utc)
    output = ExtractedOutput(output_id="records", name="Records", output_type="array", source_url="http://localhost:8080/",
        source_step_id="extract", extracted_at=now, value=[{"id": "a", "price": 12.5}])
    record = ExecutionRecord(execution_id="good", run_id="good", workflow_id="wf", workflow_name="Test", workflow_version=1,
        status="completed", validation_status="outcome_validated", started_at=now, extracted_outputs=[output])
    monitoring = base_workflow().monitoring
    baseline, _ = maybe_create_snapshot(record, monitoring=monitoring, repo=repo)
    bad = record.model_copy(deep=True, update={"execution_id": "bad", "run_id": "bad"})
    if invalid_kind == "partial":
        bad.extracted_outputs[0].valid = False
    elif invalid_kind == "duplicate":
        bad.extracted_outputs[0].value *= 2
    else:
        bad.extracted_outputs[0].value = ["raw text"]
    assert maybe_create_snapshot(bad, monitoring=monitoring, repo=repo) is None
    assert repo.get_by_id(baseline.id) is not None
