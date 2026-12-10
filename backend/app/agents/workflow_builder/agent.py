"""Workflow Builder Agent stub (Phase 2)."""

from app.agents.base_agent import BaseEchoAgent


class WorkflowBuilderAgent(BaseEchoAgent[dict, dict]):
    """Deferred to Phase 2: synthesizes validated WorkflowDefinition objects."""

    agent_name = "workflow_builder"

    async def run(self, payload: dict) -> dict:
        raise NotImplementedError("WorkflowBuilderAgent is deferred to Phase 2.")
