"""Base interface for future Echo AI agents (Phase 2+)."""

from abc import ABC, abstractmethod
from typing import Generic, TypeVar

InputT = TypeVar("InputT")
OutputT = TypeVar("OutputT")


class BaseEchoAgent(ABC, Generic[InputT, OutputT]):
    """Abstract base contract for Interpreter, Workflow Builder, and Recovery agents."""

    agent_name: str = "base_agent"

    @abstractmethod
    async def run(self, payload: InputT) -> OutputT:
        """Execute the agent against typed input and return a structured result."""
        raise NotImplementedError("AI agents are deferred to Phase 2.")
