"""Unit tests for event normalization, duplicate filtering, and overlay exclusion."""

from datetime import datetime, timedelta, timezone

from app.recording.event_filter import filter_events
from app.recording.event_normalizer import normalize_events
from app.schemas.recording import BrowserEvent, BrowserEventType, RecordedEventParameters
from app.schemas.selector import ElementMetadata, ElementSelector, SelectorType


def _dt(seconds: int) -> datetime:
    return datetime(2026, 12, 10, 10, 0, 0, tzinfo=timezone.utc) + timedelta(
        milliseconds=seconds
    )


def test_event_normalization_orders_selectors_and_lowercases_tags() -> None:
    evt = BrowserEvent(
        id="evt_norm",
        recording_id="temp",
        sequence_number=1,
        timestamp=_dt(0),
        type=BrowserEventType.CLICK,
        page_url="http://localhost:8080/",
        element=ElementMetadata(
            tag_name="BUTTON",
            role="BUTTON",
            accessible_name="Search",
            selectors=[
                ElementSelector(type=SelectorType.CSS, value="#search-btn", confidence=0.8),
                ElementSelector(type=SelectorType.TEST_ID, value="search-submit", confidence=0.98),
                ElementSelector(type=SelectorType.ROLE, value='button[name="Search"]', confidence=0.95),
            ],
        ),
        selectors=[
            ElementSelector(type=SelectorType.CSS, value="#search-btn", confidence=0.8),
        ],
    )

    normalized = normalize_events([evt], recording_id="rec_abc")
    assert normalized[0].recording_id == "rec_abc"
    assert normalized[0].element is not None
    assert normalized[0].element.tag_name == "button"
    assert [s.type for s in normalized[0].selectors] == [
        SelectorType.ROLE,
        SelectorType.TEST_ID,
        SelectorType.CSS,
    ]


def test_duplicate_clicks_input_consolidation_scroll_and_overlay_filtering() -> None:
    search_el = ElementMetadata(
        tag_name="input",
        element_id="product-search",
        input_type="search",
        accessible_name="Search products",
    )
    btn_el = ElementMetadata(
        tag_name="button",
        element_id="search-submit-btn",
        accessible_name="Search",
    )
    overlay_el = ElementMetadata(
        tag_name="button",
        element_id="echo-overlay-pause-btn",
        accessible_name="Pause",
    )

    events = [
        BrowserEvent(
            id="e1",
            recording_id="r1",
            sequence_number=1,
            timestamp=_dt(100),
            type=BrowserEventType.INPUT,
            page_url="http://localhost:8080/",
            element=search_el,
            parameters=RecordedEventParameters(value="Lap"),
        ),
        BrowserEvent(
            id="e2",
            recording_id="r1",
            sequence_number=2,
            timestamp=_dt(300),
            type=BrowserEventType.INPUT,
            page_url="http://localhost:8080/",
            element=search_el,
            parameters=RecordedEventParameters(value="Laptop"),
        ),
        BrowserEvent(
            id="e3",
            recording_id="r1",
            sequence_number=3,
            timestamp=_dt(500),
            type=BrowserEventType.CLICK,
            page_url="http://localhost:8080/",
            element=overlay_el,
            parameters=RecordedEventParameters(button="left"),
        ),
        BrowserEvent(
            id="e4",
            recording_id="r1",
            sequence_number=4,
            timestamp=_dt(700),
            type=BrowserEventType.CLICK,
            page_url="http://localhost:8080/",
            element=btn_el,
            parameters=RecordedEventParameters(button="left"),
        ),
        BrowserEvent(
            id="e5",
            recording_id="r1",
            sequence_number=5,
            timestamp=_dt(850),
            type=BrowserEventType.CLICK,
            page_url="http://localhost:8080/",
            element=btn_el,
            parameters=RecordedEventParameters(button="left"),
        ),
        BrowserEvent(
            id="e6",
            recording_id="r1",
            sequence_number=6,
            timestamp=_dt(1200),
            type=BrowserEventType.SCROLL,
            page_url="http://localhost:8080/",
            parameters=RecordedEventParameters(scroll_y=40, scroll_direction="down"),
        ),
        BrowserEvent(
            id="e7",
            recording_id="r1",
            sequence_number=7,
            timestamp=_dt(1800),
            type=BrowserEventType.SCROLL,
            page_url="http://localhost:8080/",
            parameters=RecordedEventParameters(scroll_y=420, scroll_direction="down"),
        ),
    ]

    filtered = filter_events(events)
    assert len(filtered) == 3
    assert filtered[0].type == BrowserEventType.INPUT
    assert filtered[0].parameters.value == "Laptop"
    assert filtered[1].id == "e4"
    assert filtered[2].id == "e7"
