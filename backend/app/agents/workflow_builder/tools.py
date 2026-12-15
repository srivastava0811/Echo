"""Trusted workflow assembly & post-generation enrichment helpers."""

from __future__ import annotations

from datetime import datetime, timezone
from urllib.parse import urlparse
from uuid import uuid4

from app.agents.workflow_builder.schemas import WorkflowBuilderDraft
from app.agents.workflow_builder.demonstrated import restore_demonstrated_sequence
from app.schemas.action import ActionParameters, ValidationCondition, ValidationConditionType, WorkflowActionType
from app.schemas.variable import WorkflowOutputDefinition
from app.schemas.execution import ExecutionSettings
from app.schemas.permissions import PermissionPolicy
from app.schemas.recording import RecordingSession
from app.schemas.recovery import RecoveryPolicy
from app.schemas.workflow import (
    MonitoringPreferences,
    ReportingPreferences,
    TriggerPreferences,
    WorkflowDefinition,
    WorkflowStatus,
    WorkflowTarget,
    WorkflowMetadata,
    WorkflowStep,
)


_SELECTOR_REQUIRED_CONDITIONS = {
    ValidationConditionType.ELEMENT_VISIBLE,
    ValidationConditionType.ELEMENT_HIDDEN,
    ValidationConditionType.ELEMENT_TEXT_CONTAINS,
    ValidationConditionType.ELEMENT_VALUE_EQUALS,
}


def assemble_trusted_workflow(
    draft: WorkflowBuilderDraft,
    session: RecordingSession,
    *,
    workflow_id: str | None = None,
    allowed_execution_origins: list[str] | None = None,
) -> WorkflowDefinition:
    """Attach trusted backend PermissionPolicy, preserve selectors, and validate WorkflowDefinition."""
    wf_id = workflow_id or f"wf_{uuid4().hex[:12]}"
    event_by_id = {evt.id: evt for evt in session.events}

    # Preserve every demonstrated control action, including repeated interactions.
    steps, assembly_corrections = restore_demonstrated_sequence(draft, session)
    outputs = list(draft.outputs)
    for event in session.events:
        spec = event.parameters.extraction
        if event.type.value != "extract" or spec is None:
            continue
        step = next((s for s in steps if event.id in s.source_event_ids), None)
        if step is None:
            # Explicit collection demonstration is executable evidence, not an AI proposal.
            step = WorkflowStep(id=f"extract_{len(steps) + 1}", type="extract", name="Collect demonstrated records",
                intent="Collect the visible fields explicitly selected during recording.", source_event_ids=[event.id])
            sequence = {e.id: e.sequence_number for e in session.events}
            insert_at = next((i for i, s in enumerate(steps) if s.source_event_ids and
                min(sequence.get(e, 10**9) for e in s.source_event_ids) > event.sequence_number), len(steps))
            steps.insert(insert_at, step)
        step.type = WorkflowActionType.EXTRACT
        step.target = None
        key = step.parameters.output_key or f"records_{event.sequence_number}"
        step.parameters = ActionParameters(output_key=key, collection_selector=spec.collection_selector,
            collection_container=spec.collection_container, fields=spec.fields, field_specs=spec.field_specs,
            collection_alternatives=spec.collection_alternatives,
            collection_evidence="observed",
            identity_field=spec.identity_field)
        step.expected_outcomes = [ValidationCondition(type="output_present", expected=key)]
        step.objective_critical = True
        # The user explicitly demonstrated and confirmed this read-only action.
        # Proposed extraction additions retain their separate review requirement.
        step.requires_approval = False
        if not any(o.id == key for o in outputs):
            outputs.append(WorkflowOutputDefinition(id=key, name="Demonstrated records", type="array", source_step_id=step.id, fields=spec.fields))
    for idx, step in enumerate(steps):
        next_id = steps[idx + 1].id if idx + 1 < len(steps) else None
        step.next_step = next_id
        if step.type.value == "extract" and not any(event_by_id.get(eid) and event_by_id[eid].parameters.extraction for eid in step.source_event_ids):
            step.parameters.collection_evidence = "proposed"
            for spec in step.parameters.field_specs.values():
                spec.evidence = "proposed"

        # Never replace a missing target with a generic content-change assertion.
        if not step.expected_outcomes and step.type.value == "navigate":
            step.expected_outcomes = [ValidationCondition(type="url_equals", expected=step.parameters.url)]
        if not step.expected_outcomes and step.type.value == "fill" and step.target:
            step.expected_outcomes = [ValidationCondition(type="element_value_equals",
                expected=step.parameters.value, target_selector=step.target.selectors[0])]
        if step.type.value == "fill" and step.target:
            for condition in step.expected_outcomes:
                if condition.type == ValidationConditionType.ELEMENT_VALUE_EQUALS:
                    # The executed fill value and recorded input target uniquely define this check.
                    condition.target_selector = condition.target_selector or step.target.selectors[0]
                    condition.expected = step.parameters.value

        if step.source_event_ids:
            src_evt = event_by_id.get(step.source_event_ids[0])
            if src_evt and src_evt.element and step.target is not None:
                if not step.target.selectors and src_evt.selectors:
                    step.target = WorkflowTarget(
                        role=step.target.role or src_evt.element.role,
                        accessible_name=step.target.accessible_name
                        or src_evt.element.accessible_name,
                        tag_name=step.target.tag_name or src_evt.element.tag_name,
                        associated_label=step.target.associated_label
                        or src_evt.element.associated_label,
                        placeholder=step.target.placeholder or src_evt.element.placeholder,
                        test_id=step.target.test_id or src_evt.element.test_id,
                        selectors=src_evt.selectors,
                        semantic_context=step.target.semantic_context
                        or src_evt.element.surrounding_context,
                    )

    # Derive trusted origin/domain allowlist strictly from backend config + recording origin
    trusted_origins = [session.authorized_origin]
    if allowed_execution_origins and session.authorized_origin in allowed_execution_origins:
        trusted_origins = [session.authorized_origin]

    allowed_domains: list[str] = []
    for origin in trusted_origins:
        parsed = urlparse(origin)
        if parsed.hostname and parsed.hostname.lower() not in allowed_domains:
            allowed_domains.append(parsed.hostname.lower())

    extraction_selectors: list[str] = []
    for step in steps:
        if step.type.value == "extract" and step.parameters.collection_selector:
            extraction_selectors.append(step.parameters.collection_selector)

    permissions = PermissionPolicy(
        allowed_domains=allowed_domains or ["localhost"],
        allowed_origins=trusted_origins,
        allow_external_navigation=False,
        require_consequential_action_approval=True,
        allow_data_extraction=True,
        approved_extraction_selectors=extraction_selectors,
    )

    now = datetime.now(timezone.utc)
    return WorkflowDefinition(
        schema_version="1.0.0",
        id=wf_id,
        version=1,
        name=draft.name,
        description=draft.description,
        status=WorkflowStatus.DRAFT,
        created_at=now,
        updated_at=now,
        source_recording_id=session.id,
        metadata=WorkflowMetadata(recording_event_order=[e.id for e in session.events], assembly_corrections=assembly_corrections),
        entry_step=steps[0].id,
        inputs=draft.inputs,
        outputs=outputs,
        permissions=permissions,
        settings=ExecutionSettings(self_healing=True),
        recovery_policy=RecoveryPolicy(enabled=True),
        trigger_preferences=TriggerPreferences(mode="manual", scheduling_enabled=False),
        reporting=ReportingPreferences(enabled=True, trigger="always", format="brief"),
        monitoring=MonitoringPreferences(enabled=True),
        steps=steps,
    )
