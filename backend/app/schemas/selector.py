"""Element selector and metadata schemas."""

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SelectorType(str, Enum):
    """Supported locator strategies ordered from semantic to structural."""

    ROLE = "role"
    LABEL = "label"
    TEST_ID = "test_id"
    PLACEHOLDER = "placeholder"
    TEXT = "text"
    CSS = "css"


class ElementSelector(BaseModel):
    """A single candidate locator for targeting a DOM element."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    type: SelectorType
    value: str = Field(min_length=1, max_length=500)
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)


class ParentElementSummary(BaseModel):
    """Lightweight summary of the immediate meaningful parent element."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    tag_name: str = Field(min_length=1, max_length=64)
    id: str | None = Field(default=None, max_length=160)
    role: str | None = Field(default=None, max_length=64)
    accessible_name: str | None = Field(default=None, max_length=200)

    @field_validator("tag_name")
    @classmethod
    def normalize_tag_name(cls, value: str) -> str:
        return value.lower()


class ElementMetadata(BaseModel):
    """Sanitized DOM element metadata captured during user demonstration."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    tag_name: str = Field(min_length=1, max_length=64)
    element_id: str | None = Field(default=None, max_length=160)
    role: str | None = Field(default=None, max_length=64)
    accessible_name: str | None = Field(default=None, max_length=240)
    associated_label: str | None = Field(default=None, max_length=240)
    placeholder: str | None = Field(default=None, max_length=240)
    input_type: str | None = Field(default=None, max_length=64)
    name_attr: str | None = Field(default=None, max_length=160)
    visible_text: str | None = Field(default=None, max_length=300)
    test_id: str | None = Field(default=None, max_length=160)
    surrounding_context: str | None = Field(default=None, max_length=300)
    parent: ParentElementSummary | None = None
    selectors: list[ElementSelector] = Field(default_factory=list, max_length=12)

    @field_validator("tag_name", "role", "input_type")
    @classmethod
    def normalize_lowercase_tokens(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.lower()
