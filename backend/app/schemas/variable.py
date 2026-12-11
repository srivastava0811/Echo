"""Workflow input variable and output definition schemas."""

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator

IDENTIFIER_PATTERN = r"^[a-zA-Z_][a-zA-Z0-9_]{0,63}$"


class VariableType(str, Enum):
    """Supported scalar variable types for workflow parameterization."""

    STRING = "string"
    INTEGER = "integer"
    NUMBER = "number"
    BOOLEAN = "boolean"
    ENUM = "enum"


class OutputDataType(str, Enum):
    """Supported structured output types."""

    STRING = "string"
    INTEGER = "integer"
    NUMBER = "number"
    BOOLEAN = "boolean"
    OBJECT = "object"
    ARRAY = "array"


class WorkflowInputVariable(BaseModel):
    """Declared dynamic input parameter for a workflow."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: str = Field(pattern=IDENTIFIER_PATTERN)
    name: str = Field(min_length=1, max_length=120)
    type: VariableType
    description: str | None = Field(default=None, max_length=500)
    required: bool = True
    default: str | int | float | bool | None = None
    original_value: str | int | float | bool | None = None
    enum_values: list[str] | None = Field(default=None, max_length=100)
    source_event_ids: list[str] = Field(default_factory=list, max_length=25)
    detection_reason: str | None = Field(default=None, max_length=500)
    min_length: int | None = Field(default=None, ge=0, le=2000)
    max_length: int | None = Field(default=None, ge=1, le=2000)
    min_value: float | None = None
    max_value: float | None = None
    pattern: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def validate_default_and_enum(self) -> "WorkflowInputVariable":
        if self.type == VariableType.ENUM:
            if not self.enum_values:
                raise ValueError("enum_values must be non-empty when variable type is 'enum'.")
            if self.default is not None and (
                not isinstance(self.default, str) or self.default not in self.enum_values
            ):
                raise ValueError("default must be one of enum_values for 'enum' variables.")
        if self.default is not None:
            if self.type == VariableType.STRING and not isinstance(self.default, str):
                raise ValueError("default must be a string when variable type is 'string'.")
            if self.type == VariableType.BOOLEAN and not isinstance(self.default, bool):
                raise ValueError("default must be a boolean when variable type is 'boolean'.")
            if self.type == VariableType.INTEGER and (
                isinstance(self.default, bool) or not isinstance(self.default, int)
            ):
                raise ValueError("default must be an integer when variable type is 'integer'.")
            if self.type == VariableType.NUMBER and (
                isinstance(self.default, bool) or not isinstance(self.default, (int, float))
            ):
                raise ValueError("default must be a number when variable type is 'number'.")
        if (
            self.min_length is not None
            and self.max_length is not None
            and self.min_length > self.max_length
        ):
            raise ValueError("min_length cannot exceed max_length.")
        if (
            self.min_value is not None
            and self.max_value is not None
            and self.min_value > self.max_value
        ):
            raise ValueError("min_value cannot exceed max_value.")
        return self


class WorkflowOutputDefinition(BaseModel):
    """Declared structured output produced by a workflow execution."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: str = Field(pattern=IDENTIFIER_PATTERN)
    name: str = Field(min_length=1, max_length=120)
    type: OutputDataType = OutputDataType.STRING
    description: str | None = Field(default=None, max_length=500)
    source_step_id: str | None = Field(default=None, max_length=64)
    fields: dict[str, str] | None = Field(default=None, max_length=25)
    approved: bool = True
