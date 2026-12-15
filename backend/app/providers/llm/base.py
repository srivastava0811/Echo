"""Centralized LLM provider abstraction for structured AI generation."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

OutputT = TypeVar("OutputT", bound=BaseModel)


class LLMProviderError(Exception):
    """Normalized LLM provider error safe for logs and API responses."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        retryable: bool = False,
        status_code: int = 502,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable
        self.status_code = status_code


class LLMRequest(BaseModel, Generic[OutputT]):
    """Structured generation request sent to a centralized LLM provider."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    system_prompt: str = Field(min_length=1)
    user_prompt: str = Field(min_length=1)
    output_schema: type[OutputT]
    model: str | None = None
    temperature: float = Field(default=0.1, ge=0.0, le=2.0)
    max_output_tokens: int = Field(default=4096, ge=128, le=32768)
    timeout_seconds: int = Field(default=30, ge=1, le=300)
    max_retries: int = Field(default=2, ge=0, le=5)


class LLMResponse(BaseModel, Generic[OutputT]):
    """Normalized structured response with usage and estimated cost tracking."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    parsed: OutputT
    model: str
    provider: str
    is_mock: bool = False
    duration_ms: int = Field(ge=0)
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    estimated_cost_usd: float = Field(default=0.0, ge=0.0)
    cost_is_estimated: bool = True
    attempts: int = Field(default=1, ge=1)
    attempted_models: list[str] = Field(default_factory=list)
    fallback_failures: list[dict[str, str]] = Field(default_factory=list)


# Conservative Gemini Flash-class reference rates ($ per 1M tokens) for estimation only.
_FLASH_INPUT_USD_PER_M = 0.15
_FLASH_OUTPUT_USD_PER_M = 0.60


def estimate_cost_usd(
    input_tokens: int | None,
    output_tokens: int | None,
    *,
    input_rate_per_m: float = _FLASH_INPUT_USD_PER_M,
    output_rate_per_m: float = _FLASH_OUTPUT_USD_PER_M,
) -> float:
    """Compute an estimated USD cost when token counts are available."""
    in_tok = input_tokens or 0
    out_tok = output_tokens or 0
    cost = (in_tok / 1_000_000.0) * input_rate_per_m + (
        out_tok / 1_000_000.0
    ) * output_rate_per_m
    return round(cost, 8)


class BaseLLMProvider(ABC):
    """Replaceable interface for structured model generation."""

    provider_name: str = "base"
    is_mock: bool = False

    @abstractmethod
    async def generate_structured(
        self, request: LLMRequest[OutputT]
    ) -> LLMResponse[OutputT]:
        """Execute a structured prompt and return a validated Pydantic output."""
