"""Phase 3 Recovery Agent (Tier 3 AI-assisted equivalent element resolution)."""

from __future__ import annotations

from typing import Any

from app.agents.base_agent import BaseEchoAgent
from app.agents.recovery.prompts import (
    RECOVERY_PROMPT_VERSION,
    build_recovery_system_prompt,
    build_recovery_user_prompt,
)
from app.agents.recovery.schemas import RecoveryAgentInput, RecoveryAgentOutput
from app.schemas.recovery import RecoveryProposalStatus


class RecoveryAgent(BaseEchoAgent[RecoveryAgentInput, RecoveryAgentOutput]):
    """Proposes an equivalent UI candidate when Tier 1 deterministic and Tier 2 semantic fallbacks are insufficient."""

    agent_id = "recovery_agent"
    agent_name = "Recovery Agent"
    responsibility = "Identify equivalent UI replacement candidates after selector drift"
    prompt_version = RECOVERY_PROMPT_VERSION

    input_schema = RecoveryAgentInput
    output_schema = RecoveryAgentOutput

    def build_system_prompt(self) -> str:
        return build_recovery_system_prompt()

    def build_user_prompt(self, payload: RecoveryAgentInput) -> str:
        return build_recovery_user_prompt(payload)

    def validate_domain_output(
        self, output: RecoveryAgentOutput, payload: RecoveryAgentInput
    ) -> RecoveryAgentOutput:
        candidate_ids = {c.candidate_id for c in payload.candidates}
        if output.proposal_status in (
            RecoveryProposalStatus.CANDIDATE_FOUND,
            RecoveryProposalStatus.HUMAN_REVIEW_RECOMMENDED,
        ) and output.selected_candidate_id:
            if output.selected_candidate_id not in candidate_ids:
                raise ValueError(
                    f"RecoveryAgent selected unknown candidate_id '{output.selected_candidate_id}'."
                )
        return output

    def summarize_input(self, payload: RecoveryAgentInput) -> dict[str, Any]:
        return {
            "step_id": payload.failed_step_id,
            "action_type": payload.action_type,
            "candidate_count": len(payload.candidates),
        }

    def summarize_output(self, output: RecoveryAgentOutput) -> dict[str, Any]:
        return {
            "status": output.proposal_status.value,
            "selected_candidate_id": output.selected_candidate_id,
        }
