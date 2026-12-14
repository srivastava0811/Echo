"""Typed input and structured output schemas for the Phase 3 Recovery Agent."""

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.recovery import CandidateElement, RecoveryProposalStatus, ScoredCandidate
from app.schemas.selector import ElementMetadata, ElementSelector


class RecoveryAgentInput(BaseModel):
    """Sanitized, bounded input context passed to the Tier 3 Recovery Agent."""

    model_config = ConfigDict(extra="forbid")

    execution_id: str
    workflow_id: str
    workflow_name: str
    task_objective: str
    failed_step_id: str
    action_type: str
    original_intent: str
    original_metadata: ElementMetadata | None = None
    original_selectors: list[ElementSelector] = Field(default_factory=list)
    expected_outcomes: list[str] = Field(default_factory=list)
    sanitized_page_url: str
    sanitized_page_title: str | None = None
    failure_category: str
    previous_attempts: list[str] = Field(default_factory=list)
    candidates: list[CandidateElement] = Field(default_factory=list)
    candidate_scores: list[ScoredCandidate] = Field(default_factory=list)


class RecoveryAgentOutput(BaseModel):
    """Strict structured replacement proposal emitted by the Recovery Agent."""

    model_config = ConfigDict(extra="forbid")

    failed_step_id: str
    proposal_status: RecoveryProposalStatus
    selected_candidate_id: str | None = None
    proposed_locator_strategy: str | None = None
    proposed_locator_value: str | None = None
    original_action_intent: str
    explanation: str = Field(min_length=1, max_length=600)
    supporting_evidence: list[str] = Field(default_factory=list)
    uncertainty_indicators: list[str] = Field(default_factory=list)
    expected_validation_outcome: str | None = None
