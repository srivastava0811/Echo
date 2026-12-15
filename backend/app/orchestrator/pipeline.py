"""Node graph metadata definitions for Generation and Execution agent pipelines."""

from __future__ import annotations

from typing import TypedDict


class PipelineNodeSpec(TypedDict):
    id: str
    label: str
    responsibility: str
    phase: str


GENERATION_PIPELINE_NODES: list[PipelineNodeSpec] = [
    {
        "id": "recording_input",
        "label": "Recording Input",
        "responsibility": "Load sanitized browser interaction session",
        "phase": "phase2",
    },
    {
        "id": "recording_validation",
        "label": "Recording Validation",
        "responsibility": "Verify session origin, schema, and non-empty actions",
        "phase": "phase2",
    },
    {
        "id": "interpreter_agent",
        "label": "Interpreter Agent",
        "responsibility": "Extract task intent, variables, and expected outcomes",
        "phase": "phase2",
    },
    {
        "id": "interpretation_validation",
        "label": "Interpretation Validation",
        "responsibility": "Verify agent output schema and source event references",
        "phase": "phase2",
    },
    {
        "id": "workflow_builder_agent",
        "label": "Workflow Builder Agent",
        "responsibility": "Synthesize ordered workflow steps and selector alternatives",
        "phase": "phase2",
    },
    {
        "id": "workflow_compiler",
        "label": "Workflow Compilation",
        "responsibility": "Check demonstrated chronology, dependencies, outputs and validation coverage",
        "phase": "phase5",
    },
    {
        "id": "schema_validation",
        "label": "Schema Validation",
        "responsibility": "Validate WorkflowDefinition against authoritative Pydantic rules",
        "phase": "phase2",
    },
    {
        "id": "security_policy",
        "label": "Security Policy Check",
        "responsibility": "Enforce trusted domain, origin, and extraction allowlists",
        "phase": "phase2",
    },
    {
        "id": "persist_draft",
        "label": "Save Workflow Draft",
        "responsibility": "Persist draft workflow for human inspection",
        "phase": "phase2",
    },
    {
        "id": "user_approval",
        "label": "User Review & Approval",
        "responsibility": "Await explicit approval before execution is permitted",
        "phase": "phase2",
    },
]

EXECUTION_PIPELINE_NODES: list[PipelineNodeSpec] = [
    {
        "id": "trigger",
        "label": "Execution Trigger",
        "responsibility": "Authorize manual execution request with confirmation",
        "phase": "phase2",
    },
    {
        "id": "input_validation",
        "label": "Variable Resolution",
        "responsibility": "Validate typed inputs and resolve {{inputs.*}} safely",
        "phase": "phase2",
    },
    {
        "id": "permission_check",
        "label": "Policy Verification",
        "responsibility": "Verify workflow approval hash and execution origin policy",
        "phase": "phase2",
    },
    {
        "id": "playwright_browser",
        "label": "Playwright Chromium",
        "responsibility": "Launch isolated Chromium browser context with origin guard",
        "phase": "phase2",
    },
    {
        "id": "step_runner",
        "label": "Step Execution",
        "responsibility": "Run deterministic browser actions in linear order",
        "phase": "phase2",
    },
    {
        "id": "outcome_validation",
        "label": "Outcome Validation",
        "responsibility": "Check observable DOM, URL, and extraction assertions",
        "phase": "phase2",
    },
    {
        "id": "output_extraction",
        "label": "Structured Outputs",
        "responsibility": "Validate extracted data with source URL and step provenance",
        "phase": "phase2",
    },
    {
        "id": "snapshot_capture",
        "label": "Snapshot Persistence",
        "responsibility": "Save comparable result snapshot linked to previous run",
        "phase": "phase2",
    },
    {
        "id": "summary_report",
        "label": "Deterministic Summary",
        "responsibility": "Compile factual non-AI summary strictly from run records",
        "phase": "phase2",
    },
]
