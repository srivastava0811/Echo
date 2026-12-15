"""Reusable BaseAgent abstraction with structured output validation and telemetry."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
import time
import asyncio
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.providers.llm.base import BaseLLMProvider, LLMProviderError, LLMRequest
from app.schemas.events import RunEventType

InputT = TypeVar("InputT", bound=BaseModel)
OutputT = TypeVar("OutputT", bound=BaseModel)

EventEmitter = Callable[
    [RunEventType, str, str, str, int | None, dict[str, Any]],
    Awaitable[None],
]


class AgentExecutionMetadata(BaseModel):
    """Telemetry returned for each agent invocation."""

    model_config = ConfigDict(extra="forbid")

    agent_id: str
    agent_name: str
    prompt_version: str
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


class AgentResult(BaseModel, Generic[OutputT]):
    """Validated structured agent output paired with execution metadata."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    output: OutputT
    metadata: AgentExecutionMetadata


@dataclass
class AgentContext:
    """Per-run execution context passed into an agent."""

    run_id: str
    node_id: str
    emit_event: EventEmitter | None = None
    model_override: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    async def emit(
        self,
        event_type: RunEventType,
        status: str,
        message: str,
        duration_ms: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        if self.emit_event is not None:
            await self.emit_event(
                event_type,
                self.node_id,
                status,
                message,
                duration_ms,
                metadata or {},
            )


class BaseEchoAgent(ABC, Generic[InputT, OutputT]):
    """Base contract for Interpreter, Workflow Builder, Recovery, and Reporter agents."""

    agent_id: str = "base_agent"
    agent_name: str = "Base Agent"
    responsibility: str = "Abstract Echo agent"
    prompt_version: str = "1.0.0"

    input_schema: type[InputT]
    output_schema: type[OutputT]

    def __init__(
        self,
        provider: BaseLLMProvider,
        *,
        model: str | None = None,
        temperature: float = 0.1,
        max_output_tokens: int = 4096,
        timeout_seconds: int = 30,
        max_retries: int = 2,
    ) -> None:
        self.provider = provider
        self.model = model
        self.temperature = temperature
        self.max_output_tokens = max_output_tokens
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries

    @abstractmethod
    def build_system_prompt(self) -> str:
        """Return versioned system instructions for this agent."""

    @abstractmethod
    def build_user_prompt(self, payload: InputT) -> str:
        """Serialize validated input into an untrusted-data-safe prompt."""

    def validate_domain_output(self, output: OutputT, payload: InputT) -> OutputT:
        """Optional hook for deterministic post-parse domain validation."""
        return output

    async def run(self, payload: InputT, context: AgentContext) -> AgentResult[OutputT]:
        """Execute structured generation with bounded correction retry and event emission."""
        validated_input = self.input_schema.model_validate(payload)
        started = time.perf_counter()

        await context.emit(
            RunEventType.AGENT_STARTED,
            "running",
            f"{self.agent_name} started ({self.responsibility}).",
            None,
            {
                "agent_id": self.agent_id,
                "agent_name": self.agent_name,
                "prompt_version": self.prompt_version,
                "input_summary": self.summarize_input(validated_input),
            },
        )

        system_prompt = self.build_system_prompt()
        base_user_prompt = self.build_user_prompt(validated_input)
        last_error: str | None = None
        total_in_tokens = 0
        total_out_tokens = 0
        total_cost = 0.0
        has_token_counts = False
        total_provider_attempts = 0
        attempted_models = []
        fallback_failures = []
        used_model = self.model or getattr(self.provider, "default_model", "gemini-2.5-flash")

        # Up to 1 bounded correction attempt if domain validation fails after schema parse.
        for correction_attempt in range(1, 3):
            prompt = base_user_prompt
            if last_error is not None:
                await context.emit(
                    RunEventType.AGENT_RETRYING,
                    "retrying",
                    f"{self.agent_name} retrying after validation issue.",
                    None,
                    {"attempt": correction_attempt, "reason": last_error[:300]},
                )
                prompt = (
                    f"{base_user_prompt}\n\n"
                    f"CORRECTION_REQUIRED: Your previous structured response was rejected: {last_error}. "
                    "Return corrected JSON strictly matching the output schema."
                )

            try:
                remaining = self.timeout_seconds - (time.perf_counter() - started)
                from app.engine.execution_budget import current_budget
                if current_budget.get():
                    remaining = min(remaining, current_budget.get().remaining_seconds)
                if remaining <= 0:
                    raise LLMProviderError("AI_TIMEOUT", "Overall agent time budget exhausted.", retryable=False, status_code=504)
                llm_resp = await asyncio.wait_for(self.provider.generate_structured(
                    LLMRequest(
                        system_prompt=system_prompt,
                        user_prompt=prompt,
                        output_schema=self.output_schema,
                        model=context.model_override or self.model,
                        temperature=self.temperature,
                        max_output_tokens=self.max_output_tokens,
                        timeout_seconds=self.timeout_seconds,
                        max_retries=self.max_retries,
                    )
                ), timeout=remaining)
                total_provider_attempts += llm_resp.attempts
                attempted_models.extend(llm_resp.attempted_models or [llm_resp.model])
                fallback_failures.extend(llm_resp.fallback_failures)
                used_model = llm_resp.model
                if llm_resp.input_tokens is not None or llm_resp.output_tokens is not None:
                    has_token_counts = True
                    total_in_tokens += llm_resp.input_tokens or 0
                    total_out_tokens += llm_resp.output_tokens or 0
                total_cost += llm_resp.estimated_cost_usd

                domain_output = self.validate_domain_output(llm_resp.parsed, validated_input)
                duration_ms = max(1, int((time.perf_counter() - started) * 1000))

                meta = AgentExecutionMetadata(
                    agent_id=self.agent_id,
                    agent_name=self.agent_name,
                    prompt_version=self.prompt_version,
                    model=used_model,
                    provider=llm_resp.provider,
                    is_mock=llm_resp.is_mock,
                    duration_ms=duration_ms,
                    input_tokens=total_in_tokens if has_token_counts else None,
                    output_tokens=total_out_tokens if has_token_counts else None,
                    estimated_cost_usd=round(total_cost, 8),
                    cost_is_estimated=True,
                    attempts=total_provider_attempts,
                    attempted_models=attempted_models,
                    fallback_failures=fallback_failures,
                )

                await context.emit(
                    RunEventType.AGENT_COMPLETED,
                    "completed",
                    f"{self.agent_name} completed successfully.",
                    duration_ms,
                    {
                        "agent_id": self.agent_id,
                        "model": used_model,
                        "provider": llm_resp.provider,
                        "is_mock": llm_resp.is_mock,
                        "input_tokens": meta.input_tokens,
                        "output_tokens": meta.output_tokens,
                        "estimated_cost_usd": meta.estimated_cost_usd,
                        "cost_is_estimated": True,
                        "attempts": total_provider_attempts,
                        "attempted_models": attempted_models,
                        "fallback_failures": fallback_failures,
                        "output_summary": self.summarize_output(domain_output),
                    },
                )
                return AgentResult(output=domain_output, metadata=meta)

            except (ValidationError, ValueError) as exc:
                last_error = str(exc)
                if correction_attempt >= 2:
                    break
            except LLMProviderError as exc:
                last_error = exc.message
                # Provider already owns bounded fallback/retries. Only domain errors get correction.
                break
            except asyncio.TimeoutError:
                last_error = "Overall agent time budget exhausted."
                break

        duration_ms = max(1, int((time.perf_counter() - started) * 1000))
        await context.emit(
            RunEventType.AGENT_FAILED,
            "failed",
            f"{self.agent_name} failed: {last_error or 'Unknown error'}",
            duration_ms,
            {
                "agent_id": self.agent_id,
                "model": used_model,
                "error": last_error or "Agent execution failed.",
            },
        )
        raise LLMProviderError(
            code="AGENT_EXECUTION_FAILED",
            message=last_error or f"{self.agent_name} failed to produce valid output.",
            retryable=False,
            status_code=502,
        )

    def summarize_input(self, payload: InputT) -> dict[str, Any]:
        return {"schema": type(payload).__name__}

    def summarize_output(self, output: OutputT) -> dict[str, Any]:
        return {"schema": type(output).__name__}
