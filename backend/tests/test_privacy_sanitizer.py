"""Tests for second-layer backend privacy sanitization and redaction."""

from datetime import datetime, timezone

from app.recording.sanitizer import sanitize_events
from app.schemas.recording import BrowserEvent, BrowserEventType, RecordedEventParameters
from app.schemas.selector import ElementMetadata


def _ts() -> datetime:
    return datetime(2026, 12, 10, 10, 0, 0, tzinfo=timezone.utc)


def test_drops_password_hidden_sensitive_and_unrecognized_inputs() -> None:
    events = [
        BrowserEvent(
            id="pwd",
            recording_id="r1",
            sequence_number=1,
            timestamp=_ts(),
            type=BrowserEventType.INPUT,
            page_url="http://localhost:8080/",
            element=ElementMetadata(
                tag_name="input",
                element_id="user-password",
                input_type="password",
                accessible_name="Password",
            ),
            parameters=RecordedEventParameters(value="SuperSecret123"),
        ),
        BrowserEvent(
            id="card",
            recording_id="r1",
            sequence_number=2,
            timestamp=_ts(),
            type=BrowserEventType.INPUT,
            page_url="http://localhost:8080/",
            element=ElementMetadata(
                tag_name="input",
                element_id="cc-num",
                input_type="text",
                accessible_name="Credit Card Number",
            ),
            parameters=RecordedEventParameters(value="4111111111111111"),
        ),
        BrowserEvent(
            id="unrecognized",
            recording_id="r1",
            sequence_number=3,
            timestamp=_ts(),
            type=BrowserEventType.INPUT,
            page_url="http://localhost:8080/",
            element=ElementMetadata(
                tag_name="input",
                input_type="text",
            ),
            parameters=RecordedEventParameters(value="ambiguous"),
        ),
        BrowserEvent(
            id="safe_search",
            recording_id="r1",
            sequence_number=4,
            timestamp=_ts(),
            type=BrowserEventType.INPUT,
            page_url="http://localhost:8080/?token=abc123&q=laptop",
            element=ElementMetadata(
                tag_name="input",
                element_id="product-search",
                input_type="search",
                accessible_name="Search products",
            ),
            parameters=RecordedEventParameters(
                value="Laptop Bearer eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.sig"
            ),
        ),
    ]

    result = sanitize_events(events)
    assert result.dropped_sensitive_events == 3
    assert len(result.events) == 1
    kept = result.events[0]
    assert kept.id == "safe_search"
    assert "token=%5BREDACTED%5D" in kept.page_url or "token=[REDACTED]" in kept.page_url
    assert "abc123" not in kept.page_url
    assert "eyJhbGciOiJIUzI1NiJ9" not in (kept.parameters.value or "")
    assert result.redacted_fields >= 2
