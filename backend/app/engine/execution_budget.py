"""Per-task monitor limits shared by browser recovery and model fallbacks."""
from contextvars import ContextVar
from dataclasses import dataclass
import time

from app.core.exceptions import AppError
from app.providers.llm.base import LLMProviderError


@dataclass
class ExecutionBudget:
    deadline: float
    ai_calls_left: int
    recoveries_left: int

    @property
    def remaining_seconds(self):
        return max(0.0, self.deadline - time.perf_counter())


current_budget: ContextVar[ExecutionBudget | None] = ContextVar("echo_execution_budget", default=None)


def consume_ai_call():
    budget = current_budget.get()
    if budget:
        if budget.ai_calls_left <= 0 or budget.remaining_seconds <= 0:
            raise LLMProviderError("EXECUTION_AI_LIMIT", "Monitor AI invocation or duration limit reached.", retryable=False, status_code=429)
        budget.ai_calls_left -= 1


def consume_recovery():
    budget = current_budget.get()
    if budget:
        if budget.recoveries_left <= 0 or budget.remaining_seconds <= 0:
            raise AppError(code="RECOVERY_LIMIT", message="Monitor recovery or duration limit reached.", status_code=403)
        budget.recoveries_left -= 1
