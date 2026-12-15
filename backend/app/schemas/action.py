"""Workflow action types, parameters, and validation conditions."""

from enum import Enum
import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.selector import ElementSelector

_DANGEROUS_SCHEMES = ("javascript:", "data:text/html", "vbscript:", "file:")
_SCRIPT_TAG_RE = re.compile(r"<\s*script\b", re.IGNORECASE)
ObservedSelector = Annotated[str, Field(min_length=1, max_length=300)]


class WorkflowActionType(str, Enum):
    """Supported deterministic browser actions in Echo workflows."""

    NAVIGATE = "navigate"
    CLICK = "click"
    FILL = "fill"
    SELECT = "select"
    CHECK = "check"
    UNCHECK = "uncheck"
    RADIO = "radio"
    SUBMIT = "submit"
    SCROLL = "scroll"
    WAIT = "wait"
    EXTRACT = "extract"
    SET_VARIABLE = "set_variable"
    VALIDATE = "validate"


class ValidationConditionType(str, Enum):
    """Post-step validation assertion types."""

    URL_CONTAINS = "url_contains"
    URL_EQUALS = "url_equals"
    ELEMENT_VISIBLE = "element_visible"
    ELEMENT_HIDDEN = "element_hidden"
    ELEMENT_TEXT_CONTAINS = "element_text_contains"
    ELEMENT_VALUE_EQUALS = "element_value_equals"
    RESULTS_UPDATED = "results_updated"
    RESULT_COUNT_AT_LEAST = "result_count_at_least"
    OUTPUT_PRESENT = "output_present"


class ValidationCondition(BaseModel):
    """Expected condition checked after executing a workflow step."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    type: ValidationConditionType
    expected: str = Field(min_length=1, max_length=500)
    target_selector: ElementSelector | None = None
    timeout_ms: int = Field(default=5000, ge=100, le=60000)


class ExtractionField(BaseModel):
    """Optional typed contract; selectors in fields remain backward compatible."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    type: Literal["text", "integer", "number", "currency", "boolean", "url", "date"] = "text"
    required: bool = True
    selector_alternatives: list[ObservedSelector] = Field(default_factory=list, max_length=5)
    evidence: Literal["observed", "proposed"] = "proposed"
    label: str | None = Field(default=None, max_length=120)
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    unit: str | None = Field(default=None, max_length=30)


class ActionParameters(BaseModel):
    """Strictly typed parameters for workflow step actions."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    url: str | None = Field(default=None, max_length=2048)
    value: str | None = Field(default=None, max_length=2000)
    option_value: str | None = Field(default=None, max_length=500)
    option_label: str | None = Field(default=None, max_length=500)
    checked: bool | None = None
    scroll_x: int | None = Field(default=None, ge=-50000, le=50000)
    scroll_y: int | None = Field(default=None, ge=-50000, le=50000)
    direction: Literal["up", "down", "left", "right"] | None = None
    wait_ms: int | None = Field(default=None, ge=0, le=60000)
    attribute: str | None = Field(default=None, max_length=120)
    output_key: str | None = Field(default=None, max_length=64)
    button: Literal["left", "middle", "right"] | None = None

    # Phase 2 extraction, set_variable, and validate parameters
    collection_selector: str | None = Field(default=None, max_length=300)
    fields: dict[str, str] | None = Field(default=None, max_length=20)
    field_specs: dict[str, ExtractionField] = Field(default_factory=dict, max_length=20)
    collection_container: str | None = Field(default=None, max_length=300)
    collection_alternatives: list[ObservedSelector] = Field(default_factory=list, max_length=5)
    collection_evidence: Literal["observed", "proposed"] = "proposed"
    allow_empty: bool = False
    empty_state_selector: str | None = Field(default=None, max_length=300)
    identity_field: str | None = Field(default=None, max_length=64)
    max_items: int | None = Field(default=None, ge=1, le=200)
    variable_name: str | None = Field(default=None, max_length=64)
    condition: ValidationConditionType | None = None
    expected: str | None = Field(default=None, max_length=500)
    min_count: int | None = Field(default=None, ge=0, le=1000)

    @model_validator(mode="after")
    def reject_unsafe_values(self) -> "ActionParameters":
        if self.url is not None:
            lowered = self.url.strip().lower()
            if any(lowered.startswith(scheme) for scheme in _DANGEROUS_SCHEMES):
                raise ValueError("URL uses a disallowed or unsafe scheme.")
        for field_name in (
            "value",
            "option_value",
            "option_label",
            "attribute",
            "collection_selector",
            "expected",
        ):
            field_val = getattr(self, field_name)
            if isinstance(field_val, str) and _SCRIPT_TAG_RE.search(field_val):
                raise ValueError(f"Executable script tags are not permitted in {field_name}.")
        if self.fields is not None:
            for k, v in self.fields.items():
                if not k.strip() or not v.strip():
                    raise ValueError("Extraction fields keys and selectors must be non-empty.")
                if _SCRIPT_TAG_RE.search(v):
                    raise ValueError("Executable script tags are not permitted in extraction fields.")
        return self
