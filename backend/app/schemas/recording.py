"""Recording session and captured browser event schemas."""

from datetime import datetime
from enum import Enum
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.selector import ElementMetadata, ElementSelector
from app.schemas.action import ExtractionField, ObservedSelector

SCHEMA_VERSION = "1.0.0"

_ELEMENT_BOUND_EVENT_TYPES = frozenset(
    {"click", "input", "select", "checkbox", "radio", "submit"}
)


class RecordingStatus(str, Enum):
    """Lifecycle states shared across extension, backend, and frontend."""

    IDLE = "idle"
    RECORDING = "recording"
    PAUSED = "paused"
    PROCESSING = "processing"
    COMPLETED = "completed"
    ERROR = "error"


class BrowserEventType(str, Enum):
    """Supported browser interaction event types for Phase 1 recording."""

    CLICK = "click"
    INPUT = "input"
    SELECT = "select"
    CHECKBOX = "checkbox"
    RADIO = "radio"
    NAVIGATE = "navigate"
    SUBMIT = "submit"
    SCROLL = "scroll"
    EXTRACT = "extract"


class RecordedExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    collection_selector: str = Field(min_length=1, max_length=300)
    collection_container: str | None = Field(default=None, max_length=300)
    collection_alternatives: list[ObservedSelector] = Field(default_factory=list, max_length=5)
    fields: dict[str, str] = Field(min_length=1, max_length=20)
    field_specs: dict[str, ExtractionField] = Field(default_factory=dict, max_length=20)
    identity_field: str | None = Field(default=None, max_length=64)
    confirmed: bool = False

    @model_validator(mode="after")
    def validate_fields(self):
        if any(len(k) > 64 or not k.strip() or len(v) > 300 or not v.strip() for k, v in self.fields.items()):
            raise ValueError("Extraction field names and selectors must be bounded and nonempty.")
        if not self.confirmed:
            raise ValueError("Extraction specification requires explicit confirmation.")
        return self


class RecordingContext(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    container_tag: str = Field(max_length=40)
    container_selector: str | None = Field(default=None, max_length=300)
    nearby_heading: str | None = Field(default=None, max_length=160)
    child_tags: list[str] = Field(default_factory=list, max_length=20)


class RecordedEventParameters(BaseModel):
    """Structured action parameters captured alongside a browser event."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    value: str | None = Field(default=None, max_length=2000)
    selected_value: str | None = Field(default=None, max_length=500)
    selected_label: str | None = Field(default=None, max_length=500)
    checked: bool | None = None
    url: str | None = Field(default=None, max_length=2048)
    scroll_x: int | None = Field(default=None, ge=0, le=100000)
    scroll_y: int | None = Field(default=None, ge=0, le=100000)
    scroll_direction: Literal["up", "down", "left", "right"] | None = None
    submit_method: str | None = Field(default=None, max_length=32)
    trigger_event_id: str | None = Field(default=None, max_length=120)
    button: Literal["left", "middle", "right"] | None = None
    extraction: RecordedExtraction | None = None


def _validate_http_url(url: str, field_name: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"{field_name} must be a valid http:// or https:// URL.")
    return url


class BrowserEvent(BaseModel):
    """Single sanitized browser interaction event."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: str = Field(min_length=1, max_length=120)
    recording_id: str = Field(min_length=1, max_length=120)
    sequence_number: int = Field(ge=1)
    timestamp: datetime
    type: BrowserEventType
    page_url: str = Field(min_length=1, max_length=2048)
    page_title: str | None = Field(default=None, max_length=300)
    element: ElementMetadata | None = None
    selectors: list[ElementSelector] = Field(default_factory=list, max_length=12)
    parameters: RecordedEventParameters = Field(default_factory=RecordedEventParameters)
    semantic_context: str | None = Field(default=None, max_length=300)
    structural_context: RecordingContext | None = None

    @field_validator("page_url")
    @classmethod
    def validate_page_url(cls, value: str) -> str:
        return _validate_http_url(value, "page_url")

    @model_validator(mode="after")
    def validate_element_presence(self) -> "BrowserEvent":
        if self.type.value in _ELEMENT_BOUND_EVENT_TYPES and self.element is None:
            raise ValueError(
                f"Element metadata is required for '{self.type.value}' events."
            )
        return self


class ProcessingStats(BaseModel):
    """Counts produced by the backend recording processing pipeline."""

    model_config = ConfigDict(extra="forbid")

    received_events: int = Field(ge=0)
    normalized_events: int = Field(ge=0)
    filtered_events: int = Field(ge=0)
    redacted_fields: int = Field(default=0, ge=0)
    dropped_sensitive_events: int = Field(default=0, ge=0)


class RecordingCreateRequest(BaseModel):
    """Payload submitted from the Chrome extension after user review."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    schema_version: Literal["1.0.0"] = SCHEMA_VERSION
    id: str | None = Field(default=None, min_length=1, max_length=120)
    name: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=1000)
    authorized_origin: str = Field(min_length=1, max_length=256)
    start_url: str = Field(min_length=1, max_length=2048)
    started_at: datetime
    completed_at: datetime | None = None
    duration_ms: int = Field(ge=0, le=86_400_000)
    user_confirmed_submission: bool = False
    events: list[BrowserEvent] = Field(min_length=1)

    @field_validator("authorized_origin")
    @classmethod
    def validate_authorized_origin(cls, value: str) -> str:
        return _validate_http_url(value, "authorized_origin")

    @field_validator("start_url")
    @classmethod
    def validate_start_url(cls, value: str) -> str:
        return _validate_http_url(value, "start_url")


class RecordingSession(BaseModel):
    """Authoritative persisted recording session stored by Echo."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    schema_version: Literal["1.0.0"] = SCHEMA_VERSION
    id: str = Field(min_length=1, max_length=120)
    name: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=1000)
    status: RecordingStatus
    authorized_origin: str = Field(min_length=1, max_length=256)
    start_url: str = Field(min_length=1, max_length=2048)
    started_at: datetime
    completed_at: datetime | None = None
    created_at: datetime
    duration_ms: int = Field(ge=0, le=86_400_000)
    event_count: int = Field(ge=0)
    events: list[BrowserEvent]
    processing_stats: ProcessingStats


class RecordingSummary(BaseModel):
    """Lightweight recording summary returned by list endpoints."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    schema_version: Literal["1.0.0"] = SCHEMA_VERSION
    id: str
    name: str
    description: str | None = None
    status: RecordingStatus
    authorized_origin: str
    start_url: str
    created_at: datetime
    duration_ms: int
    event_count: int


class RecordingListResponse(BaseModel):
    """Paginated or full collection response for recordings."""

    model_config = ConfigDict(extra="forbid")

    items: list[RecordingSummary]
    total: int = Field(ge=0)


class RecordingValidationResult(BaseModel):
    """Result returned by POST /api/v1/recordings/validate."""

    model_config = ConfigDict(extra="forbid")

    valid: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    received_event_count: int = Field(ge=0)
    valid_event_count: int = Field(ge=0)
    processing_stats: ProcessingStats | None = None
