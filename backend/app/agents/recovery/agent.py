"""Recovery Agent stub (Phase 3)."""

from app.agents.base_agent import BaseEchoAgent


class RecoveryAgent(BaseEchoAgent[dict, dict]):
    """Deferred to Phase 3: Tier 3 intelligent recovery when deterministic/semantic fallbacks fail."""

    agent_name = "recovery"

    async def run(self, payload: dict) -> dict:
        raise NotImplementedError("RecoveryAgent is deferred to Phase 3.")
