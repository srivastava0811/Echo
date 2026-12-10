"""Replaceable embedding provider interface (Phase 3 — deferred)."""

from abc import ABC, abstractmethod


class BaseEmbeddingProvider(ABC):
    """Abstract interface for semantic embeddings such as all-MiniLM-L6-v2."""

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError("Embedding providers are deferred to Phase 3.")
