"""Reporter Agent stub (Phase 3+ — deferred)."""

from app.agents.base_agent import AgentContext, AgentResult, BaseEchoAgent
from app.schemas.future_contracts import ReporterAgentInput, ReporterAgentOutput


class ReporterAgent(BaseEchoAgent[ReporterAgentInput, ReporterAgentOutput]):
    """Deferred to Phase 3: analyzes validated outputs and historical snapshots."""

    agent_id = "reporter"
    agent_name = "Reporter Agent"
    responsibility = "Generate source-attributed executive reports (Phase 3)"
    prompt_version = "0.0.0"

    input_schema = ReporterAgentInput
    output_schema = ReporterAgentOutput

    def build_system_prompt(self) -> str:
        raise NotImplementedError("ReporterAgent is deferred to Phase 3.")

    def build_user_prompt(self, payload: ReporterAgentInput) -> str:
        raise NotImplementedError("ReporterAgent is deferred to Phase 3.")

    async def run(
        self, payload: ReporterAgentInput, context: AgentContext
    ) -> AgentResult[ReporterAgentOutput]:
        raise NotImplementedError("ReporterAgent is deferred to Phase 3.")
