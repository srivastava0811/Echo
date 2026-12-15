"""Self-healing recovery policies, failure classification, candidate scoring, and persistence schemas."""

from datetime import datetime
from enum import Enum
from typing import Literal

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
    max_attempts: int = Field(default=3, ge=0, le=5)
    backoff_ms: int = Field(default=500, ge=0, le=10000)
    allow_tier1_deterministic: bool = True
    allow_tier2_semantic: bool = True
    allow_tier3_agent: bool = True
    fallback_action: RecoveryFallbackAction = RecoveryFallbackAction.FAIL


class FailureClass(str, Enum):
    """Granular execution failure classification for recovery gating."""

    ELEMENT_NOT_FOUND = "element_not_found"
    AMBIGUOUS_ELEMENT = "ambiguous_element"
    ELEMENT_NOT_VISIBLE = "element_not_visible"
    ELEMENT_NOT_INTERACTABLE = "element_not_interactable"
    NAVIGATION_TIMEOUT = "navigation_timeout"
    UNEXPECTED_PAGE_STATE = "unexpected_page_state"
    OUTCOME_VALIDATION_FAILED = "outcome_validation_failed"
    MISSING_EXTRACTED_DATA = "missing_extracted_data"
    NETWORK_FAILURE = "network_failure"
    BROWSER_TERMINATION = "browser_termination"
    UNAUTHORIZED_NAVIGATION = "unauthorized_navigation"
    PERMISSION_VIOLATION = "permission_violation"


class RecoveryTier(str, Enum):
    """Ordered recovery tiers in Echo's three-tier self-healing stack."""

    TIER1_DETERMINISTIC = "tier1_deterministic"
    TIER2_SEMANTIC = "tier2_semantic"
    TIER3_AI_AGENT = "tier3_ai_agent"
    HUMAN_REVIEW = "human_review"


class CandidateElement(BaseModel):
    """Bounded, sanitized interactive element candidate extracted from an authorized page."""

    model_config = ConfigDict(extra="forbid")

    candidate_id: str = Field(min_length=1, max_length=64)
    tag_name: str = Field(min_length=1, max_length=32)
    role: str | None = Field(default=None, max_length=64)
    accessible_name: str | None = Field(default=None, max_length=200)
    visible_text: str | None = Field(default=None, max_length=200)
    input_type: str | None = Field(default=None, max_length=40)
    associated_label: str | None = Field(default=None, max_length=200)
    placeholder: str | None = Field(default=None, max_length=200)
    test_id: str | None = Field(default=None, max_length=120)
    element_id: str | None = Field(default=None, max_length=120)
    name_attr: str | None = Field(default=None, max_length=120)
    surrounding_context: str | None = Field(default=None, max_length=240)
    nearby_heading: str | None = Field(default=None, max_length=160)
    locator_strategy: Literal["test_id", "role", "label", "placeholder", "text", "css"]
    locator_value: str = Field(min_length=1, max_length=400)
    visible: bool = True
    enabled: bool = True
    relative_x: float = Field(default=0.0, ge=0.0, le=1.0)
    relative_y: float = Field(default=0.0, ge=0.0, le=1.0)


class ScoredCandidate(BaseModel):
    """Semantic/structural candidate ranking record with explainable sub-scores."""

    model_config = ConfigDict(extra="forbid")

    candidate: CandidateElement
    total_score: float = Field(ge=0.0, le=1.0)
    text_score: float = Field(default=0.0, ge=0.0, le=1.0)
    role_score: float = Field(default=0.0, ge=0.0, le=1.0)
    context_score: float = Field(default=0.0, ge=0.0, le=1.0)
    structure_score: float = Field(default=0.0, ge=0.0, le=1.0)
    position_score: float = Field(default=0.0, ge=0.0, le=1.0)
    used_embeddings: bool = False
    rejection_reason: str | None = None


class RecoveryProposalStatus(str, Enum):
    """Structured Recovery Agent proposal outcome."""

    CANDIDATE_FOUND = "candidate_found"
    AMBIGUOUS_CANDIDATES = "ambiguous_candidates"
    NO_SUITABLE_CANDIDATE = "no_suitable_candidate"
    HUMAN_REVIEW_RECOMMENDED = "human_review_recommended"


class RecoveryAttemptRecord(BaseModel):
    """Audit record for each recovery attempt executed during a workflow run."""

    model_config = ConfigDict(extra="forbid")

    id: str
    execution_id: str
    workflow_id: str
    workflow_version: int = Field(ge=1)
    step_id: str
    step_name: str | None = None
    failure_class: FailureClass
    tier: RecoveryTier
    status: Literal["succeeded", "failed", "skipped", "awaiting_approval", "rejected", "candidate_found"]
    original_selector: str | None = None
    proposed_locator: str | None = None
    candidate_summary: str | None = None
    explanation: str
    score: float | None = Field(default=None, ge=0.0, le=1.0)
    requires_approval: bool = False
    approved_by_user: bool | None = None
    validation_passed: bool = False
    duration_ms: int = Field(default=0, ge=0)
    model_name: str | None = None
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    created_at: datetime


class VerifiedRepairRecord(BaseModel):
    """Auditable verified replacement locator stored without mutating workflow approval."""

    model_config = ConfigDict(extra="forbid")

    id: str
    workflow_id: str
    workflow_version: int = Field(ge=1)
    step_id: str
    original_selector: str | None = None
    replacement_strategy: str
    replacement_value: str
    recovery_tier: RecoveryTier
    validation_evidence: str
    approved_by_user: bool = False
    created_at: datetime
    last_verified_at: datetime


class PendingRecoveryApproval(BaseModel):
    """Human-in-the-loop recovery approval payload surfaced to the Studio UI."""

    model_config = ConfigDict(extra="forbid")

    approval_id: str
    execution_id: str
    workflow_id: str
    step_id: str
    step_name: str
    original_intent: str
    failure_reason: str
    proposed_locator: str
    candidate_label: str
    explanation: str
    uncertainty: str
    allowed_origins: list[str] = Field(default_factory=list)
    created_at: datetime
    status: Literal["pending", "approved", "rejected", "cancelled"] = "pending"


class RecoveryDecisionRequest(BaseModel):
    """User decision submitted for a pending human-in-the-loop recovery."""

    model_config = ConfigDict(extra="forbid")

    decision: Literal["approve", "reject", "cancel"]
    notes: str | None = Field(default=None, max_length=500)
