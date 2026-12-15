"""Filter duplicate events, Echo overlay interactions, and noise."""

from app.schemas.recording import BrowserEvent, BrowserEventType
from urllib.parse import urlparse

_MIN_SCROLL_DELTA_PX = 150
_DUPLICATE_WINDOW_MS = 400
_NAV_DUPLICATE_WINDOW_MS = 500


def _is_echo_overlay_event(event: BrowserEvent) -> bool:
    if event.element is not None:
        if event.element.element_id and event.element.element_id.startswith("echo-overlay"):
            return True
        if event.element.test_id and event.element.test_id.startswith("echo-overlay"):
            return True
    for sel in event.selectors:
        lowered = sel.value.lower()
        if "echo-overlay" in lowered or "data-echo-extension" in lowered:
            return True
    return False


def _target_fingerprint(event: BrowserEvent) -> str:
    if event.element is None:
        return f"page:{event.page_url}"
    parts = [
        event.element.tag_name,
        event.element.element_id or "",
        event.element.test_id or "",
        event.element.name_attr or "",
        event.element.accessible_name or "",
        event.selectors[0].value if event.selectors else "",
    ]
    return "|".join(parts)


def _time_diff_ms(earlier: BrowserEvent, later: BrowserEvent) -> float:
    return (later.timestamp - earlier.timestamp).total_seconds() * 1000.0


def filter_events(events: list[BrowserEvent]) -> list[BrowserEvent]:
    """Remove noise, overlay interactions, and redundant consecutive events."""
    filtered: list[BrowserEvent] = []
    last_scroll_y_by_url: dict[str, int] = {}

    for event in events:
        path = urlparse(event.page_url).path
        if path == "/control.html" or path.startswith("/api/lab/"):
            continue
        if _is_echo_overlay_event(event):
            continue

        if event.type == BrowserEventType.SCROLL:
            current_y = event.parameters.scroll_y or 0
            prev_y = last_scroll_y_by_url.get(event.page_url, 0)
            if filtered and filtered[-1].type == BrowserEventType.SCROLL and filtered[-1].page_url == event.page_url:
                # Consolidate consecutive scrolls on the same page into the latest scroll position.
                prev_anchor = last_scroll_y_by_url.get(f"anchor:{event.page_url}", 0)
                if abs(current_y - prev_anchor) >= _MIN_SCROLL_DELTA_PX:
                    filtered[-1] = event
                    last_scroll_y_by_url[event.page_url] = current_y
                continue

            if abs(current_y - prev_y) < _MIN_SCROLL_DELTA_PX:
                continue

            last_scroll_y_by_url[f"anchor:{event.page_url}"] = prev_y
            last_scroll_y_by_url[event.page_url] = current_y
            filtered.append(event)
            continue

        if not filtered:
            filtered.append(event)
            continue

        prev = filtered[-1]

        # Consolidate consecutive input events on the exact same target element.
        if (
            event.type == BrowserEventType.INPUT
            and prev.type == BrowserEventType.INPUT
            and _target_fingerprint(event) == _target_fingerprint(prev)
            and event.page_url == prev.page_url
        ):
            filtered[-1] = event
            continue

        # Deduplicate identical back-to-back navigation events within window.
        if (
            event.type == BrowserEventType.NAVIGATE
            and prev.type == BrowserEventType.NAVIGATE
            and event.page_url == prev.page_url
            and 0 <= _time_diff_ms(prev, event) <= _NAV_DUPLICATE_WINDOW_MS
        ):
            continue

        # Remove duplicate consecutive identical interactions within debounce window.
        if (
            event.type == prev.type
            and _target_fingerprint(event) == _target_fingerprint(prev)
            and event.parameters == prev.parameters
            and 0 <= _time_diff_ms(prev, event) <= _DUPLICATE_WINDOW_MS
        ):
            continue

        filtered.append(event)

    return filtered
