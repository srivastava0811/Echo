"""Interpreter Agent stub (Phase 2)."""

from app.agents.base_agent import BaseEchoAgent


class InterpreterAgent(BaseEchoAgent[dict, dict]):
    """Deferred to Phase 2: extracts user intent and candidate input variables."""

    agent_name = "interpreter"

    async def run(self, payload: dict) -> dict:
        raise NotImplementedError("InterpreterAgent is deferred to Phase 2.")
