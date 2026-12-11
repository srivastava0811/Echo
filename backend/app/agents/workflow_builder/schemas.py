"""Workflow Builder Agent structured input and output schemas."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.agents.interpreter.schemas import InterpretationResult
from app.schemas.variable import WorkflowInputVariable, WorkflowOutputDefinition
from app.schemas.workflow import WorkflowStep


class WorkflowBuilderInput(BaseModel):
    """Sanitized input context supplied to the Workflow Builder Agent."""

    model_config = ConfigDict(extra="forbid")

    recording_id: str
    authorized_origin: str
    start_url: str
    interpretation: InterpretationResult
    events: list[dict[str, Any]]
    supported_actions: list[str]


class WorkflowBuilderDraft(BaseModel):
    """Structured workflow draft produced by the Workflow Builder Agent.

    NOTE: PermissionPolicy is intentionally excluded from model output so
    trusted backend security policy cannot be overridden by an AI agent.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=1000)
    inputs: list[WorkflowInputVariable] = Field(default_factory=list, max_length=100)
    outputs: list[WorkflowOutputDefinition] = Field(default_factory=list, max_length=100)
    steps: list[WorkflowStep] = Field(min_length=1, max_length=250)
    warnings: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
