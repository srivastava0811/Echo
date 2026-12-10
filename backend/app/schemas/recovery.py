"""Self-healing recovery policy schemas."""

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class RecoveryFallbackAction(str, Enum):
    """Fallback behavior if all allowed recovery tiers fail."""

    FAIL = "fail"
    SKIP = "skip"
    PAUSE_FOR_HUMAN = "pause_for_human"


class RecoveryPolicy(BaseModel):
    """Configuration governing deterministic, semantic, and agentic recovery."""

    model_config = ConfigDict(extra="forbid")

    enabled: bool = True
    max_attempts: int = Field(default=2, ge=0, le=5)
    backoff_ms: int = Field(default=500, ge=0, le=10000)
    allow_tier1_deterministic: bool = True
    allow_tier2_semantic: bool = True
    allow_tier3_agent: bool = False
    fallback_action: RecoveryFallbackAction = RecoveryFallbackAction.FAIL
