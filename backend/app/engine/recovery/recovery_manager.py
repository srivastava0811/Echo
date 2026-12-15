"""Deterministic Three-Tier Recovery Manager coordinating Tiers 1-3 and human review."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
import time
from typing import TYPE_CHECKING, Callable
from uuid import uuid4

from playwright.async_api import Locator, Page

from app.agents.base_agent import AgentContext
from app.agents.recovery.agent import RecoveryAgent
from app.agents.recovery.schemas import RecoveryAgentInput
from app.database.phase3_repository import SQLiteRecoveryRepository
from app.engine.recovery.candidate_extractor import extract_interactive_candidates
from app.engine.recovery.deterministic import attempt_deterministic_recovery
from app.engine.recovery.scoring import (
    score_candidates,
    select_unambiguous_semantic_match,
)
from app.engine.recovery.validation import (
    classify_failure,
    is_recoverable_failure,
    validate_candidate_eligibility,
)
from app.providers.llm.base import BaseLLMProvider
from app.recording.sanitizer import sanitize_url
from app.schemas.events import RunEventType

if TYPE_CHECKING:
    from app.orchestrator.events import RunEventManager
from app.schemas.recovery import (
    CandidateElement,
    FailureClass,
    PendingRecoveryApproval,
    RecoveryAttemptRecord,
    RecoveryDecisionRequest,
    RecoveryPolicy,
    RecoveryProposalStatus,
    RecoveryTier,
    VerifiedRepairRecord,
)
from app.schemas.selector import ElementMetadata
from app.schemas.workflow import WorkflowDefinition, WorkflowStep


@dataclass
class RecoveryResolution:
    """Result returned by RecoveryManager to WorkflowExecutor."""

    recovered: bool
    tier_used: int | None = None
    tier_enum: RecoveryTier | None = None
    locator: Locator | None = None
    selector_used: str | None = None
    replacement_strategy: str | None = None
    replacement_value: str | None = None
    approved_by_user: bool = False
    cancelled_by_user: bool = False
    failure_class: FailureClass = FailureClass.ELEMENT_NOT_FOUND
    explanation: str = ""


class _PendingApprovalSlot:
    def __init__(self, payload: PendingRecoveryApproval) -> None:
        self.payload = payload
        self.event = asyncio.Event()
        self.decision: RecoveryDecisionRequest | None = None


class RecoveryManager:
    """Coordinates deterministic classification, Tiers 1-3 recovery, and human review."""

    MAX_RECOVERY_ATTEMPTS_PER_EXECUTION = 4
    DEFAULT_APPROVAL_TIMEOUT_SECONDS = 120.0

    def __init__(
        self,
        *,
        recovery_repo: SQLiteRecoveryRepository,
        event_manager: RunEventManager,
        llm_resolver: Callable[[], BaseLLMProvider | None] | None = None,
        model_name: str = "gemini-2.5-flash",
        approval_timeout_seconds: float = DEFAULT_APPROVAL_TIMEOUT_SECONDS,
    ) -> None:
        self.recovery_repo = recovery_repo
        self.event_manager = event_manager
        self.llm_resolver = llm_resolver
        self.model_name = model_name
        self.approval_timeout_seconds = approval_timeout_seconds
        self._pending_by_exec: dict[str, _PendingApprovalSlot] = {}
        self._exec_attempt_counts: dict[str, int] = {}

    def get_pending_approval(self, execution_id: str) -> PendingRecoveryApproval | None:
        slot = self._pending_by_exec.get(execution_id)
        if slot is None or slot.payload.status != "pending":
            return None
        return slot.payload

    async def persist_extraction_repairs(self, *, workflow, step, output, run_id, execution_id):
        """Tier 1 observed alternatives only, after complete field/type/identity validation.

        Every run retries the original and revalidates alternatives. Approved workflow JSON
        is never rewritten; this audit shares the existing verified-repair repository.
        """
        if not output.valid:
            return
        self.recovery_repo.create_attempt(RecoveryAttemptRecord(
            id=f"recatt_{uuid4().hex[:12]}", execution_id=execution_id, workflow_id=workflow.id,
            workflow_version=workflow.version, step_id=step.id, step_name=step.name,
            failure_class=FailureClass.MISSING_EXTRACTED_DATA, tier=RecoveryTier.TIER1_DETERMINISTIC,
            status="succeeded", original_selector=step.parameters.collection_selector,
            explanation=f"Revalidated {len(output.repairs)} approved observed extraction alternative(s).",
            validation_passed=True, created_at=datetime.now(timezone.utc)))
        for repair in output.repairs[:25]:
            now = datetime.now(timezone.utc)
            previous = next((r for r in self.recovery_repo.find_verified_repairs(workflow.id, workflow.version, f"{step.id}:{repair['field']}")
                if r.original_selector == repair["original"] and r.replacement_value == repair["replacement"]), None)
            if previous:
                self.recovery_repo.touch_verified_repair(previous.id, now)
                repair["reused"] = "true"
                await self.event_manager.emit(run_id, RunEventType.RECOVERY_SUCCEEDED, "output_extraction", "succeeded",
                    f"Revalidated stored extraction repair: {repair['field']}", metadata=repair)
                continue
            self.recovery_repo.save_verified_repair(VerifiedRepairRecord(
                id=f"rep_{uuid4().hex[:12]}", workflow_id=workflow.id,
                workflow_version=workflow.version, step_id=f"{step.id}:{repair['field']}",
                original_selector=repair["original"], replacement_strategy="observed_relative_css",
                replacement_value=repair["replacement"], recovery_tier=RecoveryTier.TIER1_DETERMINISTIC,
                validation_evidence="Approved observed alternative; unique visible relative field; complete typed records and identity validation.",
                approved_by_user=False, created_at=now, last_verified_at=now))
            await self.event_manager.emit(run_id, RunEventType.RECOVERY_SUCCEEDED,
                "output_extraction", "succeeded", f"Validated extraction repair: {repair['field']}", metadata=repair)

    def submit_decision(
        self, execution_id: str, req: RecoveryDecisionRequest
    ) -> PendingRecoveryApproval | None:
        slot = self._pending_by_exec.get(execution_id)
        if slot is None or slot.payload.status != "pending":
            return None
        slot.decision = req
        if req.decision == "approve":
            slot.payload.status = "approved"
        elif req.decision == "reject":
            slot.payload.status = "rejected"
        else:
            slot.payload.status = "cancelled"
        slot.event.set()
        return slot.payload

    def persist_verified_repair(
        self,
        *,
        workflow: WorkflowDefinition,
        step: WorkflowStep,
        resolution: RecoveryResolution,
        validation_evidence: str,
    ) -> VerifiedRepairRecord | None:
        """Persist verified repair record AFTER action + outcome validation succeed."""
        if (
            not resolution.recovered
            or not resolution.replacement_strategy
            or not resolution.replacement_value
            or resolution.tier_enum is None
        ):
            return None

        original_sel = (
            f"{step.target.selectors[0].type.value}={step.target.selectors[0].value}"
            if step.target and step.target.selectors
            else None
        )
        now = datetime.now(timezone.utc)
        repair = VerifiedRepairRecord(
            id=f"rep_{uuid4().hex[:12]}",
            workflow_id=workflow.id,
            workflow_version=workflow.version,
            step_id=step.id,
            original_selector=original_sel,
            replacement_strategy=resolution.replacement_strategy,
            replacement_value=resolution.replacement_value,
            recovery_tier=resolution.tier_enum,
            validation_evidence=validation_evidence[:400],
            approved_by_user=resolution.approved_by_user,
            created_at=now,
            last_verified_at=now,
        )
        return self.recovery_repo.save_verified_repair(repair)

    async def finalize_recovery_outcome(self, *, execution_id, run_id, step, validated):
        self.recovery_repo.finalize_candidate_attempts(execution_id, step.id, validated)
        await self.event_manager.emit(run_id, RunEventType.RECOVERY_SUCCEEDED if validated else RunEventType.RECOVERY_FAILED,
            "recovery_manager", "succeeded" if validated else "failed",
            "Recovered action independently validated." if validated else "Replacement did not establish the expected outcome; stopped safely.",
            metadata={"step_id": step.id, "validation_passed": validated})

    async def attempt_step_recovery(
        self,
        *,
        execution_id: str,
        run_id: str,
        workflow: WorkflowDefinition,
        step: WorkflowStep,
        page: Page,
        allowed_origins: set[str],
        failure_category: str,
        error_message: str,
        attempt_history: list[str],
        policy: RecoveryPolicy | None = None,
    ) -> RecoveryResolution:
        active_policy = policy or step.recovery_policy or workflow.recovery_policy
        failure_class = classify_failure(failure_category, error_message)

        if not active_policy.enabled or not workflow.settings.self_healing or active_policy.max_attempts == 0:
            return RecoveryResolution(
                recovered=False,
                failure_class=failure_class,
                explanation="Self-healing recovery is disabled for this workflow.",
            )

        await self.event_manager.emit(
            run_id,
            RunEventType.RECOVERY_STARTED,
            "recovery_manager",
            "running",
            f"Recovering step '{step.name}' after {failure_class.value.replace('_', ' ')}",
            metadata={
                "execution_id": execution_id,
                "step_id": step.id,
                "failure_class": failure_class.value,
            },
        )
        await self.event_manager.emit(
            run_id,
            RunEventType.RECOVERY_CLASSIFIED,
            "recovery_manager",
            "succeeded",
            f"Classified failure as {failure_class.value}",
            metadata={"step_id": step.id, "failure_class": failure_class.value},
        )

        if not is_recoverable_failure(failure_class):
            msg = f"Failure '{failure_class.value}' is not eligible for automated element recovery."
            await self.event_manager.emit(
                run_id,
                RunEventType.RECOVERY_FAILED,
                "recovery_manager",
                "failed",
                msg,
                metadata={"step_id": step.id, "failure_class": failure_class.value},
            )
            return RecoveryResolution(recovered=False, failure_class=failure_class, explanation=msg)

        used_attempts = self._exec_attempt_counts.get(execution_id, 0)
        if used_attempts >= min(self.MAX_RECOVERY_ATTEMPTS_PER_EXECUTION, active_policy.max_attempts):
            msg = f"Execution recovery limit reached ({self.MAX_RECOVERY_ATTEMPTS_PER_EXECUTION} attempts)."
            await self.event_manager.emit(
                run_id,
                RunEventType.RECOVERY_FAILED,
                "recovery_manager",
                "failed",
                msg,
                metadata={"step_id": step.id},
            )
            return RecoveryResolution(recovered=False, failure_class=failure_class, explanation=msg)

        self._exec_attempt_counts[execution_id] = used_attempts + 1
        from app.engine.execution_budget import consume_recovery
        from app.core.exceptions import AppError
        try:
            consume_recovery()
        except AppError as exc:
            return RecoveryResolution(recovered=False, failure_class=failure_class, explanation=exc.message)
        orig_sel = (
            f"{step.target.selectors[0].type.value}={step.target.selectors[0].value}"
            if step.target and step.target.selectors
            else None
        )

        # Tier 1: Deterministic recovery (verified repair reuse + extended deterministic checks)
        if active_policy.allow_tier1_deterministic and not step.requires_approval:
            t1_start = time.perf_counter()
            await self.event_manager.emit(
                run_id,
                RunEventType.RECOVERY_TIER_ATTEMPTED,
                "tier1_deterministic",
                "running",
                f"Checking alternative element references for '{step.name}'",
                metadata={"tier": RecoveryTier.TIER1_DETERMINISTIC.value, "step_id": step.id},
            )
            resolved, t1_msg, t1_desc, _ = await attempt_deterministic_recovery(
                page,
                workflow,
                step,
                allowed_origins=allowed_origins,
                recovery_repo=self.recovery_repo,
            )
            t1_ms = int((time.perf_counter() - t1_start) * 1000)

            if resolved is not None:
                self.recovery_repo.create_attempt(
                    RecoveryAttemptRecord(
                        id=f"recatt_{uuid4().hex[:12]}",
                        execution_id=execution_id,
                        workflow_id=workflow.id,
                        workflow_version=workflow.version,
                        step_id=step.id,
                        step_name=step.name,
                        failure_class=failure_class,
                        tier=RecoveryTier.TIER1_DETERMINISTIC,
                        status="candidate_found",
                        original_selector=orig_sel,
                        proposed_locator=resolved.selector_used,
                        explanation=t1_msg,
                        validation_passed=False,
                        duration_ms=t1_ms,
                        created_at=datetime.now(timezone.utc),
                    )
                )
                await self.event_manager.emit(
                    run_id,
                    RunEventType.RECOVERY_PROPOSAL_GENERATED,
                    "tier1_deterministic",
                    "succeeded",
                    f"Tier 1 resolved replacement locator ({resolved.selector_used})",
                    duration_ms=t1_ms,
                    metadata={
                        "tier": RecoveryTier.TIER1_DETERMINISTIC.value,
                        "selector_used": resolved.selector_used,
                        "step_id": step.id,
                    },
                )
                strategy, _, value = (t1_desc or "css=").partition("=")
                return RecoveryResolution(
                    recovered=True,
                    tier_used=1,
                    tier_enum=RecoveryTier.TIER1_DETERMINISTIC,
                    locator=resolved.locator,
                    selector_used=resolved.selector_used,
                    replacement_strategy=strategy.replace("_ci", ""),
                    replacement_value=value or resolved.selector_used,
                    failure_class=failure_class,
                    explanation=t1_msg,
                )

            self.recovery_repo.create_attempt(
                RecoveryAttemptRecord(
                    id=f"recatt_{uuid4().hex[:12]}",
                    execution_id=execution_id,
                    workflow_id=workflow.id,
                    workflow_version=workflow.version,
                    step_id=step.id,
                    step_name=step.name,
                    failure_class=failure_class,
                    tier=RecoveryTier.TIER1_DETERMINISTIC,
                    status="failed",
                    original_selector=orig_sel,
                    explanation=t1_msg,
                    duration_ms=t1_ms,
                    created_at=datetime.now(timezone.utc),
                )
            )
            await self.event_manager.emit(
                run_id,
                RunEventType.RECOVERY_TIER_ATTEMPTED,
                "tier1_deterministic",
                "failed",
                t1_msg,
                duration_ms=t1_ms,
                metadata={"tier": RecoveryTier.TIER1_DETERMINISTIC.value, "step_id": step.id},
            )

        # Collect bounded interactive candidates once for Tier 2 & Tier 3
        candidates = await extract_interactive_candidates(page, max_candidates=40)
        await self.event_manager.emit(
            run_id,
            RunEventType.RECOVERY_CANDIDATES_FOUND,
            "tier2_semantic",
            "running",
            f"Extracted {len(candidates)} visible interactive candidate(s)",
            metadata={"candidate_count": len(candidates), "step_id": step.id},
        )
        scored = score_candidates(step, candidates)

        # Tier 2: Local semantic / lexical scoring
        if active_policy.allow_tier2_semantic and candidates:
            t2_start = time.perf_counter()
            best_match, t2_msg = select_unambiguous_semantic_match(scored)
            t2_ms = int((time.perf_counter() - t2_start) * 1000)

            if best_match is not None:
                ok, locator, val_err = await validate_candidate_eligibility(
                    page,
                    best_match.candidate,
                    step,
                    allowed_origins=allowed_origins,
                    timeout_ms=workflow.settings.timeout_ms,
                )
                cand_desc = f"{best_match.candidate.locator_strategy}={best_match.candidate.locator_value}"
                if ok and locator is not None and not step.requires_approval:
                    self.recovery_repo.create_attempt(
                        RecoveryAttemptRecord(
                            id=f"recatt_{uuid4().hex[:12]}",
                            execution_id=execution_id,
                            workflow_id=workflow.id,
                            workflow_version=workflow.version,
                            step_id=step.id,
                            step_name=step.name,
                            failure_class=failure_class,
                            tier=RecoveryTier.TIER2_SEMANTIC,
                            status="candidate_found",
                            original_selector=orig_sel,
                            proposed_locator=cand_desc,
                            candidate_summary=best_match.candidate.accessible_name or best_match.candidate.visible_text,
                            explanation=t2_msg,
                            score=best_match.total_score,
                            validation_passed=False,
                            duration_ms=t2_ms,
                            created_at=datetime.now(timezone.utc),
                        )
                    )
                    await self.event_manager.emit(
                        run_id,
                        RunEventType.RECOVERY_PROPOSAL_GENERATED,
                        "tier2_semantic",
                        "succeeded",
                        f"Tier 2 found equivalent control: {best_match.candidate.accessible_name or cand_desc}",
                        duration_ms=t2_ms,
                        metadata={
                            "tier": RecoveryTier.TIER2_SEMANTIC.value,
                            "score": best_match.total_score,
                            "selector_used": cand_desc,
                            "step_id": step.id,
                        },
                    )
                    return RecoveryResolution(
                        recovered=True,
                        tier_used=2,
                        tier_enum=RecoveryTier.TIER2_SEMANTIC,
                        locator=locator,
                        selector_used=cand_desc,
                        replacement_strategy=best_match.candidate.locator_strategy,
                        replacement_value=best_match.candidate.locator_value,
                        failure_class=failure_class,
                        explanation=t2_msg,
                    )
                if not ok:
                    t2_msg = val_err or t2_msg

            self.recovery_repo.create_attempt(
                RecoveryAttemptRecord(
                    id=f"recatt_{uuid4().hex[:12]}",
                    execution_id=execution_id,
                    workflow_id=workflow.id,
                    workflow_version=workflow.version,
                    step_id=step.id,
                    step_name=step.name,
                    failure_class=failure_class,
                    tier=RecoveryTier.TIER2_SEMANTIC,
                    status="failed",
                    original_selector=orig_sel,
                    explanation=t2_msg,
                    score=scored[0].total_score if scored and scored[0].rejection_reason is None else None,
                    duration_ms=t2_ms,
                    created_at=datetime.now(timezone.utc),
                )
            )
            await self.event_manager.emit(
                run_id,
                RunEventType.RECOVERY_TIER_ATTEMPTED,
                "tier2_semantic",
                "failed",
                t2_msg,
                duration_ms=t2_ms,
                metadata={"tier": RecoveryTier.TIER2_SEMANTIC.value, "step_id": step.id},
            )

        # Tier 3: Recovery Agent (AI-assisted) when configured and candidates exist
        provider = self.llm_resolver() if self.llm_resolver else None
        if active_policy.allow_tier3_agent and candidates and provider is not None:
            t3_start = time.perf_counter()
            sanitized_url, _ = sanitize_url(page.url or "about:blank")
            try:
                page_title = (await page.title())[:240] or None
            except Exception:
                page_title = None

            orig_meta: ElementMetadata | None = None
            if step.target is not None:
                orig_meta = ElementMetadata(
                    tag_name=step.target.tag_name or "unknown",
                    role=step.target.role,
                    accessible_name=step.target.accessible_name,
                    associated_label=step.target.associated_label,
                    placeholder=step.target.placeholder,
                    test_id=step.target.test_id,
                    surrounding_context=step.target.semantic_context,
                )

            agent_input = RecoveryAgentInput(
                execution_id=execution_id,
                workflow_id=workflow.id,
                workflow_name=workflow.name,
                task_objective=workflow.description or workflow.name,
                failed_step_id=step.id,
                action_type=step.type.value,
                original_intent=step.intent,
                original_metadata=orig_meta,
                original_selectors=step.target.selectors if step.target else [],
                expected_outcomes=[o.type.value for o in step.expected_outcomes],
                sanitized_page_url=sanitized_url,
                sanitized_page_title=page_title,
                failure_category=failure_class.value,
                previous_attempts=attempt_history,
                candidates=candidates,
                candidate_scores=scored,
            )

            async def _emit_recovery_agent(
                event_type: RunEventType,
                node_id: str,
                status: str,
                message: str,
                duration_ms: int | None,
                metadata: dict,
            ) -> None:
                await self.event_manager.emit(
                    run_id,
                    event_type,
                    node_id,
                    status,
                    message,
                    duration_ms=duration_ms,
                    metadata=metadata,
                )

            try:
                agent = RecoveryAgent(provider, model=self.model_name, max_retries=1)
                agent_res = await agent.run(
                    agent_input,
                    AgentContext(
                        run_id=run_id,
                        node_id="recovery_agent",
                        emit_event=_emit_recovery_agent,
                    ),
                )
                proposal = agent_res.output
                t3_ms = int((time.perf_counter() - t3_start) * 1000)

                await self.event_manager.emit(
                    run_id,
                    RunEventType.RECOVERY_PROPOSAL_GENERATED,
                    "recovery_agent",
                    "succeeded",
                    proposal.explanation,
                    duration_ms=t3_ms,
                    metadata={
                        "proposal_status": proposal.proposal_status.value,
                        "selected_candidate_id": proposal.selected_candidate_id,
                        "model": agent_res.metadata.model,
                        "step_id": step.id,
                    },
                )

                chosen: CandidateElement | None = next(
                    (c for c in candidates if c.candidate_id == proposal.selected_candidate_id),
                    None,
                )

                if chosen is not None and proposal.proposal_status in (
                    RecoveryProposalStatus.CANDIDATE_FOUND,
                    RecoveryProposalStatus.HUMAN_REVIEW_RECOMMENDED,
                ):
                    ok, locator, val_err = await validate_candidate_eligibility(
                        page,
                        chosen,
                        step,
                        allowed_origins=allowed_origins,
                        timeout_ms=workflow.settings.timeout_ms,
                    )
                    cand_desc = f"{chosen.locator_strategy}={chosen.locator_value}"
                    if not ok or locator is None:
                        self.recovery_repo.create_attempt(
                            RecoveryAttemptRecord(
                                id=f"recatt_{uuid4().hex[:12]}",
                                execution_id=execution_id,
                                workflow_id=workflow.id,
                                workflow_version=workflow.version,
                                step_id=step.id,
                                step_name=step.name,
                                failure_class=failure_class,
                                tier=RecoveryTier.TIER3_AI_AGENT,
                                status="failed",
                                original_selector=orig_sel,
                                proposed_locator=cand_desc,
                                explanation=val_err or "Recovery Agent candidate failed validation.",
                                model_name=agent_res.metadata.model,
                                input_tokens=agent_res.metadata.input_tokens,
                                output_tokens=agent_res.metadata.output_tokens,
                                duration_ms=t3_ms,
                                created_at=datetime.now(timezone.utc),
                            )
                        )
                    else:
                        needs_human = (
                            step.requires_approval
                            or proposal.proposal_status
                            == RecoveryProposalStatus.HUMAN_REVIEW_RECOMMENDED
                            or bool(proposal.uncertainty_indicators)
                        )
                        approved_by_user = False
                        if needs_human:
                            pending_payload = PendingRecoveryApproval(
                                approval_id=f"recapr_{uuid4().hex[:10]}",
                                execution_id=execution_id,
                                workflow_id=workflow.id,
                                step_id=step.id,
                                step_name=step.name,
                                original_intent=step.intent,
                                failure_reason=error_message[:300],
                                proposed_locator=cand_desc,
                                candidate_label=chosen.accessible_name
                                or chosen.visible_text
                                or cand_desc,
                                explanation=proposal.explanation,
                                uncertainty="; ".join(proposal.uncertainty_indicators)
                                or "Replacement candidate requires explicit user approval.",
                                allowed_origins=sorted(allowed_origins),
                                created_at=datetime.now(timezone.utc),
                            )
                            slot = _PendingApprovalSlot(pending_payload)
                            self._pending_by_exec[execution_id] = slot
                            await self.event_manager.emit(
                                run_id,
                                RunEventType.RECOVERY_APPROVAL_REQUESTED,
                                "recovery_human_approval",
                                "waiting",
                                f"Waiting for user approval to replace '{step.name}' with '{pending_payload.candidate_label}'",
                                metadata=pending_payload.model_dump(mode="json"),
                            )
                            try:
                                await asyncio.wait_for(
                                    slot.event.wait(),
                                    timeout=self.approval_timeout_seconds,
                                )
                            except asyncio.TimeoutError:
                                slot.payload.status = "cancelled"
                                self._pending_by_exec.pop(execution_id, None)
                                msg = "Timed out waiting for human approval on recovery proposal."
                                await self.event_manager.emit(
                                    run_id,
                                    RunEventType.RECOVERY_FAILED,
                                    "recovery_human_approval",
                                    "failed",
                                    msg,
                                    metadata={"step_id": step.id},
                                )
                                return RecoveryResolution(
                                    recovered=False,
                                    failure_class=failure_class,
                                    explanation=msg,
                                )

                            decision = slot.decision
                            self._pending_by_exec.pop(execution_id, None)
                            if decision is None or decision.decision != "approve":
                                is_cancel = decision is not None and decision.decision == "cancel"
                                msg = (
                                    "User cancelled execution during recovery review."
                                    if is_cancel
                                    else "User rejected the proposed recovery replacement."
                                )
                                self.recovery_repo.create_attempt(
                                    RecoveryAttemptRecord(
                                        id=f"recatt_{uuid4().hex[:12]}",
                                        execution_id=execution_id,
                                        workflow_id=workflow.id,
                                        workflow_version=workflow.version,
                                        step_id=step.id,
                                        step_name=step.name,
                                        failure_class=failure_class,
                                        tier=RecoveryTier.HUMAN_REVIEW,
                                        status="rejected",
                                        original_selector=orig_sel,
                                        proposed_locator=cand_desc,
                                        explanation=msg,
                                        requires_approval=True,
                                        approved_by_user=False,
                                        duration_ms=t3_ms,
                                        created_at=datetime.now(timezone.utc),
                                    )
                                )
                                await self.event_manager.emit(
                                    run_id,
                                    RunEventType.RECOVERY_REJECTED,
                                    "recovery_human_approval",
                                    "failed",
                                    msg,
                                    metadata={"step_id": step.id},
                                )
                                return RecoveryResolution(
                                    recovered=False,
                                    cancelled_by_user=is_cancel,
                                    failure_class=failure_class,
                                    explanation=msg,
                                )

                            approved_by_user = True
                            await self.event_manager.emit(
                                run_id,
                                RunEventType.RECOVERY_APPROVAL_RECEIVED,
                                "recovery_human_approval",
                                "succeeded",
                                f"Approved replacement '{pending_payload.candidate_label}'",
                                metadata={"step_id": step.id},
                            )

                        self.recovery_repo.create_attempt(
                            RecoveryAttemptRecord(
                                id=f"recatt_{uuid4().hex[:12]}",
                                execution_id=execution_id,
                                workflow_id=workflow.id,
                                workflow_version=workflow.version,
                                step_id=step.id,
                                step_name=step.name,
                                failure_class=failure_class,
                                tier=RecoveryTier.TIER3_AI_AGENT,
                                status="candidate_found",
                                original_selector=orig_sel,
                                proposed_locator=cand_desc,
                                candidate_summary=chosen.accessible_name or chosen.visible_text,
                                explanation=proposal.explanation,
                                requires_approval=needs_human,
                                approved_by_user=approved_by_user if needs_human else None,
                                validation_passed=False,
                                model_name=agent_res.metadata.model,
                                input_tokens=agent_res.metadata.input_tokens,
                                output_tokens=agent_res.metadata.output_tokens,
                                duration_ms=t3_ms,
                                created_at=datetime.now(timezone.utc),
                            )
                        )
                        await self.event_manager.emit(
                            run_id,
                            RunEventType.RECOVERY_PROPOSAL_GENERATED,
                            "recovery_agent",
                            "succeeded",
                            f"Recovery Agent identified valid replacement: {chosen.accessible_name or cand_desc}",
                            duration_ms=t3_ms,
                            metadata={
                                "tier": RecoveryTier.TIER3_AI_AGENT.value,
                                "selector_used": cand_desc,
                                "model": agent_res.metadata.model,
                                "step_id": step.id,
                            },
                        )
                        return RecoveryResolution(
                            recovered=True,
                            tier_used=3,
                            tier_enum=RecoveryTier.TIER3_AI_AGENT,
                            locator=locator,
                            selector_used=cand_desc,
                            replacement_strategy=chosen.locator_strategy,
                            replacement_value=chosen.locator_value,
                            approved_by_user=approved_by_user,
                            failure_class=failure_class,
                            explanation=proposal.explanation,
                        )
                else:
                    self.recovery_repo.create_attempt(
                        RecoveryAttemptRecord(
                            id=f"recatt_{uuid4().hex[:12]}",
                            execution_id=execution_id,
                            workflow_id=workflow.id,
                            workflow_version=workflow.version,
                            step_id=step.id,
                            step_name=step.name,
                            failure_class=failure_class,
                            tier=RecoveryTier.TIER3_AI_AGENT,
                            status="failed",
                            original_selector=orig_sel,
                            explanation=proposal.explanation,
                            model_name=agent_res.metadata.model,
                            input_tokens=agent_res.metadata.input_tokens,
                            output_tokens=agent_res.metadata.output_tokens,
                            duration_ms=t3_ms,
                            created_at=datetime.now(timezone.utc),
                        )
                    )
            except Exception as exc:
                self.recovery_repo.create_attempt(
                    RecoveryAttemptRecord(
                        id=f"recatt_{uuid4().hex[:12]}",
                        execution_id=execution_id,
                        workflow_id=workflow.id,
                        workflow_version=workflow.version,
                        step_id=step.id,
                        step_name=step.name,
                        failure_class=failure_class,
                        tier=RecoveryTier.TIER3_AI_AGENT,
                        status="failed",
                        original_selector=orig_sel,
                        explanation=f"Recovery Agent error: {str(exc)[:240]}",
                        duration_ms=int((time.perf_counter() - t3_start) * 1000),
                        created_at=datetime.now(timezone.utc),
                    )
                )

        final_msg = (
            f"All recovery strategies exhausted for step '{step.name}'. Execution stopped safely."
        )
        await self.event_manager.emit(
            run_id,
            RunEventType.RECOVERY_FAILED,
            "recovery_manager",
            "failed",
            final_msg,
            metadata={"step_id": step.id, "failure_class": failure_class.value},
        )
        return RecoveryResolution(
            recovered=False,
            failure_class=failure_class,
            explanation=final_msg,
        )
