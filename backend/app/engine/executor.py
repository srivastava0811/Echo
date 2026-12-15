"""Deterministic Playwright Chromium workflow execution engine."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
import time
from typing import TYPE_CHECKING, Any

from app.core.exceptions import AppError
from app.core.logging import get_logger
from app.engine.action_registry import ActionRegistry
from app.engine.actions.base import ActionExecutionContext
from app.engine.browser_manager import BrowserManager
from app.engine.element_resolver import ElementResolutionError, build_recovery_request
from app.engine.recovery.recovery_manager import RecoveryManager, RecoveryResolution
from app.engine.result_validator import validate_step_outcomes
from app.engine.variable_resolver import VariableResolver
from app.recording.sanitizer import sanitize_url
from app.schemas.events import RunEventType
from app.schemas.execution import (
    ExecutionMode,
    ExecutionStatus,
    ExtractedOutput,
    OutcomeValidationStatus,
    RecoveryRequest,
    StepExecutionResult,
    StepValidationOutcome,
)
from app.schemas.workflow import WorkflowDefinition, WorkflowStep
from app.utils.urls import normalize_origin

if TYPE_CHECKING:
    from app.orchestrator.events import RunEventManager
    from app.orchestrator.state import RunControlRegistry

logger = get_logger("echo.engine.executor")


@dataclass
class ExecutionOutcome:
    """Complete structured outcome returned by WorkflowExecutor."""

    status: ExecutionStatus
    validation_status: OutcomeValidationStatus
    step_results: list[StepExecutionResult]
    extracted_outputs: list[ExtractedOutput]
    sources_checked: list[str]
    completed_step_count: int
    failed_step_id: str | None = None
    error_summary: str | None = None
    recovery_request: RecoveryRequest | None = None


def _ordered_steps(workflow: WorkflowDefinition) -> list[WorkflowStep]:
    step_map = {step.id: step for step in workflow.steps}
    has_next = any(step.next_step is not None for step in workflow.steps)
    if not has_next:
        return list(workflow.steps)

    ordered: list[WorkflowStep] = []
    cur: str | None = workflow.entry_step or workflow.steps[0].id
    seen: set[str] = set()
    while cur is not None and cur not in seen:
        seen.add(cur)
        step = step_map[cur]
        ordered.append(step)
        cur = step.next_step
    return ordered


class WorkflowExecutor:
    """Executes an approved WorkflowDefinition step-by-step via Playwright Chromium."""

    def __init__(
        self,
        *,
        browser_manager: BrowserManager,
        action_registry: ActionRegistry,
        event_manager: RunEventManager,
        run_control: RunControlRegistry,
        recovery_manager: RecoveryManager | None = None,
    ) -> None:
        self.browser_manager = browser_manager
        self.action_registry = action_registry
        self.event_manager = event_manager
        self.run_control = run_control
        self.recovery_manager = recovery_manager

    async def execute_workflow(
        self,
        workflow: WorkflowDefinition,
        *,
        execution_id: str,
        run_id: str,
        sanitized_inputs: dict[str, str | int | float | bool],
        execution_mode: ExecutionMode,
        allowed_execution_origins: list[str],
    ) -> ExecutionOutcome:
        steps = _ordered_steps(workflow)
        backend_origins = {normalize_origin(o) for o in allowed_execution_origins if o}
        wf_origins = {normalize_origin(o) for o in (workflow.permissions.allowed_origins or []) if o}
        effective_origins = sorted(backend_origins & wf_origins) if wf_origins else sorted(backend_origins)

        if not effective_origins:
            raise AppError(
                code="UNAUTHORIZED_ORIGIN",
                message="Workflow has no authorized origins permitted by backend configuration.",
                status_code=403,
            )

        await self.event_manager.emit(
            run_id,
            RunEventType.EXECUTION_STARTED,
            "playwright_browser",
            "running",
            f"Launching isolated Chromium ({execution_mode.value})",
            metadata={"execution_id": execution_id, "allowed_origins": effective_origins},
        )

        browser_start = time.perf_counter()
        session = await self.browser_manager.open_session(
            execution_id,
            execution_mode=execution_mode,
            allowed_origins=effective_origins,
            allow_external_navigation=False,
            timeout_ms=workflow.settings.timeout_ms,
        )
        await self.event_manager.emit(
            run_id,
            RunEventType.STEP_STARTED,
            "playwright_browser",
            "succeeded",
            f"Chromium context ready ({execution_mode.value})",
            duration_ms=int((time.perf_counter() - browser_start) * 1000),
        )

        step_results: list[StepExecutionResult] = []
        runtime_vars: dict[str, Any] = {}
        extracted_outputs: dict[str, ExtractedOutput] = {}
        sources_checked: list[str] = []
        baseline_page_text: str | None = None
        completed_steps = 0
        overall_validation = OutcomeValidationStatus.ACTION_COMPLETED
        recovery_req: RecoveryRequest | None = None

        try:
            for idx, step in enumerate(steps):
                # Resolve assertions as well as action values; never mutate approved definitions.
                step = step.model_copy(deep=True)
                for condition in [*step.preconditions, *step.expected_outcomes]:
                    condition.expected = VariableResolver.resolve_string(condition.expected, sanitized_inputs, runtime_vars)
                if self.run_control.is_cancelled(execution_id):
                    raise asyncio.CancelledError()

                step_started_at = datetime.now(timezone.utc)
                step_t0 = time.perf_counter()

                await self.event_manager.emit(
                    run_id,
                    RunEventType.STEP_STARTED,
                    "step_runner",
                    "running",
                    f"Step {idx + 1}/{len(steps)}: {step.name}",
                    metadata={
                        "step_id": step.id,
                        "step_index": idx + 1,
                        "total_steps": len(steps),
                        "step_name": step.name,
                        "action_type": step.type.value,
                    },
                )

                resolved_params = VariableResolver.resolve_parameters(
                    step.parameters, sanitized_inputs, runtime_vars
                )

                max_attempts = (
                    workflow.settings.max_retries + 1
                    if step.repeatable and not step.requires_approval
                    else 1
                )

                last_error: str | None = None
                last_failure_cat = "execution_error"
                last_attempt_history: list[str] = []
                selector_used: str | None = None
                step_outcomes: list[StepValidationOutcome] = []
                step_val_status = OutcomeValidationStatus.ACTION_COMPLETED
                succeeded_attempt = 0
                recovery_tier_used: int | None = None
                active_recovery_res: RecoveryResolution | None = None

                for attempt in range(1, max_attempts + 1):
                    if self.run_control.is_cancelled(execution_id):
                        raise asyncio.CancelledError()

                    ctx = ActionExecutionContext(
                        execution_id=execution_id,
                        workflow=workflow,
                        step=step,
                        resolved_parameters=resolved_params,
                        permissions=workflow.permissions,
                        page=session.page,
                        timeout_ms=workflow.settings.timeout_ms,
                        allowed_origins=set(effective_origins),
                        runtime_variables=runtime_vars,
                        extracted_outputs=extracted_outputs,
                        baseline_page_text=baseline_page_text,
                    )

                    try:
                        if step.preconditions:
                            pre_status, pre_outcomes = await validate_step_outcomes(session.page,
                                step.preconditions, extracted_outputs=extracted_outputs)
                            if pre_status != OutcomeValidationStatus.OUTCOME_VALIDATED:
                                raise AppError(code="PRECONDITION_FAILED", message="; ".join(
                                    o.details or o.condition_type for o in pre_outcomes if not o.passed), status_code=422)
                        handler = self.action_registry.get_handler(step.type)
                        handler_res = await handler(ctx)
                        selector_used = handler_res.selector_used
                        baseline_page_text = ctx.baseline_page_text
                        if handler_res.validation_passed is True:
                            step_val_status = OutcomeValidationStatus.OUTCOME_VALIDATED
                            overall_validation = OutcomeValidationStatus.OUTCOME_VALIDATED

                        if handler_res.extracted_output is not None:
                            out_rec = handler_res.extracted_output
                            await self.event_manager.emit(
                                run_id,
                                RunEventType.OUTPUT_GENERATED,
                                "output_extraction",
                                "succeeded" if out_rec.valid else "failed",
                                f"Extracted '{out_rec.output_id}' from {out_rec.source_url}",
                                metadata={
                                    "output_id": out_rec.output_id,
                                    "source_step_id": out_rec.source_step_id,
                                    "source_url": out_rec.source_url,
                                    "valid": out_rec.valid,
                                },
                            )
                            if not out_rec.valid:
                                raise AppError(code="EXTRACTION_INCOMPLETE", message=out_rec.validation_error or "Incomplete extraction", status_code=422)
                            step_val_status = OutcomeValidationStatus.OUTCOME_VALIDATED
                            overall_validation = OutcomeValidationStatus.OUTCOME_VALIDATED
                            if out_rec.repairs and self.recovery_manager:
                                await self.recovery_manager.persist_extraction_repairs(
                                    workflow=workflow, step=step, output=out_rec, run_id=run_id, execution_id=execution_id)
                                recovery_tier_used = 1

                        # Validate step expected outcomes if defined
                        if step.expected_outcomes:
                            await self.event_manager.emit(
                                run_id,
                                RunEventType.VALIDATION_STARTED,
                                "outcome_validation",
                                "running",
                                f"Validating {len(step.expected_outcomes)} condition(s) for {step.id}",
                                metadata={"step_id": step.id},
                            )
                            step_val_status, step_outcomes = await validate_step_outcomes(
                                session.page,
                                step.expected_outcomes,
                                extracted_outputs=extracted_outputs,
                                baseline_text=baseline_page_text,
                            )
                            if step_val_status == OutcomeValidationStatus.OUTCOME_VALIDATED:
                                overall_validation = OutcomeValidationStatus.OUTCOME_VALIDATED
                                await self.event_manager.emit(
                                    run_id,
                                    RunEventType.VALIDATION_COMPLETED,
                                    "outcome_validation",
                                    "succeeded",
                                    f"Validated expected outcomes for {step.id}",
                                    metadata={"step_id": step.id},
                                )
                            else:
                                overall_validation = step_val_status
                                last_error = "; ".join(
                                    o.details or o.condition_type
                                    for o in step_outcomes
                                    if not o.passed
                                )
                                await self.event_manager.emit(
                                    run_id,
                                    RunEventType.VALIDATION_FAILED,
                                    "outcome_validation",
                                    "failed",
                                    last_error or f"Outcome validation failed for {step.id}",
                                    metadata={"step_id": step.id},
                                )
                                # Never blindly retry if outcome is uncertain!
                                if step_val_status == OutcomeValidationStatus.OUTCOME_UNCERTAIN:
                                    succeeded_attempt = attempt
                                    break
                                raise AppError(
                                    code="OUTCOME_VALIDATION_FAILED",
                                    message=last_error or "Expected step outcome did not match.",
                                    status_code=422,
                                )

                        succeeded_attempt = attempt
                        break
                    except ElementResolutionError as ere:
                        last_error = ere.message
                        last_failure_cat = ere.failure_category
                        last_attempt_history = ere.attempt_history
                        if attempt < max_attempts:
                            await asyncio.sleep(0.35)
                            continue
                        # Exhausted normal retries on original locator -> invoke Phase 3 RecoveryManager
                        if (
                            self.recovery_manager is not None
                            and workflow.settings.self_healing
                        ):
                            rec_res = await self.recovery_manager.attempt_step_recovery(
                                execution_id=execution_id,
                                run_id=run_id,
                                workflow=workflow,
                                step=step,
                                page=session.page,
                                allowed_origins=set(effective_origins),
                                failure_category=last_failure_cat,
                                error_message=last_error,
                                attempt_history=last_attempt_history,
                            )
                            if rec_res.cancelled_by_user:
                                raise asyncio.CancelledError()
                            if rec_res.recovered and rec_res.locator is not None:
                                recovered_validated = False
                                try:
                                    rec_ctx = ActionExecutionContext(
                                        execution_id=execution_id,
                                        workflow=workflow,
                                        step=step,
                                        resolved_parameters=resolved_params,
                                        permissions=workflow.permissions,
                                        page=session.page,
                                        timeout_ms=workflow.settings.timeout_ms,
                                        allowed_origins=set(effective_origins),
                                        runtime_variables=runtime_vars,
                                        extracted_outputs=extracted_outputs,
                                        baseline_page_text=baseline_page_text,
                                        override_locator=rec_res.locator,
                                        override_selector_desc=rec_res.selector_used,
                                    )
                                    handler = self.action_registry.get_handler(step.type)
                                    handler_res = await handler(rec_ctx)
                                    selector_used = handler_res.selector_used or rec_res.selector_used
                                    baseline_page_text = rec_ctx.baseline_page_text

                                    if step.expected_outcomes:
                                        step_val_status, step_outcomes = await validate_step_outcomes(
                                            session.page,
                                            step.expected_outcomes,
                                            extracted_outputs=extracted_outputs,
                                            baseline_text=baseline_page_text,
                                        )
                                        if step_val_status == OutcomeValidationStatus.OUTCOME_UNCERTAIN:
                                            succeeded_attempt = attempt
                                            break
                                        if step_val_status != OutcomeValidationStatus.OUTCOME_VALIDATED:
                                            last_error = "Recovered action failed expected outcome validation."
                                            break

                                    elif handler_res.validation_passed is True:
                                        step_val_status = OutcomeValidationStatus.OUTCOME_VALIDATED
                                    else:
                                        # Interactability is insufficient evidence of recovered intent.
                                        step_val_status = OutcomeValidationStatus.OUTCOME_UNCERTAIN
                                        last_error = "Recovered action has no independent outcome check; stopped for review."
                                        succeeded_attempt = attempt
                                        break

                                    succeeded_attempt = attempt
                                    recovery_tier_used = rec_res.tier_used
                                    active_recovery_res = rec_res
                                    recovered_validated = True
                                    overall_validation = OutcomeValidationStatus.OUTCOME_VALIDATED
                                    self.recovery_manager.persist_verified_repair(
                                        workflow=workflow,
                                        step=step,
                                        resolution=rec_res,
                                        validation_evidence=(
                                            f"Step '{step.id}' completed and validated ({selector_used})"
                                        ),
                                    )
                                except Exception as rec_exc:
                                    last_error = f"Recovered execution failed: {str(rec_exc)[:300]}"
                                finally:
                                    await self.recovery_manager.finalize_recovery_outcome(
                                        execution_id=execution_id, run_id=run_id, step=step, validated=recovered_validated)
                            else:
                                last_error = rec_res.explanation or last_error
                    except AppError as ae:
                        last_error = ae.message
                        last_failure_cat = ae.code.lower()
                        # Permission/security/non-repeatable errors never retry
                        if ae.status_code == 403 or ae.code in {"PRECONDITION_FAILED", "EXTRACTION_INCOMPLETE", "OUTCOME_VALIDATION_FAILED"} or attempt >= max_attempts:
                            break
                        await asyncio.sleep(0.3)
                    except asyncio.CancelledError:
                        raise
                    except Exception as exc:
                        last_error = str(exc)[:500]
                        last_failure_cat = "browser_action_error"
                        if attempt >= max_attempts:
                            break
                        await asyncio.sleep(0.3)

                duration_ms = int((time.perf_counter() - step_t0) * 1000)

                # Record real visited page URL cleanly
                current_url = session.page.url
                if current_url and not current_url.startswith("about:blank"):
                    sanitized_cur, _ = sanitize_url(current_url)
                    if sanitized_cur not in sources_checked:
                        sources_checked.append(sanitized_cur)

                if succeeded_attempt > 0 and step_val_status == OutcomeValidationStatus.OUTCOME_UNCERTAIN:
                    step_results.append(
                        StepExecutionResult(
                            step_id=step.id,
                            step_name=step.name,
                            action_type=step.type.value,
                            status=ExecutionStatus.OUTCOME_UNCERTAIN,
                            validation_status=OutcomeValidationStatus.OUTCOME_UNCERTAIN,
                            validation_outcomes=step_outcomes,
                            started_at=step_started_at,
                            completed_at=datetime.now(timezone.utc),
                            duration_ms=duration_ms,
                            attempts=succeeded_attempt,
                            selector_used=selector_used,
                            error_message=last_error,
                        )
                    )
                    return ExecutionOutcome(
                        status=ExecutionStatus.OUTCOME_UNCERTAIN,
                        validation_status=OutcomeValidationStatus.OUTCOME_UNCERTAIN,
                        step_results=step_results,
                        extracted_outputs=list(extracted_outputs.values()),
                        sources_checked=sources_checked,
                        completed_step_count=completed_steps,
                        failed_step_id=step.id,
                        error_summary=last_error or "Step outcome uncertain; stopped safely.",
                    )

                if succeeded_attempt == 0:
                    if last_failure_cat in (
                        "element_not_found",
                        "ambiguous_selector",
                        "element_disabled",
                        "missing_selectors",
                    ):
                        recovery_req = await build_recovery_request(
                            execution_id=execution_id,
                            workflow_id=workflow.id,
                            workflow_version=workflow.version,
                            step=step,
                            permissions=workflow.permissions,
                            page=session.page,
                            failure_category=last_failure_cat,
                            attempt_history=last_attempt_history,
                        )

                    step_results.append(
                        StepExecutionResult(
                            step_id=step.id,
                            step_name=step.name,
                            action_type=step.type.value,
                            status=ExecutionStatus.FAILED,
                            validation_status=OutcomeValidationStatus.ACTION_FAILED,
                            validation_outcomes=step_outcomes,
                            started_at=step_started_at,
                            completed_at=datetime.now(timezone.utc),
                            duration_ms=duration_ms,
                            attempts=max_attempts,
                            selector_used=selector_used,
                            error_message=(last_error or "Step failed")[:1000],
                        )
                    )
                    await self.event_manager.emit(
                        run_id,
                        RunEventType.STEP_FAILED,
                        "step_runner",
                        "failed",
                        f"Step {step.id} ({step.name}) failed: {last_error}",
                        duration_ms=duration_ms,
                        metadata={
                            "step_id": step.id,
                            "failure_category": last_failure_cat,
                            "recovery_request_prepared": recovery_req is not None,
                        },
                    )
                    return ExecutionOutcome(
                        status=ExecutionStatus.FAILED,
                        validation_status=OutcomeValidationStatus.ACTION_FAILED,
                        step_results=step_results,
                        extracted_outputs=list(extracted_outputs.values()),
                        sources_checked=sources_checked,
                        completed_step_count=completed_steps,
                        failed_step_id=step.id,
                        error_summary=(last_error or f"Step '{step.id}' failed.")[:1000],
                        recovery_request=recovery_req,
                    )

                completed_steps += 1
                step_results.append(
                    StepExecutionResult(
                        step_id=step.id,
                        step_name=step.name,
                        action_type=step.type.value,
                        status=ExecutionStatus.SUCCEEDED,
                        validation_status=step_val_status,
                        validation_outcomes=step_outcomes,
                        started_at=step_started_at,
                        completed_at=datetime.now(timezone.utc),
                        duration_ms=duration_ms,
                        attempts=succeeded_attempt,
                        recovery_tier_used=recovery_tier_used,
                        selector_used=selector_used,
                    )
                )
                await self.event_manager.emit(
                    run_id,
                    RunEventType.STEP_COMPLETED,
                    "step_runner",
                    "succeeded",
                    (
                        f"Completed step {idx + 1}/{len(steps)}: {step.name} (recovered via Tier {recovery_tier_used})"
                        if recovery_tier_used
                        else f"Completed step {idx + 1}/{len(steps)}: {step.name}"
                    ),
                    duration_ms=duration_ms,
                    metadata={
                        "step_id": step.id,
                        "step_index": idx + 1,
                        "total_steps": len(steps),
                        "selector_used": selector_used,
                        "recovery_tier_used": recovery_tier_used,
                        "recovery_explanation": (
                            active_recovery_res.explanation if active_recovery_res else None
                        ),
                    },
                )

            missing_outputs = [o.id for o in workflow.outputs if o.id not in extracted_outputs or not extracted_outputs[o.id].valid]
            last_browser_action = next((s for s in reversed(steps) if s.type.value in {"click", "submit", "fill", "select", "navigate", "extract", "validate"}), None)
            uncertain_objective = not workflow.outputs and (
                overall_validation != OutcomeValidationStatus.OUTCOME_VALIDATED or (
                    last_browser_action and last_browser_action.type.value in {"click", "submit"} and not last_browser_action.expected_outcomes))
            if missing_outputs or uncertain_objective:
                return ExecutionOutcome(status=ExecutionStatus.OUTCOME_UNCERTAIN,
                    validation_status=OutcomeValidationStatus.OUTCOME_UNCERTAIN,
                    step_results=step_results, extracted_outputs=list(extracted_outputs.values()),
                    sources_checked=sources_checked, completed_step_count=completed_steps,
                    error_summary=("Required outputs missing or incomplete: " + ", ".join(missing_outputs)) if missing_outputs else "Actions completed, but the workflow objective has no independent result check.")
            return ExecutionOutcome(
                status=ExecutionStatus.COMPLETED,
                validation_status=overall_validation,
                step_results=step_results,
                extracted_outputs=list(extracted_outputs.values()),
                sources_checked=sources_checked,
                completed_step_count=completed_steps,
            )
        finally:
            await self.browser_manager.close_session(execution_id)
