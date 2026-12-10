"""Replaceable LLM provider interface (Phase 2 — deferred)."""

from abc import ABC, abstractmethod


class BaseLLMProvider(ABC):
    """Abstract interface allowing Gemini or alternative providers to be swapped."""

    @abstractmethod
    async def generate_structured(self, prompt: str, schema: type) -> dict:
        raise NotImplementedError("LLM providers are deferred to Phase 2.")
