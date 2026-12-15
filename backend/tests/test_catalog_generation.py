"""Regress collapsed/reordered modal actions without relaxing compilation or approval."""
import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from playwright.async_api import async_playwright

from app.agents.workflow_builder.schemas import WorkflowBuilderDraft
from app.agents.workflow_builder.tools import assemble_trusted_workflow
from app.engine.action_registry import ActionRegistry
from app.engine.actions.base import ActionExecutionContext
from app.engine.result_validator import validate_step_outcomes
from app.engine.variable_resolver import VariableResolver
from app.recording.event_processor import process_recording_request
from app.schemas.recording import RecordingCreateRequest
from app.services.workflow_compiler import compile_workflow


def repeated_catalog(origin="http://localhost:8080"):
    now = datetime.now(timezone.utc)
    events = []
    def event(eid, kind, selector=None, **parameters):
        index = len(events)
        events.append(dict(id=eid, recording_id="catalog", sequence_number=index + 1,
            timestamp=(now + timedelta(milliseconds=index * 50)).isoformat(), type=kind,
            page_url=origin + "/", parameters=parameters,
            element=({"tag_name": "form" if kind == "submit" else "input" if kind == "input" else "select" if kind == "select" else "button",
                      "accessible_name": selector, "test_id": selector if kind != "submit" else None}) if selector else None,
            selectors=[{"type": "css" if kind == "submit" else "test_id", "value": selector}] if selector else []))
    event("nav", "navigate", url=origin + "/")
    event("query", "input", "product-search-input", value="Laptop")
    event("search_click", "click", "search-submit-button")
    event("search", "submit", "#catalog-search-form", trigger_event_id="search_click")
    event("open_before", "click", "view-details-prod_01")
    event("close_before", "click", "close-modal-button")
    event("sort", "select", "sort-by-select", selected_value="price-asc")
    event("open_after", "click", "view-details-prod_01")
    event("close_after", "click", "close-modal-button")
    request = RecordingCreateRequest.model_validate(dict(id="catalog", name="Catalog modal regression",
        authorized_origin=origin, start_url=origin + "/", started_at=now, duration_ms=1000,
        user_confirmed_submission=True, events=events))
    session = process_recording_request(request, [origin], 50)
    def step(sid, action, source, **parameters):
        return dict(id=sid, type=action, name=sid, intent="Demonstrate catalog", source_event_ids=[source], parameters=parameters)
    # Same failure shape as interactive testing: only the earlier modal pair is
    # retained, incorrectly moved after sorting; a standalone check is inserted.
    draft = WorkflowBuilderDraft.model_validate(dict(name="Catalog test", inputs=[
        dict(id="query", name="Query", type="string", original_value="Laptop", source_event_ids=["query"]),
        dict(id="sort", name="Sort", type="string", original_value="price-asc", source_event_ids=["sort"])], steps=[
        step("nav_step", "navigate", "nav", url=origin + "/"),
        step("fill_step", "fill", "query", value="{{inputs.query}}"),
        step("search_step", "submit", "search"),
        step("sort_step", "select", "sort", option_value="{{inputs.sort}}"),
        dict(id="check", type="validate", name="Check updates", intent="Check sorting", parameters={"condition": "results_updated"}),
        step("open_step", "click", "open_before"), step("close_step", "click", "close_before")]))
    from app.schemas.action import ValidationCondition
    draft.steps[3].expected_outcomes = [ValidationCondition(type="element_value_equals", expected="price-asc",
        target_selector={"type": "test_id", "value": "sort-by-select"})]
    return session, draft


def test_restores_both_modal_pairs_in_recorded_order_and_preserves_inputs():
    session, draft = repeated_catalog()
    original = draft.model_dump()
    workflow = assemble_trusted_workflow(draft, session)
    workflow, result = compile_workflow(workflow)
    assert result.valid, result.errors
    assert [s.source_event_ids[0] for s in workflow.steps] == ["nav", "query", "search", "open_before", "close_before", "sort", "open_after", "close_after"]
    assert draft.model_dump() == original
    assert all(s.next_step == (workflow.steps[i + 1].id if i + 1 < len(workflow.steps) else None) for i, s in enumerate(workflow.steps))
    assert workflow.steps[1].parameters.value == "{{inputs.query}}"
    assert workflow.steps[5].parameters.option_value == "{{inputs.sort}}"
    assert all(s.type.value != "validate" for s in workflow.steps)
    assert workflow.steps[5].expected_outcomes[0].type.value == "element_value_equals"
    assert any(d.category == "assembly_correction" for d in result.diagnostics)


