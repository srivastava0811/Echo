"""Authoritative Pydantic schemas for Echo."""

from app.schemas.action import (
    ActionParameters,
    ValidationCondition,
    ValidationConditionType,
    WorkflowActionType,
)
from app.schemas.execution import (
    BrowserEngine,
    ExecutionMode,
    ExecutionResult,
    ExecutionSettings,
    ExecutionStatus,
    StepExecutionResult,
)
from app.schemas.permissions import PermissionPolicy
from app.schemas.recording import (
    SCHEMA_VERSION,
    BrowserEvent,
    BrowserEventType,
    ProcessingStats,
    RecordedEventParameters,
    RecordingCreateRequest,
    RecordingListResponse,
    RecordingSession,
    RecordingStatus,
    RecordingSummary,
    RecordingValidationResult,
)
from app.schemas.recovery import RecoveryFallbackAction, RecoveryPolicy
from app.schemas.selector import (
    ElementMetadata,
    ElementSelector,
    ParentElementSummary,
    SelectorType,
)
from app.schemas.variable import (
    VariableType,
    WorkflowInputVariable,
    WorkflowOutputDefinition,
)
from app.schemas.workflow import (
    WorkflowDefinition,
    WorkflowMetadata,
    WorkflowStatus,
    WorkflowStep,
    WorkflowTarget,
    WorkflowValidationResult,
)

__all__ = [
    "ActionParameters",
    "BrowserEngine",
    "BrowserEvent",
    "BrowserEventType",
    "ElementMetadata",
    "ElementSelector",
    "ExecutionMode",
    "ExecutionResult",
    "ExecutionSettings",
    "ExecutionStatus",
    "ParentElementSummary",
    "PermissionPolicy",
    "ProcessingStats",
    "RecordedEventParameters",
    "RecordingCreateRequest",
    "RecordingListResponse",
    "RecordingSession",
    "RecordingStatus",
    "RecordingSummary",
    "RecordingValidationResult",
    "RecoveryFallbackAction",
    "RecoveryPolicy",
    "SCHEMA_VERSION",
    "SelectorType",
    "StepExecutionResult",
    "ValidationCondition",
    "ValidationConditionType",
    "VariableType",
    "WorkflowActionType",
    "WorkflowDefinition",
    "WorkflowInputVariable",
    "WorkflowMetadata",
    "WorkflowOutputDefinition",
    "WorkflowStatus",
    "WorkflowStep",
    "WorkflowTarget",
    "WorkflowValidationResult",
]
