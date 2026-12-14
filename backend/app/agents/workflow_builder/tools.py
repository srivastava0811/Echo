"""Trusted workflow assembly & post-generation enrichment helpers."""

from __future__ import annotations

from datetime import datetime, timezone
from urllib.parse import urlparse
from uuid import uuid4

from app.agents.workflow_builder.schemas import WorkflowBuilderDraft
from app.schemas.action import ValidationCondition, ValidationConditionType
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

    # Ensure linear next_step pointers, enrich missing selectors, and downgrade selector-less element checks
    steps = list(draft.steps)
    for idx, step in enumerate(steps):
        next_id = steps[idx + 1].id if idx + 1 < len(steps) else None
        step.next_step = next_id

        if step.expected_outcomes:
            step.expected_outcomes = [
                ValidationCondition(
                    type=ValidationConditionType.RESULTS_UPDATED,
                    expected=cond.expected,
                    target_selector=None,
                    timeout_ms=cond.timeout_ms,
                )
                if (
                    cond.target_selector is None
                    and cond.type in _SELECTOR_REQUIRED_CONDITIONS
                )
                else cond
                for cond in step.expected_outcomes
            ]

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
        entry_step=steps[0].id,
        inputs=draft.inputs,
        outputs=draft.outputs,
        permissions=permissions,
        settings=ExecutionSettings(self_healing=True),
        recovery_policy=RecoveryPolicy(enabled=True),
        trigger_preferences=TriggerPreferences(mode="manual", scheduling_enabled=False),
        reporting=ReportingPreferences(enabled=True, trigger="always", format="brief"),
        monitoring=MonitoringPreferences(enabled=True),
        steps=steps,
    )
