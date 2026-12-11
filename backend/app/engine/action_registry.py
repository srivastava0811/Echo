"""Extensible registry mapping WorkflowActionType to deterministic handlers."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from app.core.exceptions import AppError
from app.engine.actions.base import ActionExecutionContext, ActionHandlerResult
from app.engine.actions.data_actions import (
    handle_extract,
    handle_set_variable,
    handle_validate,
)
from app.engine.actions.interaction_actions import (
    handle_check,
    handle_click,
    handle_fill,
    handle_radio,
    handle_select,
    handle_submit,
    handle_uncheck,
)
from app.engine.actions.navigation_actions import (
    handle_navigate,
    handle_scroll,
    handle_wait,
)
from app.schemas.action import WorkflowActionType

ActionHandler = Callable[[ActionExecutionContext], Awaitable[ActionHandlerResult]]


class ActionRegistry:
    """Dispatches supported workflow actions to typed deterministic handlers."""

    def __init__(self) -> None:
        self._handlers: dict[WorkflowActionType, ActionHandler] = {
            WorkflowActionType.NAVIGATE: handle_navigate,
            WorkflowActionType.CLICK: handle_click,
            WorkflowActionType.FILL: handle_fill,
            WorkflowActionType.SELECT: handle_select,
            WorkflowActionType.CHECK: handle_check,
            WorkflowActionType.UNCHECK: handle_uncheck,
            WorkflowActionType.RADIO: handle_radio,
            WorkflowActionType.SUBMIT: handle_submit,
            WorkflowActionType.SCROLL: handle_scroll,
            WorkflowActionType.WAIT: handle_wait,
            WorkflowActionType.EXTRACT: handle_extract,
            WorkflowActionType.SET_VARIABLE: handle_set_variable,
            WorkflowActionType.VALIDATE: handle_validate,
        }

    def get_handler(self, action_type: WorkflowActionType) -> ActionHandler:
        handler = self._handlers.get(action_type)
        if handler is None:
            raise AppError(
                code="UNSUPPORTED_ACTION",
                message=f"Unsupported workflow action '{action_type}'.",
                status_code=400,
            )
        return handler

    @property
    def supported_actions(self) -> list[str]:
        return [a.value for a in self._handlers]
