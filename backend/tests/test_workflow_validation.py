"""Tests for authoritative WorkflowDefinition validation and cross-field rules."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

EXAMPLES_DIR = Path(__file__).resolve().parent.parent.parent / "shared" / "examples"


def _load_sample_workflow() -> dict:
    path = EXAMPLES_DIR / "product_catalog_search.workflow.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_valid_representative_workflow_passes(client: TestClient) -> None:
    payload = _load_sample_workflow()
    resp = client.post("/api/v1/workflows/validate", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["valid"] is True
    assert body["workflow_id"] == "wf_product_search"
    assert body["step_count"] == 2
    assert body["input_count"] == 1


def test_rejects_invalid_next_step_reference(client: TestClient) -> None:
    payload = _load_sample_workflow()
    payload["steps"][0]["next_step"] = "step_999"

    resp = client.post("/api/v1/workflows/validate", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["valid"] is False
    assert any("step_999" in err for err in body["errors"])


def test_rejects_undeclared_input_variable_reference(client: TestClient) -> None:
    payload = _load_sample_workflow()
    payload["steps"][1]["parameters"]["value"] = "{{inputs.missing_var}}"

    resp = client.post("/api/v1/workflows/validate", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["valid"] is False
    assert any("missing_var" in err for err in body["errors"])


def test_rejects_cycles_in_linear_workflow(client: TestClient) -> None:
    payload = _load_sample_workflow()
    payload["steps"][1]["next_step"] = "step_001"

    resp = client.post("/api/v1/workflows/validate", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["valid"] is False
    assert any("Cycle detected" in err for err in body["errors"])


def test_rejects_arbitrary_template_or_script_expressions(client: TestClient) -> None:
    payload = _load_sample_workflow()
    payload["steps"][1]["parameters"]["value"] = "{{process.exit(1)}}"

    resp = client.post("/api/v1/workflows/validate", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["valid"] is False
    assert any("unsupported template expression" in err for err in body["errors"])


def test_rejects_external_domain_navigation(client: TestClient) -> None:
    payload = _load_sample_workflow()
    payload["steps"][0]["parameters"]["url"] = "https://untrusted.example.com"

    resp = client.post("/api/v1/workflows/validate", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["valid"] is False
    assert any("allowed_domains" in err for err in body["errors"])


def test_assemble_trusted_workflow_preserves_unverifiable_outcome_for_correction() -> None:
    from app.agents.workflow_builder.schemas import WorkflowBuilderDraft
    from app.agents.workflow_builder.tools import assemble_trusted_workflow
    from app.recording.event_processor import process_recording_request
    from app.schemas.action import (
        ActionParameters,
        ValidationCondition,
        ValidationConditionType,
        WorkflowActionType,
    )
    from app.schemas.recording import RecordingCreateRequest
    from app.schemas.selector import ElementSelector, SelectorType
    from app.schemas.workflow import WorkflowStep, WorkflowTarget
    from tests.conftest import make_valid_recording_payload

    req = RecordingCreateRequest.model_validate(make_valid_recording_payload("rec_norm_01"))
    session = process_recording_request(
        payload=req,
        allowed_demo_origins=["http://localhost:8080"],
        max_events=50,
    )

    draft = WorkflowBuilderDraft(
        name="Normalize Outcomes",
        description="Keep an unsupported element outcome blocked for correction.",
        steps=[
            WorkflowStep(
                id="step_001",
                type=WorkflowActionType.CLICK,
                name="Click View Details",
                intent="Open details modal",
                target=WorkflowTarget(
                    role="button",
                    accessible_name="View Details",
                    selectors=[
                        ElementSelector(type=SelectorType.TEXT, value="View Details")
                    ],
                ),
                parameters=ActionParameters(button="left"),
                expected_outcomes=[
                    ValidationCondition(
                        type=ValidationConditionType.ELEMENT_VISIBLE,
                        expected="Product detail modal is open",
                        target_selector=None,
                        timeout_ms=5000,
                    )
                ],
                source_event_ids=[],
            )
        ],
    )

    wf = assemble_trusted_workflow(
        draft,
        session,
        allowed_execution_origins=["http://localhost:8080"],
    )
    proposed = next(step for step in wf.steps if step.id == "step_001")
    assert proposed.expected_outcomes[0].type == ValidationConditionType.ELEMENT_VISIBLE
    from app.services.workflow_compiler import compile_workflow
    _, validation = compile_workflow(wf)
    assert not validation.valid
    assert any(d.category == "missing_expected_outcome" for d in validation.diagnostics)
    assert proposed.expected_outcomes[0].expected == "Product detail modal is open"
    assert proposed.expected_outcomes[0].target_selector is None
