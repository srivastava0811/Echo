import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

from app.schemas.workflow import WorkflowDefinition
from app.services.workflow_compiler import compile_workflow, rechain
from app.services.workflow_validation_service import validate_workflow_payload
from app.engine.result_validator import evaluate_condition
from app.schemas.action import ValidationCondition, ExtractionField
from app.engine.extraction_validation import normalize_field
import pytest


def workflow():
    return WorkflowDefinition.model_validate(json.loads((Path(__file__).resolve().parents[2] /
        "shared/examples/product_catalog_search.workflow.json").read_text()))


def test_dependency_blocks_forward_and_unknown_references():
    wf = workflow()
    wf.steps[0].depends_on = [wf.steps[1].id, "missing"]
    _, result = compile_workflow(wf)
    assert not result.valid
    assert len([d for d in result.diagnostics if d.category == "invalid_dependency"]) == 2


def test_recorded_order_is_checked_and_only_complete_evidence_can_correct():
    wf = workflow()
    from app.schemas.workflow import WorkflowMetadata
    wf.metadata = WorkflowMetadata(recording_event_order=["a", "b"])
    for step, eid in zip(wf.steps, ["a", "b"]):
        step.source_event_ids = [eid]
    wf.steps.reverse()
    rechain(wf.steps)
    wf.entry_step = wf.steps[0].id
    _, result = compile_workflow(wf)
    assert not result.valid
    fixed, result = compile_workflow(wf, correct_order=True)
    assert result.valid
    assert fixed.steps[0].type.value == "navigate"
    assert any(d.category == "ordering_correction" for d in result.diagnostics)
    assert wf.steps[0].type.value == "fill"  # no mutation
    wf.steps[0].source_event_ids = []
    _, result = compile_workflow(wf, correct_order=True)
    assert not result.valid


def test_critical_action_requires_specific_outcomes():
    wf = workflow()
    wf.steps[1].objective_critical = True
    wf.steps[1].expected_outcomes = []
    assert not validate_workflow_payload(wf.model_dump(mode="json")).valid


def test_unchanged_content_and_selectorless_visibility_do_not_validate():
    class Body:
        async def inner_text(self, **kwargs):
            return "unchanged"
    page = SimpleNamespace(locator=lambda _: Body())
    for cond in [ValidationCondition(type="results_updated", expected="true"),
                 ValidationCondition(type="element_visible", expected="true")]:
        outcome = asyncio.run(evaluate_condition(page, cond, extracted_outputs={}, baseline_text="unchanged"))
        assert not outcome.passed


@pytest.mark.parametrize("raw,spec,expected", [
    ("$1,099.50", ExtractionField(type="currency", currency="USD"), 1099.5),
    ("false", ExtractionField(type="boolean"), False),
    ("12", ExtractionField(type="integer"), 12),
    ("2026-12-14", ExtractionField(type="date"), "2026-12-14"),
])
def test_typed_extraction_normalizes_only_supported_values(raw, spec, expected):
    assert normalize_field(raw, spec) == expected


@pytest.mark.parametrize("raw,spec", [
    ("€10", ExtractionField(type="currency", currency="USD")),
    ("available", ExtractionField(type="boolean")),
    ("12.5", ExtractionField(type="integer")),
    ("javascript:alert(1)", ExtractionField(type="url")),
    ("", ExtractionField()),
])
def test_invalid_values_fail_safely(raw, spec):
    with pytest.raises(ValueError):
        normalize_field(raw, spec)
