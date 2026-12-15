"""Workflow Builder Agent implementation."""

from __future__ import annotations

import json
from typing import Any

from app.agents.base_agent import BaseEchoAgent
from app.agents.workflow_builder.config import (
    WORKFLOW_BUILDER_MAX_OUTPUT_TOKENS,
    WORKFLOW_BUILDER_PROMPT_VERSION,
    WORKFLOW_BUILDER_TEMPERATURE,
)
from app.agents.workflow_builder.prompts import WORKFLOW_BUILDER_SYSTEM_PROMPT
from app.agents.workflow_builder.schemas import (
    WorkflowBuilderDraft,
    WorkflowBuilderInput,
)
from app.providers.llm.base import BaseLLMProvider


class WorkflowBuilderAgent(BaseEchoAgent[WorkflowBuilderInput, WorkflowBuilderDraft]):
    """Synthesizes validated WorkflowDefinition drafts from Interpreter output."""

    agent_id = "workflow_builder"
    agent_name = "Workflow Builder Agent"
    responsibility = "Build schema-validated workflow steps, variables, and outputs"
    prompt_version = WORKFLOW_BUILDER_PROMPT_VERSION

    input_schema = WorkflowBuilderInput
    output_schema = WorkflowBuilderDraft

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
            temperature=WORKFLOW_BUILDER_TEMPERATURE,
            max_output_tokens=WORKFLOW_BUILDER_MAX_OUTPUT_TOKENS,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
        )

    def build_system_prompt(self) -> str:
        return WORKFLOW_BUILDER_SYSTEM_PROMPT

    def build_user_prompt(self, payload: WorkflowBuilderInput) -> str:
        serialized = json.dumps(payload.model_dump(mode="json"), indent=2)
        return (
            "Generate a WorkflowBuilderDraft JSON object from the validated interpretation "
            "and untrusted recording events below:\n"
            f"{serialized}"
        )

    def validate_domain_output(
        self, output: WorkflowBuilderDraft, payload: WorkflowBuilderInput
    ) -> WorkflowBuilderDraft:
        step_ids = {step.id for step in output.steps}
        if len(step_ids) != len(output.steps):
            raise ValueError("WorkflowBuilderDraft contains duplicate step IDs.")

        input_ids = {var.id for var in output.inputs}
        if len(input_ids) != len(output.inputs):
            raise ValueError("WorkflowBuilderDraft contains duplicate input IDs.")

        output_ids = {out.id for out in output.outputs}
        if len(output_ids) != len(output.outputs):
            raise ValueError("WorkflowBuilderDraft contains duplicate output IDs.")

        # Validate linear chaining if next_step is populated
        for step in output.steps:
            if step.next_step is not None and step.next_step not in step_ids:
                raise ValueError(
                    f"Step '{step.id}' references unknown next_step '{step.next_step}'."
                )
            if step.type.value == "extract":
                key = step.parameters.output_key
                if not key or (output_ids and key not in output_ids):
                    raise ValueError(
                        f"Extract step '{step.id}' output_key '{key}' must match an output id."
                    )
                if step.target is None and not step.parameters.collection_selector:
                    raise ValueError(
                        f"Extract step '{step.id}' requires either target or parameters.collection_selector; omit extract steps without a grounded selector."
                    )
            if step.type.value in {"click", "fill", "select", "check", "uncheck", "radio", "submit"} and step.target is None:
                raise ValueError(
                    f"Step '{step.id}' of type '{step.type.value}' requires target metadata and selectors."
                )
            if step.type.value == "validate" and step.parameters.condition is None and not step.expected_outcomes:
                raise ValueError(
                    f"Validate step '{step.id}' requires parameters.condition."
                )

        return output

    def summarize_input(self, payload: WorkflowBuilderInput) -> dict[str, Any]:
        return {
            "recording_id": payload.recording_id,
            "interpreted_actions": len(payload.interpretation.actions),
            "candidate_variables": len(payload.interpretation.candidate_variables),
        }

    def summarize_output(self, output: WorkflowBuilderDraft) -> dict[str, Any]:
        return {
            "workflow_name": output.name,
            "step_count": len(output.steps),
            "input_count": len(output.inputs),
            "output_count": len(output.outputs),
        }
