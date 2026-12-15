"""Deterministic helper utilities for preparing Interpreter Agent payloads."""

from typing import Any

from app.schemas.action import WorkflowActionType
from app.schemas.recording import RecordingSession


def build_interpreter_input_dict(session: RecordingSession) -> dict[str, Any]:
    """Project a RecordingSession into a compact, sanitized payload for the Interpreter."""
    compact_events: list[dict[str, Any]] = []
    for evt in session.events:
        el_summary: dict[str, Any] | None = None
        if evt.element is not None:
            el_summary = {
                "tag_name": evt.element.tag_name,
                "element_id": evt.element.element_id,
                "role": evt.element.role,
                "accessible_name": evt.element.accessible_name,
                "associated_label": evt.element.associated_label,
                "placeholder": evt.element.placeholder,
                "visible_text": evt.element.visible_text,
                "test_id": evt.element.test_id,
                "surrounding_context": evt.element.surrounding_context,
            }
        compact_events.append(
            {
                "id": evt.id,
                "sequence_number": evt.sequence_number,
                "type": evt.type.value,
                "page_url": evt.page_url,
                "page_title": evt.page_title,
                "element": el_summary,
                "selectors": [s.model_dump(mode="json") for s in evt.selectors[:4]],
                "parameters": evt.parameters.model_dump(mode="json", exclude_none=True),
                "semantic_context": evt.semantic_context,
                "structural_context": evt.structural_context.model_dump(mode="json") if evt.structural_context else None,
            }
        )

    return {
        "recording_id": session.id,
        "recording_name": session.name,
        "authorized_origin": session.authorized_origin,
        "start_url": session.start_url,
        "supported_actions": [a.value for a in WorkflowActionType],
        "events": compact_events,
    }