def test_conflicting_dependency_and_unknown_evidence_are_not_hidden():
    session, draft = repeated_catalog()
    draft.steps[1].depends_on = ["sort_step"]
    _, result = compile_workflow(assemble_trusted_workflow(draft, session))
    assert not result.valid
    assert any(d.category == "invalid_dependency" for d in result.diagnostics)
    draft.steps[1].source_event_ids.append("invented")
    with pytest.raises(ValueError, match="absent from the recording"):
        assemble_trusted_workflow(draft, session)


@pytest.mark.parametrize("condition", ["results_updated", "element_visible"])
def test_unusable_explicit_validation_cannot_be_approved(condition):
    from app.schemas.workflow import WorkflowStep
    from app.services.workflow_compiler import rechain
    session, draft = repeated_catalog()
    workflow = assemble_trusted_workflow(draft, session)
    workflow.steps.append(WorkflowStep(id="unsupported_check", type="validate", name="Check", intent="Check result", parameters={"condition": condition}))
    rechain(workflow.steps)
    _, validation = compile_workflow(workflow)
    assert not validation.valid


def test_role_selectors_recorded_by_extension_work_in_real_validation():
    async def run():
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=True)
            try:
                page = await browser.new_page()
                await page.set_content('<input aria-label="Search: products" value="Laptop">')
                from app.schemas.action import ValidationCondition
                from app.engine.result_validator import evaluate_condition
                for selector in ['textbox[name="Search: products"]', 'textbox:Search: products']:
                    outcome = await evaluate_condition(page, ValidationCondition(type="element_value_equals", expected="Laptop",
                        target_selector={"type": "role", "value": selector}), extracted_outputs={})
                    assert outcome.passed, outcome.details
            finally:
                await browser.close()
    asyncio.run(run())


def test_repaired_catalog_plan_replays_both_modal_pairs_and_changed_inputs():
    async def run():
        site = Path(__file__).resolve().parents[2] / "demo/websites/product-catalog"
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=True)
            try:
                page = await browser.new_page()
                async def route(request):
                    if "/api/lab/state" in request.request.url:
                        await request.fulfill(json={"priceDelta": 0})
                    else:
                        name = request.request.url.split("localhost:8080/", 1)[1].split("?", 1)[0] or "index.html"
                        await request.fulfill(path=str(site / name))
                await page.route("http://localhost:8080/**", route)
                session, draft = repeated_catalog()
                workflow = assemble_trusted_workflow(draft, session)
                registry = ActionRegistry()
                for query, selected_sort in [("Laptop", "price-asc"), ("Pro", "price-desc")]:
                    inputs = VariableResolver.validate_and_resolve_inputs(workflow.inputs, {"query": query, "sort": selected_sort})
                    for step in workflow.steps:
                        params = VariableResolver.resolve_parameters(step.parameters, inputs, {})
                        ctx = ActionExecutionContext("catalog", workflow, step, params, workflow.permissions, page, 3000, {session.authorized_origin})
                        await registry.get_handler(step.type)(ctx)
                        conditions = [c.model_copy(update={"expected": VariableResolver.resolve_string(c.expected, inputs, {})}) for c in step.expected_outcomes]
                        _, outcomes = await validate_step_outcomes(page, conditions, extracted_outputs={}, baseline_text=ctx.baseline_page_text)
                        assert all(o.passed for o in outcomes), outcomes
                        if step.source_event_ids[0].startswith("open"):
                            assert await page.get_by_test_id("close-modal-button").is_visible()
                        if step.source_event_ids[0].startswith("close"):
                            assert not await page.get_by_test_id("close-modal-button").is_visible()
                    assert await page.get_by_test_id("product-search-input").input_value() == query
                    assert await page.get_by_test_id("sort-by-select").input_value() == selected_sort
            finally:
                await browser.close()
    asyncio.run(run())


def test_polling_for_a_report_does_not_generate_one(client, monkeypatch):
    async def unexpected(*args, **kwargs):
        raise AssertionError("Polling must not start reporting")
    monkeypatch.setattr(client.app.state.orchestrator, "generate_report_for_execution", unexpected)
    response = client.get("/api/v1/executions/not_ready/report?generate_if_missing=false")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "REPORT_NOT_READY"
