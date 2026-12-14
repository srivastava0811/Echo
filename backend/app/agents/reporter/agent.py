"""Phase 3 Reporter Agent producing grounded structured reports from execution evidence."""

from __future__ import annotations

from typing import Any

from app.agents.base_agent import BaseEchoAgent
from app.agents.reporter.prompts import (
    REPORTER_PROMPT_VERSION,
    build_reporter_system_prompt,
    build_reporter_user_prompt,
)
from app.agents.reporter.schemas import ReporterInput, ReporterStructuredOutput


class ReporterAgent(BaseEchoAgent[ReporterInput, ReporterStructuredOutput]):
    """Analyzes validated outputs, recovery outcomes, and historical diffs to produce reports."""

    agent_id = "reporter_agent"
    agent_name = "Reporter Agent"
    responsibility = "Analyze validated outputs & changes into grounded reports"
    prompt_version = REPORTER_PROMPT_VERSION

    input_schema = ReporterInput
    output_schema = ReporterStructuredOutput

    def build_system_prompt(self) -> str:
        return build_reporter_system_prompt()

    def build_user_prompt(self, payload: ReporterInput) -> str:
        return build_reporter_user_prompt(payload)

    def summarize_input(self, payload: ReporterInput) -> dict[str, Any]:
        return {
            "execution_id": payload.execution_id,
            "outputs_count": len(payload.validated_outputs),
            "has_comparison": bool(payload.comparison and payload.comparison.compatible),
        }

    def summarize_output(self, output: ReporterStructuredOutput) -> dict[str, Any]:
        return {
            "findings_count": len(output.key_findings),
            "changes_count": len(output.detected_changes),
        }
