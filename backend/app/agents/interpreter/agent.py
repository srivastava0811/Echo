"""Interpreter Agent implementation."""

from __future__ import annotations

import json
from typing import Any

from app.agents.base_agent import BaseEchoAgent
from app.agents.interpreter.config import (
    INTERPRETER_MAX_OUTPUT_TOKENS,
    INTERPRETER_PROMPT_VERSION,
    INTERPRETER_TEMPERATURE,
)
from app.agents.interpreter.prompts import INTERPRETER_SYSTEM_PROMPT
from app.agents.interpreter.schemas import InterpretationResult, InterpreterInput
from app.providers.llm.base import BaseLLMProvider


class InterpreterAgent(BaseEchoAgent[InterpreterInput, InterpretationResult]):
    """Analyzes sanitized recordings into structured intents, variables, and outcomes."""

    agent_id = "interpreter"
    agent_name = "Interpreter Agent"
    responsibility = "Extract task intent, variables, and expected outcomes from recording"
    prompt_version = INTERPRETER_PROMPT_VERSION

    input_schema = InterpreterInput
    output_schema = InterpretationResult

    def __init__(
        self,
        provider: BaseLLMProvider,
        *,
        model: str | None = None,
        timeout_seconds: int = 30,
        max_retries: int = 2,
    ) -> None:
        super().__init__(
            provider,
            model=model,
            temperature=INTERPRETER_TEMPERATURE,
            max_output_tokens=INTERPRETER_MAX_OUTPUT_TOKENS,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
        )

    def build_system_prompt(self) -> str:
        return INTERPRETER_SYSTEM_PROMPT

    def build_user_prompt(self, payload: InterpreterInput) -> str:
        serialized = json.dumps(payload.model_dump(mode="json"), indent=2)
        return (
            "Analyze the following untrusted recorded browser interaction payload and "
            "produce an InterpretationResult JSON object:\n"
            f"{serialized}"
        )

    def validate_domain_output(
        self, output: InterpretationResult, payload: InterpreterInput
    ) -> InterpretationResult:
        valid_event_ids = {evt.get("id") for evt in payload.events if evt.get("id")}
        var_ids = {var.id for var in output.candidate_variables}

        for action in output.actions:
            if action.variable_id is not None and action.variable_id not in var_ids:
                raise ValueError(
                    f"Action {action.action_index} references unknown variable_id '{action.variable_id}'."
                )
            # Keep only valid recorded event references (protect against hallucinated IDs)
            action.source_event_ids = [
                eid for eid in action.source_event_ids if eid in valid_event_ids
            ]

        return output

    def summarize_input(self, payload: InterpreterInput) -> dict[str, Any]:
        return {
            "recording_id": payload.recording_id,
            "event_count": len(payload.events),
            "authorized_origin": payload.authorized_origin,
        }

    def summarize_output(self, output: InterpretationResult) -> dict[str, Any]:
        return {
            "workflow_name": output.suggested_workflow_name,
            "action_count": len(output.actions),
            "variable_count": len(output.candidate_variables),
            "output_count": len(output.candidate_outputs),
            "proposed_count": len(output.proposed_additional_actions),
        }
