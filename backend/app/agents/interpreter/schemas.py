"""Interpreter Agent structured input and output schemas."""

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.action import ValidationConditionType, WorkflowActionType
from app.schemas.variable import IDENTIFIER_PATTERN, OutputDataType, VariableType


class ActionOrigin(str, Enum):
    """Distinguishes observed user actions from agent inferences/proposals."""

    DEMONSTRATED = "demonstrated"
    INFERRED = "inferred"
    PROPOSED = "proposed"


class InterpretedAction(BaseModel):
    """Single browser action interpreted from recorded events."""

    model_config = ConfigDict(extra="forbid")

    action_index: int = Field(ge=1)
    action_type: WorkflowActionType
    intent: str = Field(min_length=1, max_length=400)
    origin: ActionOrigin = ActionOrigin.DEMONSTRATED
    source_event_ids: list[str] = Field(default_factory=list, max_length=20)
    target_description: str = Field(min_length=1, max_length=240)
    value_or_parameter: str | None = Field(default=None, max_length=1000)
    variable_id: str | None = Field(default=None, max_length=64)
    redundant: bool = False


class CandidateVariable(BaseModel):
    """Reusable input variable detected by the Interpreter Agent."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=IDENTIFIER_PATTERN)
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=400)
    type: VariableType = VariableType.STRING
    original_value: str | int | float | bool | None = None
    default_value: str | int | float | bool | None = None
    required: bool = True
    source_event_ids: list[str] = Field(default_factory=list, max_length=20)
    detection_reason: str = Field(min_length=1, max_length=400)


class ExpectedOutcomeSpec(BaseModel):
    """Observable outcome expected after task actions complete."""

    model_config = ConfigDict(extra="forbid")

    condition_type: ValidationConditionType = ValidationConditionType.RESULTS_UPDATED
    expected: str = Field(min_length=1, max_length=400)
    description: str = Field(min_length=1, max_length=400)
    source_event_ids: list[str] = Field(default_factory=list, max_length=20)


class CandidateOutput(BaseModel):
    """Proposed structured output extracted from the target website."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=IDENTIFIER_PATTERN)
    name: str = Field(min_length=1, max_length=120)
    type: OutputDataType = OutputDataType.ARRAY
    description: str = Field(min_length=1, max_length=400)
    collection_selector: str | None = Field(default=None, max_length=300)
    fields: dict[str, str] | None = Field(default=None, max_length=20)
    proposed_by_agent: bool = True


class InterpreterInput(BaseModel):
    """Sanitized input context supplied to the Interpreter Agent."""

    model_config = ConfigDict(extra="forbid")

    recording_id: str
    recording_name: str
    authorized_origin: str
    start_url: str
    supported_actions: list[str]
    events: list[dict[str, Any]]


class InterpretationResult(BaseModel):
    """Validated structured output produced by the Interpreter Agent."""

    model_config = ConfigDict(extra="forbid")

    task_objective: str = Field(min_length=1, max_length=500)
    suggested_workflow_name: str = Field(min_length=1, max_length=160)
    description: str = Field(min_length=1, max_length=1000)
    actions: list[InterpretedAction] = Field(min_length=1)
    candidate_variables: list[CandidateVariable] = Field(default_factory=list)
    expected_outcomes: list[ExpectedOutcomeSpec] = Field(default_factory=list)
    candidate_outputs: list[CandidateOutput] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    ambiguities: list[str] = Field(default_factory=list)
    unsupported_interactions: list[str] = Field(default_factory=list)
    proposed_additional_actions: list[str] = Field(default_factory=list)
