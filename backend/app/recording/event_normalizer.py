"""Normalize extension-generated browser events into consistent backend objects."""

from datetime import timezone

from app.schemas.recording import BrowserEvent
from app.schemas.selector import ElementSelector, SelectorType

_SELECTOR_PRIORITY: dict[SelectorType, int] = {
    SelectorType.ROLE: 0,
    SelectorType.LABEL: 1,
    SelectorType.TEST_ID: 2,
    SelectorType.PLACEHOLDER: 3,
    SelectorType.TEXT: 4,
    SelectorType.CSS: 5,
}


def normalize_selectors(selectors: list[ElementSelector]) -> list[ElementSelector]:
    """Deduplicate and sort selectors by semantic stability priority."""
    deduped: dict[tuple[SelectorType, str], ElementSelector] = {}
    for selector in selectors:
        cleaned_val = selector.value.strip()
        if not cleaned_val:
            continue
        key = (selector.type, cleaned_val)
        existing = deduped.get(key)
        if existing is None or selector.confidence > existing.confidence:
            deduped[key] = selector.model_copy(update={"value": cleaned_val})

    ordered = sorted(
        deduped.values(),
        key=lambda sel: (_SELECTOR_PRIORITY.get(sel.type, 99), -sel.confidence),
    )
    return ordered[:12]


def normalize_events(events: list[BrowserEvent], recording_id: str) -> list[BrowserEvent]:
    """Ensure consistent UTC timestamps, selector ordering, and recording IDs."""
    normalized: list[BrowserEvent] = []
    for event in events:
        ts = event.timestamp
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        else:
            ts = ts.astimezone(timezone.utc)

        merged_selectors = list(event.selectors)
        if event.element and event.element.selectors:
            merged_selectors.extend(event.element.selectors)
        ordered_selectors = normalize_selectors(merged_selectors)

        updated_element = event.element
        if updated_element is not None:
            updated_element = updated_element.model_copy(
                update={
                    "tag_name": updated_element.tag_name.lower(),
                    "role": updated_element.role.lower()
                    if updated_element.role
                    else None,
                    "selectors": ordered_selectors,
                }
            )

        normalized.append(
            event.model_copy(
                update={
                    "recording_id": recording_id,
                    "timestamp": ts,
                    "selectors": ordered_selectors,
                    "element": updated_element,
                }
            )
        )
    return normalized
